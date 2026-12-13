import hashlib
import json
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path


def now() -> str:
    return datetime.now(UTC).isoformat()


def identifier() -> str:
    return uuid.uuid4().hex


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


@lru_cache(maxsize=1)
def knowledge() -> dict:
    data = json.loads((Path(__file__).parent / "knowledge.json").read_text())
    source_ids = {s["id"] for s in data["sources"]}
    for rule in data["rules"]:
        if not set(rule["source_ids"]) <= source_ids:
            raise RuntimeError("Правило ссылается на отсутствующий источник")
    return data


def context_key(contexts: list[str]) -> str:
    return ",".join(sorted(set(contexts)))


def offsets(db, pid: str, epoch: int) -> dict:
    rows = db.execute(
        """SELECT f.observation_id,f.rule_id,f.value,f.reason,f.updated_at,
        o.species,o.context_key FROM feedback f
        JOIN observations o ON o.id=f.observation_id
        WHERE f.profile_id=? AND f.epoch=? ORDER BY f.updated_at,f.observation_id""",
        (pid, epoch),
    ).fetchall()
    result = {}
    for row in rows:
        key = (row["species"], row["context_key"], row["rule_id"])
        group = result.setdefault(
            key, {"bonus": 0, "count": 0, "votes": 0, "evidence": []}
        )
        group["count"] += 1
        group["votes"] += row["value"]
        group["evidence"].append(
            {k: row[k] for k in ("observation_id", "value", "reason", "updated_at")}
        )
    for group in result.values():
        group["bonus"] = max(-6, min(6, group["votes"] * 2))
    return result


def adaptation(db, profile) -> dict:
    rules = {r["id"]: r for r in knowledge()["rules"]}
    weights = []
    for (species, key, rid), value in offsets(
        db, profile["id"], profile["epoch"]
    ).items():
        weights.append(
            {
                "species": species,
                "context_key": key,
                "rule_id": rid,
                "title": rules[rid]["title"],
                **value,
            }
        )
    recent = [
        dict(r)
        for r in db.execute(
            """SELECT f.*,o.species,o.context_key FROM feedback f
        JOIN observations o ON o.id=f.observation_id
        WHERE f.profile_id=? ORDER BY f.updated_at DESC LIMIT 10""",
            (profile["id"],),
        )
    ]
    return {
        "epoch": profile["epoch"],
        "weights": weights,
        "recent": recent,
        "feedback_count": sum(w["count"] for w in weights),
        "reason": (
            "Начальная поправка 0. Отзыв с обоснованием даёт +2 или −2 к "
            "порядку гипотез, максимум ±6. Учитываются только ваши отзывы "
            "для того же вида и точного набора контекстов. Индекс "
            "согласованности, источники и правила не меняются."
        ),
    }


def interpret(data: dict, adjustments: dict) -> dict:
    kb = knowledge()
    species = next(s for s in kb["species"] if s["id"] == data["species"])
    selected = set(data["signals"])
    contexts = set(data["contexts"])
    signal_labels = {s["id"]: s["label"] for s in species["signals"]}
    context_labels = {c["id"]: c["label"] for c in kb["contexts"]}
    contradictions = [pair for pair in kb["contradictions"] if set(pair) <= selected]
    candidates = []
    key = context_key(data["contexts"])
    for rule in kb["rules"]:
        if rule["species"] != data["species"]:
            continue
        matches = [
            {"id": sid, "label": signal_labels[sid], "weight": weight}
            for sid, weight in rule["support"].items()
            if sid in selected
        ]
        against = [
            {"id": sid, "label": signal_labels[sid]}
            for sid in rule["against"]
            if sid in selected
        ]
        context_matches = [
            {"id": cid, "label": context_labels[cid]}
            for cid in rule["contexts"]
            if cid in contexts
        ]
        signal_sum = sum(m["weight"] for m in matches)
        context_count = min(2, len(context_matches))
        raw = 20 + 10 * signal_sum + 5 * context_count - 15 * len(against)
        score = max(0, min(85, raw)) if matches else 0
        cap = 85
        if len(matches) == 1:
            cap = 45
        if contradictions:
            cap = 35
        score = min(score, cap)
        bonus = (
            adjustments.get((data["species"], key, rule["id"]), {}).get("bonus", 0)
            if matches
            else 0
        )
        candidates.append(
            {
                **rule,
                "matches": matches,
                "against_matches": against,
                "context_matches": context_matches,
                "score": score,
                "bonus": bonus,
                "adaptation_evidence": adjustments.get(
                    (data["species"], key, rule["id"]), {}
                ).get("evidence", [])
                if matches
                else [],
                "rank_score": score + bonus if matches else 0,
                "supported": bool(matches),
                "calculation": {
                    "start": 20,
                    "signal_sum": signal_sum,
                    "context_count": context_count,
                    "against_count": len(against),
                    "raw": raw if matches else 0,
                    "cap": cap,
                    "formula": (
                        "20 + 10 × сумма весов признаков + 5 × контексты (до 2) − 15 × "
                        "противоречащие признаки; затем ограничения"
                    ),
                },
                "sources": [s for s in kb["sources"] if s["id"] in rule["source_ids"]],
            }
        )
    candidates.sort(key=lambda c: (-int(c["supported"]), -c["rank_score"], c["id"]))
    supported = [c for c in candidates if c["supported"]]
    status = "interpreted"
    reasons = []
    if not supported:
        status = "insufficient"
        reasons.append(
            "Нет отмеченных признаков, на которые опираются правила этого "
            "вида. Описание сохранено как заметка и автоматически не "
            "распознаётся."
        )
    if contradictions:
        status = "insufficient"
        reasons.append(
            "Одновременно отмечены противоположные позы. Уточните, что "
            "происходило в один момент, и создайте новое наблюдение."
        )
    if supported and not contradictions:
        top = supported[0]
        if top["against_matches"]:
            status = "limited"
            reasons.append(
                "Есть признаки против этой гипотезы. Уточните позу и "
                "последовательность событий; уверенный вывод невозможен."
            )
        if len(top["matches"]) < 2 or top["score"] < 50:
            status = "limited"
            reasons.append(
                "Данных мало: добавьте позу, движения и обстоятельства. Один "
                "сигнал не раскрывает состояние животного."
            )
        if len(supported) > 1 and abs(top["score"] - supported[1]["score"]) < 15:
            status = "limited"
            reasons.append(
                "Несколько объяснений близки по признакам; однозначного вывода нет."
            )
    return {
        "knowledge_version": kb["version"],
        "species": data["species"],
        "species_label": species["label"],
        "status": status,
        "reasons": reasons,
        "candidates": candidates,
        "contradictions": [[signal_labels[s] for s in pair] for pair in contradictions],
        "input": data,
        "context_key": key,
        "confidence_note": (
            "Индекс 0–85 показывает согласованность отмеченных признаков с "
            "правилом. Числа заданы для прототипа: это не вероятность, не "
            "диагноз и не подтверждение научного факта. Обратная связь "
            "меняет только порядок близких гипотез."
        ),
        "next_steps": (
            "Наблюдайте с дистанции и не вызывайте реакцию специально. При "
            "резком или необъяснимом изменении поведения обсудите его с "
            "ветеринарным специалистом."
        ),
    }

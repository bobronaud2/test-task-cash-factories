import copy
import hashlib
import json
import random
import uuid
from datetime import UTC, datetime


def now() -> str:
    return datetime.now(UTC).isoformat()


def identifier() -> str:
    return uuid.uuid4().hex


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def adaptation(db, profile_id: str) -> dict:
    epoch = db.execute(
        "SELECT epoch FROM profiles WHERE id=?", (profile_id,)
    ).fetchone()[0]
    rows = db.execute(
        """SELECT score,snapshot FROM attempts WHERE profile_id=? AND epoch=?
        AND completed_at IS NOT NULL ORDER BY completed_at DESC,id DESC LIMIT 10""",
        (profile_id, epoch),
    ).fetchall()
    total = sum(len(json.loads(row["snapshot"])["questions"]) for row in rows)
    rate = sum(row["score"] for row in rows) / total if total else None
    options = 4
    if len(rows) >= 3:
        options = 3 if rate < 0.5 else 5 if rate > 0.8 else 4
    return {
        "epoch": epoch,
        "attempt_count": len(rows),
        "accuracy": rate,
        "option_count": options,
        "reason": (
            "До трёх завершённых попыток — четыре варианта. Затем последние десять "
            "попыток: менее 50% верных — три, более 80% — пять, иначе четыре. "
            "Изменение применяется только к новым генерациям."
        ),
    }


def generate(materials: dict, option_count: int, seed: str) -> list[dict]:
    candidates = materials["candidates"]
    texts = [q for q in candidates if q["kind"] == "text"]
    images = [q for q in candidates if q["kind"] == "image"]
    if len(texts) < 8 or len(images) < 2:
        raise ValueError(
            "Недостаточно проверяемых материалов: нужны восемь текстовых вопросов "
            "и два изображения с лицензией. "
            "Выберите другую тему или повторите загрузку."
        )
    rng = random.Random(seed)
    rng.shuffle(texts)
    rng.shuffle(images)
    result = []
    for index in range(5):
        chosen = [texts[(index + j) % len(texts)] for j in range(4)]
        chosen.append(images[index % len(images)])
        questions = []
        for original in chosen:
            q = copy.deepcopy(original)
            seen = {q["answer"].casefold()}
            distractors = []
            for value in q.pop("alternatives"):
                key = value.strip().casefold()
                if key and key not in seen:
                    seen.add(key)
                    distractors.append(value.strip())
            rng.shuffle(distractors)
            options = [q["answer"], *distractors[: option_count - 1]]
            if len(options) != option_count:
                raise ValueError("Недостаточно различных вариантов ответа")
            rng.shuffle(options)
            q["options"] = options
            questions.append(q)
        rng.shuffle(questions)
        result.append(
            {
                "title": f"{materials['title']} · выпуск {index + 1}",
                "questions": questions,
            }
        )
    return result


def player_view(snapshot: dict, completed: bool) -> dict:
    data = copy.deepcopy(snapshot)
    if not completed:
        data.pop("source_context", None)
        for question in data["questions"]:
            for key in ("answer", "explanation", "sources", "fact_id"):
                question.pop(key, None)
            # Attribution can identify the object; show after finishing.
            if question.get("media"):
                question["media"] = {"url": question["media"]["url"]}
    return data

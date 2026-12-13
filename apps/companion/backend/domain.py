import hashlib
import json
import re
import uuid
from datetime import UTC, datetime

from .content import PERSONA, STORY, TOPICS


def now() -> str:
    return datetime.now(UTC).isoformat()


def identifier() -> str:
    return uuid.uuid4().hex


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def mood_name(value: int) -> str:
    return (
        "Немного задумчива"
        if value < 0
        else "Спокойна"
        if value == 0
        else "Воодушевлена"
    )


def classify(text: str) -> str:
    for key, pattern in (
        ("books", r"книг|чита|роман|писател"),
        ("art", r"рису|выстав|творч|ник[ау]|лев|льв"),
        ("city", r"город|петербург|прогул|улиц"),
    ):
        if re.search(pattern, text, re.I):
            return key
    return "life"


def extract_memory(text: str) -> list[tuple[str, str]]:
    patterns = [
        ("name", r"(?:меня зовут|моё имя|мое имя)\s+([^.!?\n]{1,60})"),
        ("city", r"я живу\s+(?:в|во)\s+([^.!?\n]{1,80})"),
        ("work", r"я работаю\s+([^.!?\n]{1,120})"),
        ("likes", r"я люблю\s+([^.!?\n]{1,160})"),
        ("note", r"запомни\s*:\s*([^\n]{1,300})"),
    ]
    return [
        (kind, match.group(1).strip())
        for kind, pattern in patterns
        if (match := re.search(r"(?:^|[.!?\n])\s*" + pattern, text, re.I))
    ]


def save_memories(db, pid: str, text: str, message_id: str) -> None:
    for kind, value in extract_memory(text):
        db.execute(
            """INSERT INTO memories
            (id,profile_id,kind,value,source_message_id,updated_at)
            VALUES(?,?,?,?,?,?) ON CONFLICT(profile_id,kind) DO UPDATE SET
            value=excluded.value,source_message_id=excluded.source_message_id,
            updated_at=excluded.updated_at""",
            (identifier(), pid, kind, value, message_id, now()),
        )


def adaptation(db, profile) -> dict:
    rows = db.execute(
        """SELECT f.*,m.topic FROM feedback f JOIN messages m ON m.id=f.message_id
        WHERE f.profile_id=? AND f.epoch=? ORDER BY f.updated_at,f.message_id""",
        (profile["id"], profile["epoch"]),
    ).fetchall()
    brief = sum(r["style"] == "shorter" for r in rows)
    detailed = sum(r["style"] == "longer" for r in rows)
    proactive = sum(r["style"] == "more_initiative" for r in rows)
    quiet = sum(r["style"] == "less_initiative" for r in rows)
    length = clamp(2 + detailed - brief, 1, 3)
    initiative = clamp(2 + proactive - quiet, 1, 3)
    weights = {topic: 0 for topic in TOPICS}
    for row in rows:
        weights[row["topic"]] += row["topic_vote"]
    weights = {topic: clamp(value, -3, 3) for topic, value in weights.items()}
    recent = db.execute(
        """SELECT topic,count(*) AS total FROM messages
        WHERE profile_id=? AND role='user'
        GROUP BY topic""",
        (profile["id"],),
    ).fetchall()
    return {
        "epoch": profile["epoch"],
        "length": length,
        "initiative": initiative,
        "weights": weights,
        "feedback_count": len(rows),
        "observed_topics": {r["topic"]: r["total"] for r in recent},
        "reason": (
            "Начальные длина и инициатива — 2 из 3. Каждый отзыв сдвигает "
            "выбранный параметр на 1 в пределах 1–3; интерес к теме меняется в"
            " пределах −3…+3. Сброс начинает новый период, не удаляя переписку"
            " и память."
        ),
        "recent": [
            {
                "style": r["style"],
                "topic": r["topic"],
                "topic_vote": r["topic_vote"],
                "updated_at": r["updated_at"],
            }
            for r in rows[-5:]
        ],
    }


def advance(db, profile, manual: bool = False) -> dict | None:
    today = now()[:10]
    if not manual and profile["last_visit"][:10] >= today:
        return None
    step = profile["story_step"]
    if step >= len(STORY):
        db.execute(
            "UPDATE profiles SET last_visit=? WHERE id=?", (now(), profile["id"])
        )
        return None
    story = STORY[step]
    mood = clamp(profile["mood"] + story["delta"], -3, 3)
    stamp = now()
    db.execute(
        """INSERT INTO events
        (profile_id,step,title,body,mood_delta,mood_after,reason,created_at)
        VALUES(?,?,?,?,?,?,?,?)""",
        (
            profile["id"],
            step + 1,
            story["title"],
            story["body"],
            mood - profile["mood"],
            mood,
            story["reason"],
            stamp,
        ),
    )
    db.execute(
        "UPDATE profiles SET story_step=?,mood=?,last_visit=? WHERE id=?",
        (step + 1, mood, stamp, profile["id"]),
    )
    event = {"step": step + 1, **story, "manual": manual}
    db.execute(
        """INSERT INTO messages(id,profile_id,role,content,topic,metadata,created_at)
        VALUES(?,?,?,?,?,?,?)""",
        (
            identifier(),
            profile["id"],
            "assistant",
            story["body"],
            "art",
            json.dumps(
                {"kind": "story", "event": event, "mode": "story", "mood_after": mood},
                ensure_ascii=False,
            ),
            stamp,
        ),
    )
    return event


def context(db, profile, turn) -> dict:
    result = {
        "persona": PERSONA,
        "mood": {
            "value": profile["mood"],
            "label": mood_name(profile["mood"]),
            "energy": profile["energy"],
        },
        "memories": [
            dict(r)
            for r in db.execute(
                (
                    "SELECT kind,value FROM memories WHERE profile_id=? ORDER BY "
                    "updated_at"
                ),
                (profile["id"],),
            )
        ],
        "events": [
            dict(r)
            for r in db.execute(
                (
                    "SELECT step,title,body,reason FROM events WHERE profile_id=? "
                    "ORDER BY step"
                ),
                (profile["id"],),
            )
        ],
        "adaptation": adaptation(db, profile),
        "history": list(
            reversed(
                [
                    {"role": r["role"], "content": r["content"]}
                    for r in db.execute(
                        (
                            "SELECT role,content FROM messages WHERE profile_id=? "
                            "AND (turn_id IS NULL OR turn_id IN "
                            "(SELECT id FROM turns WHERE status='complete')) "
                            "ORDER BY seq"
                            " DESC LIMIT 20"
                        ),
                        (profile["id"],),
                    )
                ]
            )
        )
        + [{"role": "user", "content": turn["text"]}],
        "text": turn["text"],
        "article": json.loads(turn["article_snapshot"])
        if turn["article_snapshot"]
        else None,
    }

    # Keep canonical memory and life events within the model's context window.
    selected = [result["history"][-1]]
    remaining = 6000 - len(selected[0]["content"])
    for message in reversed(result["history"][:-1]):
        if len(message["content"]) > remaining:
            break
        selected.append(message)
        remaining -= len(message["content"])
    result["history"] = list(reversed(selected))
    return result

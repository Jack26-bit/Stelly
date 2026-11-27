"""Read/write helpers shared by the API and the conversation engine."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, time, timedelta, timezone
from typing import Any

from .config import RULE_ACTIONS, SUPPORTED_LANGUAGES
from .database import Database
from .timeutils import IST, ist_date_iso, now_ist, parse_time_string, utc_iso

ALLOWED_MODES = {"auto", "approval", "blocked"}


def _json(value: str | None, default: Any) -> Any:
    try:
        return json.loads(value) if value else default
    except (TypeError, ValueError):
        return default


def _bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def setting_float(db: Database, key: str, default: float) -> float:
    try:
        return float(db.get_setting(key, default) or default)
    except (TypeError, ValueError):
        return default


def setting_bool(db: Database, key: str, default: bool) -> bool:
    value = db.get_setting(key, "true" if default else "false")
    return _bool(value)


def first_contact(db: Database) -> dict | None:
    return db.query_one(
        "SELECT * FROM contacts ORDER BY is_primary DESC, sort_order ASC, id ASC LIMIT 1"
    )


def get_primary_or_named_contact(db: Database, hinted: str = "") -> dict | None:
    contacts = db.query("SELECT * FROM contacts ORDER BY sort_order ASC, id ASC")
    if hinted:
        low = hinted.lower()
        for contact in contacts:
            candidates = [contact["name"], contact["relation"], *contact["aliases"].split(",")]
            if any(low == c.strip().lower() or (len(c.strip()) > 2 and c.strip().lower() in low) for c in candidates if c.strip()):
                return contact
    return next((c for c in contacts if c["is_primary"]), contacts[0] if contacts else None)


def load_config(db: Database, app_settings=None) -> dict:
    patient = db.query_one("SELECT * FROM patient WHERE id = 1") or {}
    caregiver = db.query_one("SELECT * FROM caregiver WHERE id = 1") or {}
    today = ist_date_iso()
    medicines = db.query(
        "SELECT * FROM medicines ORDER BY sort_order ASC, time ASC, id ASC"
    )
    for med in medicines:
        med["taken_today"] = bool(med["taken_date"] == today and med["is_active"])
        med.pop("taken_date", None)
    contacts = db.query("SELECT * FROM contacts ORDER BY is_primary DESC, sort_order ASC, id ASC")
    for contact in contacts:
        contact["is_primary"] = bool(contact["is_primary"])
    topics = db.query("SELECT * FROM sensitive_topics ORDER BY sort_order ASC, id ASC")
    for topic in topics:
        topic["answers"] = _json(topic.pop("answers_json", ""), {})
    rules = db.query("SELECT * FROM rules")
    rules_map = {rule["action"]: rule["mode"] for rule in rules}
    # Guarantee every fixed tool has a rule row even if a previous version
    # seeded an incomplete table.
    for action in RULE_ACTIONS:
        rules_map.setdefault(action, "auto")
    settings = {
        "confidence_threshold": setting_float(db, "confidence_threshold", 0.6),
        "voice_match_threshold": setting_float(db, "voice_match_threshold", 0.75),
        "voice_uncertain_threshold": setting_float(db, "voice_uncertain_threshold", 0.65),
        "voice_guard_enabled": setting_bool(db, "voice_guard_enabled", True),
        "response_rate": setting_float(db, "response_rate", 0.85),
    }
    return {
        "patient": patient,
        "caregiver": caregiver,
        "medicines": medicines,
        "contacts": contacts,
        "sensitive_topics": topics,
        "rules": [{"action": action, "mode": rules_map[action]} for action in RULE_ACTIONS],
        "rules_map": rules_map,
        "settings": settings,
        "languages": [
            {"code": "auto", "label": "Auto / mixed"},
            {"code": "en-IN", "label": "English"},
            {"code": "hi-IN", "label": "हिन्दी"},
            {"code": "kn-IN", "label": "ಕನ್ನಡ"},
            {"code": "ta-IN", "label": "தமிழ்"},
        ],
        "supported_languages": list(SUPPORTED_LANGUAGES),
    }


def config_hash(db: Database) -> str:
    config = load_config(db)
    canonical = {
        "patient": {
            key: config["patient"].get(key)
            for key in ("name", "preferred_language", "city")
        },
        "caregiver": {
            key: config["caregiver"].get(key)
            for key in ("name", "relation", "phone", "ui_language")
        },
        "medicines": [
            {key: med.get(key) for key in ("name", "time", "note", "is_active")}
            for med in config["medicines"]
        ],
        "contacts": [
            {key: contact.get(key) for key in ("name", "relation", "phone", "aliases", "is_primary", "sort_order")}
            for contact in config["contacts"]
        ],
        "sensitive_topics": [
            {"question": topic["question"], "keywords": topic["keywords"], "answers": topic["answers"]}
            for topic in config["sensitive_topics"]
        ],
        "rules": config["rules"],
        "settings": {
            key: value
            for key, value in config["settings"].items()
            if key != "demo_mode"
        },
    }
    blob = json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def log_interaction(
    db: Database,
    *,
    speaker: str,
    transcript: str,
    reply: str,
    action: str,
    language: str,
    voice_label: str,
    confidence: float | None,
    voice_score: float | None,
    status: str = "completed",
    meta: dict | None = None,
    created_at: str | None = None,
) -> int:
    return db.execute(
        """INSERT INTO interactions
           (created_at, speaker, transcript, reply, action, language, voice_label,
            confidence, voice_score, status, meta_json)
           VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            created_at or utc_iso(),
            speaker,
            transcript or "",
            reply or "",
            action,
            language,
            voice_label,
            confidence,
            voice_score,
            status,
            json.dumps(meta or {}, ensure_ascii=False),
        ),
    )


def create_alert(db: Database, kind: str, message: str, meta: dict | None = None) -> int:
    return db.execute(
        "INSERT INTO alerts(kind, message, created_at, meta_json) VALUES(?, ?, ?, ?)",
        (kind, message, utc_iso(), json.dumps(meta or {}, ensure_ascii=False)),
    )


def recent_alerts(db: Database, limit: int = 30) -> list[dict]:
    alerts = db.query(
        "SELECT * FROM alerts ORDER BY created_at DESC LIMIT ?", (limit,)
    )
    for alert in alerts:
        alert["acknowledged"] = bool(alert["acknowledged"])
        alert["meta"] = _json(alert.pop("meta_json", ""), {})
        alert["kind"] = alert["kind"]
    return alerts


def interaction_timeline(db: Database, limit: int = 60) -> list[dict]:
    rows = db.query(
        "SELECT * FROM interactions ORDER BY created_at DESC LIMIT ?", (limit,)
    )
    for row in rows:
        row["meta"] = _json(row.pop("meta_json", ""), {})
        row["speaker"] = row["speaker"] or row["voice_label"]
    return rows


def today_bounds_utc() -> tuple[str, str]:
    local_today = now_ist().date()
    start = datetime.combine(local_today, time.min, tzinfo=IST)
    end = start + timedelta(days=1)
    return utc_iso(start), utc_iso(end)


def refresh_missed_dose_alerts(db: Database) -> list[dict]:
    """Create one alert per overdue medicine per day, without duplicates."""
    today = ist_date_iso()
    now_minutes = now_ist().hour * 60 + now_ist().minute
    created = []
    existing = db.query(
        "SELECT message FROM alerts WHERE kind = 'missed_dose' AND created_at >= ?",
        (today + "T00:00:00",),
    )
    existing_messages = {row["message"] for row in existing}
    for med in db.query("SELECT * FROM medicines WHERE is_active = 1"):
        parsed = parse_time_string(med["time"])
        if not parsed:
            continue
        due = parsed.hour * 60 + parsed.minute + 30
        if now_minutes < due or med["taken_date"] == today:
            continue
        message = f"{med['name']} at {med['time']} is overdue and not marked taken today."
        if message in existing_messages:
            continue
        create_alert(
            db,
            "missed_dose",
            message,
            {"medicine": med["name"], "date": today, "due": med["time"]},
        )
        created.append(message)
    return created


def dashboard(db: Database, voice_health: dict | None = None) -> dict:
    refresh_missed_dose_alerts(db)
    start, end = today_bounds_utc()
    today_interactions = db.query(
        "SELECT * FROM interactions WHERE created_at >= ? AND created_at < ? ORDER BY created_at ASC",
        (start, end),
    )
    unknown_today = sum(1 for i in today_interactions if i["action"] == "ignored_unknown_voice")
    patient_today = sum(
        1 for i in today_interactions if i["voice_label"] in {"patient", "caregiver", "unverified", "disabled"}
    )
    sos_today = sum(1 for i in today_interactions if i["action"] == "sos")
    calls_today = db.scalar(
        "SELECT COUNT(*) FROM calls WHERE created_at >= ? AND created_at < ?", (start, end), 0
    )
    missed_alerts = db.query(
        "SELECT * FROM alerts WHERE kind = 'missed_dose' ORDER BY created_at DESC LIMIT 10"
    )
    for alert in missed_alerts:
        alert["acknowledged"] = bool(alert["acknowledged"])
        alert["meta"] = _json(alert.pop("meta_json", ""), {})
    repeated = db.query(
        """SELECT question, count, last_asked FROM question_counts
           WHERE count > 1 ORDER BY count DESC, last_asked DESC LIMIT 8"""
    )
    active_sos = [
        alert for alert in recent_alerts(db, 100)
        if alert["kind"] == "sos" and not alert["acknowledged"]
    ]
    alerts = recent_alerts(db, 40)
    return {
        "server_time": utc_iso(),
        "today": today_interactions,
        "timeline": interaction_timeline(db, 80),
        "stats": {
            "interactions_today": len(today_interactions),
            "spoken_today": patient_today,
            "unknown_ignored_today": unknown_today,
            "sos_today": sos_today,
            "calls_today": calls_today,
            "missed_doses_today": sum(
                1 for alert in missed_alerts if alert["created_at"] >= start and not alert["acknowledged"]
            ),
            "repeated_questions": sum(item["count"] for item in repeated),
        },
        "repeated_questions": repeated,
        "missed_doses": missed_alerts,
        "alerts": alerts,
        "active_sos": active_sos,
        "voice_health": voice_health or {},
    }


def acknowledge_alert(db: Database, alert_id: int) -> bool:
    row = db.query_one("SELECT id FROM alerts WHERE id = ?", (alert_id,))
    if not row:
        return False
    db.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
    return True


def normalize_question(text: str) -> str:
    return re.sub(r"\W+", " ", (text or "").lower()).strip()


def increment_question(db: Database, key: str, question: str, amount: int = 1) -> int:
    db.execute(
        """INSERT INTO question_counts(question_key, question, count, last_asked)
           VALUES(?, ?, ?, ?)
           ON CONFLICT(question_key) DO UPDATE SET
             count = question_counts.count + excluded.count,
             last_asked = excluded.last_asked,
             question = excluded.question""",
        (key, question, amount, utc_iso()),
    )
    row = db.query_one("SELECT count FROM question_counts WHERE question_key = ?", (key,))
    return int(row["count"]) if row else amount


def question_count(db: Database, key: str) -> int:
    row = db.query_one("SELECT count FROM question_counts WHERE question_key = ?", (key,))
    return int(row["count"]) if row else 0


def remember_question_once(db: Database, transcript: str) -> None:
    normalized = normalize_question(transcript)
    if len(normalized) < 3:
        return
    is_question = "?" in transcript or any(
        token in normalized
        for token in ("what", "when", "where", "who", "kya", "kab", "kahan", "kaun",
                      "yaava", "yavaga", "elli", "yaaru", "enna", "eppo", "enga", "yaaru")
    )
    if not is_question:
        return
    increment_question(db, "ask:" + normalized, transcript.strip())


def get_voice_profile_row(db: Database, speaker: str) -> dict | None:
    return db.query_one("SELECT * FROM voice_profiles WHERE speaker = ?", (speaker,))


def parse_embeddings(db: Database) -> dict[str, list[float]]:
    profiles = {}
    for row in db.query("SELECT * FROM voice_profiles"):
        values = _json(row["embedding_json"], [])
        if values:
            profiles[row["speaker"]] = [float(v) for v in values]
    return profiles

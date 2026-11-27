"""HTTP API for Stelly. No login; the demo household is pre-seeded."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from .config import RULE_ACTIONS, SUPPORTED_LANGUAGES
from .database import Database
from .engine import InteractionRequest, StellyEngine
from .intents import is_medical_advice  # noqa: F401  (documented safety boundary)
from .repository import (
    acknowledge_alert,
    config_hash,
    load_config,
    recent_alerts,
)
from .schemas import (
    AlertAction,
    CaregiverUpdate,
    ConfirmRequest,
    ContactCreate,
    ContactUpdate,
    InteractRequest,
    MedicineCreate,
    MedicineUpdate,
    PatientUpdate,
    RuleUpdate,
    SettingsUpdate,
    TopicCreate,
    TopicUpdate,
    VoiceEnroll,
    VoiceToggle,
)
from .timeutils import ist_date_iso, now_ist, parse_time_string, utc_iso
from .voice_guard import VoiceGuardError, VoiceGuardUnavailable

logger = logging.getLogger("stelly.api")
router = APIRouter(prefix="/api")


def _engine(request: Request) -> StellyEngine:
    return request.app.state.engine


def _db(request: Request) -> Database:
    return request.app.state.db


def _settings(request: Request):
    return request.app.state.settings


def _full_config(request: Request) -> dict:
    db = _db(request)
    settings = _settings(request)
    config = load_config(db)
    config["llm"] = request.app.state.llm.badge()
    config["voice_guard"] = _engine(request).voice_health()
    config["version"] = settings.app_version
    config["config_hash"] = config_hash(db)
    config["server_time"] = utc_iso()
    config["accuracy_notice"] = (
        "Voice matching can be less accurate for short phrases, accents and "
        "changing voices. When unsure, the app asks you to confirm."
    )
    config["privacy_note"] = (
        "Stelly stores transcripts, logs and voice embeddings only. Raw voice "
        "recordings are deleted immediately after processing."
    )
    return config


# ---------------------------------------------------------------- health/meta
@router.get("/health")
def health(request: Request):
    db_ok = True
    try:
        _db(request).scalar("SELECT 1", default=1)
    except Exception as exc:
        logger.error("DB health check failed: %s", exc)
        db_ok = False
    health_data = _engine(request).voice_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "stelly-backend",
        "version": _settings(request).app_version,
        "database": "ok" if db_ok else "error",
        "llm_configured": _settings(request).llm_configured,
        "voice_guard": {
            "enabled": health_data["enabled"],
            "model_state": health_data["model_state"],
            "available": health_data["available"],
            "patient_enrolled": health_data["patient_enrolled"],
        },
        "time": utc_iso(),
    }


@router.get("/version")
def version(request: Request):
    db = _db(request)
    return {
        "version": _settings(request).app_version,
        "config_hash": config_hash(db),
        "checked_at": utc_iso(),
    }


@router.get("/config")
def config(request: Request):
    return _full_config(request)


@router.get("/greeting")
def greeting(request: Request, language: str | None = None):
    return _engine(request).greeting_for(language)


@router.get("/updates/check")
def check_updates(request: Request):
    settings = _settings(request)
    manifest_path: Path = settings.updates_manifest
    result = {
        "current_version": settings.app_version,
        "config_hash": config_hash(_db(request)),
        "checked_at": utc_iso(),
        "manifest_path": str(manifest_path),
    }
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        result.update({
            "update_available": False,
            "source_version": None,
            "available": False,
            "error": f"Could not read update manifest: {exc}",
        })
        return result
    source_version = str(manifest.get("version") or "")
    available = bool(source_version and source_version != settings.app_version)
    result.update({
        "available": True,
        "update_available": available,
        "source_version": source_version,
        "channel": manifest.get("channel"),
        "published_at": manifest.get("published_at"),
        "summary": manifest.get("summary", ""),
        "notes": manifest.get("notes", {}),
        "pendant_firmware": manifest.get("pendant_firmware", {}),
        "message": (
            "An update is available. Refresh the caregiver view to reload rules and replies."
            if available else "Stelly is up to date on the demo update channel."
        ),
    })
    return result


# ---------------------------------------------------------------- patient
@router.post("/interact")
def interact(payload: InteractRequest, request: Request):
    engine = _engine(request)
    interaction = InteractionRequest(
        transcript=payload.transcript,
        confidence=payload.confidence,
        language=payload.language,
        audio=payload.audio,
        sos=payload.sos,
        source=payload.source,
        input_mode=payload.input_mode,
    )
    try:
        return engine.interact(interaction)
    except Exception as exc:
        logger.exception("Interaction failed")
        return JSONResponse(
            status_code=500,
            content={
                "reply_text": "",
                "reply_language": "en-IN",
                "action": "error",
                "voice_label": "unverified",
                "confidence_note": f"Interaction error: {type(exc).__name__}",
                "pending_confirmation": None,
            },
        )


@router.post("/confirm")
def confirm(payload: ConfirmRequest, request: Request):
    return _engine(request).confirm(payload.pending_id, payload.answer, payload.language)


# ---------------------------------------------------------------- patient config
@router.put("/patient")
def update_patient(payload: PatientUpdate, request: Request):
    db = _db(request)
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    fields = []
    values = []
    for key, value in updates.items():
        fields.append(f"{key} = ?")
        values.append(value)
    fields.append("updated_at = ?")
    values.append(utc_iso())
    values.append(1)
    db.execute(f"UPDATE patient SET {', '.join(fields)} WHERE id = ?", values)
    return _full_config(request)


@router.put("/caregiver")
def update_caregiver(payload: CaregiverUpdate, request: Request):
    db = _db(request)
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    fields = []
    values = []
    for key, value in updates.items():
        fields.append(f"{key} = ?")
        values.append(value)
    fields.append("updated_at = ?")
    values.append(utc_iso())
    values.append(1)
    db.execute(f"UPDATE caregiver SET {', '.join(fields)} WHERE id = ?", values)
    return _full_config(request)


# ---------------------------------------------------------------- medicines
def _validated_time(value: str) -> str:
    parsed = parse_time_string(value)
    if not parsed:
        raise HTTPException(status_code=422, detail="time must look like 08:00 or 8:00 PM")
    return parsed.strftime("%H:%M")


@router.post("/medicines")
def create_medicine(payload: MedicineCreate, request: Request):
    db = _db(request)
    when = _validated_time(payload.time)
    max_order = db.scalar("SELECT COALESCE(MAX(sort_order), -1) FROM medicines", default=-1) or -1
    med_id = db.execute(
        "INSERT INTO medicines(name, time, note, sort_order) VALUES(?, ?, ?, ?)",
        (payload.name.strip(), when, payload.note.strip(), int(max_order) + 1),
    )
    return {"id": med_id, "config": _full_config(request)}


@router.patch("/medicines/{medicine_id}")
def update_medicine(medicine_id: int, payload: MedicineUpdate, request: Request):
    db = _db(request)
    existing = db.query_one("SELECT * FROM medicines WHERE id = ?", (medicine_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Medicine not found")
    updates = payload.model_dump(exclude_none=True)
    if "time" in updates:
        updates["time"] = _validated_time(updates["time"])
    if "taken_today" in updates:
        updates["taken_date"] = ist_date_iso() if updates.pop("taken_today") else None
    if "is_active" in updates:
        updates["is_active"] = 1 if updates["is_active"] else 0
    if updates:
        fields = ", ".join(f"{key} = ?" for key in updates)
        db.execute(
            f"UPDATE medicines SET {fields} WHERE id = ?",
            (*updates.values(), medicine_id),
        )
    return {"config": _full_config(request)}


@router.delete("/medicines/{medicine_id}")
def delete_medicine(medicine_id: int, request: Request):
    db = _db(request)
    db.execute("DELETE FROM medicines WHERE id = ?", (medicine_id,))
    return {"deleted": True, "config": _full_config(request)}


# ---------------------------------------------------------------- contacts
def _set_primary(db: Database, contact_id: int) -> None:
    db.execute("UPDATE contacts SET is_primary = 0")
    db.execute("UPDATE contacts SET is_primary = 1 WHERE id = ?", (contact_id,))


@router.post("/contacts")
def create_contact(payload: ContactCreate, request: Request):
    db = _db(request)
    count = int(db.scalar("SELECT COUNT(*) FROM contacts", default=0) or 0)
    is_primary = 1 if payload.is_primary or count == 0 else 0
    if is_primary:
        db.execute("UPDATE contacts SET is_primary = 0")
    contact_id = db.execute(
        """INSERT INTO contacts(name, relation, phone, aliases, is_primary, sort_order)
           VALUES(?, ?, ?, ?, ?, ?)""",
        (
            payload.name.strip(), payload.relation.strip(), payload.phone.strip(),
            payload.aliases.strip(), is_primary, count,
        ),
    )
    return {"id": contact_id, "config": _full_config(request)}


@router.patch("/contacts/{contact_id}")
def update_contact(contact_id: int, payload: ContactUpdate, request: Request):
    db = _db(request)
    existing = db.query_one("SELECT * FROM contacts WHERE id = ?", (contact_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Contact not found")
    updates = payload.model_dump(exclude_none=True)
    make_primary = updates.pop("is_primary", None)
    if updates:
        fields = ", ".join(f"{key} = ?" for key in updates)
        db.execute(
            f"UPDATE contacts SET {fields} WHERE id = ?",
            (*updates.values(), contact_id),
        )
    if make_primary is True:
        _set_primary(db, contact_id)
    elif make_primary is False and existing["is_primary"]:
        # Keep one primary contact for SOS.
        other = db.query_one(
            "SELECT id FROM contacts WHERE id != ? ORDER BY sort_order, id LIMIT 1",
            (contact_id,),
        )
        if other:
            _set_primary(db, other["id"])
    return {"config": _full_config(request)}


@router.delete("/contacts/{contact_id}")
def delete_contact(contact_id: int, request: Request):
    db = _db(request)
    existing = db.query_one("SELECT * FROM contacts WHERE id = ?", (contact_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Contact not found")
    db.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
    if existing["is_primary"]:
        other = db.query_one("SELECT id FROM contacts ORDER BY sort_order, id LIMIT 1")
        if other:
            db.execute("UPDATE contacts SET is_primary = 1 WHERE id = ?", (other["id"],))
    return {"deleted": True, "config": _full_config(request)}


# ---------------------------------------------------------------- topics
@router.post("/topics")
def create_topic(payload: TopicCreate, request: Request):
    db = _db(request)
    aliases = payload.keywords.strip()
    if not aliases:
        aliases = ", ".join(
            word for word in payload.question.lower().replace("?", "").split()
            if len(word) > 3
        )
    count = int(db.scalar("SELECT COUNT(*) FROM sensitive_topics", default=0) or 0)
    topic_id = db.execute(
        """INSERT INTO sensitive_topics(question, keywords, answers_json, sort_order)
           VALUES(?, ?, ?, ?)""",
        (payload.question.strip(), aliases, json.dumps(payload.answers, ensure_ascii=False), count),
    )
    return {"id": topic_id, "config": _full_config(request)}


@router.patch("/topics/{topic_id}")
def update_topic(topic_id: int, payload: TopicUpdate, request: Request):
    db = _db(request)
    existing = db.query_one("SELECT * FROM sensitive_topics WHERE id = ?", (topic_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Topic not found")
    updates = {}
    if payload.question is not None:
        updates["question"] = payload.question.strip()
    if payload.keywords is not None:
        updates["keywords"] = payload.keywords.strip()
    if payload.answers is not None:
        answers = {key: text.strip() for key, text in payload.answers.items()}
        if not answers.get("en-IN"):
            existing_answers = json.loads(existing["answers_json"] or "{}")
            if not existing_answers.get("en-IN"):
                raise HTTPException(status_code=422, detail="An English answer is required")
        updates["answers_json"] = json.dumps(answers, ensure_ascii=False)
    if updates:
        fields = ", ".join(f"{key} = ?" for key in updates)
        db.execute(
            f"UPDATE sensitive_topics SET {fields} WHERE id = ?",
            (*updates.values(), topic_id),
        )
    return {"config": _full_config(request)}


@router.delete("/topics/{topic_id}")
def delete_topic(topic_id: int, request: Request):
    _db(request).execute("DELETE FROM sensitive_topics WHERE id = ?", (topic_id,))
    return {"deleted": True, "config": _full_config(request)}


# ---------------------------------------------------------------- rules/settings
@router.put("/rules/{action}")
def update_rule(action: str, payload: RuleUpdate, request: Request):
    if action not in RULE_ACTIONS:
        raise HTTPException(status_code=404, detail="Unknown fixed tool")
    mode = "auto" if action == "sos" else payload.mode
    _db(request).execute(
        """INSERT INTO rules(action, mode) VALUES(?, ?)
           ON CONFLICT(action) DO UPDATE SET mode = excluded.mode""",
        (action, mode),
    )
    return {
        "action": action,
        "mode": mode,
        "sos_forced": action == "sos",
        "config": _full_config(request),
    }


@router.patch("/settings")
def update_settings(payload: SettingsUpdate, request: Request):
    db = _db(request)
    data = payload.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=400, detail="Nothing to update")
    match = data.get("voice_match_threshold")
    uncertain = data.get("voice_uncertain_threshold")
    current_match = float(db.get_setting("voice_match_threshold", 0.75))
    current_uncertain = float(db.get_setting("voice_uncertain_threshold", 0.65))
    final_match = match if match is not None else current_match
    final_uncertain = uncertain if uncertain is not None else current_uncertain
    if final_uncertain > final_match:
        raise HTTPException(
            status_code=422,
            detail="voice_uncertain_threshold must be less than or equal to voice_match_threshold",
        )
    for key, value in data.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        db.set_setting(key, str(value))
    return _full_config(request)


# ---------------------------------------------------------------- dashboard
@router.get("/dashboard")
def caregiver_dashboard(request: Request):
    result = _engine(request).dashboard()
    result["greeting"] = _engine(request).greeting_for()
    return result


@router.get("/alerts")
def get_alerts(request: Request, limit: int = 40):
    return {"alerts": recent_alerts(_db(request), max(1, min(limit, 100)))}


@router.post("/alerts/{alert_id}/ack")
def ack_alert(alert_id: int, request: Request, payload: AlertAction | None = None):
    ok = acknowledge_alert(_db(request), alert_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"acknowledged": True, "alert_id": alert_id}


# ---------------------------------------------------------------- voice guard
@router.get("/voice/status")
def voice_status(request: Request):
    return _engine(request).voice_health()


@router.post("/voice/toggle")
def voice_toggle(payload: VoiceToggle, request: Request):
    return _engine(request).voice_guard.set_enabled(payload.enabled)


@router.post("/voice/enroll")
def voice_enroll(payload: VoiceEnroll, request: Request):
    engine = _engine(request)
    if not engine.voice_guard.enabled:
        return JSONResponse(
            status_code=409,
            content={"detail": "Voice Guard is off. Enable it before enrolling.", "voice_guard": engine.voice_health()},
        )
    try:
        result = engine.voice_guard.enroll(payload.speaker, payload.clips)
        result["voice_guard"] = engine.voice_health()
        return result
    except VoiceGuardUnavailable as exc:
        return JSONResponse(
            status_code=503,
            content={
                "detail": f"Voice Guard unavailable: {exc}. Stelly still responds to everyone.",
                "voice_guard": engine.voice_health(),
            },
        )
    except VoiceGuardError as exc:
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc), "voice_guard": engine.voice_health()},
        )
    except Exception as exc:
        logger.exception("Voice enrollment failed")
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"Enrollment failed safely: {type(exc).__name__}",
                "voice_guard": engine.voice_health(),
            },
        )


@router.delete("/voice/profile/{speaker}")
def voice_delete(speaker: str, request: Request):
    if speaker not in {"patient", "caregiver"}:
        raise HTTPException(status_code=400, detail="speaker must be patient or caregiver")
    deleted = _engine(request).voice_guard.delete_profile(speaker)
    return {"deleted": deleted, "voice_guard": _engine(request).voice_health()}

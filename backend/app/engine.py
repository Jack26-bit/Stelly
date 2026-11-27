"""Stelly's conversation pipeline.

Order of operations is intentional and safety-first:
1. SOS text/button is checked before anything else.
2. Voice Guard processes audio only if available; failures fall back open.
3. Unknown voices are ignored (except SOS).
4. Only the fixed toolset can run. Low confidence or uncertain voices ask
   for a YES/NO confirmation instead of acting.
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any

from .config import INTENTS, Settings
from .database import Database
from .intents import (
    IntentResult,
    classify_intent,
    contains_sos,
    find_contact,
    find_topic,
    is_medical_advice,
    looks_low_quality_transcript,
    normalize_for_count,
    parse_reminder_time,
    parse_yes_no,
)
from .languages import AUTO_LANGUAGE, DEFAULT_LANGUAGE, resolve_reply_language
from .llm import LLMAdvisor
from .replies import (
    date_reply,
    greeting,
    localize_relation,
    smalltalk,
    t,
    time_reply,
    yes_no,
)
from .repository import (
    create_alert,
    dashboard,
    first_contact,
    log_interaction,
    load_config,
    normalize_question,
    question_count,
    increment_question,
    remember_question_once,
    setting_float,
)
from .timeutils import (
    IST,
    display_time_12h,
    ist_date_iso,
    now_ist,
    parse_iso,
    parse_time_string,
    utc_iso,
)
from .voice_guard import VoiceGuard, VoiceGuardError

logger = logging.getLogger("stelly.engine")

CONFIRM_ACTIONS = {
    "check_medicine", "call_family", "set_reminder", "orientation",
    "repeated_question_answer", "alert_caregiver", "smalltalk_calm",
}


@dataclass
class InteractionRequest:
    transcript: str = ""
    confidence: float | None = None
    language: str = AUTO_LANGUAGE
    audio: str | None = None
    sos: bool = False
    source: str = "patient"
    input_mode: str = "typed"


class StellyEngine:
    def __init__(self, db: Database, settings: Settings, voice_guard: VoiceGuard, llm: LLMAdvisor):
        self.db = db
        self.settings = settings
        self.voice_guard = voice_guard
        self.llm = llm

    # ------------------------------------------------------------------ helpers
    def _config(self) -> dict:
        return load_config(self.db)

    def _caregiver_name(self, config: dict | None = None) -> str:
        cfg = config or self._config()
        return cfg["caregiver"].get("name") or "Ananya"

    def _confidence_threshold(self) -> float:
        return setting_float(self.db, "confidence_threshold", self.settings.confidence_threshold)

    def _voice_summary(self, result: dict | None, *, no_audio: bool = False) -> dict:
        if no_audio:
            return {
                "label": "unverified",
                "score": None,
                "uncertain": False,
                "reason": "Type input — voice not checked",
                "available": False,
                "threshold": self.voice_guard.threshold,
                "uncertain_threshold": self.voice_guard.uncertain_threshold,
                "quality": {},
            }
        if result is None:
            return {
                "label": "unavailable",
                "score": None,
                "uncertain": False,
                "reason": "Voice Guard did not run",
                "available": False,
                "threshold": self.voice_guard.threshold,
                "uncertain_threshold": self.voice_guard.uncertain_threshold,
                "quality": {},
            }
        return result

    @staticmethod
    def _guard_note(voice: dict) -> str:
        label = voice.get("label")
        reason = (voice.get("reason") or "").lower()
        score = voice.get("score")
        if label == "unverified":
            return "Voice not checked — responding to everyone."
        if label == "disabled":
            return "Voice Guard off — responding to everyone."
        if label == "unavailable":
            return "Voice Guard unavailable — responding to everyone."
        if label == "unknown":
            return "Unknown voice ignored (TV or visitor)."
        if voice.get("uncertain"):
            return f"Voice uncertain ({score:.2f}) — asked to confirm."
        if label in {"patient", "caregiver"}:
            return f"Voice matched {label} ({score:.2f})."
        return reason or "Voice result recorded."

    def _speaker(self, voice: dict) -> str:
        label = voice.get("label")
        if label in {"patient", "caregiver", "unknown"}:
            return label
        return "patient"

    def _response(
        self,
        *,
        reply: str,
        language: str,
        action: str,
        voice: dict,
        note: str,
        pending: dict | None = None,
        intent: str | None = None,
        pipeline: dict | None = None,
        alert_id: int | None = None,
        status: str = "completed",
        extra: dict | None = None,
    ) -> dict:
        yes_label, no_label = yes_no(language)
        body = {
            "reply_text": reply or "",
            "reply_language": language,
            "action": action,
            "voice_label": voice.get("label", "unverified"),
            "confidence_note": note,
            "pending_confirmation": pending,
            "yes_label": yes_label,
            "no_label": no_label,
            "status": status,
            "voice_guard": voice,
            "server_time": utc_iso(),
            "pipeline": pipeline or {},
            "alert_id": alert_id,
        }
        if intent:
            body["intent"] = intent
        if extra:
            body.update(extra)
        return body

    # ------------------------------------------------------------------ main
    def interact(self, request: InteractionRequest) -> dict:
        transcript = (request.transcript or "").strip()[:600]
        config = self._config()
        patient = config["patient"]
        caregiver = config["caregiver"]
        contacts = config["contacts"]
        topics = config["sensitive_topics"]
        rules_map = config["rules_map"]
        requested = request.language if request.language in {"auto", "en-IN", "hi-IN", "kn-IN", "ta-IN"} else "auto"
        reply_lang, lang_confidence = resolve_reply_language(
            transcript, requested, patient.get("preferred_language", DEFAULT_LANGUAGE)
        )
        recognition = request.confidence
        if recognition is None:
            recognition = 1.0 if request.input_mode == "typed" else 0.85
        try:
            recognition = max(0.0, min(1.0, float(recognition)))
        except (TypeError, ValueError):
            recognition = 0.0
        threshold = self._confidence_threshold()
        sos_requested = bool(request.sos) or contains_sos(transcript)

        # Voice Guard runs before action dispatch, but it can never block SOS
        # and any failure is treated as "unverified", not as an error.
        voice: dict
        if request.audio:
            try:
                voice = self.voice_guard.process_audio(request.audio, transcript)
            except Exception as exc:
                logger.warning("Voice Guard failed open: %s", exc)
                voice = {
                    "label": "unavailable",
                    "score": None,
                    "uncertain": False,
                    "reason": f"Voice Guard failed open: {exc}",
                    "available": False,
                    "threshold": self.voice_guard.threshold,
                    "uncertain_threshold": self.voice_guard.uncertain_threshold,
                    "quality": {},
                }
            if voice.get("label") == "unknown" and str(voice.get("reason", "")).startswith("Audio could not"):
                voice = {**voice, "label": "unverified", "available": False}
        else:
            voice = self._voice_summary(None, no_audio=True)

        pipeline = {
            "requested_language": requested,
            "reply_language": reply_lang,
            "language_confidence": lang_confidence,
            "recognition_confidence": round(recognition, 3),
            "confidence_threshold": threshold,
            "input_mode": request.input_mode,
            "source": request.source,
            "voice_guard": {
                "label": voice.get("label"),
                "score": voice.get("score"),
                "uncertain": voice.get("uncertain", False),
                "reason": voice.get("reason"),
                "available": voice.get("available", False),
                "quality": voice.get("quality", {}),
            },
        }

        # 1) SOS ALWAYS acts first, regardless of confidence/voice/quality.
        if sos_requested:
            return self._sos(
                transcript=transcript,
                language=reply_lang,
                voice=voice,
                recognition=recognition,
                request=request,
                pipeline=pipeline,
            )

        # 2) Unknown enrolled voice: do not act; log it silently.
        if voice.get("label") == "unknown":
            note = self._guard_note(voice)
            log_interaction(
                self.db,
                speaker="unknown",
                transcript=transcript,
                reply="",
                action="ignored_unknown_voice",
                language=reply_lang,
                voice_label="unknown",
                confidence=recognition,
                voice_score=voice.get("score"),
                status="ignored",
                meta={"voice_reason": voice.get("reason"), "source": request.source},
            )
            return self._response(
                reply="",
                language=reply_lang,
                action="ignored_unknown_voice",
                voice=voice,
                note=note,
                intent=None,
                pipeline=pipeline,
                status="ignored",
            )

        # 3) Very noisy/short audio or repeated trailing phrases: ask once to
        # repeat instead of guessing.
        quality = voice.get("quality") or {}
        poor_audio = bool(request.audio) and quality and not quality.get("reliable", True)
        repeated = looks_low_quality_transcript(transcript) if transcript else False
        if repeated or poor_audio:
            reply = t(reply_lang, "low_quality")
            reason = "poor_audio_quality" if poor_audio else "repeated_transcript"
            note = "Audio quality was low — asked once to repeat." if poor_audio else (
                "Repeated trailing phrase — asked once to repeat."
            )
            log_interaction(
                self.db,
                speaker=self._speaker(voice),
                transcript=transcript,
                reply=reply,
                action="clarify_repeat",
                language=reply_lang,
                voice_label=voice.get("label", "unverified"),
                confidence=recognition,
                voice_score=voice.get("score"),
                status="clarified",
                meta={"reason": reason, "source": request.source},
            )
            return self._response(
                reply=reply, language=reply_lang, action="clarify_repeat",
                voice=voice, note=note, intent="unclear", pipeline=pipeline,
            )

        # 4) Caregiver admin command (only a high-confidence caregiver voice).
        admin = self._maybe_admin_medicine(transcript, voice, reply_lang, recognition, request, pipeline)
        if admin is not None:
            return admin

        # 5) Deterministic intent classification, with optional LLM assist
        # only when the rule engine is unsure. The toolset stays fixed.
        intent_result = classify_intent(
            transcript,
            contacts,
            topics,
            [med["name"] for med in config["medicines"] if med.get("is_active", 1)],
        )
        llm_used = False
        if self.llm.available and intent_result.intent == "unclear" and transcript:
            suggested = self.llm.suggest_intent(transcript, reply_lang, intent_result.intent)
            if suggested and suggested in INTENTS and suggested != "sos":
                contact, _ = find_contact(transcript, contacts)
                topic = find_topic(transcript, topics) if suggested == "repeated_question_answer" else None
                intent_result = IntentResult(
                    intent=suggested,
                    confidence=0.75 if suggested else 0.0,
                    matched=["llm"],
                    contact=contact,
                    topic=topic,
                    method="llm",
                )
                llm_used = True
        pipeline["intent"] = intent_result.intent
        pipeline["intent_confidence"] = round(intent_result.confidence, 2)
        pipeline["intent_method"] = intent_result.method
        pipeline["llm_used"] = llm_used

        # 6) Unclear -> gentle retry. Never guess a medicine, call or SOS.
        if intent_result.intent == "unclear" or intent_result.method == "fallback":
            reply = t(reply_lang, "clarify")
            log_interaction(
                self.db,
                speaker=self._speaker(voice),
                transcript=transcript,
                reply=reply,
                action="clarify_repeat",
                language=reply_lang,
                voice_label=voice.get("label", "unverified"),
                confidence=recognition,
                voice_score=voice.get("score"),
                status="clarified",
                meta={"intent_confidence": intent_result.confidence, "source": request.source},
            )
            return self._response(
                reply=reply, language=reply_lang, action="clarify_repeat", voice=voice,
                note="Could not map safely to the fixed toolset — asked to repeat.",
                intent="unclear", pipeline=pipeline,
            )

        # 7) Confirmation is mandatory for low recognition, an uncertain voice,
        # or an approval rule. The tool is not executed before YES.
        rule_mode = rules_map.get(intent_result.intent, "auto")
        pipeline["rule_mode"] = rule_mode
        if intent_result.intent == "sos":
            # SOS was already checked above; keep a belt-and-braces branch.
            return self._sos(transcript, reply_lang, voice, recognition, request, pipeline)
        if rule_mode == "blocked":
            reply = t(reply_lang, "blocked", name=self._caregiver_name(config))
            log_interaction(
                self.db,
                speaker=self._speaker(voice),
                transcript=transcript,
                reply=reply,
                action="blocked_by_rule",
                language=reply_lang,
                voice_label=voice.get("label", "unverified"),
                confidence=recognition,
                voice_score=voice.get("score"),
                status="blocked",
                meta={"intent": intent_result.intent, "reason": "caregiver_rule"},
            )
            return self._response(
                reply=reply, language=reply_lang, action="blocked_by_rule", voice=voice,
                note="Caregiver set this tool to blocked.", intent=intent_result.intent,
                pipeline=pipeline, status="blocked",
            )

        reason = None
        if recognition < threshold and request.input_mode != "typed":
            reason = "low_confidence"
        elif voice.get("uncertain") and request.audio:
            reason = "voice_uncertain"
        elif intent_result.confidence < 0.55:
            reason = "low_intent_confidence"
        if rule_mode == "approval" and voice.get("label") != "caregiver":
            reason = reason or "rule_approval"
        # An uncertain voice always asks YES/NO, including a caregiver voice.
        # A verified caregiver voice may bypass an approval rule, but never a
        # doubtful speaker match.

        if reason:
            pending = self._create_pending(
                intent_result=intent_result,
                transcript=transcript,
                language=reply_lang,
                reason=reason,
                voice=voice,
                recognition=recognition,
                request=request,
            )
            note = self._confirmation_note(reason, recognition, voice, threshold)
            log_interaction(
                self.db,
                speaker=self._speaker(voice),
                transcript=transcript,
                reply=pending["question"],
                action="confirm_requested",
                language=reply_lang,
                voice_label=voice.get("label", "unverified"),
                confidence=recognition,
                voice_score=voice.get("score"),
                status="pending",
                meta={"pending_id": pending["id"], "reason": reason, "intent": intent_result.intent},
            )
            return self._response(
                reply=pending["question"], language=reply_lang, action="confirm",
                voice=voice, note=note, pending=pending,
                intent=intent_result.intent, pipeline=pipeline,
            )

        # 8) Execute the fixed tool and log it.
        outcome = self._execute_intent(
            intent_result, transcript, reply_lang, config, confirmed=False,
        )
        reply = outcome["reply"]
        if outcome["action"] == "smalltalk_calm" and self.llm.available:
            rewritten = self.llm.rephrase(transcript, reply, "smalltalk_calm", reply_lang)
            if rewritten:
                reply = rewritten
                pipeline["llm_rephrased"] = True
        if outcome["action"] != "repeated_question_answer":
            remember_question_once(self.db, transcript)
        note = self._success_note(outcome, voice, recognition)
        interaction_id = log_interaction(
            self.db,
            speaker=self._speaker(voice),
            transcript=transcript,
            reply=reply,
            action=outcome["action"],
            language=reply_lang,
            voice_label=voice.get("label", "unverified"),
            confidence=recognition,
            voice_score=voice.get("score"),
            status="completed",
            meta={
                "intent": intent_result.intent,
                "source": request.source,
                "input_mode": request.input_mode,
                **outcome.get("meta", {}),
            },
        )
        if outcome.get("alert_id"):
            self.db.execute(
                "UPDATE alerts SET meta_json = ? WHERE id = ?",
                (json.dumps({"interaction_id": interaction_id}), outcome["alert_id"]),
            )
        return self._response(
            reply=reply, language=reply_lang, action=outcome["action"],
            voice=voice, note=note, intent=intent_result.intent,
            pipeline=pipeline, alert_id=outcome.get("alert_id"),
            extra={"tool_result": outcome.get("meta", {}), "interaction_id": interaction_id},
        )

    # ------------------------------------------------------------------ voice admin
    def _maybe_admin_medicine(
        self, transcript: str, voice: dict, language: str, recognition: float,
        request: InteractionRequest, pipeline: dict,
    ) -> dict | None:
        if voice.get("label") != "caregiver" or not transcript:
            return None
        if recognition < self._confidence_threshold():
            return None
        lowered = transcript.lower()
        admin_pattern = any(term in lowered for term in (
            "mark", "record", "set ", "taken", "liya", "togondidini", "saapten", "sapten",
            "दर्ज", "लिया", "ತೆಗೆದುಕೊಂಡ", "எடுத்த",
        ))
        if not admin_pattern:
            return None
        meds = self.db.query("SELECT * FROM medicines WHERE is_active = 1")
        named = next(
            (med for med in meds if med["name"].lower() in lowered),
            None,
        )
        if not named:
            return None
        today = ist_date_iso()
        self.db.execute("UPDATE medicines SET taken_date = ? WHERE id = ?", (today, named["id"]))
        reply = t(language, "admin_medicine_marked", medicine=named["name"])
        interaction_id = log_interaction(
            self.db,
            speaker="caregiver",
            transcript=transcript,
            reply=reply,
            action="check_medicine_admin",
            language=language,
            voice_label="caregiver",
            confidence=recognition,
            voice_score=voice.get("score"),
            meta={"intent": "check_medicine", "admin": True, "medicine_id": named["id"]},
        )
        pipeline["admin_command"] = "mark_medicine_taken"
        return self._response(
            reply=reply, language=language, action="check_medicine_admin", voice=voice,
            note=f"Caregiver voice verified ({voice.get('score', 0):.2f}); marked medicine taken.",
            intent="check_medicine", pipeline=pipeline,
            extra={"interaction_id": interaction_id, "medicine_id": named["id"]},
        )

    # ------------------------------------------------------------------ SOS
    def _sos(
        self, transcript: str, language: str, voice: dict, recognition: float,
        request: InteractionRequest, pipeline: dict,
    ) -> dict:
        contact = first_contact(self.db)
        if not contact:
            caregiver = self.db.query_one("SELECT * FROM caregiver WHERE id = 1") or {}
            contact = {
                "id": None,
                "name": caregiver.get("name", "your caregiver"),
                "phone": caregiver.get("phone", ""),
                "relation": caregiver.get("relation", "caregiver"),
            }
        name = contact.get("name") or "your caregiver"
        reply = t(language, "sos", name=name) if contact else t(language, "sos_fallback")
        alert_id = create_alert(
            self.db,
            "sos",
            f"SOS activated. Simulated call to {name} ({contact.get('phone', '')}).",
            {
                "contact": name,
                "phone": contact.get("phone", ""),
                "transcript": transcript,
                "voice_label": voice.get("label"),
                "simulated": True,
            },
        )
        self.db.execute(
            """INSERT INTO calls(contact_name, contact_phone, mode, created_at, interaction_id)
               VALUES(?, ?, ?, ?, ?)""",
            (name, contact.get("phone", ""), "simulated_sos", utc_iso(), None),
        )
        interaction_id = log_interaction(
            self.db,
            speaker=self._speaker(voice),
            transcript=transcript or "SOS button",
            reply=reply,
            action="sos",
            language=language,
            voice_label=voice.get("label", "unverified"),
            confidence=recognition,
            voice_score=voice.get("score"),
            status="sos",
            meta={
                "alert_id": alert_id,
                "contact": name,
                "voice_reason": voice.get("reason"),
                "source": request.source,
                "simulated": True,
            },
        )
        pipeline["sos_priority"] = True
        pipeline["sos_contact"] = name
        return self._response(
            reply=reply, language=language, action="sos", voice=voice,
            note=f"SOS priority — acted immediately, even without a voice match. Simulated call to {name}.",
            intent="sos", pipeline=pipeline, alert_id=alert_id, status="sos",
            extra={"interaction_id": interaction_id, "sos_contact": name},
        )

    # ------------------------------------------------------------------ pending
    def _question_for_confirmation(
        self, intent: str, language: str, transcript: str,
        contact: dict | None, voice_uncertain: bool,
    ) -> str:
        caregiver = self._caregiver_name()
        if intent == "call_family" and contact:
            question = t(language, "confirm_call", name=contact.get("name", "them"))
        elif intent == "check_medicine":
            question = t(language, "confirm_medicine")
        elif intent == "set_reminder":
            question = t(language, "confirm_reminder")
        elif intent == "orientation":
            question = t(language, "confirm_orientation")
        elif intent == "alert_caregiver":
            question = t(language, "confirm_alert", caregiver=caregiver)
        else:
            question = t(language, "confirm_generic", transcript=transcript)
        if voice_uncertain:
            question = t(language, "confirm_voice_prefix") + question
        return question

    def _create_pending(
        self, *, intent_result: IntentResult, transcript: str, language: str,
        reason: str, voice: dict, recognition: float, request: InteractionRequest,
    ) -> dict:
        contact = intent_result.contact
        if intent_result.intent == "call_family" and not contact:
            contact, _ = find_contact(transcript, load_config(self.db)["contacts"])
        question = self._question_for_confirmation(
            intent_result.intent, language, transcript, contact,
            voice.get("uncertain", False) or reason == "voice_uncertain",
        )
        pending_id = uuid.uuid4().hex
        now = now_ist()
        expires = now + timedelta(minutes=15)
        payload = {
            "intent": intent_result.intent,
            "contact_id": contact.get("id") if contact else None,
            "topic_id": intent_result.topic.get("id") if intent_result.topic else None,
            "subtype": intent_result.subtype,
            "transcript": transcript,
            "recognition": recognition,
            "voice_label": voice.get("label"),
            "voice_score": voice.get("score"),
            "source": request.source,
            "input_mode": request.input_mode,
            "reason": reason,
        }
        self.db.execute(
            """INSERT INTO pending_confirmations
               (id, created_at, expires_at, intent, payload_json, question, language,
                transcript, reason, status)
               VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
            (
                pending_id, utc_iso(now), utc_iso(expires), intent_result.intent,
                json.dumps(payload, ensure_ascii=False), question, language,
                transcript, reason,
            ),
        )
        yes_label, no_label = yes_no(language)
        return {
            "id": pending_id,
            "intent": intent_result.intent,
            "question": question,
            "reason": reason,
            "language": language,
            "yes_label": yes_label,
            "no_label": no_label,
            "expires_at": utc_iso(expires),
            "options": [{"label": yes_label, "answer": "yes"}, {"label": no_label, "answer": "no"}],
        }

    def confirm(
        self, pending_id: str, answer: str | bool, language: str | None = None,
    ) -> dict:
        row = self.db.query_one(
            "SELECT * FROM pending_confirmations WHERE id = ?", (pending_id,)
        )
        if not row:
            return self._confirm_error("That question has expired. Let's start again.", language)
        if row["status"] != "pending":
            return self._confirm_error("That question has already been answered.", language)
        expires = parse_iso(row["expires_at"])
        if expires and expires < datetime.now(expires.tzinfo):
            self.db.execute(
                "UPDATE pending_confirmations SET status = 'expired' WHERE id = ?",
                (pending_id,),
            )
            return self._confirm_error("That question has expired. Let's start again.", language)
        lang = row["language"] if row["language"] in {"en-IN", "hi-IN", "kn-IN", "ta-IN"} else (
            language if language in {"en-IN", "hi-IN", "kn-IN", "ta-IN"} else DEFAULT_LANGUAGE
        )
        if isinstance(answer, bool):
            parsed = answer
        else:
            parsed = parse_yes_no(str(answer or ""))
        if parsed is None:
            attempts = int(row["attempts"] or 0) + 1
            if attempts >= 2:
                self.db.execute(
                    "UPDATE pending_confirmations SET status = 'cancelled', attempts = ? WHERE id = ?",
                    (attempts, pending_id),
                )
                reply = t(lang, "cancelled")
                log_interaction(
                    self.db, speaker="patient", transcript=str(answer or ""), reply=reply,
                    action="cancelled", language=lang, voice_label="unverified",
                    confidence=None, voice_score=None, status="cancelled",
                    meta={"pending_id": pending_id, "reason": "confirmation_ambiguous_twice"},
                )
                return {
                    "reply_text": reply, "reply_language": lang, "action": "cancelled",
                    "resolved": True, "pending_confirmation": None,
                    "confidence_note": "Could not understand YES/NO twice — cancelled safely.",
                }
            self.db.execute(
                "UPDATE pending_confirmations SET attempts = ? WHERE id = ?",
                (attempts, pending_id),
            )
            reply = t(lang, "no_answer")
            log_interaction(
                self.db, speaker="patient", transcript=str(answer or ""), reply=reply,
                action="confirm_retry", language=lang, voice_label="unverified",
                confidence=None, voice_score=None, status="pending",
                meta={"pending_id": pending_id},
            )
            return {
                "reply_text": reply,
                "reply_language": lang,
                "action": "confirm",
                "resolved": False,
                "pending_confirmation": {
                    "id": pending_id,
                    "intent": row["intent"],
                    "question": row["question"],
                    "reason": row["reason"],
                    "language": lang,
                    "yes_label": yes_no(lang)[0],
                    "no_label": yes_no(lang)[1],
                    "options": [
                        {"label": yes_no(lang)[0], "answer": "yes"},
                        {"label": yes_no(lang)[1], "answer": "no"},
                    ],
                },
                "confidence_note": "Answer was not a clear yes or no — asked once more.",
            }
        payload = json.loads(row["payload_json"] or "{}")
        if not parsed:
            self.db.execute(
                "UPDATE pending_confirmations SET status = 'declined' WHERE id = ?",
                (pending_id,),
            )
            reply = t(lang, "cancelled")
            log_interaction(
                self.db, speaker=payload.get("voice_label", "patient"),
                transcript=str(answer), reply=reply, action="cancelled", language=lang,
                voice_label=payload.get("voice_label", "unverified"), confidence=None,
                voice_score=payload.get("voice_score"), status="cancelled",
                meta={"pending_id": pending_id, "intent": row["intent"]},
            )
            return {
                "reply_text": reply, "reply_language": lang, "action": "cancelled",
                "resolved": True, "pending_confirmation": None,
                "confidence_note": "Patient said NO — no action taken.",
            }

        # YES: re-check the caregiver rule then execute.
        config = self._config()
        rule_mode = config["rules_map"].get(payload.get("intent"), "auto")
        if rule_mode == "blocked" and payload.get("intent") != "sos":
            self.db.execute(
                "UPDATE pending_confirmations SET status = 'blocked' WHERE id = ?",
                (pending_id,),
            )
            reply = t(lang, "blocked", name=self._caregiver_name(config))
            log_interaction(
                self.db, speaker=payload.get("voice_label", "patient"),
                transcript=str(answer), reply=reply, action="blocked_by_rule",
                language=lang, voice_label=payload.get("voice_label", "unverified"),
                confidence=None, voice_score=payload.get("voice_score"), status="blocked",
                meta={"pending_id": pending_id, "intent": payload.get("intent")},
            )
            return {
                "reply_text": reply, "reply_language": lang, "action": "blocked_by_rule",
                "resolved": True, "pending_confirmation": None,
                "confidence_note": "Caregiver rule blocks this tool.",
            }

        self.db.execute(
            "UPDATE pending_confirmations SET status = 'confirmed' WHERE id = ?",
            (pending_id,),
        )
        intent_result = self._intent_from_payload(payload)
        voice = {
            "label": payload.get("voice_label", "unverified"),
            "score": payload.get("voice_score"),
            "uncertain": False,
            "reason": "confirmed by patient",
            "available": False,
            "threshold": self.voice_guard.threshold,
            "uncertain_threshold": self.voice_guard.uncertain_threshold,
            "quality": {},
        }
        transcript = payload.get("transcript") or row["transcript"]
        outcome = self._execute_intent(intent_result, transcript, lang, config, confirmed=True)
        reply = outcome["reply"]
        if outcome["action"] != "repeated_question_answer":
            remember_question_once(self.db, transcript)
        log_interaction(
            self.db, speaker=voice["label"], transcript=transcript, reply=reply,
            action=outcome["action"], language=lang, voice_label=voice["label"],
            confidence=payload.get("recognition"), voice_score=voice["score"],
            status="confirmed", meta={
                "pending_id": pending_id, "intent": payload.get("intent"),
                "patient_answer": str(answer), **outcome.get("meta", {}),
            },
        )
        return {
            "reply_text": reply,
            "reply_language": lang,
            "action": outcome["action"],
            "resolved": True,
            "pending_confirmation": None,
            "confidence_note": "Patient confirmed YES — fixed tool executed.",
            "voice_label": voice["label"],
            "alert_id": outcome.get("alert_id"),
            "tool_result": outcome.get("meta", {}),
        }

    def _intent_from_payload(self, payload: dict) -> IntentResult:
        intent = payload.get("intent", "unclear")
        contact = None
        if payload.get("contact_id"):
            contact = self.db.query_one(
                "SELECT * FROM contacts WHERE id = ?", (payload["contact_id"],)
            )
        topic = None
        if payload.get("topic_id"):
            topic = self.db.query_one(
                "SELECT * FROM sensitive_topics WHERE id = ?", (payload["topic_id"],)
            )
            if topic:
                try:
                    topic["answers"] = json.loads(topic["answers_json"])
                except (ValueError, TypeError):
                    topic["answers"] = {}
        return IntentResult(
            intent=intent,
            confidence=1.0,
            matched=["confirmation"],
            contact=contact,
            topic=topic,
            subtype=payload.get("subtype"),
            method="confirmation",
        )

    def _confirm_error(self, message: str, language: str | None = None) -> dict:
        lang = language if language in {"en-IN", "hi-IN", "kn-IN", "ta-IN"} else DEFAULT_LANGUAGE
        return {
            "reply_text": message,
            "reply_language": lang,
            "action": "confirm_error",
            "resolved": True,
            "pending_confirmation": None,
            "confidence_note": "Confirmation was not valid or is no longer pending.",
        }

    # ------------------------------------------------------------------ tools
    def _execute_intent(
        self, intent_result: IntentResult, transcript: str, language: str,
        config: dict, confirmed: bool,
    ) -> dict:
        intent = intent_result.intent
        if intent == "check_medicine":
            return self._tool_medicine(intent_result, transcript, language, config)
        if intent == "call_family":
            return self._tool_call(intent_result, transcript, language, config)
        if intent == "set_reminder":
            return self._tool_reminder(transcript, language)
        if intent == "orientation":
            return self._tool_orientation(intent_result, language, config)
        if intent == "repeated_question_answer":
            return self._tool_repeated(intent_result, language, config)
        if intent == "alert_caregiver":
            return self._tool_alert(intent_result, transcript, language, config)
        if intent == "smalltalk_calm":
            return {
                "reply": smalltalk(language, transcript),
                "action": "smalltalk_calm",
                "meta": {},
            }
        return {"reply": t(language, "clarify"), "action": "clarify_repeat", "meta": {}}

    def _localized_med_time(self, value: str, language: str) -> str:
        from .languages import localized_time
        parsed = parse_time_string(value)
        if not parsed:
            return value
        today = ist_date_iso()
        dt = datetime.combine(datetime.fromisoformat(today).date(), parsed, tzinfo=IST)
        return localized_time(dt, language)

    def _tool_medicine(
        self, intent_result: IntentResult, transcript: str, language: str, config: dict,
    ) -> dict:
        caregiver = self._caregiver_name(config)
        today = ist_date_iso()
        meds = self.db.query(
            "SELECT * FROM medicines WHERE is_active = 1 ORDER BY time ASC, sort_order ASC, id ASC"
        )
        lowered = transcript.lower()
        if is_medical_advice(transcript):
            alert_id = create_alert(
                self.db, "medical_alert",
                f"Medical advice question blocked and escalated: {transcript}",
                {"interaction": transcript},
            )
            return {
                "reply": t(language, "medicine_no_advice", caregiver=caregiver),
                "action": "alert_caregiver",
                "alert_id": alert_id,
                "meta": {"safety_override": "medical_advice"},
            }
        if not meds:
            return {"reply": t(language, "medicine_none"), "action": "check_medicine", "meta": {}}
        named = next((med for med in meds if med["name"].lower() in lowered), None)
        for med in meds:
            med["is_taken"] = bool(med.get("taken_date") == today)
        if named:
            med = next(item for item in meds if item["id"] == named["id"])
            med_time = self._localized_med_time(med["time"], language)
            if med["is_taken"]:
                reply = t(language, "medicine_taken", medicine=med["name"])
            else:
                reply = t(
                    language, "medicine_not_taken", medicine=med["name"],
                    time=med_time, caregiver=caregiver,
                )
            return {
                "reply": reply, "action": "check_medicine",
                "meta": {"medicine": med["name"], "taken_today": med["is_taken"]},
            }
        taken = [med for med in meds if med["is_taken"]]
        pending = [med for med in meds if not med["is_taken"]]
        if not pending:
            return {
                "reply": t(language, "medicine_all_done", caregiver=caregiver),
                "action": "check_medicine",
                "meta": {"taken": len(taken), "total": len(meds)},
            }
        current_minutes = now_ist().hour * 60 + now_ist().minute
        upcoming = None
        for med in pending:
            parsed = parse_time_string(med["time"])
            if parsed and parsed.hour * 60 + parsed.minute >= current_minutes:
                upcoming = med
                break
        next_med = upcoming or pending[0]
        next_time = self._localized_med_time(next_med["time"], language)
        next_text = t(language, "medicine_next", medicine=next_med["name"], time=next_time)
        reply = t(
            language, "medicine_summary", taken=len(taken), total=len(meds),
            next_text=next_text,
        )
        return {
            "reply": reply, "action": "check_medicine",
            "meta": {"taken": len(taken), "total": len(meds), "next": next_med["name"]},
        }

    def _tool_call(
        self, intent_result: IntentResult, transcript: str, language: str, config: dict,
    ) -> dict:
        contact = intent_result.contact
        if not contact:
            contact, _ = find_contact(transcript, config["contacts"])
        if not contact:
            return {
                "reply": t(language, "call_no_contact"),
                "action": "call_needs_contact",
                "meta": {"reason": "no_contact_match"},
            }
        name = contact.get("name", "your family")
        self.db.execute(
            """INSERT INTO calls(contact_name, contact_phone, mode, created_at, interaction_id)
               VALUES(?, ?, ?, ?, ?)""",
            (name, contact.get("phone", ""), "simulated", utc_iso(), None),
        )
        return {
            "reply": t(language, "call_made", name=name),
            "action": "call_family",
            "meta": {
                "contact": name,
                "phone": contact.get("phone", ""),
                "simulated": True,
            },
        }

    def _tool_reminder(self, transcript: str, language: str) -> dict:
        parsed = parse_reminder_time(transcript)
        if not parsed:
            reminder_text = transcript or "Reminder requested"
            self.db.execute(
                "INSERT INTO reminders(text, remind_at, created_at) VALUES(?, ?, ?)",
                (reminder_text, None, utc_iso()),
            )
            return {
                "reply": t(language, "reminder_soon"),
                "action": "set_reminder",
                "meta": {"reminder_time": None},
            }
        hour, minute, label = parsed
        now = now_ist()
        remind_at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if remind_at <= now:
            remind_at += timedelta(days=1)
        self.db.execute(
            "INSERT INTO reminders(text, remind_at, created_at) VALUES(?, ?, ?)",
            (transcript, utc_iso(remind_at), utc_iso()),
        )
        return {
            "reply": t(language, "reminder_set", time=label),
            "action": "set_reminder",
            "meta": {"reminder_time": label, "remind_at": utc_iso(remind_at)},
        }

    def _tool_orientation(
        self, intent_result: IntentResult, language: str, config: dict,
    ) -> dict:
        patient = config["patient"]
        caregiver = config["caregiver"]
        now = now_ist()
        subtype = intent_result.subtype or "generic"
        if subtype == "date":
            reply = date_reply(language, now)
        elif subtype == "time":
            reply = time_reply(language, now)
        elif subtype == "where":
            reply = t(language, "orientation_where", city=patient.get("city") or "your home")
        elif subtype == "who":
            name = caregiver.get("name") or "your caregiver"
            relation = localize_relation(caregiver.get("relation") or "caregiver", language)
            reply = t(language, "orientation_who", name=name, relation=relation)
        else:
            from .languages import localized_date
            reply = t(
                language, "orientation_generic",
                date=localized_date(now, language),
                city=patient.get("city") or "your home",
            )
        return {"reply": reply, "action": "orientation", "meta": {"subtype": subtype}}

    def _tool_repeated(
        self, intent_result: IntentResult, language: str, config: dict,
    ) -> dict:
        topic = intent_result.topic
        if not topic and intent_result.matched:
            topic = find_topic(intent_result.matched[0], config["sensitive_topics"])
        if not topic:
            return {
                "reply": t(language, "clarify"),
                "action": "clarify_repeat",
                "meta": {"reason": "missing_sensitive_topic"},
            }
        # Re-read the caregiver's latest answer, in case it was just edited.
        fresh = self.db.query_one(
            "SELECT * FROM sensitive_topics WHERE id = ?", (topic.get("id"),)
        )
        answers = {}
        if fresh:
            try:
                answers = json.loads(fresh["answers_json"])
            except (ValueError, TypeError):
                answers = {}
        answer = answers.get(language) or answers.get("en-IN")
        if not answer:
            return {
                "reply": t(language, "clarify"),
                "action": "clarify_repeat",
                "meta": {"reason": "empty_sensitive_answer"},
            }
        key = f"topic:{topic.get('id')}"
        count = increment_question(self.db, key, topic.get("question", intent_result.matched[0]))
        return {
            "reply": answer,
            "action": "repeated_question_answer",
            "meta": {
                "topic_id": topic.get("id"),
                "repeated_count": count,
                "same_answer_every_time": True,
            },
        }

    def _tool_alert(
        self, intent_result: IntentResult, transcript: str, language: str, config: dict,
    ) -> dict:
        caregiver = self._caregiver_name(config)
        # Only an actual request for medical advice uses the "no medical
        # advice" wording. A symptom such as chest pain still escalates, but
        # with the warmer caregiver-alert reply.
        medical = bool(intent_result.medical_advice)
        kind = "medical_alert" if medical else "caregiver_alert"
        alert_id = create_alert(
            self.db,
            kind,
            f"{'Medical advice request' if medical else 'Medical concern'}: {transcript}",
            {
                "transcript": transcript,
                "intent": intent_result.intent,
                "subtype": intent_result.subtype,
                "simulated": True,
            },
        )
        reply_key = "medical_alert" if medical else "alert_caregiver"
        return {
            "reply": t(language, reply_key, name=caregiver),
            "action": "alert_caregiver",
            "alert_id": alert_id,
            "meta": {"alert_kind": kind, "caregiver": caregiver},
        }

    # ------------------------------------------------------------------ notes
    def _confirmation_note(
        self, reason: str, recognition: float, voice: dict, threshold: float,
    ) -> str:
        if reason == "low_confidence":
            return f"Low recognition confidence ({recognition:.2f} < {threshold:.2f}) — asked YES/NO before acting."
        if reason == "voice_uncertain":
            score = voice.get("score")
            return f"Voice in the uncertain band ({score:.2f}) — asked YES/NO before acting."
        if reason == "rule_approval":
            return "Caregiver rule needs approval — asked YES/NO before acting."
        if reason == "low_intent_confidence":
            return "Intent was weak — asked to confirm instead of guessing."
        return "Asked for confirmation before acting."

    @staticmethod
    def _success_note(outcome: dict, voice: dict, recognition: float) -> str:
        if outcome.get("action") == "check_medicine":
            return "Answered only from the caregiver's medicine schedule."
        if outcome.get("action") == "call_family":
            return f"Simulated call logged. Voice: {voice.get('label')}."
        if outcome.get("action") == "repeated_question_answer":
            return "Repeated question answered with the same gentle caregiver answer."
        if outcome.get("action") == "sos":
            return "SOS acted immediately."
        if outcome.get("alert_id"):
            return "Caregiver alerted."
        return f"Voice: {voice.get('label')}; recognition {recognition:.2f}."

    # ------------------------------------------------------------------ helpers for API
    def voice_health(self) -> dict:
        return self.voice_guard.health()

    def dashboard(self) -> dict:
        return dashboard(self.db, self.voice_guard.health())

    def greeting_for(self, language: str | None = None) -> dict:
        config = self._config()
        patient = config["patient"]
        lang = language if language in {"en-IN", "hi-IN", "kn-IN", "ta-IN"} else (
            patient.get("preferred_language") if patient.get("preferred_language") in {"en-IN", "hi-IN", "kn-IN", "ta-IN"} else DEFAULT_LANGUAGE
        )
        return {
            "reply_text": greeting(patient.get("name") or "friend", lang),
            "reply_language": lang,
            "action": "greeting",
            "voice_label": "unverified",
            "confidence_note": "Initial greeting.",
            "pending_confirmation": None,
            "yes_label": yes_no(lang)[0],
            "no_label": yes_no(lang)[1],
            "llm": self.llm.badge(),
        }

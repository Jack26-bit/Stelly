from __future__ import annotations

import pytest

from backend.app.timeutils import ist_date_iso
from backend.app.voice_guard import VoiceGuardUnavailable
from backend.tests.helpers import FakeVoiceGuard, build_client, custom_settings

AUDIO = "data:audio/wav;base64,AAAA"


def interact(client, text="", **kwargs):
    payload = {"transcript": text, "input_mode": kwargs.pop("input_mode", "typed"), **kwargs}
    response = client.post("/api/interact", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def confirm(client, pending_id, answer):
    response = client.post(
        "/api/confirm",
        json={"pending_id": pending_id, "answer": answer},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(
    "language,medicine,call,date,topic",
    [
        (
            "en-IN",
            "Did I take my medicine?",
            "Call Ravi",
            "What day is it?",
            "Where is my husband?",
        ),
        (
            "hi-IN",
            "क्या मैंने दवा ली?",
            "रवि को फोन करो",
            "आज कौन सा दिन है?",
            "मेरे पति कहाँ हैं?",
        ),
        (
            "kn-IN",
            "ನಾನು ಔಷಧ ತೆಗೆದುಕೊಂಡಿದ್ದೇನೆ?",
            "ರವಿಗೆ ಕರೆ ಮಾಡು",
            "ಇಂದು ಯಾವ ದಿನ?",
            "ನನ್ನ ಗಂಡ ಎಲ್ಲಿ?",
        ),
        (
            "ta-IN",
            "நான் மருந்து எடுத்தேனா?",
            "ரவிக்கு அழை",
            "இன்று என்ன நாள்?",
            "என் கணவர் எங்கே?",
        ),
    ],
)
def test_four_language_intents(client, language, medicine, call, date, topic):
    first = interact(client, medicine, language="auto")
    assert first["action"] == "check_medicine"
    assert first["reply_language"] == language
    assert first["reply_text"]

    second = interact(client, call, language="auto")
    assert second["action"] == "call_family"
    assert second["reply_language"] == language
    assert "Ravi" in second["reply_text"]

    third = interact(client, date, language="auto")
    assert third["action"] == "orientation"
    assert third["reply_language"] == language
    assert third["reply_text"]

    fourth = interact(client, topic, language="auto")
    assert fourth["action"] == "repeated_question_answer"
    assert fourth["reply_language"] == language
    assert fourth["reply_text"] == {
        "en-IN": "Raghav is remembered with so much love. You are safe here, and Ananya is close by.",
        "hi-IN": "राघव को बहुत प्यार से याद किया जाता है. आप सुरक्षित हैं, और अनन्या आपके पास है.",
        "kn-IN": "ರಾಘವ ಅವರನ್ನು ತುಂಬಾ ಪ್ರೀತಿಯಿಂದ ನೆನಪಿಸಿಕೊಳ್ಳಲಾಗುತ್ತದೆ. ನೀವು ಸುರಕ್ಷಿತರಾಗಿದ್ದೀರಿ, ಅನನ್ಯ ನಿಮ್ಮ ಹತ್ತಿರ ಇದ್ದಾಳೆ.",
        "ta-IN": "ராகவ் மிகவும் அன்புடன் நினைவுகூரப்படுகிறார். நீங்கள் பாதுகாப்பாக இருக்கிறீர்கள், அனன்யா உங்கள் அருகில் இருக்கிறாள்.",
    }[language]


def test_low_confidence_voice_forces_yes_no_before_acting(client, db):
    result = interact(
        client,
        "Call Ravi",
        input_mode="voice",
        confidence=0.2,
        language="en-IN",
    )
    assert result["action"] == "confirm"
    assert result["pending_confirmation"] is not None
    pending_id = result["pending_confirmation"]["id"]
    assert result["yes_label"] == "Yes"
    assert result["no_label"] == "No"
    assert int(db.scalar("SELECT COUNT(*) FROM calls", default=0)) == 0

    # An unclear answer must ask once more, not act.
    retry = confirm(client, pending_id, "maybe")
    assert retry["resolved"] is False
    assert retry["action"] == "confirm"
    assert int(db.scalar("SELECT COUNT(*) FROM calls", default=0)) == 0

    declined = confirm(client, pending_id, "no")
    assert declined["resolved"] is True
    assert declined["action"] == "cancelled"
    assert int(db.scalar("SELECT COUNT(*) FROM calls", default=0)) == 0

    # Same low-confidence request, now confirmed YES: the fixed tool runs.
    again = interact(
        client,
        "Call Ravi",
        input_mode="voice",
        confidence=0.2,
        language="en-IN",
    )
    approved = confirm(client, again["pending_confirmation"]["id"], True)
    assert approved["resolved"] is True
    assert approved["action"] == "call_family"
    assert int(db.scalar("SELECT COUNT(*) FROM calls", default=0)) == 1


def test_uncertain_voice_forces_yes_no_even_for_caregiver(tmp_path):
    guard = FakeVoiceGuard(label="caregiver", score=0.68, uncertain=True)
    client, app = build_client(tmp_path, guard)
    result = interact(
        client,
        "Call Ravi",
        input_mode="voice",
        confidence=0.95,
        audio=AUDIO,
    )
    assert result["action"] == "confirm"
    assert result["voice_label"] == "caregiver"
    assert result["pending_confirmation"] is not None
    assert "uncertain" in result["confidence_note"].lower() or "voice" in result["confidence_note"].lower()


def test_unknown_voice_is_ignored_except_sos(tmp_path):
    guard = FakeVoiceGuard(label="unknown", score=0.2, reason="below the uncertain threshold")
    client, app = build_client(tmp_path, guard)
    db = app.state.db

    ignored = interact(
        client,
        "Call Ravi",
        input_mode="voice",
        confidence=0.98,
        audio=AUDIO,
    )
    assert ignored["action"] == "ignored_unknown_voice"
    assert ignored["reply_text"] == ""
    assert ignored["status"] == "ignored"
    assert int(db.scalar("SELECT COUNT(*) FROM calls", default=0)) == 0
    assert int(db.scalar("SELECT COUNT(*) FROM alerts WHERE kind = 'sos'", default=0)) == 0

    sos = interact(
        client,
        "",
        sos=True,
        input_mode="sos",
        confidence=0.0,
        audio=AUDIO,
    )
    assert sos["action"] == "sos"
    assert sos["status"] == "sos"
    assert int(db.scalar("SELECT COUNT(*) FROM calls", default=0)) == 1
    assert int(db.scalar("SELECT COUNT(*) FROM alerts WHERE kind = 'sos'", default=0)) == 1


def test_spoken_sos_from_unknown_voice_also_acts(tmp_path):
    guard = FakeVoiceGuard(label="unknown", score=0.1)
    client, app = build_client(tmp_path, guard)
    result = interact(
        client,
        "Help me, I fell down",
        input_mode="voice",
        confidence=0.2,
        audio=AUDIO,
    )
    assert result["action"] == "sos"
    assert app.state.db.scalar("SELECT COUNT(*) FROM alerts WHERE kind = 'sos'", default=0) == 1


def test_sos_first_when_voice_guard_raises(client, app):
    def explode(audio, transcript=""):
        raise RuntimeError("simulated Voice Guard crash")

    app.state.engine.voice_guard.process_audio = explode
    result = interact(
        client,
        "",
        sos=True,
        input_mode="sos",
        confidence=0.0,
        audio=AUDIO,
    )
    assert result["action"] == "sos"
    assert result["pipeline"]["sos_priority"] is True


def test_model_load_fallback_answers_everyone(client, app):
    guard = app.state.engine.voice_guard

    def missing_model(raw, extension):
        raise VoiceGuardUnavailable("simulated missing speaker model")

    guard._embed_clip = missing_model
    result = interact(
        client,
        "Did I take Donepezil?",
        input_mode="voice",
        confidence=0.95,
        audio=AUDIO,
    )
    assert result["action"] == "check_medicine"
    assert result["voice_label"] == "unavailable"
    assert result["pipeline"]["voice_guard"]["available"] is False
    assert "Donepezil" in result["reply_text"]


def test_voice_guard_off_falls_open(tmp_path):
    guard = FakeVoiceGuard(label="disabled", available=False, enabled=False)
    client, app = build_client(tmp_path, guard)
    result = interact(
        client,
        "Did I take Donepezil?",
        input_mode="voice",
        confidence=0.95,
        audio=AUDIO,
    )
    assert result["action"] == "check_medicine"
    assert result["voice_label"] == "disabled"


def test_medical_advice_is_escalated_not_answered(client, db):
    result = interact(client, "Should I take an extra dose?", language="en-IN")
    assert result["action"] == "alert_caregiver"
    assert result["intent"] == "alert_caregiver"
    assert "advice" in result["reply_text"].lower()
    assert int(db.scalar("SELECT COUNT(*) FROM alerts WHERE kind = 'medical_alert'", default=0)) >= 1


def test_medical_concern_reply_is_warm_and_escalates(client):
    result = interact(client, "I have chest pain", language="en-IN")
    assert result["action"] == "alert_caregiver"
    assert "Ananya" in result["reply_text"]
    assert "advice" not in result["reply_text"].lower()


def test_call_the_doctor_escalates_instead_of_calling(client):
    result = interact(client, "Call the doctor", language="en-IN")
    assert result["action"] == "alert_caregiver"


@pytest.mark.parametrize(
    "text",
    [
        "क्या मुझे दवा लेनी चाहिए?",
        "ನಾನು ಔಷಧ ತೆಗೆದುಕೊಳ್ಳಬೇಕೇ?",
        "நான் மருந்து எடுக்கலாமா?",
    ],
)
def test_medical_advice_escalates_in_all_languages(client, text):
    result = interact(client, text, language="auto")
    assert result["action"] == "alert_caregiver"


def test_medicine_answers_come_only_from_the_database(client, db):
    taken = interact(client, "Did I take Donepezil?", language="en-IN")
    assert taken["action"] == "check_medicine"
    assert "Donepezil" in taken["reply_text"]
    assert "not marked" not in taken["reply_text"]

    pending = interact(client, "Did I take Metformin?", language="en-IN")
    assert pending["action"] == "check_medicine"
    assert "Metformin" in pending["reply_text"]
    assert "not marked" in pending["reply_text"]

    # A medicine that is not in the caregiver's list is never invented.
    unknown = interact(client, "Did I take Crocin?", language="en-IN")
    assert unknown["action"] in {"clarify_repeat", "check_medicine"}
    if unknown["action"] == "check_medicine":
        assert "Crocin" not in unknown["reply_text"]


def test_caregiver_rule_approval_and_blocked(client, db):
    blocked = client.put("/api/rules/set_reminder", json={"mode": "blocked"})
    assert blocked.status_code == 200
    assert blocked.json()["mode"] == "blocked"
    result = interact(client, "Remind me at 5 pm to drink water", language="en-IN")
    assert result["action"] == "blocked_by_rule"
    assert int(db.scalar("SELECT COUNT(*) FROM reminders", default=0)) == 0

    approval = client.put("/api/rules/set_reminder", json={"mode": "approval"})
    assert approval.json()["mode"] == "approval"
    asked = interact(client, "Remind me at 5 pm to drink water", language="en-IN")
    assert asked["action"] == "confirm"
    done = confirm(client, asked["pending_confirmation"]["id"], "yes")
    assert done["action"] == "set_reminder"
    assert int(db.scalar("SELECT COUNT(*) FROM reminders", default=0)) == 1


def test_sos_rule_can_never_be_blocked(client):
    response = client.put("/api/rules/sos", json={"mode": "blocked"})
    assert response.status_code == 200
    assert response.json()["mode"] == "auto"
    assert response.json()["sos_forced"] is True
    assert interact(client, "Help me", language="en-IN")["action"] == "sos"


def test_caregiver_voice_can_mark_medicine_taken(tmp_path):
    guard = FakeVoiceGuard(label="caregiver", score=0.93)
    client, app = build_client(tmp_path, guard)
    db = app.state.db
    result = interact(
        client,
        "Mark Donepezil as taken",
        input_mode="voice",
        confidence=0.95,
        audio=AUDIO,
    )
    assert result["action"] == "check_medicine_admin"
    row = db.query_one("SELECT taken_date FROM medicines WHERE name = 'Donepezil'")
    assert row["taken_date"] == ist_date_iso()


def test_voice_guard_toggle_and_enrollment_validation(client):
    off = client.post("/api/voice/toggle", json={"enabled": False})
    assert off.status_code == 200
    assert off.json()["enabled"] is False

    enroll_off = client.post(
        "/api/voice/enroll",
        json={"speaker": "patient", "clips": [AUDIO, AUDIO, AUDIO]},
    )
    assert enroll_off.status_code == 409

    too_few = client.post(
        "/api/voice/enroll",
        json={"speaker": "patient", "clips": [AUDIO, AUDIO]},
    )
    assert too_few.status_code == 422

    on = client.post("/api/voice/toggle", json={"enabled": True})
    assert on.status_code == 200
    assert on.json()["enabled"] is True


def test_dashboard_and_alerts(client):
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["stats"]["repeated_questions"] >= 5
    assert data["repeated_questions"]
    assert any(alert["kind"] == "missed_dose" for alert in data["alerts"])
    assert data["voice_health"]["enabled"] is True
    assert data["greeting"]["reply_text"]

    alerts = client.get("/api/alerts").json()["alerts"]
    assert alerts
    first = alerts[0]
    ack = client.post(f"/api/alerts/{first['id']}/ack")
    assert ack.status_code == 200
    refreshed = client.get("/api/alerts").json()["alerts"]
    assert next(a for a in refreshed if a["id"] == first["id"])["acknowledged"] is True


def test_config_hash_changes_when_caregiver_changes_a_rule(client):
    before = client.get("/api/version").json()["config_hash"]
    client.put("/api/rules/orientation", json={"mode": "approval"})
    after = client.get("/api/version").json()["config_hash"]
    assert before != after


def test_updates_manifest_missing_is_graceful(tmp_path):
    settings = custom_settings(updates_manifest=tmp_path / "does-not-exist.json")
    client, _ = build_client(tmp_path, settings=settings)
    response = client.get("/api/updates/check")
    assert response.status_code == 200
    data = response.json()
    assert data["available"] is False
    assert "Could not read update manifest" in data["error"]


def test_greeting_in_every_language(client):
    for language, marker in (
        ("en-IN", "Stelly"),
        ("hi-IN", "स्टेली"),
        ("kn-IN", "ಸ್ಟೆಲ್ಲಿ"),
        ("ta-IN", "ஸ்டெல்லி"),
    ):
        response = client.get(f"/api/greeting?language={language}")
        assert response.status_code == 200
        data = response.json()
        assert data["reply_language"] == language
        assert marker in data["reply_text"]


def test_repeated_question_uses_the_same_caregiver_answer(client):
    first = interact(client, "When is Ravi coming?", language="en-IN")
    second = interact(client, "When is Ravi coming?", language="en-IN")
    assert first["action"] == second["action"] == "repeated_question_answer"
    assert first["reply_text"] == second["reply_text"]
    assert first["tool_result"]["same_answer_every_time"] is True


def test_interact_edge_cases_never_500_or_422(client):
    edge_cases = [
        {"transcript": "", "language": "auto"},
        {"transcript": "hello " * 500, "language": "en-IN"},
        {"transcript": "Did I take my medicine?", "language": "xx-YY"},
        {"transcript": "Did I take my medicine?", "audio": None},
        {"transcript": "Did I take my medicine?", "audio": "not-base64!!!"},
        {"transcript": "Did I take my medicine?", "audio": "data:audio/webm;base64,Z2FyYmFnZQ=="},
        {"transcript": "Call Ravi", "confidence": 0.2, "input_mode": "voice"},
    ]
    for payload in edge_cases:
        resp = client.post("/api/interact", json=payload)
        assert resp.status_code == 200
        body = resp.json()
        assert isinstance(body.get("reply_text"), str)
        assert body.get("action")

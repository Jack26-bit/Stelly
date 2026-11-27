from __future__ import annotations

import pytest

from backend.app.intents import (
    classify_intent,
    contains_sos,
    find_contact,
    is_medical_advice,
    looks_low_quality_transcript,
    parse_reminder_time,
    parse_yes_no,
)
from backend.app.languages import detect_language, resolve_reply_language
from backend.app.replies import _STRINGS

CONTACTS = [
    {"id": 1, "name": "Ananya", "relation": "Daughter", "aliases": "ananya,अनन्या,ಅನನ್ಯ,அனன்யா"},
    {"id": 2, "name": "Ravi", "relation": "Son", "aliases": "ravi,रवि,ರವಿ,ரவி"},
]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("yes", True),
        ("yes please", True),
        ("haan", True),
        ("हाँ", True),
        ("ಹೌದು", True),
        ("ஆம்", True),
        ("no", False),
        ("नहीं", False),
        ("ಇಲ್ಲ", False),
        ("இல்லை", False),
        ("maybe later", None),
    ],
)
def test_parse_yes_no_in_four_languages(text, expected):
    assert parse_yes_no(text) is expected


@pytest.mark.parametrize(
    "text",
    [
        "help me",
        "I fell down",
        "मदद करो",
        "बचाओ",
        "ಸಹಾಯ",
        "ಕಾಪಾಡಿ",
        "உதவி",
        "காப்பாற்று",
    ],
)
def test_sos_phrases_are_detected(text):
    assert contains_sos(text) is True


def test_ordinary_family_call_is_not_sos():
    assert contains_sos("please call Ananya") is False


@pytest.mark.parametrize(
    "text",
    [
        "Should I take an extra dose?",
        "Is it safe to stop taking my tablet?",
        "क्या मुझे दवा लेनी चाहिए?",
        "ನಾನು ಔಷಧ ತೆಗೆದುಕೊಳ್ಳಬೇಕೇ?",
        "நான் மருந்து எடுக்கலாமா?",
    ],
)
def test_medical_advice_is_detected_in_four_languages(text):
    assert is_medical_advice(text) is True


def test_classify_medicine_and_native_contact_in_hindi():
    result = classify_intent("रवि को फोन करो", CONTACTS, [])
    assert result.intent == "call_family"
    assert result.contact is not None
    assert result.contact["name"] == "Ravi"


def test_native_case_suffixes_still_match_contacts():
    contact, _ = find_contact("ರವಿಗೆ ಕರೆ ಮಾಡು", CONTACTS)
    assert contact is not None and contact["name"] == "Ravi"
    contact, _ = find_contact("ரவிக்கு அழை", CONTACTS)
    assert contact is not None and contact["name"] == "Ravi"


def test_medical_concern_beats_call_word_doctor():
    result = classify_intent("Call the doctor", CONTACTS, [])
    assert result.intent == "alert_caregiver"
    assert result.medical_advice is False


@pytest.mark.parametrize(
    "text,lang",
    [
        ("Did I take my medicine?", "en-IN"),
        ("dawa liya kya", "hi-IN"),
        ("ravi ge call maadu", "kn-IN"),
        ("en marundhu saapten", "ta-IN"),
        ("क्या मैंने दवा ली?", "hi-IN"),
        ("ನಾನು ಔಷಧ ತೆಗೆದುಕೊಂಡಿದ್ದೇನೆ?", "kn-IN"),
        ("நான் மருந்து எடுத்தேனா?", "ta-IN"),
    ],
)
def test_language_detection(text, lang):
    detected, confidence = resolve_reply_language(text, "auto", "en-IN")
    assert detected == lang
    assert confidence > 0.3


def test_language_detection_respects_explicit_request_for_english():
    assert detect_language("What day is it?", "en-IN", "hi-IN") == "en-IN"


def test_low_quality_transcript_rules():
    assert looks_low_quality_transcript("") is True
    # A single valid word must not be rejected: "hello", "medicine".
    assert looks_low_quality_transcript("hello") is False
    assert looks_low_quality_transcript("medicine") is False
    assert looks_low_quality_transcript("hello hello hello hello") is True


def test_parse_reminder_time():
    hour, minute, label = parse_reminder_time("remind me at 5:30 pm to drink water")
    assert (hour, minute) == (17, 30)
    assert label == "5:30 PM"


def test_all_canned_replies_exist_in_all_four_languages():
    required = {
        "greeting", "timeout", "clarify", "low_quality", "cancelled", "yes", "no",
        "sos", "sos_fallback", "call_made", "blocked", "reminder_set",
        "alert_caregiver", "medical_alert", "orientation_date", "orientation_time",
        "orientation_where", "orientation_who", "medicine_taken",
        "medicine_not_taken", "medicine_no_advice", "confirm_medicine",
        "confirm_call", "confirm_reminder", "confirm_alert", "no_answer",
        "admin_medicine_marked", "call_logged",
    }
    for language in ("en-IN", "hi-IN", "kn-IN", "ta-IN"):
        assert language in _STRINGS
        missing = required - set(_STRINGS[language])
        assert not missing, f"{language} missing {sorted(missing)}"


@pytest.mark.parametrize(
    "text,expected_intent",
    [
        ("ನನ್ನ ಗುಳಿಗೆ ಯಾವಾಗ?", "check_medicine"),
        ("ಮೀರಾ ಜೊತೆ ಮಾತಾಡಬೇಕು", "call_family"),
        ("abhi time kya hua hai?", "orientation"),
        ("Is it morning or evening?", "orientation"),
        ("Remember to call Meera at 4", "set_reminder"),
        ("अलार्म लगा दो 6 बजे", "set_reminder"),
        ("ಅಲಾರಾಂ ಇಡು", "set_reminder"),
        ("அலாரம் வை", "set_reminder"),
        ("5 manikku ninaivoottu", "set_reminder"),
        ("अनन्या को बता दो", "alert_caregiver"),
        ("ಅನನ್ಯಗೆ ತಿಳಿಸು", "alert_caregiver"),
        ("அனன்யாவிடம் சொல்லு", "alert_caregiver"),
        ("caregiver ko inform karo", "alert_caregiver"),
        ("आप कैसे हैं?", "smalltalk_calm"),
        ("ಹೇಗಿದ್ದೀರಾ?", "smalltalk_calm"),
        ("எப்படி இருக்கீங்க?", "smalltalk_calm"),
    ],
)
def test_multilingual_and_romanized_intents(text, expected_intent):
    result = classify_intent(text, CONTACTS, [])
    assert result.intent == expected_intent


def test_parse_reminder_time_indic_units():
    hour, minute, label = parse_reminder_time("मुझे 5 बजे याद दिलाना")
    assert (hour, minute, label) == (17, 0, "5:00 PM")
    hour, minute, label = parse_reminder_time("5 ಗಂಟೆಗೆ ನೆನಪಿಸು")
    assert (hour, minute, label) == (17, 0, "5:00 PM")

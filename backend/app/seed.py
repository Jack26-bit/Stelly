"""First-start demo seed. No login, no setup, a working household."""
from __future__ import annotations

import json
from datetime import timedelta

from .config import RULE_ACTIONS, Settings
from .database import Database
from .replies import t
from .timeutils import (
    now_ist,
    parse_time_string,
    minutes_since_ist_midnight,
    utc_iso,
)


TOPIC_HUSBAND = {
    "en-IN": "Raghav is remembered with so much love. You are safe here, and Ananya is close by.",
    "hi-IN": "राघव को बहुत प्यार से याद किया जाता है. आप सुरक्षित हैं, और अनन्या आपके पास है.",
    "kn-IN": "ರಾಘವ ಅವರನ್ನು ತುಂಬಾ ಪ್ರೀತಿಯಿಂದ ನೆನಪಿಸಿಕೊಳ್ಳಲಾಗುತ್ತದೆ. ನೀವು ಸುರಕ್ಷಿತರಾಗಿದ್ದೀರಿ, ಅನನ್ಯ ನಿಮ್ಮ ಹತ್ತಿರ ಇದ್ದಾಳೆ.",
    "ta-IN": "ராகவ் மிகவும் அன்புடன் நினைவுகூரப்படுகிறார். நீங்கள் பாதுகாப்பாக இருக்கிறீர்கள், அனன்யா உங்கள் அருகில் இருக்கிறாள்.",
}

TOPIC_RAVI = {
    "en-IN": "Ravi will come when he can. He loves you very much, and Ananya is close by now.",
    "hi-IN": "रवि जब आ सके तो आएगा. वह आपसे बहुत प्यार करता है, और अनन्या अभी पास है.",
    "kn-IN": "ರವಿ ಸಾಧ್ಯವಾದಾಗ ಬರುತ್ತಾನೆ. ಅವನು ನಿಮ್ಮನ್ನು ತುಂಬಾ ಪ್ರೀತಿಸುತ್ತಾನೆ, ಅನನ್ಯ ಈಗ ಹತ್ತಿರ ಇದ್ದಾಳೆ.",
    "ta-IN": "ரவி முடிந்தபோது வருவார். அவர் உங்களை மிகவும் நேசிக்கிறார், அனன்யா இப்போது அருகில் இருக்கிறாள்.",
}


def seed_if_empty(db: Database, settings: Settings) -> bool:
    """Seed once. Returns True when demo data was inserted."""
    if db.query_one("SELECT id FROM patient WHERE id = 1"):
        return False

    now = now_ist()
    today = now.date().isoformat()
    yesterday = (now - timedelta(days=1)).date().isoformat()
    now_iso = utc_iso(now)

    db.execute(
        """INSERT INTO patient(id, name, preferred_language, city, updated_at)
           VALUES(1, ?, ?, ?, ?)""",
        ("Lakshmi", "en-IN", "Bengaluru", now_iso),
    )
    db.execute(
        """INSERT INTO caregiver(id, name, relation, phone, ui_language, updated_at)
           VALUES(1, ?, ?, ?, ?, ?)""",
        ("Ananya", "Daughter", "+91 98450 12345", "en-IN", now_iso),
    )

    meds = [
        ("Metformin", "08:00", "", None, 1, 0),
        ("Donepezil", "09:00", "After breakfast", today, 1, 1),
        ("Amlodipine", "20:00", "", None, 1, 2),
    ]
    db.execute_many(
        """INSERT INTO medicines(name, time, note, taken_date, is_active, sort_order)
           VALUES(?, ?, ?, ?, ?, ?)""",
        meds,
    )

    contacts = [
        (
            "Ananya", "Daughter", "+91 98450 12345",
            "ananya,amma,akka,putta,daughter,अनन्या,ಅನನ್ಯ,அனன்யா", 1, 0,
        ),
        (
            "Ravi", "Son", "+91 98450 67890",
            "ravi,anna,son,maga,रवि,ರವಿ,ரவி", 0, 1,
        ),
        (
            "Saraswati", "Sister", "+91 98450 22222",
            "saraswati,akka,sister,सरस्वती,ಸರಸ್ವತಿ,சரஸ்வதி", 0, 2,
        ),
        (
            "Meera", "Neighbour", "+91 98450 33333",
            "meera,neighbour,neighbor,मीरा,ಮೀರಾ,மீரா", 0, 3,
        ),
    ]
    db.execute_many(
        """INSERT INTO contacts(name, relation, phone, aliases, is_primary, sort_order)
           VALUES(?, ?, ?, ?, ?, ?)""",
        contacts,
    )

    db.execute(
        """INSERT INTO sensitive_topics(question, keywords, answers_json, sort_order)
           VALUES(?, ?, ?, ?)""",
        (
            "Where is my husband?",
            "husband,wife,pati,ganda,kanavan,purushan,where is my husband,where is my wife,missing him,missing her,"
            "मेरे पति,पति कहाँ,पति,ನನ್ನ ಗಂಡ,ಗಂಡ ಎಲ್ಲಿ,ಗಂಡ,என் கணவர்,கணவர் எங்கே,கணவர்",
            json.dumps(TOPIC_HUSBAND, ensure_ascii=False),
            0,
        ),
    )
    ravi_id = db.execute(
        """INSERT INTO sensitive_topics(question, keywords, answers_json, sort_order)
           VALUES(?, ?, ?, ?)""",
        (
            "When is my son Ravi coming?",
            "son,ravi,beta,maga,magan,coming,aayega,barutane,varuvan,when is my son,when is ravi coming,"
            "रवि कब,रवि,बेटा कब,बेटा,ರವಿ ಯಾವಾಗ,ರವಿ,ಮಗ ಯಾವಾಗ,ಮಗ,ரவி எப்போது,ரவி,மகன் எப்போது,மகன்",
            json.dumps(TOPIC_RAVI, ensure_ascii=False),
            1,
        ),
    )

    for index, action in enumerate(RULE_ACTIONS):
        mode = "approval" if action == "set_reminder" else "auto"
        if action == "sos":
            mode = "auto"  # SOS can never be blocked
        db.execute(
            "INSERT OR REPLACE INTO rules(action, mode) VALUES(?, ?)",
            (action, mode),
        )

    defaults = {
        "confidence_threshold": settings.confidence_threshold,
        "voice_match_threshold": settings.voice_match_threshold,
        "voice_uncertain_threshold": settings.voice_uncertain_threshold,
        "voice_guard_enabled": "true" if settings.voice_guard_enabled else "false",
        "response_rate": "0.85",
        "demo_mode": "true",
    }
    for key, value in defaults.items():
        db.execute(
            "INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)",
            (key, str(value).lower() if isinstance(value, bool) else str(value)),
        )

    # A small preloaded timeline so the caregiver dashboard is useful at first
    # paint, without requiring a microphone or a click.
    timestamps = [
        (now - timedelta(minutes=86), "patient", "Did I take my medicine?",
         t("en-IN", "medicine_taken", medicine="Donepezil"), "check_medicine",
         "patient", 0.94, "completed"),
        (now - timedelta(minutes=54), "patient", "When is my son Ravi coming?",
         TOPIC_RAVI["en-IN"], "repeated_question_answer", "patient", 0.91, "completed"),
        (now - timedelta(minutes=31), "patient", "When is Ravi coming?",
         TOPIC_RAVI["en-IN"], "repeated_question_answer", "patient", 0.89, "completed"),
        (now - timedelta(minutes=18), "unknown", "TV: buy gold today, limited offer",
         "", "ignored_unknown_voice", "unknown", 0.0, "ignored"),
    ]
    for created, speaker, transcript, reply, action, label, confidence, status in timestamps:
        db.execute(
            """INSERT INTO interactions
               (created_at, speaker, transcript, reply, action, language, voice_label,
                confidence, voice_score, status, meta_json)
               VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                utc_iso(created), speaker, transcript, reply, action, "en-IN",
                label, confidence, confidence if label != "unknown" else 0.31,
                status,
                json.dumps({"demo": True}, ensure_ascii=False),
            ),
        )

    db.execute(
        """INSERT INTO question_counts(question_key, question, count, last_asked)
           VALUES(?, ?, ?, ?)
           ON CONFLICT(question_key) DO UPDATE SET count=excluded.count,
             last_asked=excluded.last_asked""",
        (f"topic:{ravi_id}", "When is my son Ravi coming?", 5, now_iso),
    )

    # One older missed-dose example is always visible. Live missed doses are
    # derived from today's schedule by the dashboard as well.
    db.execute(
        """INSERT INTO alerts(kind, message, created_at, acknowledged, meta_json)
           VALUES(?, ?, ?, ?, ?)""",
        (
            "missed_dose",
            "Metformin at 08:00 was not marked taken yesterday.",
            utc_iso(now - timedelta(days=1, hours=1)),
            0,
            json.dumps({"medicine": "Metformin", "date": yesterday, "demo": True}),
        ),
    )

    # If a dose is already overdue today, surface it immediately too.
    for med in db.query("SELECT * FROM medicines WHERE is_active = 1"):
        parsed = parse_time_string(med["time"])
        if parsed and minutes_since_ist_midnight() > (parsed.hour * 60 + parsed.minute + 30):
            if med["taken_date"] != today:
                db.execute(
                    """INSERT INTO alerts(kind, message, created_at, acknowledged, meta_json)
                       VALUES(?, ?, ?, ?, ?)""",
                    (
                        "missed_dose",
                        f"{med['name']} at {med['time']} is overdue and not marked taken today.",
                        now_iso,
                        0,
                        json.dumps({"medicine": med["name"], "date": today}),
                    ),
                )

    db.set_meta("demo_seeded", now_iso)
    db.set_meta("seed_version", settings.app_version)
    return True

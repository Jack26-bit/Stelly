"""Language detection and localized date helpers.

The patient may speak Kannada, Hindi, Tamil or English, often mixed with
romanized words. We never force a language from a caregiver setting when the
words themselves make the language clear.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime

SUPPORTED = ("en-IN", "hi-IN", "kn-IN", "ta-IN")
DEFAULT_LANGUAGE = "en-IN"
AUTO_LANGUAGE = "auto"
LANG_TO_CODE = {"en-IN": "en", "hi-IN": "hi", "kn-IN": "kn", "ta-IN": "ta"}

SUPPORTED_LANGUAGES = [
    {"code": "kn-IN", "name": "Kannada", "native_name": "ಕನ್ನಡ", "speech_code": "kn-IN", "script": "kannada"},
    {"code": "hi-IN", "name": "Hindi", "native_name": "हिन्दी", "speech_code": "hi-IN", "script": "devanagari"},
    {"code": "ta-IN", "name": "Tamil", "native_name": "தமிழ்", "speech_code": "ta-IN", "script": "tamil"},
    {"code": "en-IN", "name": "English", "native_name": "English", "speech_code": "en-IN", "script": "latin"},
]
SUPPORTED_CODES = set(SUPPORTED)

_SCRIPTS = {
    "hi-IN": (0x0900, 0x097F),
    "kn-IN": (0x0C80, 0x0CFF),
    "ta-IN": (0x0B80, 0x0BFF),
}

_ROMANIZED = {
    "hi-IN": {
        "hai", "hain", "kya", "kaise", "kaisi", "kab", "kahan", "karo", "kar",
        "karna", "mera", "meri", "mujhe", "maine", "liya", "li", "kha", "khaya",
        "baje", "aaj", "kal", "dawa", "dawai", "goli", "madad", "bachao",
        "bachaao", "nahi", "nahin", "haan", "theek", "accha", "yaad", "dila",
        "baat", "raha", "rahi", "gir", "gaya", "gayi", "bhai", "behen", "beta",
        "beti", "pati", "patni", "chahiye", "pareshan", "dukhi", "tabiyat",
        "bimar", "seekha", "samajh", "bolo", "batao", "sunо", "milao",
    },
    "kn-IN": {
        "naanu", "nanu", "nanna", "nange", "ninna", "nimma", "ide", "iddini",
        "iddene", "togondidini", "togondiddini", "thogondidini", "madu", "maadu",
        "madbeku", "beku", "yaava", "yavaga", "elli", "illi", "yaaru", "indu",
        "ivattu", "dina", "dinanka", "matre", "maddu", "dava", "sahaya",
        "sahaaya", "kaapadi", "banni", "hogi", "ideya", "gottilla", "sari",
        "houdu", "haudu", "helu", "bidde", "biddе", "biddu", "aagide", "aaytu",
        "kare", "matadi", "matadisu", "namaskara", "hegiddira", "chennagide",
        "chennagilla", "novu", "tale", "mane", "maga", "magalu", "ganda",
    },
    "ta-IN": {
        "naan", "nan", "en", "enna", "un", "unga", "irukken", "irukku", "illa",
        "illai", "pannu", "pannunga", "panna", "venum", "vendum", "venu",
        "eppo", "eppadi", "enga", "enge", "yaaru", "yaru", "innaikku", "iniku",
        "naal", "thethi", "marundhu", "marunthu", "maathirai", "saapten",
        "saapdu", "sappitten", "uthavi", "udhavi", "kaapaathu", "azhai",
        "kuppidu", "pesu", "vanakkam", "nandri", "aam", "aama", "ama", "alla",
        "thambi", "akka", "anna", "sollu", "sollunga", "vaanga", "poganum",
        "aachu", "nenappu", "nyabagam", "udambu", "vali", "bayam", "kavalai",
    },
}

_COMMON_ROMANIZED = {
    "medicine", "tablet", "phone", "call", "help", "emergency", "remind",
    "reminder", "today", "date", "time", "where", "who", "when", "hello",
    "amma", "appa", "akka", "anna", "sos",
}


def _strip_accents(text: str) -> str:
    """Remove accents only from Latin letters; never strip Indic vowel signs."""
    out = []
    for ch in unicodedata.normalize("NFKD", text):
        if unicodedata.combining(ch) and out and ord(out[-1]) < 0x0250:
            continue
        out.append(ch)
    return "".join(out)


def normalize_text(text: str) -> str:
    text = (text or "").strip().lower()
    text = _strip_accents(text)
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokens(text: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u097F\u0B80-\u0BFF\u0C80-\u0CFF]+", normalize_text(text))


def _script_counts(text: str) -> dict[str, int]:
    counts = {lang: 0 for lang in SUPPORTED}
    for ch in text:
        code = ord(ch)
        for lang, (start, end) in _SCRIPTS.items():
            if start <= code <= end:
                counts[lang] += 1
                break
    return counts


def _romanized_scores(text: str) -> dict[str, float]:
    words = re.findall(r"[a-zA-Z']+", _strip_accents(text).lower())
    scores = {lang: 0.0 for lang in SUPPORTED}
    for word in words:
        if word in _COMMON_ROMANIZED:
            for lang in SUPPORTED[:3]:
                scores[lang] += 0.25
            continue
        for lang in ("hi-IN", "kn-IN", "ta-IN"):
            if word in _ROMANIZED[lang]:
                scores[lang] += 2.0
            elif len(word) > 4 and any(
                len(marker) > 4 and word.startswith(marker[:5]) for marker in _ROMANIZED[lang]
            ):
                scores[lang] += 0.35
        if word in {
            "the", "this", "that", "what", "when", "where", "who", "how", "is",
            "are", "am", "my", "me", "i", "you", "want", "need", "take", "call",
            "medicine", "today", "tomorrow", "help", "please", "feel", "feeling",
            "fine", "good", "morning", "evening", "night", "son", "daughter",
            "wife", "husband", "home", "with", "and", "not", "yes", "no",
        }:
            scores["en-IN"] += 0.55
    return scores


def detect_language(
    text: str,
    requested: str | None = "auto",
    patient_preferred: str | None = "en-IN",
) -> str:
    """Pick the reply language from the words used, not just the UI setting."""
    request = requested if requested in SUPPORTED else None
    preferred = patient_preferred if patient_preferred in SUPPORTED else "en-IN"
    if not (text or "").strip():
        return request or preferred

    scripts = _script_counts(text)
    script_total = sum(scripts.values())
    if script_total >= 2:
        best_script = max(scripts, key=lambda k: scripts[k])
        if scripts[best_script] / max(script_total, 1) >= 0.5 or script_total >= 5:
            return best_script

    roman = _romanized_scores(text)
    best_roman = max(roman, key=lambda k: roman[k])
    if roman[best_roman] >= 2.0:
        runner_up = sorted(roman.values())[-2]
        if roman[best_roman] - runner_up >= 1.0:
            return best_roman
        if request and roman.get(request, 0) >= 1.0:
            return request
        return best_roman

    if request:
        return request
    return preferred


def resolve_reply_language(
    transcript: str, requested: str | None, preferred: str = AUTO_LANGUAGE
) -> tuple[str, float]:
    result = detect_language(transcript, requested, preferred)
    scores = _romanized_scores(transcript)
    scripts = _script_counts(transcript)
    confidence = 0.35
    if sum(scripts.values()) >= 2:
        confidence = 0.9
    elif max(scores.values(), default=0) > 0:
        total = sum(scores.values()) or 1
        confidence = min(0.9, 0.4 + 0.5 * (max(scores.values()) / total))
    return result, round(confidence, 2)


def language_details(text: str, requested: str, patient_preferred: str) -> dict:
    return {
        "requested": requested,
        "patient_preferred": patient_preferred,
        "detected": detect_language(text, requested, patient_preferred),
        "script_counts": _script_counts(text),
        "romanized_scores": {k: round(v, 2) for k, v in _romanized_scores(text).items()},
    }


def language_options() -> list[dict]:
    return [
        {**item, "auto": False} for item in SUPPORTED_LANGUAGES
    ] + [
        {
            "code": AUTO_LANGUAGE,
            "name": "Auto / mixed",
            "native_name": "Auto / mixed",
            "speech_code": "en-IN",
            "script": "auto",
            "auto": True,
        }
    ]


_WEEKDAYS = {
    "en-IN": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hi-IN": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "kn-IN": ["ಸೋಮವಾರ", "ಮಂಗಳವಾರ", "ಬುಧವಾರ", "ಗುರುವಾರ", "ಶುಕ್ರವಾರ", "ಶನಿವಾರ", "ಭಾನುವಾರ"],
    "ta-IN": ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"],
}
_MONTHS = {
    "en-IN": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "hi-IN": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "kn-IN": ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"],
    "ta-IN": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
}
_PART_OF_DAY = {
    "en-IN": ["at night", "in the morning", "in the afternoon", "in the evening"],
    "hi-IN": ["रात", "सुबह", "दोपहर", "शाम"],
    "kn-IN": ["ರಾತ್ರಿ", "ಬೆಳಿಗ್ಗೆ", "ಮಧ್ಯಾಹ್ನ", "ಸಂಜೆ"],
    "ta-IN": ["இரவு", "காலை", "மதியம்", "மாலை"],
}


def localized_date(value: datetime, lang: str) -> str:
    lang = lang if lang in SUPPORTED else "en-IN"
    weekday = _WEEKDAYS[lang][value.weekday()]
    month = _MONTHS[lang][value.month - 1]
    return f"{weekday}, {value.day} {month}"


def localized_time(value: datetime, lang: str) -> str:
    lang = lang if lang in SUPPORTED else "en-IN"
    hour = value.hour
    suffix = _PART_OF_DAY[lang][0 if hour < 5 else 1 if hour < 12 else 2 if hour < 17 else 3]
    clock = value.strftime("%I:%M").lstrip("0") or "12:00"
    if lang == "en-IN":
        return f"{clock} {value.strftime('%p')}"
    return f"{suffix} {clock}"


def weekday_name(day_index: int, lang: str) -> str:
    return _WEEKDAYS.get(lang, _WEEKDAYS["en-IN"])[day_index % 7]


def month_name(month: int, lang: str) -> str:
    return _MONTHS.get(lang, _MONTHS["en-IN"])[month - 1]

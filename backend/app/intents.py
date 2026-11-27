"""Fixed-toolset intent matching across four languages and romanized input.

No LLM is required here. The same deterministic engine is used when an LLM
key is present, which keeps the safety boundary fixed.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Iterable

from .languages import normalize_text

INTENTS = (
    "check_medicine",
    "call_family",
    "set_reminder",
    "orientation",
    "repeated_question_answer",
    "alert_caregiver",
    "sos",
    "smalltalk_calm",
    "unclear",
)

SOS_TERMS = (
    "help", "help me", "save me", "emergency", "ambulance", "accident",
    "i fell", "i fall", "fell down", "fall down", "fell", "fall",
    "bachao", "bachaao", "bacau", "madad", "madad karo", "sahayata",
    "sahaya", "sahay", "kaapadi", "kaapadu", "raksha", "uthavi", "udhavi",
    "kaapaathu", "kaapathu", "ayyo", "ayyō", "ayyoo",
    "बचाओ", "मदद", "गिर गया", "गिर गई", "मदद करो",
    "ಸಹಾಯ", "ಕಾಪಾಡಿ", "ಉಳಿಸಿ", "ಬಿದ್ದೆ", "ಬಿದ್ದಿದ್ದೇನೆ",
    "உதவி", "காப்பாற்று", "காப்பாத்து", "விழுந்தேன்", "உதவுங்கள்",
)

MEDICINE_TERMS = (
    "medicine", "medicines", "tablet", "tablets", "pill", "pills", "dose",
    "medication", "medications", "meds", "take my medicine", "took my medicine",
    "taken my medicine", "medicine togondidini", "togondidini", "togondiddini",
    "dawa", "dawai", "dava", "goli", "davai", "medicine liya", "dawa liya",
    "दवा", "दवाई", "गोली", "दवाइयाँ", "औषध", "दवा ली",
    "aushadha", "matre", "maddu", "dava", "gulige",
    "ಔಷಧ", "ಔಷಧಿ", "ಮಾತ್ರೆ", "ಮದ್ದು", "ದವಾ", "ಗುಳಿಗೆ", "ಗುಳಿಗೆಗಳು", "ದವಾಯಿ",
    "marundhu", "marunthu", "mathirai", "maathirai", "marundhu saapten",
    "மருந்து", "மாத்திரை", "மருந்துகள்",
)

CALL_TERMS = (
    "call", "phone", "ring", "dial", "speak to", "talk to", "reach",
    "call karo", "phone karo", "baat karao", "baat karo", "call pannu",
    "phone pannu", "phone podu", "call maadu", "phone maadu", "kare maadu", "matadisu",
    "फ़ोन", "फोन", "कॉल", "बात करो", "बात कराओ", "मिलाओ", "कॉल लगा", "फोन मिला",
    "ಕರೆ", "ಫೋನ್", "ಕಾಲ್", "ಮಾತಾಡಿಸು", "ಕರೆ ಮಾಡು", "ಮಾತಾಡ", "ಮಾತನಾಡ", "ಫೋನ್ ಹಚ್ಚ", "ಫೋನ್ ಮಾಡು",
    "அழை", "கூப்பிடு", "பேச", "பேசணும்", "போன்", "கால்", "போன் பண்ணு", "போன் போடு",
)

REMINDER_TERMS = (
    "remind", "reminder", "remind me", "set a reminder", "remember to", "wake me", "alarm",
    "yaad dila", "yaad dilana", "yaad dilao", "nenapu", "nennapu", "nennapisu", "nenapisu",
    "ನೆನಪಿಸು", "ನೆನಪು", "ಅಲಾರಾಂ", "ಅಲಾರಂ",
    "நினைவூட்டு", "ஞாபகம்", "அலாரம்", "nyabagam", "nenappu", "ninaivoottu", "ninaivootu",
    "याद दिला", "याद रखना", "अलार्म",
)

ORIENTATION_DATE = (
    "what day", "which day", "what date", "todays date", "today's date",
    "what is the date", "what's the date", "what day is it", "what is today",
    "aaj kaun sa din", "aaj kya din", "aaj ki tarikh", "aaj ka din",
    "indu yaava dina", "indu enu dina", "ivattu", "dinanka", "yaava dina",
    "innaikku enna naal", "enna thethi", "innaikku thethi", "enna naal",
    "आज कौन सा दिन", "आज क्या दिन", "आज की तारीख", "आज",
    "ಇಂದು ಯಾವ ದಿನ", "ಇಂದು ಏನು ದಿನ", "ಇವತ್ತು", "ದಿನಾಂಕ",
    "இன்று என்ன நாள்", "தேதி", "இன்னைக்கு",
)
ORIENTATION_TIME = (
    "what time", "time is it", "what is the time", "current time", "morning or evening",
    "is it morning", "is it evening", "kitne baje", "kitna baja", "time kya hua",
    "samay kya", "kya samay", "eshtu gante", "yaava samaya", "samaya",
    "enna neram", "neram enna", "mani enna",
    "कितने बजे", "समय", "अभी कितना समय",
    "ಎಷ್ಟು ಗಂಟೆ", "ಸಮಯ", "ಈಗ ಸಮಯ",
    "என்ன நேரம்", "நேரம்", "மணி",
)
ORIENTATION_WHERE = (
    "where am i", "where is this", "which place", "kahan hoon", "main kahan",
    "kahan par hoon", "elli iddini", "naanu elli", "elli idini", "enge irukken",
    "naan enge", "where am i now",
    "मैं कहाँ", "कहाँ पर हूँ",
    "ನಾನು ಎಲ್ಲಿ", "ಎಲ್ಲಿ ಇದ್ದೀನಿ",
    "நான் எங்கே", "எங்கே இருக்கேன்",
)
ORIENTATION_WHO = (
    "who is that", "who is this", "who is with me", "who is it", "who is there",
    "ye kaun", "kaun hai", "kaun hain", "ivaru yaaru", "yaaru", "yaru",
    "yaar", "who is ananya", "who is ravi",
    "ये कौन", "कौन है", "वो कौन",
    "ಇವರು ಯಾರು", "ಯಾರು", "ಅದು ಯಾರು",
    "இவர் யார்", "யார்", "அது யார்",
)

ALERT_TERMS = (
    "not feeling well", "don't feel well", "dont feel well", "unwell", "sick",
    "pain", "headache", "chest pain", "dizzy", "fever", "vomit", "nausea",
    "side effect", "feeling weak", "weakness", "fall risk",
    "tabiyat", "theek nahi", "dard", "chakkar", "bimar", "beemar",
    "chennagilla", "aarogya", "noga", "tale novu", "novu",
    "udambu", "sugam illa", "vali", "thalai vali",
    "तबीयत", "ठीक नहीं", "दर्द", "चक्कर", "बीमार",
    "ಆರೋಗ್ಯ", "ಚೆನ್ನಾಗಿಲ್ಲ", "ನೋವು", "ತಲೆ ನೋವು",
    "உடம்பு", "சுகமில்லை", "வலி", "தலை வலி",
    "tell ananya", "let ananya know", "inform ananya", "message ananya", "send a note",
    "message my caregiver", "note to my caregiver", "notify caregiver", "tell my caregiver",
    "let my caregiver know", "caregiver ko", "caregiver ge", "caregiver ku",
    "call doctor", "call the doctor", "need doctor", "doctor", "hospital",
    "ananya ko bata", "bata do", "inform karo", "message bhejo", "khabar karo",
    "संदेश भेजो", "खबर करो", "बता दो", "देखभालकर्ता को",
    "ananya ge helu", "ananya ge tilisu", "tilisu", "ge helu",
    "ತಿಳಿಸು", "ಆರೈಕೆದಾರರಿಗೆ", "ಮೆಸೇಜ್ ಕಳುಹಿಸು",
    "ananya kitta sollu", "kitta sollu", "message anuppu",
    "பராமரிப்பாளருக்கு", "தெரிவி", "தகவல் அனுப்பு", "சொல்லு",
    "डॉक्टर", "अस्पताल", "वैद्य", "ಆಸ್ಪತ್ರೆ",
    "மருத்துவர்", "மருத்துவமனை",
)

MEDICAL_ADVICE_TERMS = (
    "should i take", "can i take", "should i stop", "stop taking", "extra dose",
    "double dose", "increase my", "reduce my", "is it safe", "side effect",
    "side effects", "what medicine for", "which tablet for", "dose badha",
    "dawa band", "dawa kam", "tablet for", "medicine for", "aspirin",
    "paracetamol", "antibiotic", "blood pressure medicine", "sugar medicine",
    "क्या लूँ", "क्या लूं", "दवा बंद", "दवा बढ़ा", "दवा कम", "कौन सी दवा", "साइड इफेक्ट",
    "दवा लेनी चाहिए", "दवा लेना चाहिए", "दवा ले सकती", "दवा ले सकता", "दवा ठीक है",
    "एक्स्ट्रा डोज़", "डबल डोज़",
    "ಔಷಧ ಬೇಡ", "ಔಷಧ ಹೆಚ್ಚು", "ಯಾವ ಔಷಧ", "ಅಡ್ಡಪರಿಣಾಮ",
    "ಔಷಧ ತೆಗೆದುಕೊಳ್ಳಬೇಕೇ", "ಔಷಧ ತೆಗೆದುಕೊಳ್ಳಲೇ", "ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಬೇಕೇ", "ಔಷಧ ಸರಿಯೇ",
    "மருந்து எடுக்கலாமா", "மருந்து சாப்பிடலாமா", "மருந்து நிறுத்த", "எந்த மருந்து",
    "பக்க விளைவு", "மருந்து அதிகம்", "மருந்து வேண்டுமா",
)

SMALLTALK_TERMS = (
    "hello", "hi", "hey", "namaste", "namaskar", "namaskara", "vanakkam",
    "good morning", "good afternoon", "good evening", "how are you",
    "kaise ho", "kaise hain", "hegiddira", "eppadi irukkenga", "i am fine",
    "i'm fine", "thank you", "thanks", "dhanyavada", "dhanyavadagalu",
    "nandri", "i love you", "love you", "i am happy", "i'm happy",
    "lonely", "alone", "scared", "afraid", "anxious", "sad", "missing him",
    "missing her", "akeli", "tanha", "darr", "bhay", "bhayavagide", "bayam",
    "नमस्ते", "नमस्कार", "धन्यवाद", "अकेली", "डर", "उदास", "ठीक हूँ", "आप कैसे हैं", "कैसी हो", "सुप्रभात", "शुभ प्रभात",
    "ನಮಸ್ಕಾರ", "ಧನ್ಯವಾದ", "ಒಂಟಿ", "ಭಯ", "ದುಃಖ", "ಚೆನ್ನಾಗಿದ್ದೇನೆ", "ಹೇಗಿದ್ದೀರಾ", "ಶುಭೋದಯ",
    "வணக்கம்", "நன்றி", "தனியாக", "பயம்", "கவலை", "நல்லா இருக்கேன்", "எப்படி இருக்கீங்க", "எப்படி இருக்கிறீர்கள்", "காலை வணக்கம்",
)

YES_WORDS = {
    "yes", "yeah", "yep", "yup", "sure", "okay", "ok", "correct", "right",
    "haan", "han", "ha", "aam", "aama", "aamaam", "houdu", "howdu", "hau",
    "sari", "sare", "athe", "aama", "ஆம்", "ஆமாம்", "ஆமா", "ಹೌದು", "ಸರಿ",
    "हाँ", "हां", "ठीक", "जी", "हो", "yes please",
}
NO_WORDS = {
    "no", "nope", "nah", "not", "none", "stop", "cancel", "wrong",
    "illa", "ila", "alla", "nahi", "nahin", "na", "mat", "venda", "venam",
    "இல்லை", "வேண்டாம்", "ಇಲ್ಲ", "ಬೇಡ", "नहीं", "मत", "नही",
}

_MEDICAL_SYMPTOMS = {
    "pain", "chest pain", "dizzy", "fever", "vomit", "nausea", "unwell",
    "sick", "side effect", "weakness", "dard", "chakkar", "bimar", "tabiyat",
    "chennagilla", "novu", "noga", "vali", "udambu", "சுகமில்லை", "வலி",
    "दर्द", "बीमार", "नोवु", "ನೋವು",
}


@dataclass
class IntentResult:
    intent: str
    confidence: float = 0.0
    matched: list[str] = field(default_factory=list)
    contact: dict | None = None
    topic: dict | None = None
    subtype: str | None = None
    medical_advice: bool = False
    method: str = "rules"


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _word_hit(text: str, phrase: str, allow_fuzzy: bool = True) -> bool:
    phrase = phrase.strip().lower()
    if not phrase:
        return False
    if re.search(r"[^\x00-\x7F]", phrase):
        return phrase in text
    if " " in phrase:
        if phrase in text:
            return True
        if not allow_fuzzy:
            return False
        words = re.findall(r"[a-z']+", text)
        target = phrase.split()
        # A fuzzy phrase match allows one typo in the longest word.
        if len(target) > 2:
            for i in range(len(words) - len(target) + 1):
                window = words[i:i + len(target)]
                ratio = SequenceMatcher(None, " ".join(target), " ".join(window)).ratio()
                if ratio >= 0.88:
                    return True
        return False
    if re.search(r"(?<![a-z'])" + re.escape(phrase) + r"(?![a-z'])", text):
        return True
    if allow_fuzzy and len(phrase) >= 5:
        for token in re.findall(r"[a-z']+", text):
            if len(token) >= 4 and SequenceMatcher(None, token, phrase).ratio() >= 0.84:
                return True
    return False


def _hits(text: str, terms: Iterable[str], fuzzy: bool = True) -> list[str]:
    found = []
    for term in terms:
        if _word_hit(text, term, allow_fuzzy=fuzzy):
            found.append(term)
    return found


def contains_sos(text: str) -> bool:
    cleaned = _clean(text)
    if not cleaned:
        return False
    return bool(_hits(cleaned, SOS_TERMS, fuzzy=False))


def is_medical_advice(text: str) -> bool:
    cleaned = _clean(text)
    return bool(_hits(cleaned, MEDICAL_ADVICE_TERMS, fuzzy=False)) or any(
        token in cleaned for token in ("side effect", "side effects", "dose badha", "dawa band")
    )


def is_medical_concern(text: str) -> bool:
    cleaned = _clean(text)
    return bool(_hits(cleaned, ALERT_TERMS, fuzzy=True)) or is_medical_advice(cleaned)


def parse_yes_no(text: str) -> bool | None:
    cleaned = normalize_text(text)
    if not cleaned:
        return None
    # Strip punctuation and common polite fillers.
    tokens = re.findall(r"[a-zA-Z\u0900-\u0CFF]+", cleaned)
    if not tokens:
        return None
    token_set = set(tokens)
    if token_set & YES_WORDS:
        return True
    if token_set & NO_WORDS:
        return False
    # Full phrases such as "yes please" or "no thank you".
    if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", cleaned) for word in YES_WORDS):
        return True
    if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", cleaned) for word in NO_WORDS):
        return False
    return None


def find_contact(text: str, contacts: list[dict]) -> tuple[dict | None, str | None]:
    cleaned = normalize_text(text)
    sorted_contacts = sorted(contacts, key=lambda c: len(c.get("name", "")), reverse=True)
    for contact in sorted_contacts:
        candidates = [contact.get("name", ""), contact.get("relation", "")]
        candidates.extend(part.strip() for part in (contact.get("aliases") or "").split(","))
        for candidate in candidates:
            candidate = candidate.strip().lower()
            if not candidate:
                continue
            # Indic names often take case suffixes ("ರವಿಗೆ", "ரவிக்கு").
            # Substring matching handles those inflections; Latin names keep
            # word boundaries so "ravi" does not match "ravindra".
            if re.search(r"[^\x00-\x7F]", candidate):
                if candidate in cleaned:
                    return contact, candidate
            elif re.search(r"(?<!\w)" + re.escape(candidate) + r"(?!\w)", cleaned):
                return contact, candidate
    return None, None


def find_topic(text: str, topics: list[dict]) -> dict | None:
    cleaned = normalize_text(text)
    best = None
    best_score = 0
    for topic in topics:
        keywords = [k.strip() for k in (topic.get("keywords") or "").split(",") if k.strip()]
        question_words = [w for w in re.findall(r"[a-zA-Z\u0900-\u0CFF]+", topic.get("question", "").lower())
                          if len(w) > 3 and w not in {"what", "when", "where", "with", "your", "coming"}]
        keywords.extend(question_words)
        score = 0
        for keyword in keywords:
            if _word_hit(cleaned, keyword, allow_fuzzy=True):
                score += 2 if len(keyword) > 4 else 1
        if score > best_score:
            best_score = score
            best = topic
    return best if best_score >= 2 else None


def orientation_subtype(text: str) -> str:
    cleaned = _clean(text)
    if _hits(cleaned, ORIENTATION_WHERE, fuzzy=False):
        return "where"
    if _hits(cleaned, ORIENTATION_WHO, fuzzy=False):
        return "who"
    if _hits(cleaned, ORIENTATION_TIME, fuzzy=False):
        return "time"
    if _hits(cleaned, ORIENTATION_DATE, fuzzy=False):
        return "date"
    return "generic"


def classify_intent(
    text: str,
    contacts: list[dict] | None = None,
    topics: list[dict] | None = None,
    medicine_names: list[str] | None = None,
) -> IntentResult:
    cleaned = _clean(text)
    contacts = contacts or []
    topics = topics or []
    medicine_names = medicine_names or []
    if not cleaned:
        return IntentResult("unclear", 0.0, method="empty")

    if contains_sos(cleaned):
        return IntentResult("sos", 1.0, matched=["sos"], method="keyword")

    advice = is_medical_advice(cleaned)
    medical_concern = is_medical_concern(cleaned)

    medicine_hits = _hits(cleaned, MEDICINE_TERMS)
    # A patient may ask by name only ("Did I take Donepezil?"). Only names
    # that exist in the caregiver's schedule are recognized, so Stelly can
    # never invent a medicine or answer about one that was never prescribed.
    medicine_hits += [
        name for name in medicine_names
        if name and _word_hit(cleaned, name.strip().lower(), allow_fuzzy=False)
    ]
    call_hits = _hits(cleaned, CALL_TERMS)
    reminder_hits = _hits(cleaned, REMINDER_TERMS)
    orientation_hits = _hits(
        cleaned, ORIENTATION_DATE + ORIENTATION_TIME + ORIENTATION_WHERE + ORIENTATION_WHO, fuzzy=False
    )
    topic = find_topic(cleaned, topics)
    contact, contact_term = find_contact(cleaned, contacts)

    if advice:
        return IntentResult(
            "alert_caregiver", 0.93, matched=["medical-advice"], subtype="medical_advice",
            medical_advice=True, contact=contact, method="safety",
        )
    # A medical concern always escalates to the caregiver, even when the
    # sentence also contains a call word ("call the doctor", "tell Ananya I
    # have chest pain"). Calling family is never a substitute for care.
    if medical_concern:
        return IntentResult(
            "alert_caregiver", 0.9, matched=["medical-concern"], subtype="medical",
            medical_advice=advice, contact=contact, method="safety",
        )

    if medicine_hits:
        return IntentResult(
            "check_medicine",
            min(0.98, 0.8 + 0.05 * len(medicine_hits)),
            matched=medicine_hits,
            medical_advice=advice,
            method="keyword" if not any(len(h) < 4 for h in medicine_hits) else "fuzzy",
        )

    if reminder_hits:
        return IntentResult(
            "set_reminder",
            min(0.96, 0.8 + 0.05 * len(reminder_hits)),
            matched=reminder_hits,
            method="keyword",
        )

    if call_hits:
        return IntentResult(
            "call_family",
            min(0.98, 0.82 + 0.05 * len(call_hits)),
            matched=call_hits,
            contact=contact,
            subtype=contact_term,
            method="keyword",
        )

    if topic:
        return IntentResult(
            "repeated_question_answer",
            0.94,
            matched=[topic["question"]],
            topic=topic,
            method="topic",
        )

    if orientation_hits:
        return IntentResult(
            "orientation",
            min(0.95, 0.78 + 0.04 * len(orientation_hits)),
            matched=orientation_hits,
            subtype=orientation_subtype(cleaned),
            method="keyword",
        )

    if medical_concern:
        return IntentResult(
            "alert_caregiver", 0.86, matched=["medical-concern"], subtype="medical",
            contact=contact, method="safety",
        )

    smalltalk_hits = _hits(cleaned, SMALLTALK_TERMS, fuzzy=False)
    if smalltalk_hits:
        return IntentResult(
            "smalltalk_calm",
            0.85,
            matched=smalltalk_hits,
            method="keyword",
        )

    return IntentResult("unclear", 0.15, method="fallback")


def looks_low_quality_transcript(text: str) -> bool:
    """Repeated trailing words or an almost-empty result are low reliability."""
    cleaned = normalize_text(text)
    tokens = re.findall(r"[a-zA-Z\u0900-\u0CFF']+", cleaned)
    if not tokens:
        return True
    if len(tokens) < 2:
        return False
    if len(tokens) >= 4 and len(set(tokens[-3:])) == 1:
        return True
    for ngram_size in (1, 2, 3):
        grams = [tuple(tokens[i:i + ngram_size]) for i in range(len(tokens) - ngram_size + 1)]
        for gram in set(grams):
            if len(gram[0]) <= 2 and ngram_size == 1:
                continue
            if grams.count(gram) >= 3:
                return True
    return False


def parse_reminder_time(text: str) -> tuple[int, int, str] | None:
    """Return (hour, minute, spoken_label) for simple Indian-English time phrases."""
    cleaned = _clean(text)
    match = re.search(r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje|बजे|ಗಂಟೆ|gante|mani|மணி|o'?clock)?(?![a-zA-Z0-9_])", cleaned)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    marker = (match.group(3) or "").lower()
    if hour > 23 or minute > 59:
        return None
    if marker in {"pm", "baje", "बजे", "ಗಂಟೆ", "gante", "mani", "மணி", "o'clock", "oclock"}:
        if hour < 12:
            hour += 12
    elif marker == "am":
        if hour == 12:
            hour = 0
    # "8 baje" in Indian usage could mean 8am, but when no marker assume the
    # next occurrence in the day; the reply makes the interpretation explicit.
    label_hour = hour % 12 or 12
    suffix = "AM" if hour < 12 else "PM"
    return hour, minute, f"{label_hour}:{minute:02d} {suffix}"


def normalize_for_count(text: str) -> str:
    return re.sub(r"\W+", " ", unicodedata.normalize("NFKC", text or "").lower()).strip()

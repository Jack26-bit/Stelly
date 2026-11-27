"""Every patient-facing canned reply in English, Hindi, Kannada and Tamil.

Safety rules for this file:
* never give medical advice;
* never invent facts or argue with the patient;
* never say "you already asked";
* sensitive-topic answers are always caregiver-written database text.
"""
from __future__ import annotations

from .languages import localized_date, localized_time

SUPPORTED = ("en-IN", "hi-IN", "kn-IN", "ta-IN")
DEFAULT_LANG = "en-IN"

_STRINGS: dict[str, dict[str, str]] = {
    "en-IN": {
        "greeting": "Hello {name}. I am Stelly. Tap the big button and speak to me.",
        "timeout": "I am here, take your time.",
        "clarify": "I didn't hear that clearly. Could you say it once more for me?",
        "clarify_again": "I want to understand. Could you tell me that again, slowly?",
        "low_quality": "I didn't catch that clearly. Could you say it once more for me?",
        "cancelled": "That's all right. I won't do that. I'm here with you.",
        "yes": "Yes",
        "no": "No",
        "sos": "I am calling {name} now. Stay with me, help is coming.",
        "sos_fallback": "I am alerting your caregiver now. Stay with me, help is coming.",
        "call_made": "I am calling {name} now. Please stay with me.",
        "call_no_contact": "Who would you like me to call? You can say Ananya or Ravi.",
        "call_no_match": "I couldn't find that person in your family list. Ananya can help.",
        "blocked": "I am not allowed to do that right now. I can let {name} know if you like.",
        "reminder_set": "I will remind you at {time}. Ananya can see this too.",
        "reminder_soon": "I will remind you soon. Ananya can see this too.",
        "alert_caregiver": "I have let {name} know. You are safe, and I am here with you.",
        "medical_alert": "I won't give medical advice. I have let {name} know, and she will help you.",
        "orientation_date": "Today is {date}.",
        "orientation_time": "It is {time} now.",
        "orientation_where": "You are at home in {city}. You are safe.",
        "orientation_who": "That is {name}, your {relation}.",
        "orientation_generic": "Today is {date}. You are at home in {city}.",
        "medicine_taken": "Yes, {medicine} is marked as taken today.",
        "medicine_not_taken": "{medicine} is scheduled for {time}, and it is not marked as taken yet. {caregiver} can help you with it.",
        "medicine_next": "The next medicine is {medicine} at {time}.",
        "medicine_all_done": "All your medicines are marked as taken today. {caregiver} can see the schedule too.",
        "medicine_none": "There is no medicine in your schedule today.",
        "medicine_unknown": "I don't see {medicine} in your medicine list. {caregiver} can check that for you.",
        "medicine_no_advice": "I can't give medical advice. I have let {caregiver} know that you asked about your medicine.",
        "medicine_summary": "You have taken {taken} of {total} medicines today. {next_text}",
        "confirm_medicine": "Did you say you want to check your medicine?",
        "confirm_call": "Did you say you want to call {name}?",
        "confirm_reminder": "Would you like me to set a reminder?",
        "confirm_orientation": "Did you want to know the date and time?",
        "confirm_alert": "Should I let {caregiver} know?",
        "confirm_generic": "I want to make sure I heard you. Did you mean: \"{transcript}\"?",
        "confirm_voice_prefix": "Let me make sure it is you. ",
        "confirm_rule": "May I do that for you?",
        "confirmed": "Thank you. I have done that.",
        "no_answer": "I didn't catch a yes or no. Please tap Yes or No.",
        "unknown_voice_log": "Unknown voice ignored",
        "admin_medicine_marked": "I have marked {medicine} as taken today.",
        "admin_medicine_not_found": "I couldn't find that medicine in today's schedule.",
        "admin_only": "Only a caregiver voice can do that.",
        "call_logged": "I have noted the call to {name} in the care log.",
    },
    "hi-IN": {
        "greeting": "नमस्ते {name}. मैं स्टेली हूँ. बड़ा बटन दबाइए और मुझसे बात कीजिए.",
        "timeout": "मैं यहाँ हूँ, आराम से बोलिए.",
        "clarify": "मैं ठीक से सुन नहीं पाई. क्या आप एक बार फिर बोलेंगी?",
        "clarify_again": "मैं समझना चाहती हूँ. धीरे से एक बार फिर बताइए.",
        "low_quality": "आवाज़ ठीक से नहीं आई. क्या आप एक बार फिर बोलेंगी?",
        "cancelled": "कोई बात नहीं. मैं यह नहीं करूँगी. मैं आपके साथ हूँ.",
        "yes": "हाँ",
        "no": "नहीं",
        "sos": "मैं अभी {name} को फ़ोन कर रही हूँ. मेरे साथ रहिए, मदद आ रही है.",
        "sos_fallback": "मैं अभी आपके देखभालकर्ता को सूचित कर रही हूँ. मेरे साथ रहिए, मदद आ रही है.",
        "call_made": "मैं अभी {name} को फ़ोन कर रही हूँ. मेरे साथ रहिए.",
        "call_no_contact": "आप किसे फ़ोन करना चाहती हैं? आप अनन्या या रवि कह सकती हैं.",
        "call_no_match": "यह नाम आपकी परिवार सूची में नहीं मिला. अनन्या मदद कर सकती है.",
        "blocked": "मैं अभी यह नहीं कर सकती. अगर आप चाहें तो मैं {name} को बता दूँ.",
        "reminder_set": "मैं आपको {time} पर याद दिलाऊँगी. अनन्या भी यह देख सकती है.",
        "reminder_soon": "मैं आपको जल्द याद दिलाऊँगी. अनन्या भी यह देख सकती है.",
        "alert_caregiver": "मैंने {name} को बता दिया है. आप सुरक्षित हैं, और मैं आपके साथ हूँ.",
        "medical_alert": "मैं डॉक्टरी सलाह नहीं दे सकती. मैंने {name} को बता दिया है, वह आपकी मदद करेंगी.",
        "orientation_date": "आज {date} है.",
        "orientation_time": "अभी {time} है.",
        "orientation_where": "आप {city} में घर पर हैं. आप सुरक्षित हैं.",
        "orientation_who": "वे {name} हैं, आपकी {relation}.",
        "orientation_generic": "आज {date} है. आप {city} में घर पर हैं.",
        "medicine_taken": "हाँ, {medicine} आज ली हुई दर्ज है.",
        "medicine_not_taken": "{medicine} {time} के लिए है, और अभी ली हुई दर्ज नहीं है. {caregiver} आपकी मदद कर सकती है.",
        "medicine_next": "अगली दवा {medicine} है, {time} पर.",
        "medicine_all_done": "आज की सभी दवाइयाँ ली हुई दर्ज हैं. {caregiver} भी समय-सारणी देख सकती हैं.",
        "medicine_none": "आज आपकी दवा की कोई समय-सारणी नहीं है.",
        "medicine_unknown": "आपकी दवा सूची में {medicine} नहीं दिख रही. {caregiver} जाँच कर सकती है.",
        "medicine_no_advice": "मैं डॉक्टरी सलाह नहीं दे सकती. मैंने {caregiver} को बता दिया है कि आपने दवा के बारे में पूछा.",
        "medicine_summary": "आज आपने {total} में से {taken} दवाइयाँ ली हैं. {next_text}",
        "confirm_medicine": "क्या आपने दवा के बारे में पूछा?",
        "confirm_call": "क्या आप {name} को फ़ोन करना चाहती हैं?",
        "confirm_reminder": "क्या आप चाहती हैं कि मैं याद दिलाऊँ?",
        "confirm_orientation": "क्या आप तारीख और समय जानना चाहती हैं?",
        "confirm_alert": "क्या मैं {caregiver} को बता दूँ?",
        "confirm_generic": "मैं पुष्टि करना चाहती हूँ. क्या आपने कहा: \"{transcript}\"?",
        "confirm_voice_prefix": "पहले पुष्टि कर लूँ कि यह आप हैं. ",
        "confirm_rule": "क्या मैं यह कर दूँ?",
        "confirmed": "धन्यवाद. मैंने यह कर दिया.",
        "no_answer": "हाँ या नहीं सुनाई नहीं दिया. कृपया हाँ या नहीं दबाइए.",
        "unknown_voice_log": "अनजानी आवाज़ नज़रअंदाज़ की गई",
        "admin_medicine_marked": "मैंने {medicine} को आज लिया हुआ दर्ज कर दिया है.",
        "admin_medicine_not_found": "आज की दवा सूची में वह दवा नहीं मिली.",
        "admin_only": "यह केवल देखभालकर्ता की आवाज़ से हो सकता है.",
        "call_logged": "मैंने {name} को किए गए कॉल को देखभाल लॉग में दर्ज कर दिया है.",
    },
    "kn-IN": {
        "greeting": "ನಮಸ್ಕಾರ {name}. ನಾನು ಸ್ಟೆಲ್ಲಿ. ದೊಡ್ಡ ಬಟನ್ ಒತ್ತಿ ನನ್ನೊಂದಿಗೆ ಮಾತನಾಡಿ.",
        "timeout": "ನಾನು ಇಲ್ಲಿದ್ದೇನೆ, ನಿಧಾನವಾಗಿ ಹೇಳಿ.",
        "clarify": "ನನಗೆ ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ಇನ್ನೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ?",
        "clarify_again": "ನಾನು ಅರ್ಥಮಾಡಿಕೊಳ್ಳಬೇಕು. ನಿಧಾನವಾಗಿ ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ.",
        "low_quality": "ಧ್ವನಿ ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ಇನ್ನೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ?",
        "cancelled": "ಪರವಾಗಿಲ್ಲ. ನಾನು ಅದನ್ನು ಮಾಡುವುದಿಲ್ಲ. ನಾನು ನಿಮ್ಮ ಜೊತೆ ಇದ್ದೇನೆ.",
        "yes": "ಹೌದು",
        "no": "ಇಲ್ಲ",
        "sos": "ನಾನು ಈಗ {name} ಅವರಿಗೆ ಕರೆ ಮಾಡುತ್ತೇನೆ. ನನ್ನೊಂದಿಗೆ ಇರಿ, ಸಹಾಯ ಬರುತ್ತಿದೆ.",
        "sos_fallback": "ನಾನು ಈಗ ನಿಮ್ಮ ಆರೈಕೆದಾರರಿಗೆ ತಿಳಿಸುತ್ತೇನೆ. ನನ್ನೊಂದಿಗೆ ಇರಿ, ಸಹಾಯ ಬರುತ್ತಿದೆ.",
        "call_made": "ನಾನು ಈಗ {name} ಅವರಿಗೆ ಕರೆ ಮಾಡುತ್ತೇನೆ. ನನ್ನೊಂದಿಗೆ ಇರಿ.",
        "call_no_contact": "ಯಾರಿಗೆ ಕರೆ ಮಾಡಬೇಕು? ಅನನ್ಯ ಅಥವಾ ರವಿ ಎಂದು ಹೇಳಬಹುದು.",
        "call_no_match": "ಆ ಹೆಸರು ಕುಟುಂಬ ಪಟ್ಟಿಯಲ್ಲಿ ಕಂಡುಬಂದಿಲ್ಲ. ಅನನ್ಯ ಸಹಾಯ ಮಾಡಬಹುದು.",
        "blocked": "ಈಗ ನಾನು ಅದನ್ನು ಮಾಡಲು ಅನುಮತಿ ಇಲ್ಲ. ಬೇಕಾದರೆ {name} ಅವರಿಗೆ ತಿಳಿಸುತ್ತೇನೆ.",
        "reminder_set": "ನಾನು {time} ಗೆ ನೆನಪಿಸುತ್ತೇನೆ. ಅನನ್ಯ ಕೂಡ ಇದನ್ನು ನೋಡಬಹುದು.",
        "reminder_soon": "ನಾನು ಶೀಘ್ರದಲ್ಲೇ ನೆನಪಿಸುತ್ತೇನೆ. ಅನನ್ಯ ಕೂಡ ಇದನ್ನು ನೋಡಬಹುದು.",
        "alert_caregiver": "ನಾನು {name} ಅವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ. ನೀವು ಸುರಕ್ಷಿತರಾಗಿದ್ದೀರಿ, ನಾನು ನಿಮ್ಮ ಜೊತೆ ಇದ್ದೇನೆ.",
        "medical_alert": "ನಾನು ವೈದ್ಯಕೀಯ ಸಲಹೆ ನೀಡಲಾರೆ. ನಾನು {name} ಅವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ, ಅವರು ಸಹಾಯ ಮಾಡುತ್ತಾರೆ.",
        "orientation_date": "ಇಂದು {date}.",
        "orientation_time": "ಈಗ {time} ಆಗಿದೆ.",
        "orientation_where": "ನೀವು {city} ನಲ್ಲಿ ಮನೆಯಲ್ಲಿದ್ದೀರಿ. ನೀವು ಸುರಕ್ಷಿತರಾಗಿದ್ದೀರಿ.",
        "orientation_who": "ಅವರು {name}, ನಿಮ್ಮ {relation}.",
        "orientation_generic": "ಇಂದು {date}. ನೀವು {city} ನಲ್ಲಿ ಮನೆಯಲ್ಲಿದ್ದೀರಿ.",
        "medicine_taken": "ಹೌದು, {medicine} ಇಂದು ತೆಗೆದುಕೊಂಡಿದ್ದೀರಿ ಎಂದು ದಾಖಲಾಗಿದೆ.",
        "medicine_not_taken": "{medicine} {time} ಗೆ ನಿಗದಿಯಾಗಿದೆ, ಇನ್ನೂ ತೆಗೆದುಕೊಂಡಿದ್ದೀರಿ ಎಂದು ದಾಖಲಾಗಿಲ್ಲ. {caregiver} ಸಹಾಯ ಮಾಡಬಹುದು.",
        "medicine_next": "ಮುಂದಿನ ಔಷಧ {medicine}, {time} ಗೆ.",
        "medicine_all_done": "ಇಂದಿನ ಎಲ್ಲಾ ಔಷಧಗಳನ್ನು ತೆಗೆದುಕೊಂಡಿದ್ದೀರಿ ಎಂದು ದಾಖಲಾಗಿದೆ. {caregiver} ಕೂಡ ನೋಡಬಹುದು.",
        "medicine_none": "ಇಂದು ಯಾವುದೇ ಔಷಧದ ವೇಳಾಪಟ್ಟಿ ಇಲ್ಲ.",
        "medicine_unknown": "ನಿಮ್ಮ ಔಷಧ ಪಟ್ಟಿಯಲ್ಲಿ {medicine} ಕಾಣುತ್ತಿಲ್ಲ. {caregiver} ಪರಿಶೀಲಿಸಬಹುದು.",
        "medicine_no_advice": "ನಾನು ವೈದ್ಯಕೀಯ ಸಲಹೆ ನೀಡಲಾರೆ. ನೀವು ಔಷಧದ ಬಗ್ಗೆ ಕೇಳಿದ್ದನ್ನು {caregiver} ಅವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ.",
        "medicine_summary": "ಇಂದು {total} ರಲ್ಲಿ {taken} ಔಷಧಗಳನ್ನು ತೆಗೆದುಕೊಂಡಿದ್ದೀರಿ. {next_text}",
        "confirm_medicine": "ನೀವು ಔಷಧದ ಬಗ್ಗೆ ಕೇಳಿದಿರಾ?",
        "confirm_call": "ನೀವು {name} ಅವರಿಗೆ ಕರೆ ಮಾಡಬೇಕೆಂದಿರುವಿರಾ?",
        "confirm_reminder": "ನಾನು ನೆನಪಿಸಬೇಕೆ?",
        "confirm_orientation": "ನೀವು ದಿನಾಂಕ ಮತ್ತು ಸಮಯ ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
        "confirm_alert": "ನಾನು {caregiver} ಅವರಿಗೆ ತಿಳಿಸಬೇಕೆ?",
        "confirm_generic": "ನಾನು ಖಚಿತಪಡಿಸಿಕೊಳ್ಳುತ್ತೇನೆ. ನೀವು ಹೇಳಿದ್ದು: \"{transcript}\"?",
        "confirm_voice_prefix": "ಮೊದಲು ನೀವೇ ಎಂದು ಖಚಿತಪಡಿಸಿಕೊಳ್ಳುತ್ತೇನೆ. ",
        "confirm_rule": "ನಾನು ಅದನ್ನು ಮಾಡಬಹುದೇ?",
        "confirmed": "ಧನ್ಯವಾದ. ನಾನು ಅದನ್ನು ಮಾಡಿದ್ದೇನೆ.",
        "no_answer": "ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಒತ್ತಿ.",
        "unknown_voice_log": "ಗುರುತಿಸದ ಧ್ವನಿಯನ್ನು ನಿರ್ಲಕ್ಷಿಸಲಾಗಿದೆ",
        "admin_medicine_marked": "ನಾನು {medicine} ಅನ್ನು ಇಂದು ತೆಗೆದುಕೊಂಡಿದ್ದೀರಿ ಎಂದು ದಾಖಲಿಸಿದ್ದೇನೆ.",
        "admin_medicine_not_found": "ಇಂದಿನ ಔಷಧ ಪಟ್ಟಿಯಲ್ಲಿ ಆ ಔಷಧ ಕಂಡುಬಂದಿಲ್ಲ.",
        "admin_only": "ಇದನ್ನು ಆರೈಕೆದಾರರ ಧ್ವನಿಯಿಂದ ಮಾತ್ರ ಮಾಡಬಹುದು.",
        "call_logged": "{name} ಅವರಿಗೆ ಕರೆಯನ್ನು ಆರೈಕೆ ದಾಖಲೆಯಲ್ಲಿ ಬರೆದಿದ್ದೇನೆ.",
    },
    "ta-IN": {
        "greeting": "வணக்கம் {name}. நான் ஸ்டெல்லி. பெரிய பொத்தானை அழுத்தி என்னிடம் பேசுங்கள்.",
        "timeout": "நான் இங்கே இருக்கிறேன், நிதானமாகச் சொல்லுங்கள்.",
        "clarify": "எனக்கு சரியாகக் கேட்கவில்லை. மீண்டும் ஒருமுறை சொல்வீர்களா?",
        "clarify_again": "நான் புரிந்துகொள்ள விரும்புகிறேன். மெதுவாக மீண்டும் சொல்லுங்கள்.",
        "low_quality": "குரல் சரியாகக் கேட்கவில்லை. மீண்டும் ஒருமுறை சொல்வீர்களா?",
        "cancelled": "பரவாயில்லை. நான் அதைச் செய்ய மாட்டேன். நான் உங்களுடன் இருக்கிறேன்.",
        "yes": "ஆம்",
        "no": "இல்லை",
        "sos": "நான் இப்போது {name}க்கு அழைக்கிறேன். என்னுடன் இருங்கள், உதவி வருகிறது.",
        "sos_fallback": "நான் இப்போது உங்கள் பராமரிப்பாளருக்குத் தெரிவிக்கிறேன். என்னுடன் இருங்கள், உதவி வருகிறது.",
        "call_made": "நான் இப்போது {name}க்கு அழைக்கிறேன். என்னுடன் இருங்கள்.",
        "call_no_contact": "யாருக்கு அழைக்க வேண்டும்? அனன்யா அல்லது ரவி என்று சொல்லலாம்.",
        "call_no_match": "அந்தப் பெயர் குடும்பப் பட்டியலில் இல்லை. அனன்யா உதவ முடியும்.",
        "blocked": "இப்போது அதற்கு எனக்கு அனுமதி இல்லை. வேண்டுமானால் {name}க்குத் தெரிவிக்கிறேன்.",
        "reminder_set": "நான் {time}க்கு நினைவூட்டுகிறேன். அனன்யாவும் இதைப் பார்க்கலாம்.",
        "reminder_soon": "நான் விரைவில் நினைவூட்டுகிறேன். அனன்யாவும் இதைப் பார்க்கலாம்.",
        "alert_caregiver": "நான் {name}க்குத் தெரிவித்துவிட்டேன். நீங்கள் பாதுகாப்பாக இருக்கிறீர்கள், நான் உங்களுடன் இருக்கிறேன்.",
        "medical_alert": "நான் மருத்துவ ஆலோசனை வழங்க முடியாது. {name}க்குத் தெரிவித்துவிட்டேன், அவர் உதவுவார்.",
        "orientation_date": "இன்று {date}.",
        "orientation_time": "இப்போது {time} ஆகிறது.",
        "orientation_where": "நீங்கள் {city}ல் வீட்டில் இருக்கிறீர்கள். நீங்கள் பாதுகாப்பாக இருக்கிறீர்கள்.",
        "orientation_who": "அவர்கள் {name}, உங்கள் {relation}.",
        "orientation_generic": "இன்று {date}. நீங்கள் {city}ல் வீட்டில் இருக்கிறீர்கள்.",
        "medicine_taken": "ஆம், {medicine} இன்று எடுத்ததாகப் பதிவாகியுள்ளது.",
        "medicine_not_taken": "{medicine} {time}க்கு திட்டமிடப்பட்டுள்ளது, இன்னும் எடுத்ததாகப் பதிவாகவில்லை. {caregiver} உதவலாம்.",
        "medicine_next": "அடுத்த மருந்து {medicine}, {time}க்கு.",
        "medicine_all_done": "இன்றைய எல்லா மருந்துகளும் எடுத்ததாகப் பதிவாகியுள்ளன. {caregiver} பார்க்கலாம்.",
        "medicine_none": "இன்று மருந்து அட்டவணை எதுவும் இல்லை.",
        "medicine_unknown": "உங்கள் மருந்து பட்டியலில் {medicine} தெரியவில்லை. {caregiver} சரிபார்க்கலாம்.",
        "medicine_no_advice": "நான் மருத்துவ ஆலோசனை வழங்க முடியாது. மருந்து பற்றி நீங்கள் கேட்டதை {caregiver}க்குத் தெரிவித்துவிட்டேன்.",
        "medicine_summary": "இன்று {total}ல் {taken} மருந்துகளை எடுத்துள்ளீர்கள். {next_text}",
        "confirm_medicine": "உங்கள் மருந்தைப் பற்றிக் கேட்டீர்களா?",
        "confirm_call": "நீங்கள் {name}க்கு அழைக்க விரும்புகிறீர்களா?",
        "confirm_reminder": "நான் நினைவூட்ட வேண்டுமா?",
        "confirm_orientation": "தேதி மற்றும் நேரத்தை அறிய விரும்புகிறீர்களா?",
        "confirm_alert": "நான் {caregiver}க்குத் தெரிவிக்கலாமா?",
        "confirm_generic": "உறுதிப்படுத்துகிறேன். நீங்கள் சொன்னது: \"{transcript}\"?",
        "confirm_voice_prefix": "முதலில் நீங்கள்தான் என்று உறுதிப்படுத்துகிறேன். ",
        "confirm_rule": "நான் அதைச் செய்யலாமா?",
        "confirmed": "நன்றி. நான் அதைச் செய்துவிட்டேன்.",
        "no_answer": "ஆம் அல்லது இல்லை என்று கேட்கவில்லை. ஆம் அல்லது இல்லை அழுத்துங்கள்.",
        "unknown_voice_log": "தெரியாத குரல் புறக்கணிக்கப்பட்டது",
        "admin_medicine_marked": "{medicine} இன்று எடுத்ததாகப் பதிவு செய்துவிட்டேன்.",
        "admin_medicine_not_found": "இன்றைய மருந்து அட்டவணையில் அந்த மருந்து இல்லை.",
        "admin_only": "இதைப் பராமரிப்பாளர் குரலால் மட்டுமே செய்ய முடியும்.",
        "call_logged": "{name}க்கான அழைப்பைப் பராமரிப்புப் பதிவில் குறித்துவிட்டேன்.",
    },
}

SMALLTALK = {
    "en-IN": [
        "I am right here with you. You are doing well.",
        "It is good to hear your voice. You are not alone.",
        "Thank you for telling me. I am here, and Ananya is close by.",
        "You are safe at home. Take a slow breath with me.",
    ],
    "hi-IN": [
        "मैं आपके साथ हूँ. आप ठीक हैं.",
        "आपकी आवाज़ सुनकर अच्छा लगा. आप अकेली नहीं हैं.",
        "मुझे बताने के लिए धन्यवाद. मैं यहाँ हूँ, और अनन्या पास है.",
        "आप घर पर सुरक्षित हैं. मेरे साथ धीरे से साँस लीजिए.",
    ],
    "kn-IN": [
        "ನಾನು ನಿಮ್ಮ ಜೊತೆ ಇದ್ದೇನೆ. ನೀವು ಚೆನ್ನಾಗಿದ್ದೀರಿ.",
        "ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಿ ಸಂತೋಷವಾಯಿತು. ನೀವು ಒಂಟಿಯಲ್ಲ.",
        "ಹೇಳಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದ. ನಾನು ಇಲ್ಲಿದ್ದೇನೆ, ಅನನ್ಯ ಹತ್ತಿರ ಇದ್ದಾಳೆ.",
        "ನೀವು ಮನೆಯಲ್ಲಿ ಸುರಕ್ಷಿತರಾಗಿದ್ದೀರಿ. ನನ್ನೊಂದಿಗೆ ನಿಧಾನವಾಗಿ ಉಸಿರೆಳೆಯಿರಿ.",
    ],
    "ta-IN": [
        "நான் உங்களுடன் இருக்கிறேன். நீங்கள் நன்றாக இருக்கிறீர்கள்.",
        "உங்கள் குரலைக் கேட்டது மகிழ்ச்சி. நீங்கள் தனியாக இல்லை.",
        "சொன்னதற்கு நன்றி. நான் இங்கே இருக்கிறேன், அனன்யா அருகில் இருக்கிறாள்.",
        "நீங்கள் வீட்டில் பாதுகாப்பாக இருக்கிறீர்கள். என்னுடன் மெதுவாக மூச்சு விடுங்கள்.",
    ],
}

_RELATIONS = {
    "daughter": {"hi-IN": "बेटी", "kn-IN": "ಮಗಳು", "ta-IN": "மகள்", "en-IN": "daughter"},
    "son": {"hi-IN": "बेटा", "kn-IN": "ಮಗ", "ta-IN": "மகன்", "en-IN": "son"},
    "wife": {"hi-IN": "पत्नी", "kn-IN": "ಹೆಂಡತಿ", "ta-IN": "மனைவி", "en-IN": "wife"},
    "husband": {"hi-IN": "पति", "kn-IN": "ಗಂಡ", "ta-IN": "கணவர்", "en-IN": "husband"},
    "sister": {"hi-IN": "बहन", "kn-IN": "ಸಹೋದರಿ", "ta-IN": "சகோதரி", "en-IN": "sister"},
    "brother": {"hi-IN": "भाई", "kn-IN": "ಸಹೋದರ", "ta-IN": "சகோதரர்", "en-IN": "brother"},
    "sister-in-law": {"hi-IN": "ननद", "kn-IN": "ನಾದಿನಿ", "ta-IN": "நாத்தனார்", "en-IN": "sister-in-law"},
    "neighbour": {"hi-IN": "पड़ोसी", "kn-IN": "ನೆರೆಯವರು", "ta-IN": "அண்டை வீட்டார்", "en-IN": "neighbour"},
    "neighbor": {"hi-IN": "पड़ोसी", "kn-IN": "ನೆರೆಯವರು", "ta-IN": "அண்டை வீட்டார்", "en-IN": "neighbor"},
    "doctor": {"hi-IN": "डॉक्टर", "kn-IN": "ವೈದ್ಯರು", "ta-IN": "மருத்துவர்", "en-IN": "doctor"},
}


def lang_or_default(lang: str | None) -> str:
    return lang if lang in SUPPORTED else DEFAULT_LANG


def t(lang: str, key: str, **kwargs) -> str:
    lang = lang_or_default(lang)
    template = _STRINGS[lang].get(key) or _STRINGS[DEFAULT_LANG].get(key, key)
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError):
        return template


def yes_no(lang: str) -> tuple[str, str]:
    return t(lang, "yes"), t(lang, "no")


def smalltalk(lang: str, seed: str = "") -> str:
    lines = SMALLTALK[lang_or_default(lang)]
    return lines[sum(ord(ch) for ch in seed) % len(lines)]


def localize_relation(relation: str, lang: str) -> str:
    key = (relation or "").strip().lower()
    return _RELATIONS.get(key, {}).get(lang_or_default(lang), relation or "family")


def greeting(patient_name: str, lang: str) -> str:
    return t(lang, "greeting", name=patient_name or "friend")


def date_reply(lang: str, dt) -> str:
    return t(lang, "orientation_date", date=localized_date(dt, lang))


def time_reply(lang: str, dt) -> str:
    return t(lang, "orientation_time", time=localized_time(dt, lang))

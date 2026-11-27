import { SPEECH_CODES } from "./i18n";

function pickVoice(synth, lang) {
  const voices = synth.getVoices ? synth.getVoices() : [];
  if (!voices.length) return null;
  const exact = voices.find((voice) => voice.lang?.toLowerCase() === lang.toLowerCase());
  if (exact) return exact;
  const prefix = lang.slice(0, 2).toLowerCase();
  return voices.find((voice) => voice.lang?.toLowerCase().startsWith(prefix)) || null;
}

export function speak(text, language, options = {}) {
  if (!text || typeof window === "undefined" || !window.speechSynthesis) {
    options.onEnd?.();
    return;
  }
  const synth = window.speechSynthesis;
  try {
    synth.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = SPEECH_CODES[language] || "en-IN";
    utterance.rate = options.rate || 0.86;
    utterance.pitch = 1;
    const voice = pickVoice(synth, utterance.lang);
    if (voice) utterance.voice = voice;
    utterance.onstart = () => options.onStart?.();
    utterance.onend = () => options.onEnd?.();
    utterance.onerror = () => options.onEnd?.();
    synth.speak(utterance);
  } catch {
    // Speech is an enhancement; the on-screen text is the source of truth.
    options.onEnd?.();
  }
}

export function stopSpeaking() {
  if (typeof window !== "undefined" && window.speechSynthesis) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // ignore
    }
  }
}

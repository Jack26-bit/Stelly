import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Check, Globe, Keyboard, Loader2, Mic, Send, Square, Volume2, X } from "lucide-react";
import { api, confirmAction, interact } from "../api";
import Brand from "../components/Brand";
import ErrorBanner from "../components/ErrorBanner";
import LanguagePicker from "../components/LanguagePicker";
import { LlmBadge, VoiceBadge } from "../components/StatusBadges";
import { LANGUAGE_OPTIONS } from "../i18n";
import { useLanguage } from "../LanguageContext";
import { speak, stopSpeaking } from "../speech";
import { usePatientRecorder } from "../usePatientRecorder";

const SOS_HOLD_MS = 1000;
const SOS_CLIENT_TERMS = [
  "sos", "help", "help me", "emergency", "bachao", "madad",
  "बचाओ", "मदद", "ಸಹಾಯ", "ಕಾಪಾಡಿ", "உதவி", "காப்பாற்று",
];

function looksLikeSos(text) {
  const lower = (text || "").trim().toLowerCase();
  return SOS_CLIENT_TERMS.some((term) => lower.includes(term));
}

function SosHoldButton({ onTrigger, disabled, label, hint, holdHint }) {
  const [holding, setHolding] = useState(false);
  const [progress, setProgress] = useState(0);
  const rafRef = useRef(null);
  const startRef = useRef(0);
  const firedRef = useRef(false);

  const cancelHold = useCallback(() => {
    setHolding(false);
    setProgress(0);
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
  }, []);

  useEffect(() => cancelHold, [cancelHold]);

  const startHold = useCallback(() => {
    if (disabled || holding) return;
    firedRef.current = false;
    setHolding(true);
    startRef.current = performance.now();
    const tick = (now) => {
      const pct = Math.min(1, (now - startRef.current) / SOS_HOLD_MS);
      setProgress(pct);
      if (pct >= 1) {
        firedRef.current = true;
        cancelHold();
        onTrigger();
        return;
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }, [cancelHold, disabled, holding, onTrigger]);

  const circumference = 2 * Math.PI * 16;
  const dashOffset = circumference * (1 - progress);

  return (
    <div className="sos-hold-wrap">
      <button
        type="button"
        className={`sos-button ${holding ? "holding" : ""}`}
        disabled={disabled}
        aria-label={`${label} — ${holdHint}`}
        onPointerDown={startHold}
        onPointerUp={cancelHold}
        onPointerLeave={cancelHold}
        onPointerCancel={cancelHold}
        onKeyDown={(e) => {
          if ((e.key === " " || e.key === "Enter") && !e.repeat) {
            e.preventDefault();
            startHold();
          }
        }}
        onKeyUp={(e) => {
          if (e.key === " " || e.key === "Enter") {
            e.preventDefault();
            if (!firedRef.current) cancelHold();
          }
        }}
      >
        <svg className="sos-ring" width="40" height="40" viewBox="0 0 40 40" aria-hidden="true">
          <circle cx="20" cy="20" r="16" fill="none" stroke="rgba(255,255,255,0.28)" strokeWidth="4" />
          <circle
            cx="20"
            cy="20"
            r="16"
            fill="none"
            stroke="#ffffff"
            strokeWidth="4"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
        </svg>
        <AlertTriangle size={24} aria-hidden="true" />
        <span className="sos-button-text">
          <strong>{label}</strong>
          <span>{holding ? holdHint : hint}</span>
        </span>
      </button>
    </div>
  );
}

export default function Patient() {
  const { language, t } = useLanguage();
  const [greeting, setGreeting] = useState("");
  const [greetingLoading, setGreetingLoading] = useState(true);
  const [reply, setReply] = useState(null);
  const [pending, setPending] = useState(null);
  const [transient, setTransient] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const [status, setStatus] = useState("idle"); // idle | listening | thinking | speaking | confirm
  const [typedOpen, setTypedOpen] = useState(false);
  const [typedText, setTypedText] = useState("");
  const [heard, setHeard] = useState("");
  const [config, setConfig] = useState(null);
  const [sosBusy, setSosBusy] = useState(false);
  const [sosFlash, setSosFlash] = useState(false);
  const [greetingNonce, setGreetingNonce] = useState(0);
  const hashRef = useRef(null);
  const noticeTimer = useRef(null);

  const showNotice = useCallback((message) => {
    setNotice(message);
    if (noticeTimer.current) clearTimeout(noticeTimer.current);
    noticeTimer.current = setTimeout(() => setNotice(""), 6000);
  }, []);

  useEffect(() => () => {
    stopSpeaking();
    if (noticeTimer.current) clearTimeout(noticeTimer.current);
  }, []);

  useEffect(() => {
    let alive = true;
    setGreetingLoading(true);
    const query = language === "auto" ? "" : `?language=${encodeURIComponent(language)}`;
    api
      .get(`/api/greeting${query}`)
      .then((data) => {
        if (alive) setGreeting(data.reply_text || "");
      })
      .catch(() => {
        if (alive) setOffline(true);
      })
      .finally(() => {
        if (alive) setGreetingLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [language, greetingNonce]);

  const loadConfig = useCallback(async () => {
    try {
      const data = await api.get("/api/config");
      setConfig(data);
      hashRef.current = data.config_hash;
      setOffline(false);
    } catch {
      setOffline(true);
    }
  }, []);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  useEffect(() => {
    const timer = setInterval(async () => {
      try {
        const version = await api.get("/api/version");
        if (hashRef.current && version.config_hash !== hashRef.current) {
          await loadConfig();
          setGreetingNonce((value) => value + 1);
          showNotice(t("updateApplied"));
        }
      } catch {
        setOffline(true);
      }
    }, 10 * 60 * 1000);
    return () => clearInterval(timer);
  }, [loadConfig, showNotice, t]);

  const speakReply = useCallback((text, lang, nextPending) => {
    if (!text) {
      setStatus(nextPending ? "confirm" : "idle");
      return;
    }
    speak(text, lang, {
      onStart: () => setStatus("speaking"),
      onEnd: () => setStatus(nextPending ? "confirm" : "idle"),
    });
  }, []);

  const handleResponse = useCallback(
    (data) => {
      setError("");
      setHeard("");
      if (!data || data.action === "ignored_unknown_voice") {
        setReply(null);
        setPending(null);
        setStatus("idle");
        showNotice(t("voiceNotRecognised"));
        return;
      }
      setReply(data);
      setTransient("");
      const nextPending = data.pending_confirmation || null;
      setPending(nextPending);
      if (data.action === "sos") {
        setSosFlash(true);
        showNotice(t("sosSent"));
      }
      if (data.reply_text) {
        speakReply(data.reply_text, data.reply_language || language, nextPending);
      } else {
        setStatus(nextPending ? "confirm" : "idle");
      }
    },
    [language, showNotice, speakReply, t],
  );

  const submitUtterance = useCallback(
    async ({ transcript, confidence, audio, inputMode }) => {
      stopSpeaking();
      setStatus("thinking");
      setError("");
      setTransient("");
      setHeard(transcript);
      try {
        let data;
        if (pending && !looksLikeSos(transcript)) {
          data = await confirmAction(pending.id, transcript, language);
        } else {
          data = await interact({
            transcript,
            confidence,
            language,
            audio,
            input_mode: inputMode,
            source: "patient",
          });
        }
        handleResponse(data);
      } catch {
        setStatus(pending ? "confirm" : "idle");
        setError(t("noServer"));
        setOffline(true);
      }
    },
    [handleResponse, language, pending, t],
  );

  const onUtterance = useCallback(
    ({ transcript, confidence, audio }) =>
      submitUtterance({ transcript, confidence, audio, inputMode: "voice" }),
    [submitUtterance],
  );

  const onTimeout = useCallback(() => {
    const message = t("timeoutMessage");
    setTransient(message);
    setReply(null);
    setPending(null);
    speakReply(message, language === "auto" ? "en-IN" : language, null);
  }, [language, speakReply, t]);

  const onError = useCallback(
    (code) => {
      setStatus(pending ? "confirm" : "idle");
      setTypedOpen(true);
      setError(
        code === "mic_denied"
          ? t("micDenied")
          : code === "mic_unsupported"
            ? t("micUnsupported")
            : t("micError"),
      );
    },
    [pending, t],
  );

  const onUnsupported = useCallback(() => {
    setStatus(pending ? "confirm" : "idle");
    setTypedOpen(true);
    setError(t("micUnsupported"));
  }, [pending, t]);

  const recorder = usePatientRecorder({
    language,
    onUtterance,
    onTimeout,
    onError,
    onUnsupported,
  });

  const startTalking = async () => {
    if (status === "thinking") return;
    stopSpeaking();
    setError("");
    setTransient("");
    setNotice("");
    const started = await recorder.start();
    if (started) setStatus("listening");
  };

  const toggleTalk = async () => {
    if (recorder.recording) {
      recorder.stop();
      return;
    }
    await startTalking();
  };

  const sendTyped = async (event) => {
    event.preventDefault();
    const text = typedText.trim();
    if (!text || status === "thinking") return;
    setTypedText("");
    await submitUtterance({ transcript: text, confidence: null, audio: null, inputMode: "typed" });
  };

  const answer = async (value) => {
    if (!pending || status === "thinking") return;
    stopSpeaking();
    setStatus("thinking");
    setError("");
    try {
      const data = await confirmAction(pending.id, value, language);
      handleResponse(data);
    } catch {
      setStatus("confirm");
      setError(t("noServer"));
    }
  };

  const triggerSos = useCallback(async () => {
    if (sosBusy) return;
    setSosBusy(true);
    setError("");
    stopSpeaking();
    try {
      const data = await interact({
        transcript: "",
        confidence: null,
        language,
        sos: true,
        input_mode: "sos",
        source: "patient",
      });
      handleResponse(data);
    } catch {
      setError(t("noServer"));
      setOffline(true);
    } finally {
      setSosBusy(false);
    }
  }, [handleResponse, language, sosBusy, t]);

  const primary =
    config?.contacts?.find((contact) => contact.is_primary) || config?.contacts?.[0] || null;

  const displayText =
    transient ||
    reply?.reply_text ||
    greeting ||
    (status === "listening" ? t("listening") : t("tapToTalk"));

  const talkState = recorder.recording
    ? "listening"
    : status === "thinking"
      ? "thinking"
      : status === "speaking"
        ? "speaking"
        : "idle";

  const statusText =
    talkState === "listening"
      ? `${t("listening")} ${recorder.elapsed || 0}s`
      : talkState === "thinking"
        ? t("processing")
        : talkState === "speaking"
          ? t("replyLabel")
          : pending
            ? t("askYesNo")
            : t("tapToTalk");

  const voiceScore = reply?.voice_guard?.score;
  const confScore = reply?.pipeline?.recognition_confidence;
  const shownPct =
    typeof voiceScore === "number"
      ? Math.round(voiceScore * 100)
      : typeof confScore === "number"
        ? Math.round(confScore * 100)
        : null;

  return (
    <div className={`patient-page ${sosFlash ? "sos-flash" : ""}`}>
      <header className="patient-header">
        <Brand />
        <div className="patient-header-actions">
          <LanguagePicker compact />
          <Link className="subtle-link" to="/caregiver">
            {t("caregiverLink")}
          </Link>
        </div>
      </header>

      <div className="patient-status-row" aria-label="Status">
        <span className="badge">
          <Globe size={14} aria-hidden="true" />
          {t((LANGUAGE_OPTIONS.find((opt) => opt.code === language) || LANGUAGE_OPTIONS[0]).labelKey)}
        </span>
        {recorder.recording && (
          <span className="badge badge-good">
            <Mic size={14} aria-hidden="true" />
            {t("listening")}
          </span>
        )}
        <VoiceBadge health={config?.voice_guard} />
        <LlmBadge llm={config?.llm} />
      </div>

      {offline && (
        <div style={{ maxWidth: 720, width: "100%", margin: "0.75rem auto 0" }}>
          <ErrorBanner message={t("offlineBanner")} onRetry={loadConfig} />
        </div>
      )}

      <main className="patient-main">
        <section className={`reply-card ${reply?.action === "sos" ? "sos-reply" : ""}`}>
          <p className="eyebrow">{t("replyLabel")}</p>
          {greetingLoading && !reply && !transient ? (
            <div style={{ marginTop: "0.75rem" }}>
              <div className="skeleton skeleton-line" style={{ width: "80%", margin: "0 auto 0.5rem" }} />
              <div className="skeleton skeleton-line" style={{ width: "55%", margin: "0 auto" }} />
            </div>
          ) : (
            <p className="reply-text" aria-live="polite" data-action={reply?.action || ""}>
              {displayText}
            </p>
          )}
          {heard && !pending && (
            <p className="heard-line">
              {t("transcriptLabel")}: {heard}
            </p>
          )}
          {reply?.voice_label && reply.voice_label !== "unverified" && (
            <span className="reply-voice">
              {t("voiceLabel")}: {reply.voice_label}
              {shownPct !== null ? ` · ${shownPct}%` : ""}
            </span>
          )}
          {notice && <p className="soft-notice">{notice}</p>}
        </section>

        {pending && (
          <section className="confirm-card" aria-live="assertive">
            <p className="confirm-question">{pending.question}</p>
            <p className="confirm-hint">{t("askYesNo")}</p>
            <div className="confirm-actions">
              <button
                type="button"
                className="confirm-button yes"
                disabled={status === "thinking"}
                aria-label={pending.yes_label || t("yes")}
                onClick={() => answer(true)}
              >
                <Check size={24} aria-hidden="true" />
                {pending.yes_label || t("yes")}
              </button>
              <button
                type="button"
                className="confirm-button no"
                disabled={status === "thinking"}
                aria-label={pending.no_label || t("no")}
                onClick={() => answer(false)}
              >
                <X size={24} aria-hidden="true" />
                {pending.no_label || t("no")}
              </button>
            </div>
          </section>
        )}

        <section className="voice-panel">
          <div className={`talk-orbit state-${talkState}`}>
            <button
              type="button"
              className={`talk-button state-${talkState}`}
              onClick={toggleTalk}
              disabled={status === "thinking"}
              aria-label={recorder.recording ? t("stop") : t("talk")}
              aria-pressed={recorder.recording}
            >
              {talkState === "listening" ? (
                <Square size={44} aria-hidden="true" />
              ) : talkState === "thinking" ? (
                <Loader2 size={44} aria-hidden="true" />
              ) : talkState === "speaking" ? (
                <Volume2 size={44} aria-hidden="true" />
              ) : (
                <Mic size={48} aria-hidden="true" />
              )}
              <span className="talk-button-label">
                {talkState === "listening"
                  ? t("stop")
                  : talkState === "thinking"
                    ? t("processing")
                    : t("talk")}
              </span>
              {talkState === "listening" && (
                <span className="talk-button-sub">{recorder.elapsed || 0}s</span>
              )}
            </button>
          </div>
          <p className={`talk-status ${talkState === "listening" ? "live" : ""}`}>{statusText}</p>
          {recorder.interim && <p className="interim-line">{recorder.interim}</p>}
          <SosHoldButton
            onTrigger={triggerSos}
            disabled={sosBusy}
            label={t("sos")}
            hint={t("sosHint")}
            holdHint="Hold 1s for SOS"
          />
        </section>

        <section className="typed-panel">
          <button
            type="button"
            className="link-button"
            onClick={() => setTypedOpen((open) => !open)}
          >
            <Keyboard size={18} aria-hidden="true" />
            {t("typeInstead")}
          </button>
          {typedOpen && (
            <form className="typed-form" onSubmit={sendTyped}>
              <label className="sr-only" htmlFor="typed-input">
                {t("typePlaceholder")}
              </label>
              <input
                id="typed-input"
                value={typedText}
                onChange={(event) => setTypedText(event.target.value)}
                placeholder={t("typePlaceholder")}
                autoComplete="off"
                maxLength={600}
              />
              <button
                type="submit"
                className="button send-button"
                disabled={status === "thinking"}
              >
                <Send size={18} aria-hidden="true" />
                {t("send")}
              </button>
            </form>
          )}
        </section>

        <ErrorBanner message={error} />
        {error && primary?.phone && (
          <a className="call-fallback" href={`tel:${String(primary.phone).replace(/[^\d+]/g, "")}`}>
            {t("callNow", { name: primary.name })}
          </a>
        )}

        <footer className="patient-footer">
          <p>{t("accuracyFooter")}</p>
          <p>{t("privacyFooter")}</p>
          <div className="footer-links">
            <Link to="/test">{t("openTestMode")}</Link>
            <Link to="/caregiver">{t("caregiverView")}</Link>
          </div>
        </footer>
      </main>
    </div>
  );
}

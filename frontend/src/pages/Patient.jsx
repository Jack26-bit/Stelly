import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, confirmAction, interact } from "../api";
import Brand from "../components/Brand";
import ErrorBanner from "../components/ErrorBanner";
import LanguagePicker from "../components/LanguagePicker";
import { useLanguage } from "../LanguageContext";
import { speak, stopSpeaking } from "../speech";
import { usePatientRecorder } from "../usePatientRecorder";

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="mic-icon">
      <path
        d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z"
        fill="currentColor"
      />
      <path
        d="M5.5 11.5a.9.9 0 0 1 1.8 0 4.7 4.7 0 0 0 9.4 0 .9.9 0 1 1 1.8 0 6.5 6.5 0 0 1-5.6 6.4V21h-1.8v-3.1a6.5 6.5 0 0 1-5.6-6.4Z"
        fill="currentColor"
      />
    </svg>
  );
}

export default function Patient() {
  const { language, t } = useLanguage();
  const [greeting, setGreeting] = useState("");
  const [reply, setReply] = useState(null);
  const [pending, setPending] = useState(null);
  const [transient, setTransient] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const [status, setStatus] = useState("idle");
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

  useEffect(() => stopSpeaking, []);

  useEffect(() => {
    let alive = true;
    const query = language === "auto" ? "" : `?language=${encodeURIComponent(language)}`;
    api
      .get(`/api/greeting${query}`)
      .then((data) => {
        if (alive) setGreeting(data.reply_text || "");
      })
      .catch(() => {
        if (alive) setOffline(true);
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

  // Poll the config hash every ten minutes, as required for local updates.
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
      if (data.pending_confirmation) {
        setPending(data.pending_confirmation);
        setStatus("confirm");
      } else {
        setPending(null);
        setStatus("idle");
      }
      if (data.reply_text) speak(data.reply_text, data.reply_language || language);
      if (data.action === "sos") {
        setSosFlash(true);
        showNotice(t("sosSent"));
      }
    },
    [language, showNotice, t],
  );

  const onUtterance = useCallback(
    async ({ transcript, confidence, audio }) => {
      setStatus("processing");
      setError("");
      setTransient("");
      setHeard(transcript);
      try {
        const data = await interact({
          transcript,
          confidence,
          language,
          audio,
          input_mode: "voice",
          source: "patient",
        });
        handleResponse(data);
      } catch {
        setStatus("idle");
        setError(t("noServer"));
        setOffline(true);
      }
    },
    [handleResponse, language, t],
  );

  const onTimeout = useCallback(() => {
    setStatus("idle");
    const message = t("timeoutMessage");
    setTransient(message);
    setReply(null);
    setPending(null);
    speak(message, language === "auto" ? "en-IN" : language);
  }, [language, t]);

  const onError = useCallback(
    (code) => {
      setStatus("idle");
      setTypedOpen(true);
      setError(
        code === "mic_denied"
          ? t("micDenied")
          : code === "mic_unsupported"
            ? t("micUnsupported")
            : t("micError"),
      );
    },
    [t],
  );

  const onUnsupported = useCallback(() => {
    setStatus("idle");
    setTypedOpen(true);
    setError(t("micUnsupported"));
  }, [t]);

  const recorder = usePatientRecorder({
    language,
    onUtterance,
    onTimeout,
    onError,
    onUnsupported,
  });

  const startTalking = async () => {
    if (status === "processing" || pending) return;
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
    if (!text || pending || status === "processing") return;
    setTypedText("");
    setStatus("processing");
    setError("");
    setTransient("");
    setHeard(text);
    try {
      const data = await interact({
        transcript: text,
        confidence: null,
        language,
        input_mode: "typed",
        source: "patient",
      });
      handleResponse(data);
    } catch {
      setStatus("idle");
      setError(t("noServer"));
      setOffline(true);
    }
  };

  const answer = async (value) => {
    if (!pending) return;
    setStatus("processing");
    setError("");
    try {
      const data = await confirmAction(pending.id, value, language);
      setPending(null);
      setReply(data);
      setStatus("idle");
      if (data.reply_text) speak(data.reply_text, data.reply_language || language);
    } catch {
      setStatus("confirm");
      setError(t("noServer"));
    }
  };

  const triggerSos = async () => {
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
  };

  const primary =
    config?.contacts?.find((contact) => contact.is_primary) || config?.contacts?.[0] || null;

  const displayText =
    transient ||
    reply?.reply_text ||
    greeting ||
    (status === "listening" ? t("listening") : t("tapToTalk"));

  const statusText =
    status === "listening"
      ? `${t("listening")} ${recorder.elapsed || 0}s`
      : status === "processing"
        ? t("processing")
        : pending
          ? t("askYesNo")
          : t("tapToTalk");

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

      {offline && <ErrorBanner message={t("offlineBanner")} onRetry={loadConfig} />}

      <main className="patient-main">
        <section className={`reply-card ${reply?.action === "sos" ? "sos-reply" : ""}`}>
          <p className="eyebrow">{t("replyLabel")}</p>
          <p className="reply-text" aria-live="polite" data-action={reply?.action || ""}>
            {displayText}
          </p>
          {heard && !pending && <p className="heard-line">{t("transcriptLabel")}: {heard}</p>}
          {reply?.voice_label && reply.voice_label !== "unverified" && (
            <span className="reply-voice">
              {t("voiceLabel")}: {reply.voice_label} · {Math.round(reply.pipeline?.confidence_threshold * 100)}%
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
                disabled={status === "processing"}
                onClick={() => answer(true)}
              >
                {pending.yes_label || t("yes")}
              </button>
              <button
                type="button"
                className="confirm-button no"
                disabled={status === "processing"}
                onClick={() => answer(false)}
              >
                {pending.no_label || t("no")}
              </button>
            </div>
          </section>
        )}

        <section className="voice-panel">
          <div className={`talk-orbit ${recorder.recording ? "live" : ""}`}>
            <button
              type="button"
              className={`talk-button ${recorder.recording ? "recording" : ""}`}
              onClick={toggleTalk}
              disabled={status === "processing" || Boolean(pending)}
              aria-label={recorder.recording ? t("stop") : t("talk")}
              aria-pressed={recorder.recording}
            >
              <MicIcon />
              <span>{recorder.recording ? t("stop") : t("talk")}</span>
            </button>
          </div>
          <p className={`talk-status ${recorder.recording ? "live" : ""}`}>{statusText}</p>
          {recorder.interim && <p className="interim-line">{recorder.interim}</p>}
          <p className="listen-hint">{t("listenHint")}</p>
          <button
            type="button"
            className="sos-button"
            onClick={triggerSos}
            disabled={sosBusy}
          >
            <strong>{t("sos")}</strong>
            <span>{t("sosHint")}</span>
          </button>
        </section>

        <section className="typed-panel">
          <button
            type="button"
            className="link-button"
            onClick={() => setTypedOpen((open) => !open)}
          >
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
              <button type="submit" className="button send-button" disabled={!!pending}>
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

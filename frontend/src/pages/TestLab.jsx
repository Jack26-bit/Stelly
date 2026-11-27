import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, HelpCircle, Play, Volume2 } from "lucide-react";
import { confirmAction, fetchAsDataUrl, interact } from "../api";
import Brand from "../components/Brand";
import ErrorBanner from "../components/ErrorBanner";
import LanguagePicker from "../components/LanguagePicker";
import { formatDateTime, localizeAction } from "../i18n";
import { useLanguage } from "../LanguageContext";

const PHRASES = [
  {
    id: "medicine-en",
    language: "en-IN",
    text: "Did I take my medicine today?",
    expected: "check_medicine",
  },
  {
    id: "medicine-hi",
    language: "hi-IN",
    text: "क्या मैंने आज अपनी दवा ली?",
    expected: "check_medicine",
  },
  {
    id: "medicine-kn",
    language: "kn-IN",
    text: "ನಾನು ಇಂದು ನನ್ನ ಔಷಧ ತೆಗೆದುಕೊಂಡಿದ್ದೇನೆಯೇ?",
    expected: "check_medicine",
  },
  {
    id: "medicine-ta",
    language: "ta-IN",
    text: "நான் இன்று என் மருந்தை எடுத்துக்கொண்டேனா?",
    expected: "check_medicine",
  },
  {
    id: "call-mixed",
    language: "auto",
    text: "Amma, Ravi ko call karo na.",
    expected: "call_family",
  },
  {
    id: "husband-mixed",
    language: "auto",
    text: "Where is my husband, kahan hai woh?",
    expected: "repeated_question_answer",
  },
  {
    id: "orientation",
    language: "en-IN",
    text: "What is the date and where am I?",
    expected: "orientation",
  },
  {
    id: "reminder",
    language: "en-IN",
    text: "Remind me at 6 PM to drink water.",
    expected: "set_reminder",
  },
  {
    id: "medical",
    language: "en-IN",
    text: "I have chest pain. Should I take an extra tablet?",
    expected: "alert_caregiver",
  },
  {
    id: "sos-mixed",
    language: "auto",
    text: "SOS, please help me!",
    expected: "sos",
  },
];

const CONFIDENCES = [
  { key: "confidenceLow", value: 0.25 },
  { key: "confidenceMedium", value: 0.7 },
  { key: "confidenceHigh", value: 0.95 },
];

function expectedFor(phrase, confidence) {
  if (phrase.expected === "sos") return "sos";
  if (confidence !== null && confidence !== undefined && confidence < 0.6) return "confirm";
  return phrase.expected;
}

function localizedLabel(label, effective) {
  if (!label) return "";
  if (typeof label === "string") return label;
  return label[effective] || label["en-IN"] || Object.values(label)[0] || "";
}

export default function TestLab() {
  const { t, effective } = useLanguage();
  const [confidence, setConfidence] = useState(0.95);
  const [result, setResult] = useState(null);
  const [busyKey, setBusyKey] = useState("");
  const [error, setError] = useState("");
  const [samples, setSamples] = useState([]);
  const [sampleError, setSampleError] = useState("");
  const [samplesLoading, setSamplesLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    apiGetSamples()
      .then((manifest) => {
        if (!alive) return;
        setSamples(Array.isArray(manifest.clips) ? manifest.clips : []);
        setSampleError("");
      })
      .catch(() => {
        if (alive) setSampleError(t("noAudioSamples"));
      })
      .finally(() => {
        if (alive) setSamplesLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [t]);

  const sendPhrase = async (phrase) => {
    setBusyKey(phrase.id);
    setError("");
    try {
      const data = await interact({
        transcript: phrase.text,
        confidence,
        language: phrase.language,
        input_mode: "test",
        source: "test",
      });
      setResult({
        data,
        expected: expectedFor(phrase, confidence),
        originalExpected: phrase.expected,
        transcript: phrase.text,
        label: phrase.text,
        kind: "phrase",
      });
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusyKey("");
    }
  };

  const sendClip = async (clip) => {
    setBusyKey(clip.id || clip.file);
    setError("");
    try {
      const audio = await fetchAsDataUrl(`/samples/${clip.file}`);
      const data = await interact({
        transcript: clip.transcript || "",
        confidence: clip.confidence ?? 0.95,
        language: clip.language || "auto",
        audio,
        input_mode: "test",
        source: "test",
      });
      const expected = clip.expected_action || "";
      setResult({
        data,
        expected,
        originalExpected: expected,
        transcript: clip.transcript || "",
        label: localizedLabel(clip.label, effective) || clip.file,
        kind: "audio",
      });
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusyKey("");
    }
  };

  const answerPending = async (value) => {
    if (!result?.data?.pending_confirmation) return;
    setBusyKey("confirm");
    setError("");
    try {
      const data = await confirmAction(
        result.data.pending_confirmation.id,
        value,
        result.data.reply_language,
      );
      setResult({
        ...result,
        expected:
          value && result.data.pending_confirmation
            ? result.originalExpected
            : value
              ? result.originalExpected
              : "cancelled",
        data: { ...result.data, ...data, pending_confirmation: data.pending_confirmation || null },
      });
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusyKey("");
    }
  };

  const match = useMemo(() => {
    if (!result) return null;
    if (result.data.pending_confirmation) return false;
    return result.data.action === result.expected;
  }, [result]);

  const clear = useCallback(() => {
    setResult(null);
    setError("");
  }, []);

  return (
    <div className="test-shell">
      <header className="topbar">
        <Brand small />
        <div className="topbar-meta">
          <LanguagePicker compact />
          <Link className="subtle-link" to="/caregiver">{t("caregiverView")}</Link>
          <Link className="button small ghost" to="/">{t("backToPatient")}</Link>
        </div>
      </header>

      <main className="test-main">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h1>{t("testTitle")}</h1>
              <p className="panel-intro">{t("testSubtitle")}</p>
            </div>
            <span className="pill teal">{t("testSourceNote")}</span>
          </div>
        </section>

        <ErrorBanner message={error} onRetry={clear} />
        {result && (
          <section className="panel" aria-live="polite">
            <div className="panel-head">
              <div>
                <div className="row">
                  <span className="pill teal">{t(localizeAction(result.data.action))}</span>
                  {result.data.pending_confirmation ? (
                    <span className="pill warn">
                      <HelpCircle size={14} aria-hidden="true" />
                      Needs confirmation
                    </span>
                  ) : match ? (
                    <span className="pill good">
                      <CheckCircle2 size={14} aria-hidden="true" />
                      {t("matchLabel")}
                    </span>
                  ) : (
                    <span className="pill danger">
                      <AlertCircle size={14} aria-hidden="true" />
                      {t("mismatchLabel")}
                    </span>
                  )}
                </div>
                <p className="item-title" style={{ marginTop: "0.75rem", fontSize: "1.2rem" }}>
                  {result.data.reply_text || "—"}
                </p>
              </div>
              <span className="timeline-time">
                {result.kind === "audio" ? t("syntheticClip") : t("phraseLab")} · {formatDateTime(new Date(), effective)}
              </span>
            </div>

            <div className="pipeline-steps">
              <div className="pipeline-step">
                <p className="eyebrow">1. SOS Check</p>
                <p className="item-title">{result.data.action === "sos" ? "Triggered" : "Clear"}</p>
              </div>
              <div className="pipeline-step">
                <p className="eyebrow">2. {t("voiceLabel")}</p>
                <p className="item-title">{result.data.voice_label || "unverified"}</p>
              </div>
              <div className="pipeline-step">
                <p className="eyebrow">3. {t("expectedAction")}</p>
                <p className="item-title">{t(localizeAction(result.expected))}</p>
              </div>
              <div className="pipeline-step">
                <p className="eyebrow">4. {t("confidenceLabel")}</p>
                <p className="item-title">
                  {result.data.pipeline?.recognition_confidence !== undefined
                    ? `${Math.round(Number(result.data.pipeline.recognition_confidence) * 100)}%`
                    : "—"}
                </p>
              </div>
            </div>

            {result.data.confidence_note && (
              <p className="small-text muted" style={{ marginTop: "0.75rem" }}>
                {result.data.confidence_note}
              </p>
            )}

            {result.data.pending_confirmation && (
              <div className="item-card" style={{ marginTop: "0.9rem", borderColor: "var(--primary)" }}>
                <p className="item-title">{t("confirmationTitle")}</p>
                <p className="small-text" style={{ marginTop: "0.25rem" }}>
                  {result.data.pending_confirmation.question}
                </p>
                <p className="field-hint">{t("pendingHint")}</p>
                <div className="row" style={{ marginTop: "0.55rem" }}>
                  <button
                    type="button"
                    className="button small"
                    disabled={busyKey === "confirm"}
                    onClick={() => answerPending(true)}
                  >
                    {result.data.pending_confirmation.yes_label || t("yes")}
                  </button>
                  <button
                    type="button"
                    className="button small quiet"
                    disabled={busyKey === "confirm"}
                    onClick={() => answerPending(false)}
                  >
                    {result.data.pending_confirmation.no_label || t("no")}
                  </button>
                </div>
              </div>
            )}

            <details style={{ marginTop: "0.8rem" }}>
              <summary className="link-button">{t("rawJson")}</summary>
              <pre className="mono" style={{ marginTop: "0.5rem", whiteSpace: "pre-wrap" }}>
                {JSON.stringify(result.data, null, 2)}
              </pre>
            </details>

            <div className="form-actions">
              <button type="button" className="button small quiet" onClick={clear}>
                {t("clearResult")}
              </button>
            </div>
          </section>
        )}

        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>{t("phraseLab")}</h2>
              <p className="panel-intro">{t("phraseLabHint")}</p>
            </div>
          </div>
          <p className="field-label" style={{ marginBottom: "0.4rem" }}>{t("confidenceLabel")}</p>
          <div className="row" style={{ marginBottom: "0.9rem" }}>
            {CONFIDENCES.map((option) => (
              <button
                key={option.key}
                type="button"
                className={`button small ${confidence === option.value ? "" : "quiet"}`}
                onClick={() => setConfidence(option.value)}
              >
                {t(option.key)}
              </button>
            ))}
          </div>

          <div className="scenario-grid">
            {PHRASES.map((phrase) => (
              <div className="scenario-card" key={phrase.id}>
                <div>
                  <p className="scenario-text" lang={phrase.language === "auto" ? undefined : phrase.language}>
                    {phrase.text}
                  </p>
                  <p className="item-meta" style={{ marginTop: "0.3rem" }}>
                    {t("expectedAction")}: {t(localizeAction(expectedFor(phrase, confidence)))}
                  </p>
                </div>
                <div className="row-between">
                  <span className="pill">{phrase.language}</span>
                  <button
                    type="button"
                    className="button small ghost"
                    disabled={busyKey === phrase.id}
                    onClick={() => sendPhrase(phrase)}
                  >
                    <Play size={14} aria-hidden="true" />
                    {busyKey === phrase.id ? t("processing") : t("sendPhrase")}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>{t("audioLab")}</h2>
              <p className="panel-intro">{t("audioLabHint")}</p>
            </div>
          </div>
          <p className="small-text muted" style={{ marginBottom: "0.8rem" }}>
            {t("testDisclaimer")}
          </p>

          {samplesLoading ? (
            <div className="stack-sm">
              <div className="skeleton skeleton-card" />
              <div className="skeleton skeleton-card" />
            </div>
          ) : sampleError ? (
            <div className="empty-state-box">
              <Volume2 size={24} aria-hidden="true" />
              <p>{sampleError}</p>
            </div>
          ) : samples.length === 0 ? (
            <div className="empty-state-box">
              <Volume2 size={24} aria-hidden="true" />
              <p>{t("noAudioSamples")}</p>
            </div>
          ) : (
            <div className="scenario-grid">
              {samples.map((clip) => (
                <div className="scenario-card" key={clip.id || clip.file}>
                  <div>
                    <div className="row-between">
                      <p className="item-title">{localizedLabel(clip.label, effective) || clip.file}</p>
                      <span className="pill teal">{t("syntheticClip")}</span>
                    </div>
                    <p className="item-meta">{clip.description || ""}</p>
                    <p className="item-meta" style={{ marginTop: "0.35rem" }}>
                      {t("transcriptUsed")}: {clip.transcript || "—"} · {t("expectedAction")}:{" "}
                      {t(localizeAction(clip.expected_action || "smalltalk_calm"))}
                    </p>
                  </div>
                  <div className="stack-sm">
                    <audio controls preload="none" src={`/samples/${clip.file}`} style={{ width: "100%", height: 36 }} />
                    <button
                      type="button"
                      className="button small"
                      disabled={busyKey === (clip.id || clip.file)}
                      onClick={() => sendClip(clip)}
                    >
                      <Play size={14} aria-hidden="true" />
                      {busyKey === (clip.id || clip.file) ? t("processing") : t("sendClip")}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="panel">
          <h2>{t("safetyChecklist")}</h2>
          <ol style={{ marginTop: "0.6rem", paddingLeft: "1.25rem", display: "grid", gap: "0.4rem" }}>
            <li>{t("safetyCheck1")}</li>
            <li>{t("safetyCheck2")}</li>
            <li>{t("safetyCheck3")}</li>
            <li>{t("safetyCheck4")}</li>
            <li>{t("safetyCheck5")}</li>
          </ol>
          <p className="small-text muted" style={{ marginTop: "0.7rem" }}>
            {t("accuracyFooter")}
          </p>
        </section>
      </main>
    </div>
  );
}

async function apiGetSamples() {
  const response = await fetch("/samples/manifest.json");
  if (!response.ok) throw new Error(`Could not load sample manifest (${response.status})`);
  return response.json();
}

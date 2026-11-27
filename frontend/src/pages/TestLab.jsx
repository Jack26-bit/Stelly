import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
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
    <div className="lab-page">
      <header className="lab-header">
        <Brand />
        <div className="lab-header-actions">
          <LanguagePicker compact />
          <Link className="subtle-link" to="/">{t("backToPatient")}</Link>
          <Link className="subtle-link" to="/caregiver">{t("caregiverView")}</Link>
        </div>
      </header>

      <main className="lab-main">
        <section className="panel lab-hero">
          <h1>{t("testTitle")}</h1>
          <p>{t("testSubtitle")}</p>
          <div className="row" style={{ marginTop: "0.7rem" }}>
            <span className="pill teal">{t("testSourceNote")}</span>
          </div>
        </section>

        <ErrorBanner message={error} onRetry={clear} />
        {result && (
          <section className="result-panel">
            <div className="row-between">
              <span className="result-action">{t(localizeAction(result.data.action))}</span>
              <span className="timeline-time">
                {result.kind === "audio" ? t("syntheticClip") : t("phraseLab")} · {formatDateTime(new Date(), effective)}
              </span>
            </div>
            <p className="result-reply">{result.data.reply_text || "—"}</p>

            <div className="reply-meta-grid">
              <div className="meta-cell">
                <strong>{t("expectedAction")}</strong>
                {t(localizeAction(result.expected))}
              </div>
              <div className="meta-cell">
                <strong>{t("transcriptUsed")}</strong>
                {result.transcript || "—"}
              </div>
              <div className="meta-cell">
                <strong>{t("voiceLabel")}</strong>
                {result.data.voice_label || "—"}
              </div>
              <div className="meta-cell">
                <strong>{t("confidenceLabel")}</strong>
                {result.data.pipeline?.recognition_confidence !== undefined
                  ? `${Math.round(Number(result.data.pipeline.recognition_confidence) * 100)}%`
                  : "—"}
              </div>
            </div>

            {!result.data.pending_confirmation && (
              <span className={`result-match ${match ? "good" : "bad"}`}>
                {match ? `✓ ${t("matchLabel")}` : `• ${t("mismatchLabel")}`}
              </span>
            )}

            {result.data.confidence_note && (
              <p className="small-text muted" style={{ marginTop: "0.45rem" }}>
                {result.data.confidence_note}
              </p>
            )}

            {result.data.pending_confirmation && (
              <div className="pending-test">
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
              <pre className="raw-json">{JSON.stringify(result.data, null, 2)}</pre>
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
          <div className="row" style={{ marginBottom: "0.8rem" }}>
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

          <div className="phrases-grid">
            {PHRASES.map((phrase) => (
              <div className="phrase-card" key={phrase.id}>
                <p className="phrase-text" lang={phrase.language === "auto" ? undefined : phrase.language}>
                  {phrase.text}
                </p>
                <p className="phrase-expected">
                  {t("expectedAction")}: {t(localizeAction(expectedFor(phrase, confidence)))}
                </p>
                <div className="row" style={{ marginTop: "0.35rem" }}>
                  <span className="pill">{phrase.language}</span>
                  <button
                    type="button"
                    className="button small ghost"
                    disabled={busyKey === phrase.id}
                    onClick={() => sendPhrase(phrase)}
                  >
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
          <p className="empty-state" style={{ textAlign: "left", marginBottom: "0.8rem" }}>
            {t("testDisclaimer")}
          </p>

          {samplesLoading ? (
            <p className="empty-state">{t("loading")}</p>
          ) : sampleError ? (
            <p className="empty-state">{sampleError}</p>
          ) : samples.length === 0 ? (
            <p className="empty-state">{t("noAudioSamples")}</p>
          ) : (
            <div className="stack-sm">
              {samples.map((clip) => (
                <div className="item-card" key={clip.id || clip.file}>
                  <div className="row-between">
                    <div>
                      <p className="item-title">{localizedLabel(clip.label, effective) || clip.file}</p>
                      <p className="item-meta">{clip.description || ""}</p>
                    </div>
                    <span className="pill teal">{t("syntheticClip")}</span>
                  </div>
                  <p className="item-meta" style={{ marginTop: "0.35rem" }}>
                    {t("transcriptUsed")}: {clip.transcript || "—"} · {t("expectedAction")}:{" "}
                    {t(localizeAction(clip.expected_action || "smalltalk_calm"))}
                  </p>
                  <div className="row" style={{ marginTop: "0.45rem" }}>
                    <audio controls preload="none" src={`/samples/${clip.file}`} />
                    <button
                      type="button"
                      className="button small"
                      disabled={busyKey === (clip.id || clip.file)}
                      onClick={() => sendClip(clip)}
                    >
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
          <ol className="checklist">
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

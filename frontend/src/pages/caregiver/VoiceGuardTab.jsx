import { useEffect, useState } from "react";
import { CheckCircle2, Mic } from "lucide-react";
import { api } from "../../api";
import ClipRecorder from "../../components/ClipRecorder";
import ErrorBanner from "../../components/ErrorBanner";
import { formatDateTime } from "../../i18n";
import { useLanguage } from "../../LanguageContext";
import { scoreValue } from "./shared";

function MatchSparkline({ scores }) {
  if (!scores || scores.length < 2) return null;
  const ordered = [...scores].reverse();
  const w = 240;
  const h = 48;
  const pad = 4;
  const points = ordered
    .map((item, idx) => {
      const x = pad + (idx / Math.max(1, ordered.length - 1)) * (w - pad * 2);
      const val = Math.max(0, Math.min(1, Number(item.score || 0)));
      const y = h - pad - val * (h - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg
      width={w}
      height={h}
      viewBox={`0 0 ${w} ${h}`}
      role="img"
      aria-label="Recent voice match score trend"
      style={{ display: "block", marginTop: "0.5rem" }}
    >
      <polyline
        fill="none"
        stroke="var(--primary)"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points}
      />
    </svg>
  );
}

function ModelState({ health, t }) {
  if (!health) return null;
  let label = t("modelNotLoaded");
  let tone = "warn";
  if (health.model_state === "ready") {
    label = t("modelReady");
    tone = "good";
  } else if (health.model_state === "unavailable") {
    label = t("modelUnavailable");
    tone = "danger";
  }
  return (
    <div className="stack-sm">
      <span className={`pill ${tone}`}>{label}</span>
      <p className="field-hint">{t("modelLoadsOnFirstClip")}</p>
      {health.model_state === "unavailable" && health.model_error && (
        <p className="field-error">{health.model_error}</p>
      )}
    </div>
  );
}

function EnrollmentBlock({ speaker, phrases, health, onHealth, disabled }) {
  const { t } = useLanguage();
  const [clips, setClips] = useState([null, null, null]);
  const [resetKey, setResetKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const profile = (health?.profiles || []).find((item) => item.speaker === speaker);

  const enroll = async () => {
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      const data = await api.post("/api/voice/enroll", {
        speaker,
        clips: clips.filter(Boolean),
        language: "auto",
      });
      onHealth?.(data.voice_guard);
      setClips([null, null, null]);
      setResetKey((value) => value + 1);
      setSaved(true);
    } catch (cause) {
      if (cause.body?.voice_guard) onHealth?.(cause.body.voice_guard);
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    const speakerLabel = speaker === "patient" ? t("patientProfile") : t("caregiverProfile");
    if (!window.confirm(t("removeProfileConfirm", { speaker: speakerLabel }))) return;
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      const data = await api.del(`/api/voice/profile/${speaker}`);
      onHealth?.(data.voice_guard);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusy(false);
    }
  };

  const ready = clips.every(Boolean);

  return (
    <div className="profile-card">
      <div className="profile-head">
        <div>
          <h3>{speaker === "patient" ? t("patientProfile") : t("caregiverProfile")}</h3>
          <p className="item-meta">
            {profile ? t("enrolled") : t("notEnrolled")}
            {profile ? ` · ${t("sampleCount", { count: profile.sample_count })}` : ""}
          </p>
          {profile && (
            <p className="item-meta">
              {t("updatedAt")}: {formatDateTime(profile.updated_at, "en-IN")}
            </p>
          )}
        </div>
        {profile && (
          <button
            type="button"
            className="button small subtle-danger"
            disabled={busy}
            onClick={remove}
          >
            {t("removeProfile")}
          </button>
        )}
      </div>

      <p className="field-hint" style={{ marginTop: "0.35rem" }}>
        {t("enrollThreePhrases")} ({clips.filter(Boolean).length}/3)
      </p>
      <div className="wizard-steps" aria-hidden="true">
        {[0, 1, 2].map((idx) => (
          <div
            key={idx}
            className={`wizard-step ${clips[idx] ? "done" : idx === clips.findIndex((c) => !c) ? "current" : ""}`}
          />
        ))}
      </div>
      <div className="stack-sm" style={{ marginTop: "0.55rem" }}>
        {phrases.map((phrase, index) => (
          <div key={`${resetKey}-${index}`} className="stack-sm">
            <p className="phrase">
              {index + 1}. {phrase}
            </p>
            <ClipRecorder
              disabled={disabled || busy}
              onClipChange={(clip) => {
                setClips((current) => {
                  const next = [...current];
                  next[index] = clip;
                  return next;
                });
                setSaved(false);
              }}
            />
          </div>
        ))}
      </div>

      <ErrorBanner message={error} />
      <div className="form-actions">
        <button type="button" className="button" disabled={!ready || busy || disabled} onClick={enroll}>
          {busy ? t("enrolling") : t("enrollVoice")}
        </button>
        {!ready && <span className="field-hint">{t("enrollThreePhrases")}</span>}
        {saved && <span className="save-note">{t("saved")}</span>}
      </div>
    </div>
  );
}

export default function VoiceGuardTab({ config, onSaved, onVoiceHealth }) {
  const { t } = useLanguage();
  const [thresholds, setThresholds] = useState({ match: 0.75, uncertain: 0.65 });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  const health = config?.voice_guard;

  useEffect(() => {
    if (!config?.settings) return;
    setThresholds({
      match: config.settings.voice_match_threshold ?? 0.75,
      uncertain: config.settings.voice_uncertain_threshold ?? 0.65,
    });
  }, [
    config?.settings?.voice_match_threshold,
    config?.settings?.voice_uncertain_threshold,
  ]);

  if (!config) return null;

  const patient = config.patient || {};
  const caregiver = config.caregiver || {};
  const enabled = Boolean(config.settings?.voice_guard_enabled);

  const toggleGuard = async (next) => {
    setError("");
    setSaved(false);
    try {
      const data = await api.patch("/api/settings", { voice_guard_enabled: next });
      onSaved?.(data);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    }
  };

  const saveThresholds = async (event) => {
    event.preventDefault();
    if (Number(thresholds.uncertain) > Number(thresholds.match)) {
      setError(t("thresholdHelp"));
      return;
    }
    setSaving(true);
    setError("");
    setSaved(false);
    try {
      const data = await api.patch("/api/settings", {
        voice_match_threshold: Number(thresholds.match),
        voice_uncertain_threshold: Number(thresholds.uncertain),
      });
      onSaved?.(data);
      setSaved(true);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setSaving(false);
    }
  };

  const drift = health?.drift;
  const driftKey =
    drift?.status === "changed"
      ? "driftChanged"
      : drift?.status === "stable"
        ? "driftStable"
        : "driftCollecting";
  const driftTone = drift?.status === "changed" ? "danger" : drift?.status === "stable" ? "good" : "warn";

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>{t("voiceGuard")}</h2>
            <p className="panel-intro">{t("voiceGuardIntro")}</p>
          </div>
          <ModelState health={health} t={t} />
        </div>

        <div className="toggle-row">
          <div>
            <p className="item-title">{t("voiceGuardEnabled")}</p>
            <p className="item-meta">{enabled ? t("enabled") : t("disabled")}</p>
          </div>
          <label className="switch">
            <span className="sr-only">{t("voiceGuardEnabled")}</span>
            <input type="checkbox" checked={enabled} onChange={(event) => toggleGuard(event.target.checked)} />
            <span aria-hidden="true" />
          </label>
        </div>

        <p className="small-text muted" style={{ marginTop: "0.55rem" }}>
          {t("caregiverVoiceNote")}
        </p>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>{t("enrollment")}</h2>
        </div>
        {!enabled ? (
          <p className="empty-state">{t("enableVoiceFirst")}</p>
        ) : (
          <div className="grid-two">
            <EnrollmentBlock
              speaker="patient"
              disabled={!enabled}
              health={health}
              onHealth={onVoiceHealth}
              phrases={[
                t("enrollPhraseOne", { name: patient.name || "" }),
                t("enrollPhraseTwo"),
                t("enrollPhraseThree"),
              ]}
            />
            <EnrollmentBlock
              speaker="caregiver"
              disabled={!enabled}
              health={health}
              onHealth={onVoiceHealth}
              phrases={[
                t("caregiverPhraseOne", { name: caregiver.name || "" }),
                t("caregiverPhraseTwo", { patient: patient.name || "" }),
                t("caregiverPhraseThree"),
              ]}
            />
          </div>
        )}
      </section>

      <div className="grid-two">
        <section className="panel">
          <h2>{t("thresholdLabel")}</h2>
          <form onSubmit={saveThresholds} style={{ marginTop: "0.7rem" }}>
            <div className="threshold-grid">
              <div className="field">
                <label htmlFor="threshold-match">{t("thresholdLabel")}</label>
                <input
                  id="threshold-match"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={thresholds.match}
                  onChange={(event) => {
                    setThresholds({ ...thresholds, match: event.target.value });
                    setSaved(false);
                  }}
                />
              </div>
              <div className="field">
                <label htmlFor="threshold-uncertain">{t("uncertainThresholdLabel")}</label>
                <input
                  id="threshold-uncertain"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={thresholds.uncertain}
                  onChange={(event) => {
                    setThresholds({ ...thresholds, uncertain: event.target.value });
                    setSaved(false);
                  }}
                />
              </div>
            </div>
            <p className="field-hint" style={{ marginTop: "0.45rem" }}>
              {t("thresholdHelp")}
            </p>
            <ErrorBanner message={error} />
            <div className="form-actions">
              <button type="submit" className="button" disabled={saving}>
                {saving ? t("saving") : t("saveThresholds")}
              </button>
              {saved && <span className="save-note">{t("saved")}</span>}
            </div>
          </form>
        </section>

        <section className="panel">
          <h2>{t("driftStatus")}</h2>
          <div className="row" style={{ marginTop: "0.6rem" }}>
            <span className={`pill ${driftTone}`}>{t(driftKey)}</span>
            {drift?.delta !== null && drift?.delta !== undefined && (
              <span className="pill">
                {t("driftDelta")}: {scoreValue(drift.delta)}
              </span>
            )}
          </div>
          <p className="small-text muted" style={{ marginTop: "0.5rem" }}>
            {t("accuracyWarning")}
          </p>
          <hr className="divider" />
          <h3>{t("recentMatches")}</h3>
          <MatchSparkline scores={health?.recent_scores || []} />
          <div style={{ marginTop: "0.4rem" }}>
            {(health?.recent_scores || []).length === 0 ? (
              <div className="empty-state-box">
                <Mic size={24} aria-hidden="true" />
                <p>{t("noMatches")}</p>
              </div>
            ) : (
              health.recent_scores.map((item, index) => (
                <div className="score-row" key={`${item.created_at}-${index}`}>
                  <span>{item.label}</span>
                  <span className="timeline-time">{formatDateTime(item.created_at, "en-IN")}</span>
                  <span className="score-value">{scoreValue(item.score)}</span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      <section className="panel">
        <p className="small-text muted">{t("privacyNote")}</p>
      </section>
    </div>
  );
}

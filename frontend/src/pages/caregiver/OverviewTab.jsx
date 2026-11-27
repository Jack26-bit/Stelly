import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Compass,
  HelpCircle,
  MessageCircle,
  Phone,
  Pill,
  ShieldCheck,
} from "lucide-react";
import { formatDateTime } from "../../i18n";
import { useLanguage } from "../../LanguageContext";
import { actionText, describeAlert, speakerText } from "./shared";

function ActionIcon({ action }) {
  if (action === "sos") return <AlertTriangle size={16} aria-hidden="true" />;
  if (action?.includes("medicine")) return <Pill size={16} aria-hidden="true" />;
  if (action?.includes("call")) return <Phone size={16} aria-hidden="true" />;
  if (action?.includes("reminder")) return <Bell size={16} aria-hidden="true" />;
  if (action?.includes("orientation")) return <Compass size={16} aria-hidden="true" />;
  if (action?.includes("clarify") || action?.includes("confirm")) return <HelpCircle size={16} aria-hidden="true" />;
  return <MessageCircle size={16} aria-hidden="true" />;
}

function TimelineRow({ item, compact = false }) {
  const { t, effective } = useLanguage();
  return (
    <article className={`timeline-item action-${item.action || "unknown"}`}>
      <div className="timeline-head">
        <span className={`pill ${item.action === "sos" ? "danger" : "teal"}`}>
          <ActionIcon action={item.action} />
          {actionText(item.action || "smalltalk_calm", t)}
        </span>
        <span className="timeline-time">{formatDateTime(item.created_at, effective)}</span>
      </div>
      {item.transcript && (
        <p className="timeline-utterance">
          {t("transcriptLabel")}: {item.transcript}
        </p>
      )}
      {!compact && item.reply && (
        <p className="timeline-reply">
          {t("replyLabelShort")}: {item.reply}
        </p>
      )}
      <div className="timeline-meta">
        <span className="pill">{speakerText(item.speaker || item.voice_label, t)}</span>
        {item.voice_label && item.voice_label !== "unverified" && (
          <span className="pill">{t("voiceLabel")}: {item.voice_label}</span>
        )}
        {item.confidence !== null && item.confidence !== undefined && (
          <span className="pill">
            {t("confidenceLabel")}: {Math.round(Number(item.confidence) * 100)}%
          </span>
        )}
      </div>
    </article>
  );
}

export default function OverviewTab({ dashboard, onAck, onOpenTimeline, acknowledging }) {
  const { t, effective } = useLanguage();
  if (!dashboard) return null;
  const stats = dashboard.stats || {};
  const alerts = dashboard.alerts || [];
  const activeSos = dashboard.active_sos || [];
  const repeated = dashboard.repeated_questions || [];
  const timeline = (dashboard.timeline || []).slice(0, 6);

  return (
    <div className="stack">
      {activeSos.length > 0 ? (
        <section className="sos-banner" role="alert">
          <div>
            <h2>{t("activeSos")} · {activeSos.length}</h2>
            <p>{describeAlert(activeSos[0], t)}</p>
          </div>
          <button
            type="button"
            className="button danger"
            disabled={acknowledging === activeSos[0].id}
            onClick={() => onAck(activeSos[0].id)}
          >
            {t("acknowledge")}
          </button>
        </section>
      ) : (
        <p className="sos-calm">
          <ShieldCheck size={18} aria-hidden="true" />
          {t("noActiveSos")}
        </p>
      )}

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>{t("dailySummary")}</h2>
            <p className="panel-intro">
              {typeof dashboard.greeting === "string"
                ? dashboard.greeting
                : dashboard.greeting?.reply_text || ""}
            </p>
          </div>
          <span className="timeline-time">{formatDateTime(dashboard.server_time, effective)}</span>
        </div>
        <div className="stats-grid">
          <div className="stat-card">
            <span className="stat-value">{stats.interactions_today ?? 0}</span>
            <span className="stat-label">{t("interactionsToday")}</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{stats.spoken_today ?? 0}</span>
            <span className="stat-label">{t("spokenToday")}</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{stats.repeated_questions ?? 0}</span>
            <span className="stat-label">{t("repeatedQuestions")}</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{stats.missed_doses_today ?? 0}</span>
            <span className="stat-label">{t("missedDoses")}</span>
          </div>
          <div className={`stat-card ${stats.sos_today ? "alert-stat" : ""}`}>
            <span className="stat-value">{stats.sos_today ?? 0}</span>
            <span className="stat-label">{t("sosToday")}</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{stats.unknown_ignored_today ?? 0}</span>
            <span className="stat-label">{t("unknownIgnored")}</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{stats.calls_today ?? 0}</span>
            <span className="stat-label">{t("callsToday")}</span>
          </div>
        </div>
      </section>

      <div className="grid-two">
        <section className="panel">
          <h2>{t("repeatedList")}</h2>
          <div className="stack-sm" style={{ marginTop: "0.7rem" }}>
            {repeated.length === 0 ? (
              <div className="empty-state-box">
                <MessageCircle size={24} aria-hidden="true" />
                <p>{t("noRepeats")}</p>
              </div>
            ) : (
              repeated.map((item) => (
                <div className="repeat-item" key={item.question}>
                  <span className="repeat-question">{item.question}</span>
                  <span className="pill warn">{t("timesAsked", { count: item.count })}</span>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="panel">
          <h2>{t("alerts")}</h2>
          <div className="stack-sm" style={{ marginTop: "0.7rem" }}>
            {alerts.length === 0 ? (
              <div className="empty-state-box">
                <CheckCircle2 size={24} aria-hidden="true" />
                <p>{t("noAlerts")}</p>
              </div>
            ) : (
              alerts.slice(0, 6).map((alert) => (
                <div
                  className={`alert-item kind-${alert.kind} ${alert.acknowledged ? "acknowledged" : ""}`}
                  key={alert.id}
                >
                  <div>
                    <p className="small-text">{describeAlert(alert, t)}</p>
                    <p className="timeline-time">{formatDateTime(alert.created_at, effective)}</p>
                  </div>
                  {!alert.acknowledged && (
                    <button
                      type="button"
                      className="button small ghost"
                      disabled={acknowledging === alert.id}
                      onClick={() => onAck(alert.id)}
                    >
                      {t("acknowledge")}
                    </button>
                  )}
                  {alert.acknowledged && <span className="pill good">{t("acknowledged")}</span>}
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      <section className="panel">
        <div className="panel-head">
          <h2>{t("recentTimeline")}</h2>
          <button type="button" className="button small quiet" onClick={onOpenTimeline}>
            {t("viewFullTimeline")}
          </button>
        </div>
        {timeline.length === 0 ? (
          <p className="empty-state">{t("noInteractions")}</p>
        ) : (
          <div className="timeline-list">
            {timeline.map((item) => (
              <TimelineRow key={item.id} item={item} compact />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

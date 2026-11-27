import {
  AlertTriangle,
  Bell,
  Compass,
  HelpCircle,
  History,
  MessageCircle,
  Phone,
  Pill,
} from "lucide-react";
import { formatDateTime } from "../../i18n";
import { useLanguage } from "../../LanguageContext";
import { actionText, speakerText } from "./shared";

function ActionIcon({ action }) {
  if (action === "sos") return <AlertTriangle size={16} aria-hidden="true" />;
  if (action?.includes("medicine")) return <Pill size={16} aria-hidden="true" />;
  if (action?.includes("call")) return <Phone size={16} aria-hidden="true" />;
  if (action?.includes("reminder")) return <Bell size={16} aria-hidden="true" />;
  if (action?.includes("orientation")) return <Compass size={16} aria-hidden="true" />;
  if (action?.includes("clarify") || action?.includes("confirm")) return <HelpCircle size={16} aria-hidden="true" />;
  return <MessageCircle size={16} aria-hidden="true" />;
}

export default function TimelineTab({ dashboard }) {
  const { t, effective } = useLanguage();
  if (!dashboard) return null;
  const timeline = dashboard.timeline || [];

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{t("timeline")}</h2>
          <p className="panel-intro">{t("timelineIntro")}</p>
        </div>
        <span className="pill teal">{t("totalLabel")}: {timeline.length}</span>
      </div>

      {timeline.length === 0 ? (
        <div className="empty-state-box">
          <History size={28} aria-hidden="true" />
          <p>{t("noInteractions")}</p>
        </div>
      ) : (
        <div className="timeline-list">
          {timeline.map((item) => (
            <article className={`timeline-item action-${item.action || "unknown"}`} key={item.id}>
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
              {item.reply && (
                <p className="timeline-reply">
                  {t("replyLabelShort")}: {item.reply}
                </p>
              )}
              <div className="timeline-meta">
                <span className="pill">{t("speakerLabel")}: {speakerText(item.speaker || item.voice_label, t)}</span>
                {item.voice_label && (
                  <span className="pill">{t("voiceLabel")}: {item.voice_label}</span>
                )}
                {item.confidence !== null && item.confidence !== undefined && (
                  <span className="pill">
                    {t("confidenceLabel")}: {Math.round(Number(item.confidence) * 100)}%
                  </span>
                )}
                {item.status && item.status !== "completed" && (
                  <span className="pill warn">{item.status}</span>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

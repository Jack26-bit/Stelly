import { formatDateTime } from "../../i18n";
import { useLanguage } from "../../LanguageContext";
import { actionText, speakerText } from "./shared";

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
        <p className="empty-state">{t("noInteractions")}</p>
      ) : (
        <div className="timeline-list">
          {timeline.map((item) => (
            <article className={`timeline-item action-${item.action || "unknown"}`} key={item.id}>
              <div className="timeline-head">
                <span className="pill teal">{actionText(item.action || "smalltalk_calm", t)}</span>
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

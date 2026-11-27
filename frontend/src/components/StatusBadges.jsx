import { useLanguage } from "../LanguageContext";

export function LlmBadge({ llm }) {
  const { t } = useLanguage();
  if (!llm) return null;
  return (
    <span className={`badge ${llm.configured ? "badge-good" : "badge-muted"}`}>
      {llm.configured ? t("llmConfigured") : t("llmOffline")}
    </span>
  );
}

export function VoiceBadge({ health }) {
  const { t } = useLanguage();
  if (!health) return null;
  if (!health.enabled) return <span className="badge badge-warn">{t("disabled")}</span>;
  if (health.available) return <span className="badge badge-good">{t("voiceReady")}</span>;
  if (health.model_state === "unavailable") {
    return <span className="badge badge-warn">{t("voiceUnavailable")}</span>;
  }
  return <span className="badge badge-muted">{t("voiceNotLoaded")}</span>;
}

export function UpdateBadge({ update }) {
  const { t } = useLanguage();
  if (!update?.update_available) return null;
  return <span className="badge badge-warn">{t("updateAvailable")}</span>;
}

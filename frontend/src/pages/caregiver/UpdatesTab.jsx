import { formatDateTime } from "../../i18n";
import { useLanguage } from "../../LanguageContext";

export default function UpdatesTab({ config, updates, checking, onCheck }) {
  const { t, effective } = useLanguage();
  if (!config) return null;
  const notes = updates?.notes || {};
  const localizedNotes = notes[effective] || notes["en-IN"] || updates?.summary || "";
  const available = updates?.available;
  const updateFound = Boolean(updates?.update_available);

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{t("updates")}</h2>
          <p className="panel-intro">{t("updatesIntro")}</p>
        </div>
        <button type="button" className="button small" onClick={onCheck} disabled={checking}>
          {checking ? t("loading") : t("checkNow")}
        </button>
      </div>

      <div className="grid-two">
        <div className="update-box">
          <p className="field-label">{t("currentVersion")}</p>
          <p className="version-value">{config.version || "1.0.0"}</p>
          <p className="field-label" style={{ marginTop: "0.5rem" }}>
            {t("configHash")}
          </p>
          <p className="mono">{config.config_hash || ""}</p>
          <div style={{ marginTop: "0.7rem" }}>
            {available === false ? (
              <span className="pill danger">{t("manifestError")}</span>
            ) : updateFound ? (
              <span className="pill warn">{t("updateAvailable")}</span>
            ) : (
              <span className="pill good">{t("upToDate")}</span>
            )}
          </div>
          {updates?.error && <p className="field-error" style={{ marginTop: "0.5rem" }}>{updates.error}</p>}
        </div>

        <div className="update-box">
          <p className="field-label">{t("versionLabel")}</p>
          <p className="item-title">{updates?.source_version || t("notAvailable")}</p>
          <p className="item-meta">
            {t("channelLabel")}: {updates?.channel || t("notAvailable")}
          </p>
          <p className="item-meta">
            {t("publishedAt")}:{" "}
            {updates?.published_at ? formatDateTime(updates.published_at, effective) : t("notAvailable")}
          </p>
          <p className="item-meta">
            {t("lastChecked")}:{" "}
            {updates?.checked_at ? formatDateTime(updates.checked_at, effective) : t("notAvailable")}
          </p>
        </div>
      </div>

      <div className="grid-two" style={{ marginTop: "0.9rem" }}>
        <div>
          <h3>{t("updateNotes")}</h3>
          <p className="notes" style={{ marginTop: "0.45rem" }}>
            {localizedNotes || t("notAvailable")}
          </p>
        </div>
        <div>
          <h3>{t("pendantFirmware")}</h3>
          <p className="item-meta" style={{ marginTop: "0.45rem" }}>
            {t("versionLabel")}: {updates?.pendant_firmware?.latest || t("notAvailable")}
          </p>
          <p className="item-meta">
            {t("channelLabel")}: {updates?.pendant_firmware?.transport || t("notAvailable")}
          </p>
        </div>
      </div>

      <p className="small-text muted" style={{ marginTop: "1rem" }}>
        {t("updatePollingNote")}
      </p>
      <p className="small-text muted" style={{ marginTop: "0.3rem" }}>
        {t("everyTenMinutes")}
      </p>
    </section>
  );
}

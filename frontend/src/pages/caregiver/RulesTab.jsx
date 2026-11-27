import { useState } from "react";
import { api } from "../../api";
import ErrorBanner from "../../components/ErrorBanner";
import { useLanguage } from "../../LanguageContext";
import { actionText } from "./shared";

const MODES = [
  { id: "auto", key: "ruleAuto", help: "ruleAutoHelp" },
  { id: "approval", key: "ruleApproval", help: "ruleApprovalHelp" },
  { id: "blocked", key: "ruleBlocked", help: "ruleBlockedHelp" },
];

export default function RulesTab({ config, onSaved }) {
  const { t } = useLanguage();
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");

  if (!config) return null;
  const rules = config.rules || [];

  const setMode = async (action, mode) => {
    if (action === "sos") return;
    setBusy(action);
    setError("");
    try {
      const data = await api.put(`/api/rules/${action}`, { mode });
      onSaved?.(data.config);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{t("rules")}</h2>
          <p className="panel-intro">{t("rulesIntro")}</p>
        </div>
      </div>

      <div>
        {rules.map((rule) => {
          const selected = MODES.find((mode) => mode.id === rule.mode) || MODES[0];
          const locked = rule.action === "sos";
          return (
            <div className="rule-row" key={rule.action}>
              <div>
                <p className="rule-title">
                  {actionText(rule.action, t)}
                  {locked && (
                    <span className="pill danger" style={{ marginLeft: "0.45rem" }}>
                      {t("sos")}
                    </span>
                  )}
                </p>
                <p className="rule-desc">
                  {t("ruleDescription")}: {t(selected.help)}
                </p>
              </div>
              <div className="segmented" role="group" aria-label={actionText(rule.action, t)}>
                {MODES.map((mode) => (
                  <button
                    key={mode.id}
                    type="button"
                    className={`${rule.mode === mode.id ? "selected" : ""} ${
                      mode.id === "approval" && rule.mode === mode.id
                        ? "approval"
                        : mode.id === "blocked" && rule.mode === mode.id
                          ? "blocked"
                          : ""
                    }`}
                    disabled={locked || busy === rule.action}
                    onClick={() => setMode(rule.action, mode.id)}
                  >
                    {t(mode.key)}
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      <p className="sos-calm" style={{ marginTop: "0.8rem" }}>
        {t("sosLocked")}
      </p>
      <p className="small-text muted" style={{ marginTop: "0.5rem" }}>
        {t("fixedToolsetNote")}
      </p>
      <ErrorBanner message={error} />
    </section>
  );
}

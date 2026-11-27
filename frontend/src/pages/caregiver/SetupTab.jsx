import { useEffect, useRef, useState } from "react";
import { api } from "../../api";
import { LANGUAGE_OPTIONS } from "../../i18n";
import { useLanguage } from "../../LanguageContext";
import ErrorBanner from "../../components/ErrorBanner";

export default function SetupTab({ config, onSaved }) {
  const { t } = useLanguage();
  const [form, setForm] = useState({
    patientName: "",
    preferredLanguage: "en-IN",
    city: "",
    caregiverName: "",
    relation: "",
    phone: "",
    uiLanguage: "en-IN",
  });
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");
  const savedTimer = useRef(null);

  useEffect(() => {
    if (!config) return;
    setForm({
      patientName: config.patient?.name || "",
      preferredLanguage: config.patient?.preferred_language || "en-IN",
      city: config.patient?.city || "",
      caregiverName: config.caregiver?.name || "",
      relation: config.caregiver?.relation || "",
      phone: config.caregiver?.phone || "",
      uiLanguage: config.caregiver?.ui_language || "en-IN",
    });
  }, [
    config?.patient?.name,
    config?.patient?.preferred_language,
    config?.patient?.city,
    config?.caregiver?.name,
    config?.caregiver?.relation,
    config?.caregiver?.phone,
    config?.caregiver?.ui_language,
  ]);

  useEffect(
    () => () => {
      if (savedTimer.current) clearTimeout(savedTimer.current);
    },
    [],
  );

  const update = (key) => (event) => {
    setForm((current) => ({ ...current, [key]: event.target.value }));
    setSaved(false);
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!form.patientName.trim() || !form.caregiverName.trim()) {
      setError(t("requiredField"));
      return;
    }
    setSaving(true);
    setError("");
    setSaved(false);
    try {
      await api.put("/api/patient", {
        name: form.patientName.trim(),
        preferred_language: form.preferredLanguage,
        city: form.city.trim(),
      });
      const latest = await api.put("/api/caregiver", {
        name: form.caregiverName.trim(),
        relation: form.relation.trim(),
        phone: form.phone.trim(),
        ui_language: form.uiLanguage,
      });
      onSaved?.(latest);
      setSaved(true);
      if (savedTimer.current) clearTimeout(savedTimer.current);
      savedTimer.current = setTimeout(() => setSaved(false), 4000);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setSaving(false);
    }
  };

  if (!config) return null;

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{t("setup")}</h2>
          <p className="panel-intro">{t("setupIntro")}</p>
        </div>
        <span className="pill teal">{t("demoBadge")}</span>
      </div>

      <form onSubmit={submit}>
        <div className="grid-two">
          <div className="stack-sm">
            <h3>{t("patientName")}</h3>
            <div className="field">
              <label htmlFor="patient-name">{t("patientName")}</label>
              <input
                id="patient-name"
                value={form.patientName}
                onChange={update("patientName")}
                maxLength={80}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="patient-language">{t("preferredLanguage")}</label>
              <select
                id="patient-language"
                value={form.preferredLanguage}
                onChange={update("preferredLanguage")}
              >
                {LANGUAGE_OPTIONS.map((option) => (
                  <option key={option.code} value={option.code}>
                    {t(option.labelKey)}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="patient-city">{t("city")}</label>
              <input
                id="patient-city"
                value={form.city}
                onChange={update("city")}
                maxLength={80}
              />
            </div>
          </div>

          <div className="stack-sm">
            <h3>{t("caregiverName")}</h3>
            <div className="field">
              <label htmlFor="caregiver-name">{t("caregiverName")}</label>
              <input
                id="caregiver-name"
                value={form.caregiverName}
                onChange={update("caregiverName")}
                maxLength={80}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="caregiver-relation">{t("relation")}</label>
              <input
                id="caregiver-relation"
                value={form.relation}
                onChange={update("relation")}
                maxLength={40}
              />
            </div>
            <div className="field">
              <label htmlFor="caregiver-phone">{t("phone")}</label>
              <input
                id="caregiver-phone"
                value={form.phone}
                onChange={update("phone")}
                maxLength={30}
              />
            </div>
            <div className="field">
              <label htmlFor="caregiver-language">{t("languageLabel")}</label>
              <select
                id="caregiver-language"
                value={form.uiLanguage}
                onChange={update("uiLanguage")}
              >
                {LANGUAGE_OPTIONS.map((option) => (
                  <option key={option.code} value={option.code}>
                    {t(option.labelKey)}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <ErrorBanner message={error} />
        <div className="form-actions">
          <button type="submit" className="button" disabled={saving}>
            {saving ? t("saving") : t("saveSetup")}
          </button>
          {saved && <span className="save-note">{t("saved")}</span>}
        </div>
      </form>
    </section>
  );
}

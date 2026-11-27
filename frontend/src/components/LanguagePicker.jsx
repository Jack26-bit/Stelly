import { LANGUAGE_OPTIONS } from "../i18n";
import { useLanguage } from "../LanguageContext";

export default function LanguagePicker({ compact = false }) {
  const { language, setLanguage, t } = useLanguage();
  return (
    <label className={`language-picker ${compact ? "compact" : ""}`}>
      <span className="sr-only">{t("languageLabel")}</span>
      <span className="globe" aria-hidden="true">
        ◉
      </span>
      <select value={language} onChange={(event) => setLanguage(event.target.value)}>
        {LANGUAGE_OPTIONS.map((option) => (
          <option key={option.code} value={option.code}>
            {t(option.labelKey)}
          </option>
        ))}
      </select>
    </label>
  );
}

import { useLanguage } from "../LanguageContext";

export default function ErrorBanner({ message, onRetry }) {
  const { t } = useLanguage();
  if (!message) return null;
  return (
    <div className="error-banner" role="alert">
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="button small ghost" onClick={onRetry}>
          {t("retry")}
        </button>
      )}
    </div>
  );
}

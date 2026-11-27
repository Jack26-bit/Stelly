import { Link } from "react-router-dom";
import { useLanguage } from "../LanguageContext";

export default function Brand({ to = "/", small = false }) {
  const { t } = useLanguage();
  return (
    <Link className={`brand ${small ? "brand-small" : ""}`} to={to} aria-label="Stelly">
      <span className="brand-mark" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span className="brand-words">
        <strong>Stelly</strong>
        {!small && <small>{t("tagline")}</small>}
      </span>
    </Link>
  );
}

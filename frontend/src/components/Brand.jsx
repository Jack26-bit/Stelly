import { Link } from "react-router-dom";
import { useLanguage } from "../LanguageContext";

export function StellyLogo({ size = 36 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      aria-hidden="true"
      className="brand-svg"
    >
      <rect width="64" height="64" rx="18" fill="currentColor" className="brand-svg-bg" />
      <path
        d="M32 13L35.6 24.4L47 28L35.6 31.6L32 43L28.4 31.6L17 28L28.4 24.4L32 13Z"
        fill="#FAF8F5"
      />
      <path
        d="M21 47C25.5 50.5 38.5 50.5 43 47"
        stroke="#F4B860"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </svg>
  );
}

export default function Brand({ to = "/", small = false }) {
  const { t } = useLanguage();
  return (
    <Link className={`brand ${small ? "brand-small" : ""}`} to={to} aria-label="Stelly">
      <StellyLogo size={small ? 32 : 40} />
      <span className="brand-words">
        <strong>Stelly</strong>
        {!small && <small>{t("tagline")}</small>}
      </span>
    </Link>
  );
}

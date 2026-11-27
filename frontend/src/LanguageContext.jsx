import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { SPEECH_CODES, effectiveLanguage, t } from "./i18n";

const LanguageContext = createContext(null);
const STORAGE_KEY = "stelly-language";

export function LanguageProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) || "auto";
    } catch {
      return "auto";
    }
  });

  const setLanguage = (code) => {
    setLanguageState(code);
    try {
      localStorage.setItem(STORAGE_KEY, code);
    } catch {
      // local storage is optional
    }
  };

  useEffect(() => {
    document.documentElement.lang = effectiveLanguage(language);
  }, [language]);

  const value = useMemo(
    () => ({
      language,
      setLanguage,
      effective: effectiveLanguage(language),
      speechCode: SPEECH_CODES[language] || "en-IN",
      t: (key, vars) => t(effectiveLanguage(language), key, vars),
    }),
    [language],
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) throw new Error("useLanguage must be used inside LanguageProvider");
  return context;
}

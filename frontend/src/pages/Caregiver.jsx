import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  Contrast,
  History,
  LayoutDashboard,
  MessageSquareQuote,
  Mic,
  Pill,
  RefreshCw,
  ShieldCheck,
  Sliders,
  Sun,
  Users,
} from "lucide-react";
import { api } from "../api";
import Brand from "../components/Brand";
import ErrorBanner from "../components/ErrorBanner";
import LanguagePicker from "../components/LanguagePicker";
import { LlmBadge, UpdateBadge, VoiceBadge } from "../components/StatusBadges";
import { useLanguage } from "../LanguageContext";
import { useTheme } from "../ThemeContext";
import ContactsTab from "./caregiver/ContactsTab";
import MedicinesTab from "./caregiver/MedicinesTab";
import OverviewTab from "./caregiver/OverviewTab";
import RulesTab from "./caregiver/RulesTab";
import SetupTab from "./caregiver/SetupTab";
import TimelineTab from "./caregiver/TimelineTab";
import TopicsTab from "./caregiver/TopicsTab";
import UpdatesTab from "./caregiver/UpdatesTab";
import VoiceGuardTab from "./caregiver/VoiceGuardTab";

const TABS = [
  { id: "overview", key: "overview", icon: LayoutDashboard },
  { id: "setup", key: "setup", icon: Sliders },
  { id: "medicines", key: "medicines", icon: Pill },
  { id: "contacts", key: "contacts", icon: Users },
  { id: "topics", key: "sensitiveAnswers", icon: MessageSquareQuote },
  { id: "rules", key: "rules", icon: ShieldCheck },
  { id: "voice", key: "voiceGuard", icon: Mic },
  { id: "timeline", key: "timeline", icon: History },
  { id: "updates", key: "updates", icon: RefreshCw },
];

export default function Caregiver() {
  const { t } = useLanguage();
  const { theme, toggleTheme } = useTheme();
  const [config, setConfig] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [updates, setUpdates] = useState(null);
  const [tab, setTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [checkingUpdates, setCheckingUpdates] = useState(false);
  const [acknowledging, setAcknowledging] = useState(null);
  const hashRef = useRef(null);
  const noticeTimer = useRef(null);

  const showNotice = useCallback((message) => {
    setNotice(message);
    if (noticeTimer.current) clearTimeout(noticeTimer.current);
    noticeTimer.current = setTimeout(() => setNotice(""), 5000);
  }, []);

  useEffect(
    () => () => {
      if (noticeTimer.current) clearTimeout(noticeTimer.current);
    },
    [],
  );

  const loadDashboard = useCallback(async () => {
    try {
      const data = await api.get("/api/dashboard");
      setDashboard(data);
      return data;
    } catch {
      return null;
    }
  }, []);

  const refreshAll = useCallback(async () => {
    setLoading(true);
    setError("");
    const [configResult, dashboardResult, updatesResult] = await Promise.allSettled([
      api.get("/api/config"),
      api.get("/api/dashboard"),
      api.get("/api/updates/check"),
    ]);
    if (configResult.status === "fulfilled") {
      setConfig(configResult.value);
      hashRef.current = configResult.value.config_hash;
    }
    if (dashboardResult.status === "fulfilled") setDashboard(dashboardResult.value);
    if (updatesResult.status === "fulfilled") setUpdates(updatesResult.value);
    if (
      configResult.status === "rejected" &&
      dashboardResult.status === "rejected" &&
      updatesResult.status === "rejected"
    ) {
      setError(t("offlineBanner"));
    }
    setLoading(false);
  }, [t]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // The caregiver and patient screens check for changed caregiver config each
  // ten minutes; this is the same local update channel described in README.
  useEffect(() => {
    const timer = setInterval(async () => {
      try {
        const version = await api.get("/api/version");
        if (hashRef.current && version.config_hash !== hashRef.current) {
          await refreshAll();
          showNotice(t("updateApplied"));
        }
      } catch {
        setError(t("offlineBanner"));
      }
    }, 10 * 60 * 1000);
    return () => clearInterval(timer);
  }, [refreshAll, showNotice, t]);

  const onSaved = useCallback(
    (nextConfig) => {
      if (nextConfig) {
        setConfig(nextConfig);
        hashRef.current = nextConfig.config_hash;
      }
      setError("");
      showNotice(t("saved"));
      loadDashboard();
    },
    [loadDashboard, showNotice, t],
  );

  const onVoiceHealth = useCallback(
    (health) => {
      if (!health) return;
      setConfig((current) => (current ? { ...current, voice_guard: health } : current));
      loadDashboard();
    },
    [loadDashboard],
  );

  const acknowledge = async (alertId) => {
    setAcknowledging(alertId);
    setError("");
    try {
      await api.post(`/api/alerts/${alertId}/ack`, {});
      await loadDashboard();
      showNotice(t("acknowledged"));
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setAcknowledging(null);
    }
  };

  const checkUpdates = async () => {
    setCheckingUpdates(true);
    setError("");
    try {
      const data = await api.get("/api/updates/check");
      setUpdates(data);
      showNotice(data.update_available ? t("updateAvailable") : t("upToDate"));
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setCheckingUpdates(false);
    }
  };

  const renderTab = () => {
    if (tab === "setup") {
      return <SetupTab config={config} onSaved={onSaved} />;
    }
    if (tab === "medicines") {
      return <MedicinesTab config={config} onSaved={onSaved} />;
    }
    if (tab === "contacts") {
      return <ContactsTab config={config} onSaved={onSaved} />;
    }
    if (tab === "topics") {
      return <TopicsTab config={config} onSaved={onSaved} />;
    }
    if (tab === "rules") {
      return <RulesTab config={config} onSaved={onSaved} />;
    }
    if (tab === "voice") {
      return <VoiceGuardTab config={config} onSaved={onSaved} onVoiceHealth={onVoiceHealth} />;
    }
    if (tab === "timeline") {
      return <TimelineTab dashboard={dashboard} />;
    }
    if (tab === "updates") {
      return (
        <UpdatesTab
          config={config}
          updates={updates}
          checking={checkingUpdates}
          onCheck={checkUpdates}
        />
      );
    }
    return (
      <OverviewTab
        dashboard={dashboard}
        config={config}
        acknowledging={acknowledging}
        onAck={acknowledge}
        onOpenTimeline={() => setTab("timeline")}
      />
    );
  };

  return (
    <div className="dashboard-shell">
      <header className="topbar">
        <Brand small />
        <div className="topbar-meta">
          <LlmBadge llm={config?.llm} />
          <VoiceBadge health={config?.voice_guard} />
          <UpdateBadge update={updates} />
          <button
            type="button"
            className="button small quiet"
            onClick={toggleTheme}
            aria-pressed={theme === "high-contrast"}
            aria-label={theme === "high-contrast" ? "Switch to calm light theme" : "Switch to high-contrast theme"}
          >
            {theme === "high-contrast" ? <Sun size={16} aria-hidden="true" /> : <Contrast size={16} aria-hidden="true" />}
            <span>{theme === "high-contrast" ? "Light" : "High contrast"}</span>
          </button>
          <LanguagePicker compact />
          <Link className="subtle-link" to="/test">
            {t("testMode")}
          </Link>
          <Link className="button small ghost" to="/">
            {t("backToPatient")}
          </Link>
        </div>
      </header>

      <div className="dashboard-body">
        <nav className="sidebar-nav" aria-label={t("caregiverTitle")}>
          {TABS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-tab ${tab === item.id ? "active" : ""}`}
                aria-current={tab === item.id ? "page" : undefined}
                onClick={() => setTab(item.id)}
              >
                <Icon size={18} aria-hidden="true" />
                <span>{t(item.key)}</span>
              </button>
            );
          })}
        </nav>

        <main className="dashboard-main">
          <ErrorBanner message={error} onRetry={refreshAll} />
          {loading && !config && !dashboard ? (
            <section className="panel stack-sm">
              <div className="skeleton skeleton-line" style={{ width: "40%" }} />
              <div className="skeleton skeleton-card" />
              <div className="skeleton skeleton-card" />
            </section>
          ) : (
            renderTab()
          )}
        </main>
      </div>

      {notice && (
        <div className="toast" role="status" aria-live="polite">
          <CheckCircle2 size={18} aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}
    </div>
  );
}

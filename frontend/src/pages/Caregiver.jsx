import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import Brand from "../components/Brand";
import ErrorBanner from "../components/ErrorBanner";
import LanguagePicker from "../components/LanguagePicker";
import { LlmBadge, UpdateBadge, VoiceBadge } from "../components/StatusBadges";
import { useLanguage } from "../LanguageContext";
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
  { id: "overview", key: "overview" },
  { id: "setup", key: "setup" },
  { id: "medicines", key: "medicines" },
  { id: "contacts", key: "contacts" },
  { id: "topics", key: "sensitiveAnswers" },
  { id: "rules", key: "rules" },
  { id: "voice", key: "voiceGuard" },
  { id: "timeline", key: "timeline" },
  { id: "updates", key: "updates" },
];

export default function Caregiver() {
  const { t } = useLanguage();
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
    <div className="caregiver-page">
      <header className="caregiver-header">
        <Brand />
        <div className="caregiver-header-actions">
          <LanguagePicker compact />
          <Link className="subtle-link" to="/">
            {t("backToPatient")}
          </Link>
        </div>
      </header>

      <section className="caregiver-hero">
        <div>
          <h1>{t("caregiverTitle")}</h1>
          <p>{t("caregiverSubtitle")}</p>
        </div>
        <div className="hero-badges">
          <LlmBadge llm={config?.llm} />
          <VoiceBadge health={config?.voice_guard} />
          <UpdateBadge update={updates} />
        </div>
      </section>

      <nav className="caregiver-nav" aria-label={t("caregiverTitle")}>
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={tab === item.id ? "active" : ""}
            aria-current={tab === item.id ? "page" : undefined}
            onClick={() => setTab(item.id)}
          >
            {t(item.key)}
          </button>
        ))}
      </nav>

      <main className="caregiver-main">
        {notice && <div className="notice-bar">{notice}</div>}
        <ErrorBanner message={error} onRetry={refreshAll} />
        {loading && !config && !dashboard ? (
          <section className="panel">
            <p className="empty-state">{t("loading")}</p>
          </section>
        ) : (
          renderTab()
        )}
      </main>
    </div>
  );
}

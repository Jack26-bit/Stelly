import { localizeAction } from "../../i18n";

export function speakerText(speaker, t) {
  if (speaker === "patient") return t("speakerPatient");
  if (speaker === "caregiver") return t("speakerCaregiver");
  if (speaker === "unknown") return t("speakerUnknown");
  return t("speakerUnverified");
}

export function describeAlert(alert, t) {
  const meta = alert.meta || {};
  if (alert.kind === "missed_dose") {
    return t("alertMissedDose", {
      medicine: meta.medicine || alert.message,
      time: meta.due || "",
    });
  }
  if (alert.kind === "sos") {
    return t("alertSos", { name: meta.contact || meta.name || "" });
  }
  if (alert.kind === "medical_alert") {
    return t("alertMedical");
  }
  if (alert.kind === "voice_drift") {
    return t("alertVoiceDrift");
  }
  if (alert.kind === "caregiver_alert") {
    return t("alertCaregiver");
  }
  return alert.message || t("alerts");
}

export function actionText(action, t) {
  return t(localizeAction(action));
}

export function confidencePercent(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return null;
  return `${Math.round(Number(value) * 100)}%`;
}

export function scoreValue(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toFixed(3);
}

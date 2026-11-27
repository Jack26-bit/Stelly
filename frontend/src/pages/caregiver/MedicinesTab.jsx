import { useState } from "react";
import { api } from "../../api";
import ErrorBanner from "../../components/ErrorBanner";
import { useLanguage } from "../../LanguageContext";

export default function MedicinesTab({ config, onSaved }) {
  const { t } = useLanguage();
  const [form, setForm] = useState({ name: "", time: "08:00", note: "" });
  const [busyId, setBusyId] = useState(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");

  if (!config) return null;
  const medicines = config.medicines || [];

  const add = async (event) => {
    event.preventDefault();
    if (!form.name.trim() || !form.time) {
      setError(t("requiredField"));
      return;
    }
    setAdding(true);
    setError("");
    try {
      const data = await api.post("/api/medicines", {
        name: form.name.trim(),
        time: form.time,
        note: form.note.trim(),
      });
      setForm({ name: "", time: "08:00", note: "" });
      onSaved?.(data.config);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setAdding(false);
    }
  };

  const setTaken = async (medicine, taken) => {
    setBusyId(medicine.id);
    setError("");
    try {
      const data = await api.patch(`/api/medicines/${medicine.id}`, { taken_today: taken });
      onSaved?.(data.config);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (medicine) => {
    if (!window.confirm(t("deleteMedicineConfirm", { name: medicine.name }))) return;
    setBusyId(medicine.id);
    setError("");
    try {
      const data = await api.del(`/api/medicines/${medicine.id}`);
      onSaved?.(data.config);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{t("medicines")}</h2>
          <p className="panel-intro">{t("medicinesIntro")}</p>
        </div>
      </div>

      <div className="stack-sm">
        {medicines.length === 0 ? (
          <p className="empty-state">{t("noMedicines")}</p>
        ) : (
          medicines.map((medicine) => (
            <div className="medicine-row" key={medicine.id}>
              <span className="medicine-time">{medicine.time}</span>
              <div>
                <p className="medicine-name">{medicine.name}</p>
                <p className="medicine-note">
                  {medicine.note || ""}
                  {medicine.note ? " · " : ""}
                  {medicine.taken_today ? t("takenToday") : t("notTakenToday")}
                </p>
              </div>
              <div className="row">
                <span className={`pill ${medicine.taken_today ? "good" : "warn"}`}>
                  {medicine.taken_today ? t("takenToday") : t("notTakenToday")}
                </span>
                <button
                  type="button"
                  className="button small ghost"
                  disabled={busyId === medicine.id}
                  onClick={() => setTaken(medicine, !medicine.taken_today)}
                >
                  {medicine.taken_today ? t("markNotTaken") : t("markTaken")}
                </button>
                <button
                  type="button"
                  className="button small subtle-danger"
                  disabled={busyId === medicine.id}
                  onClick={() => remove(medicine)}
                >
                  {t("delete")}
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      <hr className="divider" />

      <form onSubmit={add}>
        <h3>{t("addMedicine")}</h3>
        <div className="form-grid" style={{ marginTop: "0.6rem" }}>
          <div className="field">
            <label htmlFor="medicine-name">{t("medicineName")}</label>
            <input
              id="medicine-name"
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              maxLength={80}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="medicine-time">{t("medicineTime")}</label>
            <input
              id="medicine-time"
              type="time"
              value={form.time}
              onChange={(event) => setForm({ ...form, time: event.target.value })}
              required
            />
          </div>
          <div className="field span-two">
            <label htmlFor="medicine-note">{t("medicineNote")}</label>
            <input
              id="medicine-note"
              value={form.note}
              onChange={(event) => setForm({ ...form, note: event.target.value })}
              maxLength={120}
            />
          </div>
        </div>
        <ErrorBanner message={error} />
        <div className="form-actions">
          <button type="submit" className="button" disabled={adding}>
            {adding ? t("saving") : t("addMedicine")}
          </button>
        </div>
      </form>
    </section>
  );
}

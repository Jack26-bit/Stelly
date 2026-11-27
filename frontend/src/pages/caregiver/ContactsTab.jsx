import { useState } from "react";
import { api } from "../../api";
import ErrorBanner from "../../components/ErrorBanner";
import { useLanguage } from "../../LanguageContext";

const EMPTY = {
  name: "",
  relation: "Daughter",
  phone: "",
  aliases: "",
  is_primary: false,
};

export default function ContactsTab({ config, onSaved }) {
  const { t } = useLanguage();
  const [form, setForm] = useState(EMPTY);
  const [editingId, setEditingId] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  if (!config) return null;
  const contacts = config.contacts || [];

  const reset = () => {
    setForm(EMPTY);
    setEditingId(null);
    setError("");
  };

  const startEdit = (contact) => {
    setEditingId(contact.id);
    setError("");
    setForm({
      name: contact.name || "",
      relation: contact.relation || "",
      phone: contact.phone || "",
      aliases: contact.aliases || "",
      is_primary: Boolean(contact.is_primary),
    });
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!form.name.trim()) {
      setError(t("requiredField"));
      return;
    }
    setSaving(true);
    setError("");
    const body = {
      name: form.name.trim(),
      relation: form.relation.trim(),
      phone: form.phone.trim(),
      aliases: form.aliases.trim(),
    };
    try {
      const data = editingId
        ? await api.patch(`/api/contacts/${editingId}`, {
            ...body,
            ...(form.is_primary ? { is_primary: true } : {}),
          })
        : await api.post("/api/contacts", { ...body, is_primary: form.is_primary });
      onSaved?.(data.config);
      reset();
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setSaving(false);
    }
  };

  const makePrimary = async (contact) => {
    setBusyId(contact.id);
    setError("");
    try {
      const data = await api.patch(`/api/contacts/${contact.id}`, { is_primary: true });
      onSaved?.(data.config);
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (contact) => {
    if (!window.confirm(t("deleteContactConfirm", { name: contact.name }))) return;
    setBusyId(contact.id);
    setError("");
    try {
      const data = await api.del(`/api/contacts/${contact.id}`);
      onSaved?.(data.config);
      if (editingId === contact.id) reset();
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
          <h2>{t("contacts")}</h2>
          <p className="panel-intro">{t("contactsIntro")}</p>
        </div>
      </div>

      <div className="stack-sm">
        {contacts.length === 0 ? (
          <p className="empty-state">{t("noContacts")}</p>
        ) : (
          contacts.map((contact) => (
            <div className="item-card" key={contact.id}>
              <div className="row-between">
                <div>
                  <p className="item-title">
                    {contact.name}
                    {contact.is_primary && (
                      <span className="pill good" style={{ marginLeft: "0.45rem" }}>
                        {t("primaryContact")}
                      </span>
                    )}
                  </p>
                  <p className="item-meta">
                    {contact.relation} · {contact.phone || t("notAvailable")}
                  </p>
                </div>
              </div>
              {contact.aliases && (
                <p className="item-meta" style={{ marginTop: "0.25rem" }}>
                  {t("aliases")}: {contact.aliases}
                </p>
              )}
              <div className="item-actions">
                {!contact.is_primary && (
                  <button
                    type="button"
                    className="button small ghost"
                    disabled={busyId === contact.id}
                    onClick={() => makePrimary(contact)}
                  >
                    {t("makePrimary")}
                  </button>
                )}
                <button type="button" className="button small quiet" onClick={() => startEdit(contact)}>
                  {t("edit")}
                </button>
                <button
                  type="button"
                  className="button small subtle-danger"
                  disabled={busyId === contact.id}
                  onClick={() => remove(contact)}
                >
                  {t("delete")}
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      <hr className="divider" />

      <form onSubmit={submit}>
        <div className="row-between">
          <h3>{editingId ? t("editContact") : t("addContact")}</h3>
          {editingId && (
            <button type="button" className="button small quiet" onClick={reset}>
              {t("cancel")}
            </button>
          )}
        </div>
        <div className="form-grid" style={{ marginTop: "0.6rem" }}>
          <div className="field">
            <label htmlFor="contact-name">{t("contactName")}</label>
            <input
              id="contact-name"
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              maxLength={60}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="contact-relation">{t("relationLabel")}</label>
            <input
              id="contact-relation"
              value={form.relation}
              onChange={(event) => setForm({ ...form, relation: event.target.value })}
              maxLength={40}
            />
          </div>
          <div className="field">
            <label htmlFor="contact-phone">{t("phoneLabel")}</label>
            <input
              id="contact-phone"
              value={form.phone}
              onChange={(event) => setForm({ ...form, phone: event.target.value })}
              maxLength={30}
            />
          </div>
          <div className="field">
            <label htmlFor="contact-aliases">{t("aliases")}</label>
            <input
              id="contact-aliases"
              value={form.aliases}
              onChange={(event) => setForm({ ...form, aliases: event.target.value })}
              maxLength={200}
              placeholder={t("aliasesHint")}
            />
            <span className="field-hint">{t("aliasesHint")}</span>
          </div>
          <label className="row" style={{ gridColumn: "1 / -1" }}>
            <input
              type="checkbox"
              checked={form.is_primary}
              onChange={(event) => setForm({ ...form, is_primary: event.target.checked })}
            />
            <span>{t("primaryContact")}</span>
          </label>
        </div>
        <ErrorBanner message={error} />
        <div className="form-actions">
          <button type="submit" className="button" disabled={saving}>
            {saving ? t("saving") : editingId ? t("save") : t("add")}
          </button>
        </div>
      </form>
    </section>
  );
}

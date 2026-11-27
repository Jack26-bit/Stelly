import { useState } from "react";
import { api } from "../../api";
import ErrorBanner from "../../components/ErrorBanner";
import { useLanguage } from "../../LanguageContext";

const LANGS = [
  { code: "en-IN", key: "english" },
  { code: "hi-IN", key: "hindi" },
  { code: "kn-IN", key: "kannada" },
  { code: "ta-IN", key: "tamil" },
];

const EMPTY = {
  question: "",
  keywords: "",
  answers: { "en-IN": "", "hi-IN": "", "kn-IN": "", "ta-IN": "" },
};

export default function TopicsTab({ config, onSaved }) {
  const { t } = useLanguage();
  const [form, setForm] = useState(EMPTY);
  const [editingId, setEditingId] = useState(null);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  if (!config) return null;
  const topics = config.sensitive_topics || [];

  const reset = () => {
    setForm(EMPTY);
    setEditingId(null);
    setError("");
  };

  const startEdit = (topic) => {
    setEditingId(topic.id);
    setError("");
    setForm({
      question: topic.question || "",
      keywords: topic.keywords || "",
      answers: {
        "en-IN": topic.answers?.["en-IN"] || "",
        "hi-IN": topic.answers?.["hi-IN"] || "",
        "kn-IN": topic.answers?.["kn-IN"] || "",
        "ta-IN": topic.answers?.["ta-IN"] || "",
      },
    });
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!form.question.trim()) {
      setError(t("requiredField"));
      return;
    }
    if (!form.answers["en-IN"].trim()) {
      setError(t("englishAnswerRequired"));
      return;
    }
    setSaving(true);
    setError("");
    const answers = Object.fromEntries(
      Object.entries(form.answers)
        .map(([code, text]) => [code, text.trim()])
        .filter(([, text]) => text),
    );
    const body = {
      question: form.question.trim(),
      keywords: form.keywords.trim(),
      answers,
    };
    try {
      const data = editingId
        ? await api.patch(`/api/topics/${editingId}`, body)
        : await api.post("/api/topics", body);
      onSaved?.(data.config);
      reset();
    } catch (cause) {
      setError(cause.message || t("errorTitle"));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (topic) => {
    if (!window.confirm(t("deleteTopicConfirm"))) return;
    setBusyId(topic.id);
    setError("");
    try {
      const data = await api.del(`/api/topics/${topic.id}`);
      onSaved?.(data.config);
      if (editingId === topic.id) reset();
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
          <h2>{t("sensitiveAnswers")}</h2>
          <p className="panel-intro">{t("topicsIntro")}</p>
        </div>
      </div>

      <div className="stack-sm">
        {topics.length === 0 ? (
          <p className="empty-state">{t("noTopics")}</p>
        ) : (
          topics.map((topic) => (
            <div className="item-card" key={topic.id}>
              <p className="item-title">{topic.question}</p>
              <p className="item-meta">
                {t("keywords")}: {topic.keywords || t("notAvailable")}
              </p>
              <div className="answer-grid" style={{ marginTop: "0.45rem" }}>
                {LANGS.map((lang) => (
                  <div className="topic-answer" key={lang.code}>
                    <strong>{t(lang.key)}</strong>
                    {topic.answers?.[lang.code] || t("notAvailable")}
                  </div>
                ))}
              </div>
              <div className="item-actions">
                <button type="button" className="button small quiet" onClick={() => startEdit(topic)}>
                  {t("edit")}
                </button>
                <button
                  type="button"
                  className="button small subtle-danger"
                  disabled={busyId === topic.id}
                  onClick={() => remove(topic)}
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
          <h3>{editingId ? t("edit") : t("addTopic")}</h3>
          {editingId && (
            <button type="button" className="button small quiet" onClick={reset}>
              {t("cancel")}
            </button>
          )}
        </div>
        <div className="form-grid" style={{ marginTop: "0.6rem" }}>
          <div className="field">
            <label htmlFor="topic-question">{t("topicQuestion")}</label>
            <input
              id="topic-question"
              value={form.question}
              onChange={(event) => setForm({ ...form, question: event.target.value })}
              maxLength={200}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="topic-keywords">{t("keywords")}</label>
            <input
              id="topic-keywords"
              value={form.keywords}
              onChange={(event) => setForm({ ...form, keywords: event.target.value })}
              maxLength={300}
              placeholder={t("keywordsHint")}
            />
            <span className="field-hint">{t("keywordsHint")}</span>
          </div>
          {LANGS.map((lang) => (
            <div className="field" key={lang.code}>
              <label htmlFor={`topic-answer-${lang.code}`}>
                {t("answerLanguage", { language: t(lang.key) })}
                {lang.code === "en-IN" ? " *" : ""}
              </label>
              <textarea
                id={`topic-answer-${lang.code}`}
                value={form.answers[lang.code]}
                onChange={(event) =>
                  setForm({
                    ...form,
                    answers: { ...form.answers, [lang.code]: event.target.value },
                  })
                }
                rows={3}
              />
            </div>
          ))}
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

import { useEffect, useRef } from "react";
import { CheckCircle2, Mic, Square } from "lucide-react";
import { useLanguage } from "../LanguageContext";
import { useMediaClip } from "../useMediaClip";

export default function ClipRecorder({ onClipChange, disabled = false }) {
  const { t } = useLanguage();
  const { recording, clip, seconds, level, error, start, stop } = useMediaClip();
  const callback = useRef(onClipChange);
  callback.current = onClipChange;

  useEffect(() => {
    if (clip) callback.current?.(clip);
  }, [clip]);

  return (
    <div className={`clip-recorder ${clip ? "has-clip" : ""}`}>
      {!recording ? (
        <button
          type="button"
          className="button small quiet"
          disabled={disabled}
          onClick={start}
        >
          <Mic size={16} aria-hidden="true" />
          <span>{clip ? t("rerecord") : t("recordPhrase")}</span>
        </button>
      ) : (
        <div className="row">
          <button type="button" className="button small danger" onClick={stop}>
            <Square size={14} aria-hidden="true" />
            <span>
              {t("stopRecording")} · {seconds}s
            </span>
          </button>
          <div className="level-meter" aria-label="Microphone input level">
            <div className="level-meter-fill" style={{ width: `${Math.round(level * 100)}%` }} />
          </div>
        </div>
      )}
      {clip && (
        <span className="clip-ready">
          <CheckCircle2 size={16} aria-hidden="true" />
          {t("clipReady")} <audio controls src={clip} />
        </span>
      )}
      {error && (
        <span className="field-error">
          {error === "mic_denied"
            ? t("micDenied")
            : error === "mic_unsupported"
              ? t("micUnsupported")
              : t("micError")}
        </span>
      )}
    </div>
  );
}

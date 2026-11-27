import { useEffect, useRef } from "react";
import { useLanguage } from "../LanguageContext";
import { useMediaClip } from "../useMediaClip";

export default function ClipRecorder({ onClipChange, disabled = false }) {
  const { t } = useLanguage();
  const { recording, clip, seconds, error, start, stop } = useMediaClip();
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
          className="button small record-button"
          disabled={disabled}
          onClick={start}
        >
          <span className={`record-dot ${clip ? "ready" : ""}`} aria-hidden="true" />
          {clip ? t("rerecord") : t("recordPhrase")}
        </button>
      ) : (
        <button type="button" className="button small danger" onClick={stop}>
          ■ {t("stopRecording")} · {seconds}s
        </button>
      )}
      {clip && (
        <span className="clip-ready">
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

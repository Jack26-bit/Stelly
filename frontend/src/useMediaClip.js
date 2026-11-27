import { useCallback, useEffect, useRef, useState } from "react";
import { blobToDataUrl } from "./api";

const MAX_MS = 12000;

function stopTracks(stream) {
  try {
    stream?.getTracks().forEach((track) => track.stop());
  } catch {
    // ignore
  }
}

/** A small MediaRecorder helper used by the caregiver enrollment form. */
export function useMediaClip() {
  const [recording, setRecording] = useState(false);
  const [clip, setClip] = useState(null);
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState("");
  const session = useRef(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      const state = session.current;
      session.current = null;
      if (state) {
        for (const timer of state.timers) clearTimeout(timer);
        try {
          if (state.recorder && state.recorder.state !== "inactive") state.recorder.stop();
        } catch {
          // ignore
        }
        stopTracks(state.stream);
      }
    };
  }, []);

  const reset = useCallback(() => {
    setClip(null);
    setError("");
    setSeconds(0);
  }, []);

  const cleanup = useCallback((state) => {
    for (const timer of state.timers) clearTimeout(timer);
    state.timers = [];
    if (state.raf) cancelAnimationFrame(state.raf);
    state.raf = null;
    try {
      if (state.ctx && state.ctx.state !== "closed") state.ctx.close();
    } catch {
      // ignore
    }
    stopTracks(state.stream);
    if (session.current === state) session.current = null;
    if (mounted.current) {
      setRecording(false);
      setSeconds(0);
      setLevel(0);
    }
  }, []);

  const start = useCallback(async () => {
    if (session.current) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("mic_unsupported");
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (cause) {
      setError(cause?.name === "NotAllowedError" ? "mic_denied" : "mic_error");
      return;
    }
    if (typeof MediaRecorder === "undefined") {
      stopTracks(stream);
      setError("mic_unsupported");
      return;
    }
    const chunks = [];
    let recorder;
    try {
      recorder = new MediaRecorder(stream);
    } catch {
      stopTracks(stream);
      setError("mic_error");
      return;
    }
    const state = {
      stream,
      recorder,
      chunks,
      timers: [],
      done: false,
      type: recorder.mimeType || "audio/webm",
    };
    session.current = state;
    setClip(null);
    setError("");
    setSeconds(0);

    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) chunks.push(event.data);
    };
    recorder.onstop = async () => {
      if (state.done) return;
      state.done = true;
      cleanup(state);
      if (!chunks.length) {
        if (mounted.current) setError("mic_error");
        return;
      }
      try {
        const dataUrl = await blobToDataUrl(new Blob(chunks, { type: state.type }));
        if (mounted.current) setClip(dataUrl);
      } catch {
        if (mounted.current) setError("mic_error");
      }
    };

    try {
      recorder.start(250);
    } catch {
      cleanup(state);
      setError("mic_error");
      return;
    }
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (AudioContext) {
        state.ctx = new AudioContext();
        const src = state.ctx.createMediaStreamSource(stream);
        const analyser = state.ctx.createAnalyser();
        analyser.fftSize = 256;
        src.connect(analyser);
        const buf = new Uint8Array(analyser.fftSize);
        const tick = () => {
          if (state.done || !mounted.current) return;
          analyser.getByteTimeDomainData(buf);
          let sum = 0;
          for (const v of buf) {
            const d = (v - 128) / 128;
            sum += d * d;
          }
          setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 4));
          state.raf = requestAnimationFrame(tick);
        };
        state.raf = requestAnimationFrame(tick);
      }
    } catch {
      // meter is optional
    }

    setRecording(true);
    state.timers.push(
      setInterval(() => {
        if (mounted.current) setSeconds((value) => value + 1);
      }, 1000),
    );
    state.timers.push(
      setTimeout(() => {
        if (state.recorder.state !== "inactive") {
          try {
            state.recorder.stop();
          } catch {
            cleanup(state);
          }
        }
      }, MAX_MS),
    );
  }, [cleanup]);

  const stop = useCallback(() => {
    const state = session.current;
    if (!state) return;
    try {
      if (state.recorder.state !== "inactive") state.recorder.stop();
    } catch {
      cleanup(state);
    }
  }, [cleanup]);

  return { recording, clip, seconds, level, error, start, stop, reset };
}

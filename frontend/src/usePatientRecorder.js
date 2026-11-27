import { useCallback, useEffect, useRef, useState } from "react";
import { blobToDataUrl } from "./api";
import { SPEECH_CODES } from "./i18n";

const SILENCE_MS = 6000;
const MAX_MS = 15000;
const RMS_THRESHOLD = 0.014;

function clearState(state) {
  if (!state) return;
  for (const timer of state.timers) clearTimeout(timer);
  state.timers = [];
  for (const interval of state.intervals || []) clearInterval(interval);
  state.intervals = [];
  if (state.raf) cancelAnimationFrame(state.raf);
  state.raf = null;
  try {
    if (state.sr) state.sr.abort();
  } catch {
    // ignore
  }
  try {
    if (state.stream) state.stream.getTracks().forEach((track) => track.stop());
  } catch {
    // ignore
  }
  try {
    if (state.ctx && state.ctx.state !== "closed") state.ctx.close();
  } catch {
    // ignore
  }
}

/**
 * Records microphone audio and asks the browser for a transcript at the same
 * time. If the patient is silent for six seconds, Stelly stops and says a
 * reassuring timeout line instead of guessing.
 */
export function usePatientRecorder({
  language,
  onUtterance,
  onTimeout,
  onError,
  onUnsupported,
}) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [interim, setInterim] = useState("");
  const session = useRef(null);
  const startingRef = useRef(false);
  const callbacks = useRef({});
  const mounted = useRef(true);

  callbacks.current = { onUtterance, onTimeout, onError, onUnsupported };

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      const state = session.current;
      session.current = null;
      clearState(state);
    };
  }, []);

  const finalize = useCallback(async (state) => {
    if (state.finalized) return;
    state.finalized = true;
    clearState(state);
    if (session.current === state) session.current = null;
    if (mounted.current) {
      setRecording(false);
      setElapsed(0);
      setInterim("");
    }
    const transcript = (state.transcript || state.interim || "").trim();
    if (state.reason === "error") {
      callbacks.current.onError?.(state.detail || "mic");
      return;
    }
    if (!transcript) {
      callbacks.current.onTimeout?.();
      return;
    }
    let audio = null;
    if (state.chunks.length) {
      try {
        const type = state.mimeType || "audio/webm";
        const blob = new Blob(state.chunks, { type });
        audio = await blobToDataUrl(blob);
      } catch {
        audio = null;
      }
    }
    callbacks.current.onUtterance?.({
      transcript,
      confidence: state.confidence,
      audio,
    });
  }, []);

  const requestStop = useCallback(
    (reason, detail = null) => {
      const state = session.current;
      if (!state || state.done) return;
      state.done = true;
      state.reason = reason;
      state.detail = detail;
      for (const timer of state.timers) clearTimeout(timer);
      state.timers = [];
      for (const interval of state.intervals || []) clearInterval(interval);
      state.intervals = [];
      if (state.raf) cancelAnimationFrame(state.raf);
      state.raf = null;
      try {
        if (state.sr) state.sr.abort();
      } catch {
        // ignore
      }
      if (state.mr && state.mr.state !== "inactive") {
        try {
          state.mr.stop();
          const fallbackTimer = setTimeout(() => finalize(state), 500);
          state.timers.push(fallbackTimer);
        } catch {
          finalize(state);
        }
      } else {
        finalize(state);
      }
    },
    [finalize],
  );

  const start = useCallback(async () => {
    if (session.current || startingRef.current) return false;
    if (typeof window === "undefined") return false;
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      callbacks.current.onUnsupported?.();
      return false;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      callbacks.current.onError?.("mic_unsupported");
      return false;
    }

    startingRef.current = true;
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
    } catch (error) {
      startingRef.current = false;
      const denied = ["NotAllowedError", "SecurityError", "PermissionDeniedError"].includes(
        error?.name,
      );
      callbacks.current.onError?.(denied ? "mic_denied" : "mic_error");
      return false;
    }
    startingRef.current = false;

    if (!mounted.current) {
      stream.getTracks().forEach((track) => track.stop());
      return false;
    }

    const state = {
      stream,
      chunks: [],
      transcript: "",
      interim: "",
      confidence: null,
      done: false,
      finalized: false,
      reason: null,
      detail: null,
      timers: [],
      intervals: [],
      mr: null,
      sr: null,
      ctx: null,
      raf: null,
      mimeType: "",
      lastSoundAt: performance.now(),
      finalizedAt: null,
    };
    session.current = state;

    if (typeof MediaRecorder !== "undefined") {
      try {
        state.mr = new MediaRecorder(stream);
        state.mimeType = state.mr.mimeType || "audio/webm";
        state.mr.ondataavailable = (event) => {
          if (event.data && event.data.size > 0) state.chunks.push(event.data);
        };
        state.mr.onstop = () => finalize(state);
        state.mr.start(250);
      } catch {
        state.mr = null;
      }
    }

    // A tiny analyser drives the six-second silence rule.
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (AudioContext) {
        state.ctx = new AudioContext();
        const source = state.ctx.createMediaStreamSource(stream);
        const analyser = state.ctx.createAnalyser();
        analyser.fftSize = 1024;
        source.connect(analyser);
        const samples = new Uint8Array(analyser.fftSize);
        const monitor = () => {
          if (state.done) return;
          analyser.getByteTimeDomainData(samples);
          let sum = 0;
          for (const sample of samples) {
            const value = (sample - 128) / 128;
            sum += value * value;
          }
          const rms = Math.sqrt(sum / samples.length);
          const now = performance.now();
          if (rms >= RMS_THRESHOLD) state.lastSoundAt = now;
          if (now - state.lastSoundAt >= SILENCE_MS) {
            requestStop("timeout");
            return;
          }
          state.raf = requestAnimationFrame(monitor);
        };
        state.raf = requestAnimationFrame(monitor);
      }
    } catch {
      // The max-duration timer still protects the flow.
    }

    const recognition = new Recognition();
    state.sr = recognition;
    recognition.lang = SPEECH_CODES[language] || "en-IN";
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      let finalText = "";
      let interimText = "";
      let confidence = null;
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index];
        const alternative = result[0];
        if (result.isFinal) {
          finalText += ` ${alternative.transcript || ""}`;
          if (typeof alternative.confidence === "number" && alternative.confidence > 0) {
            confidence = alternative.confidence;
          }
        } else {
          interimText += ` ${alternative.transcript || ""}`;
        }
      }
      if (finalText.trim()) {
        state.transcript = `${state.transcript} ${finalText}`.trim();
        if (confidence !== null) state.confidence = confidence;
        if (mounted.current) setInterim(state.transcript);
        requestStop("result");
      } else if (interimText.trim()) {
        state.interim = interimText.trim();
        if (mounted.current) setInterim(state.interim);
      }
    };

    recognition.onerror = (event) => {
      if (event.error === "aborted") return;
      if (event.error === "no-speech") {
        requestStop("timeout");
        return;
      }
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        requestStop("error", "mic_denied");
        return;
      }
      requestStop("error", event.error || "mic_error");
    };

    recognition.onend = () => {
      if (state.done) return;
      if (state.transcript || state.interim) requestStop("result");
      else requestStop("timeout");
    };

    try {
      recognition.start();
    } catch {
      requestStop("error", "mic_error");
      return false;
    }

    if (mounted.current) {
      setRecording(true);
      setElapsed(0);
      setInterim("");
    }
    state.intervals.push(
      setInterval(() => {
        if (mounted.current) setElapsed((value) => value + 1);
      }, 1000),
    );
    state.timers.push(
      setTimeout(() => {
        if (state.transcript || state.interim) requestStop("result");
        else requestStop("timeout");
      }, MAX_MS),
    );
    return true;
  }, [finalize, language, requestStop]);

  const stop = useCallback(() => {
    const state = session.current;
    if (!state) return;
    if (state.transcript || state.interim) requestStop("result");
    else requestStop("timeout");
  }, [requestStop]);

  return { recording, elapsed, interim, start, stop };
}

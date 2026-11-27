"""Voice Guard: denoise, embed, compare and adapt.

Raw audio is written only to a TemporaryDirectory, converted with ffmpeg to
16 kHz mono WAV, and deleted before the request returns. Only normalized
embeddings are stored in SQLite.

Heavy ML imports are lazy. If torch/resemblyzer/ffmpeg are unavailable the
rest of Stelly keeps working; voice_label becomes "unavailable".
"""
from __future__ import annotations

import base64
import binascii
import json
import logging
import math
import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import Any

from .config import Settings
from .database import Database
from .repository import (
    create_alert,
    get_voice_profile_row,
    parse_embeddings,
    setting_bool,
    setting_float,
)
from .timeutils import parse_iso, utc_iso

logger = logging.getLogger("stelly.voice_guard")

MAX_AUDIO_BYTES = 12 * 1024 * 1024
MIN_CLIP_SECONDS = 1.0
MAX_CLIP_SECONDS = 15.0


class VoiceGuardError(Exception):
    pass


class VoiceGuardUnavailable(VoiceGuardError):
    pass


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(left, right))
    norm_left = math.sqrt(sum(float(a) * float(a) for a in left))
    norm_right = math.sqrt(sum(float(b) * float(b) for b in right))
    if not norm_left or not norm_right:
        return 0.0
    return dot / (norm_left * norm_right)


def normalized_mean(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return []
    length = min(len(v) for v in vectors)
    mean = [sum(v[i] for v in vectors) / len(vectors) for i in range(length)]
    norm = math.sqrt(sum(value * value for value in mean)) or 1.0
    return [value / norm for value in mean]


def adaptive_update(current: list[float], observed: list[float], alpha: float = 0.04) -> list[float]:
    """Slow EMA. Returns a normalized profile vector."""
    if not current:
        return observed
    if len(current) != len(observed):
        return current
    mixed = [(1.0 - alpha) * float(c) + alpha * float(o) for c, o in zip(current, observed)]
    norm = math.sqrt(sum(value * value for value in mixed)) or 1.0
    return [value / norm for value in mixed]


class VoiceGuard:
    def __init__(self, db: Database, settings: Settings):
        self.db = db
        self.settings = settings
        self._model = None
        self._model_state = "not_loaded"
        self._model_error: str | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ state
    @property
    def enabled(self) -> bool:
        return setting_bool(self.db, "voice_guard_enabled", self.settings.voice_guard_enabled)

    @property
    def threshold(self) -> float:
        return setting_float(self.db, "voice_match_threshold", self.settings.voice_match_threshold)

    @property
    def uncertain_threshold(self) -> float:
        return setting_float(
            self.db, "voice_uncertain_threshold", self.settings.voice_uncertain_threshold
        )

    def set_enabled(self, enabled: bool) -> dict:
        self.db.set_setting("voice_guard_enabled", "true" if enabled else "false")
        return self.health()

    def _load_model(self):
        if self._model_state == "ready" and self._model is not None:
            return self._model
        if self._model_state == "unavailable":
            raise VoiceGuardUnavailable(self._model_error or "Voice Guard model unavailable")
        if not self.enabled:
            raise VoiceGuardUnavailable("Voice Guard is off")
        with self._lock:
            if self._model_state == "ready" and self._model is not None:
                return self._model
            try:
                # Lazy imports keep app startup and typed-only use fast.
                import torch  # noqa: F401
                from resemblyzer import VoiceEncoder

                self._model = VoiceEncoder("cpu")
                self._model_state = "ready"
                self._model_error = None
                logger.info("Voice Guard model loaded on CPU")
            except Exception as exc:  # broad: model must never crash the app
                self._model_state = "unavailable"
                self._model_error = f"{type(exc).__name__}: {exc}"
                logger.warning("Voice Guard unavailable: %s", self._model_error)
                raise VoiceGuardUnavailable(self._model_error) from exc
        return self._model

    # ------------------------------------------------------------------ audio
    @staticmethod
    def _decode_data_url(audio: str) -> tuple[bytes, str]:
        if not audio or not isinstance(audio, str):
            raise VoiceGuardError("No audio was supplied")
        header = ""
        payload = audio
        if audio.startswith("data:"):
            try:
                header, payload = audio.split(",", 1)
            except ValueError as exc:
                raise VoiceGuardError("Malformed audio data URL") from exc
        try:
            raw = base64.b64decode(payload, validate=False)
        except (binascii.Error, ValueError) as exc:
            raise VoiceGuardError("Audio was not valid base64") from exc
        if not raw:
            raise VoiceGuardError("Audio clip was empty")
        if len(raw) > MAX_AUDIO_BYTES:
            raise VoiceGuardError("Audio clip is too large")
        extension = ".webm"
        lowered = header.lower()
        for mime, suffix in (
            ("audio/wav", ".wav"), ("audio/x-wav", ".wav"), ("audio/wave", ".wav"),
            ("audio/ogg", ".ogg"), ("audio/mp4", ".m4a"), ("audio/mpeg", ".mp3"),
            ("audio/webm", ".webm"),
        ):
            if mime in lowered:
                extension = suffix
                break
        return raw, extension

    @staticmethod
    def _convert_to_wav(raw: bytes, extension: str, folder: Path) -> tuple[Path, Path]:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise VoiceGuardUnavailable("ffmpeg is not installed")
        raw_path = folder / f"upload{extension}"
        wav_path = folder / "clean16k.wav"
        raw_path.write_bytes(raw)
        command = [
            ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(raw_path), "-ac", "1", "-ar", "16000",
            "-acodec", "pcm_s16le", str(wav_path),
        ]
        try:
            completed = subprocess.run(command, capture_output=True, timeout=45, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise VoiceGuardError(f"ffmpeg could not decode this clip: {exc}") from exc
        finally:
            # The original browser audio is deleted immediately; only the
            # temporary WAV survives until embedding completes.
            try:
                raw_path.unlink(missing_ok=True)
            except OSError:
                pass
        if completed.returncode != 0 or not wav_path.exists():
            detail = (completed.stderr or b"").decode("utf-8", "ignore")[:200]
            raise VoiceGuardError(f"ffmpeg failed to decode audio: {detail}")
        return raw_path, wav_path

    @staticmethod
    def _read_wav(path: Path):
        import numpy as np

        with wave.open(str(path), "rb") as wav_file:
            channels = wav_file.getnchannels()
            width = wav_file.getsampwidth()
            rate = wav_file.getframerate()
            frames = wav_file.readframes(wav_file.getnframes())
        if width != 2:
            raise VoiceGuardError("Expected 16-bit WAV from ffmpeg")
        samples = np.frombuffer(frames, dtype=np.int16).astype("float32") / 32768.0
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        duration = len(samples) / float(rate or 16000)
        return samples, rate, duration

    def _embed_clip(self, raw: bytes, extension: str) -> dict:
        import numpy as np

        with tempfile.TemporaryDirectory(prefix="stelly-audio-") as temp:
            folder = Path(temp)
            _, wav_path = self._convert_to_wav(raw, extension, folder)
            audio, rate, duration = self._read_wav(wav_path)
            if len(audio) < rate * 0.35:
                raise VoiceGuardError("Clip is too short")
            if duration > MAX_CLIP_SECONDS:
                raise VoiceGuardError("Clip is too long; keep it under 15 seconds")
            clipped_fraction = float(np.mean(np.abs(audio) > 0.985))
            rms = float(np.sqrt(np.mean(audio * audio))) if len(audio) else 0.0
            denoised = False
            clean = audio
            try:
                import noisereduce as nr

                clean = nr.reduce_noise(y=audio, sr=rate, stationary=False, prop_decrease=0.72)
                denoised = True
            except Exception as exc:  # denoise is an enhancement, not a gate
                logger.warning("Denoise skipped: %s", exc)
            if isinstance(clean, tuple):
                clean = clean[0]
            clean = np.asarray(clean, dtype="float32")
            if float(np.max(np.abs(clean))) > 1.0:
                clean = clean / 32768.0
            try:
                from resemblyzer import preprocess_wav

                model = self._load_model()
                prepared = preprocess_wav(clean, source_sr=rate)
                embedding = model.embed_utterance(prepared)
                vector = [float(x) for x in embedding]
            except VoiceGuardUnavailable:
                raise
            except Exception as exc:
                raise VoiceGuardError(f"Speaker embedding failed: {exc}") from exc
            reliable = duration >= MIN_CLIP_SECONDS and clipped_fraction <= 0.055 and rms >= 0.004
            return {
                "embedding": vector,
                "duration_seconds": round(duration, 2),
                "denoised": denoised,
                "clipped_fraction": round(clipped_fraction, 3),
                "rms": round(rms, 4),
                "reliable": reliable,
            }

    # ------------------------------------------------------------------ match
    def process_audio(self, audio: str, transcript: str = "") -> dict:
        if not self.enabled:
            return self._result("disabled", reason="Voice Guard is switched off", available=False)
        profiles = parse_embeddings(self.db)
        try:
            raw, extension = self._decode_data_url(audio)
            measured = self._embed_clip(raw, extension)
        except VoiceGuardUnavailable as exc:
            return self._result(
                "unavailable", reason=str(exc), available=False
            )
        except VoiceGuardError as exc:
            return self._result("unknown", reason=f"Audio could not be analysed: {exc}", available=True)
        if not profiles:
            return self._result(
                "unverified",
                reason="No voice profile is enrolled yet",
                available=False,
                quality=self._quality(measured),
                extra={"embedding_ready": True},
            )

        best_speaker = None
        best_score = -1.0
        for speaker, profile in profiles.items():
            score = cosine_similarity(measured["embedding"], profile)
            if score > best_score:
                best_speaker = speaker
                best_score = score
        best_score = round(max(0.0, min(1.0, best_score)), 3)
        threshold = self.threshold
        uncertain_threshold = min(self.uncertain_threshold, threshold)
        uncertain = False
        if best_score >= threshold:
            label = best_speaker or "unknown"
        elif best_score >= uncertain_threshold:
            label = best_speaker or "unknown"
            uncertain = True
        else:
            label = "unknown"

        quality = self._quality(measured)
        if not quality["reliable"] and label == "patient":
            uncertain = True

        self.db.execute(
            """INSERT INTO voice_matches(created_at, speaker, score, label, source)
               VALUES(?, ?, ?, ?, ?)""",
            (utc_iso(), best_speaker or "unknown", best_score, label, "interaction"),
        )

        if (
            label == "patient"
            and not uncertain
            and best_score > 0.85
            and quality["reliable"]
            and profiles.get("patient")
        ):
            updated = adaptive_update(profiles["patient"], measured["embedding"], alpha=0.04)
            self.db.execute(
                "UPDATE voice_profiles SET embedding_json = ?, updated_at = ? WHERE speaker = 'patient'",
                (json.dumps(updated), utc_iso()),
            )
            drift = self.compute_drift("patient")
            if drift.get("drift"):
                self._raise_drift_alert(drift)

        reason = "matched"
        if uncertain:
            reason = "uncertain band — ask the patient to confirm"
        elif label == "unknown":
            reason = "below the uncertain threshold"
        return self._result(
            label,
            reason=reason,
            available=True,
            score=best_score,
            best_speaker=best_speaker,
            uncertain=uncertain,
            quality=quality,
            extra={"denoised": measured["denoised"]},
        )

    def _quality(self, measured: dict) -> dict:
        return {
            "reliable": bool(measured.get("reliable")),
            "duration_seconds": measured.get("duration_seconds"),
            "denoised": bool(measured.get("denoised")),
            "clipped_fraction": measured.get("clipped_fraction"),
            "rms": measured.get("rms"),
        }

    def _result(
        self,
        label: str,
        *,
        reason: str,
        available: bool,
        score: float | None = None,
        best_speaker: str | None = None,
        uncertain: bool = False,
        quality: dict | None = None,
        extra: dict | None = None,
    ) -> dict:
        result = {
            "label": label,
            "score": score,
            "best_speaker": best_speaker,
            "uncertain": uncertain,
            "reason": reason,
            "available": available,
            "threshold": self.threshold,
            "uncertain_threshold": self.uncertain_threshold,
            "quality": quality or {},
        }
        result.update(extra or {})
        return result

    # ------------------------------------------------------------------ enroll
    def enroll(self, speaker: str, clips: list[str]) -> dict:
        if speaker not in {"patient", "caregiver"}:
            raise VoiceGuardError("Speaker must be patient or caregiver")
        if not self.enabled:
            raise VoiceGuardUnavailable("Voice Guard is off. Enable it before enrolling.")
        if not clips:
            raise VoiceGuardError("At least one clip is required")
        if len(clips) != 3:
            raise VoiceGuardError("Voice enrollment needs exactly 3 short phrases")
        self._load_model()
        embeddings = []
        durations = []
        for index, clip in enumerate(clips, start=1):
            try:
                raw, extension = self._decode_data_url(clip)
                measured = self._embed_clip(raw, extension)
                if measured["duration_seconds"] < MIN_CLIP_SECONDS:
                    raise VoiceGuardError(f"Phrase {index} was shorter than one second")
                embeddings.append(measured["embedding"])
                durations.append(measured["duration_seconds"])
            except VoiceGuardError:
                raise
            except Exception as exc:
                raise VoiceGuardError(f"Phrase {index} could not be processed: {exc}") from exc
        mean = normalized_mean(embeddings)
        now = utc_iso()
        existing = get_voice_profile_row(self.db, speaker)
        self.db.execute(
            """INSERT INTO voice_profiles(speaker, embedding_json, sample_count, source, created_at, updated_at)
               VALUES(?, ?, ?, ?, ?, ?)
               ON CONFLICT(speaker) DO UPDATE SET
                 embedding_json = excluded.embedding_json,
                 sample_count = excluded.sample_count,
                 source = excluded.source,
                 created_at = excluded.created_at,
                 updated_at = excluded.updated_at""",
            (speaker, json.dumps(mean), len(embeddings), "caregiver_enrollment", now, now),
        )
        # Re-enrollment starts a fresh drift baseline.
        self.db.execute(
            "DELETE FROM voice_matches WHERE label = ?", (speaker,)
        )
        self.db.execute(
            "UPDATE alerts SET acknowledged = 1 WHERE kind = 'voice_drift'"
        )
        return {
            "speaker": speaker,
            "sample_count": len(embeddings),
            "duration_total_seconds": round(sum(durations), 1),
            "re_enrolled": bool(existing),
            "updated_at": now,
            "privacy": "Only the averaged embedding was stored. Raw audio was deleted.",
        }

    def delete_profile(self, speaker: str) -> bool:
        if speaker not in {"patient", "caregiver"}:
            return False
        existing = get_voice_profile_row(self.db, speaker)
        if not existing:
            return False
        self.db.execute("DELETE FROM voice_profiles WHERE speaker = ?", (speaker,))
        self.db.execute("DELETE FROM voice_matches WHERE label = ?", (speaker,))
        return True

    # ------------------------------------------------------------------ drift
    def compute_drift(self, speaker: str = "patient") -> dict:
        rows = self.db.query(
            """SELECT created_at, score FROM voice_matches
               WHERE label = ? ORDER BY created_at ASC""",
            (speaker,),
        )
        parsed = [(parse_iso(row["created_at"]), float(row["score"])) for row in rows]
        parsed = [(dt, score) for dt, score in parsed if dt is not None]
        if len(parsed) < 4:
            return {
                "status": "collecting",
                "drift": False,
                "first_week_mean": None,
                "recent_mean": None,
                "delta": None,
                "samples": len(parsed),
                "message": "Not enough match history yet.",
            }
        start = parsed[0][0]
        first_week = [score for dt, score in parsed if dt < start.replace(microsecond=0)]
        # The first window is the seven days from the first stored match.
        from datetime import timedelta

        first_week = [score for dt, score in parsed if dt < start + timedelta(days=7)]
        latest = parsed[-1][0]
        recent_start = latest - timedelta(days=7)
        recent = [score for dt, score in parsed if dt >= recent_start]
        if latest < start + timedelta(days=7) or len(first_week) < 2 or len(recent) < 2:
            return {
                "status": "collecting",
                "drift": False,
                "first_week_mean": round(sum(first_week) / len(first_week), 3) if first_week else None,
                "recent_mean": round(sum(recent) / len(recent), 3) if recent else None,
                "delta": None,
                "samples": len(parsed),
                "message": "Drift needs at least one week of high-confidence matches.",
            }
        first_mean = sum(first_week) / len(first_week)
        recent_mean = sum(recent) / len(recent)
        delta = first_mean - recent_mean
        drift = delta > 0.1
        return {
            "status": "changed" if drift else "stable",
            "drift": drift,
            "first_week_mean": round(first_mean, 3),
            "recent_mean": round(recent_mean, 3),
            "delta": round(delta, 3),
            "samples": len(parsed),
            "message": (
                "Voice has changed, consider re-enrolling."
                if drift else "Voice profile looks stable."
            ),
        }

    def _raise_drift_alert(self, drift: dict) -> None:
        recent = self.db.query(
            "SELECT id FROM alerts WHERE kind = 'voice_drift' AND acknowledged = 0 ORDER BY created_at DESC LIMIT 1"
        )
        if recent:
            return
        create_alert(
            self.db,
            "voice_drift",
            "Voice has changed, consider re-enrolling.",
            {"delta": drift.get("delta"), "first_week_mean": drift.get("first_week_mean")},
        )

    # ------------------------------------------------------------------ health
    def recent_scores(self, limit: int = 8) -> list[dict]:
        rows = self.db.query(
            "SELECT created_at, score, label FROM voice_matches ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [
            {"created_at": row["created_at"], "score": round(float(row["score"]), 3), "label": row["label"]}
            for row in rows
        ]

    def health(self) -> dict:
        profiles = []
        for row in self.db.query("SELECT * FROM voice_profiles ORDER BY speaker"):
            profiles.append({
                "speaker": row["speaker"],
                "sample_count": row["sample_count"],
                "source": row["source"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            })
        return {
            "enabled": self.enabled,
            "model_state": self._model_state,
            "available": self._model_state == "ready",
            "model_error": self._model_error,
            "profiles": profiles,
            "patient_enrolled": any(p["speaker"] == "patient" for p in profiles),
            "caregiver_enrolled": any(p["speaker"] == "caregiver" for p in profiles),
            "threshold": self.threshold,
            "uncertain_threshold": self.uncertain_threshold,
            "recent_scores": self.recent_scores(),
            "drift": self.compute_drift(),
            "accuracy_notice": (
                "Voice matching can be less accurate for short phrases, accents and "
                "changing voices. When unsure, the app asks you to confirm."
            ),
        }

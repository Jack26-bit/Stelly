"""Shared test helpers. No ML model or ffmpeg is required."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


class FakeVoiceGuard:
    """A deterministic stand-in for the real Voice Guard.

    It exercises the engine's safety branches (unknown, uncertain, disabled,
    unavailable) without torch, resemblyzer or ffmpeg.
    """

    def __init__(
        self,
        label: str = "unverified",
        score: float | None = None,
        uncertain: bool = False,
        available: bool = True,
        reason: str | None = None,
        enabled: bool = True,
    ):
        self.label = label
        self.score = score
        self.uncertain = uncertain
        self.available = available
        self.reason = reason or f"fake voice result: {label}"
        self.enabled = enabled
        self.calls: list[dict] = []

    @property
    def threshold(self) -> float:
        return 0.75

    @property
    def uncertain_threshold(self) -> float:
        return 0.65

    def process_audio(self, audio: str, transcript: str = "") -> dict:
        self.calls.append({"audio": audio[:40], "transcript": transcript})
        return {
            "label": self.label,
            "score": self.score,
            "best_speaker": self.label if self.label in {"patient", "caregiver"} else None,
            "uncertain": self.uncertain,
            "reason": self.reason,
            "available": self.available,
            "threshold": self.threshold,
            "uncertain_threshold": self.uncertain_threshold,
            "quality": {"reliable": True, "duration_seconds": 2.0, "denoised": True},
        }

    def health(self) -> dict:
        return {
            "enabled": self.enabled,
            "model_state": "ready" if self.available else "unavailable",
            "available": self.available,
            "model_error": None if self.available else self.reason,
            "profiles": [],
            "patient_enrolled": False,
            "caregiver_enrolled": False,
            "threshold": self.threshold,
            "uncertain_threshold": self.uncertain_threshold,
            "recent_scores": [],
            "drift": {
                "status": "collecting",
                "drift": False,
                "first_week_mean": None,
                "recent_mean": None,
                "delta": None,
                "samples": 0,
                "message": "Not enough match history yet.",
            },
            "accuracy_notice": "Voice matching can be less accurate for short phrases.",
        }

    def set_enabled(self, enabled: bool) -> dict:
        self.enabled = enabled
        return self.health()

    def delete_profile(self, speaker: str) -> bool:
        return False


def build_app(tmp_path: Path, guard: FakeVoiceGuard | None = None, settings: Settings | None = None):
    base = settings or Settings.from_env()
    selected = guard or FakeVoiceGuard()
    return create_app(
        base,
        db_path=tmp_path / "stelly-test.db",
        voice_guard_factory=lambda db, app_settings: selected,
    )


def build_client(tmp_path: Path, guard: FakeVoiceGuard | None = None, settings: Settings | None = None):
    app = build_app(tmp_path, guard=guard, settings=settings)
    return TestClient(app), app


def custom_settings(**overrides) -> Settings:
    return replace(Settings.from_env(), **overrides)

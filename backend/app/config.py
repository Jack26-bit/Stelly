"""Runtime configuration for Stelly.

Everything has a safe default: the app must boot with no .env, no API key and
no speaker model.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_VERSION = "1.0.0"

SUPPORTED_LANGUAGES = ("en-IN", "hi-IN", "kn-IN", "ta-IN")
LANGUAGE_NAMES = {
    "en-IN": "English",
    "hi-IN": "हिन्दी",
    "kn-IN": "ಕನ್ನಡ",
    "ta-IN": "தமிழ்",
    "auto": "Auto / mixed",
}
LANGUAGE_LABELS = {
    "en-IN": "English",
    "hi-IN": "Hindi",
    "kn-IN": "Kannada",
    "ta-IN": "Tamil",
    "auto": "Auto / mixed",
}

INTENTS = (
    "check_medicine",
    "call_family",
    "set_reminder",
    "orientation",
    "repeated_question_answer",
    "alert_caregiver",
    "sos",
    "smalltalk_calm",
    "unclear",
)

RULE_ACTIONS = (
    "check_medicine",
    "call_family",
    "set_reminder",
    "orientation",
    "repeated_question_answer",
    "alert_caregiver",
    "smalltalk_calm",
    "sos",
)


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _float(value: str | None, default: float) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def _project_root() -> Path:
    configured = os.getenv("STELLY_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    # <repo>/backend/app/config.py -> <repo>
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    root_dir: Path
    db_path: Path
    updates_manifest: Path
    samples_dir: Path
    app_version: str = APP_VERSION
    confidence_threshold: float = 0.6
    voice_match_threshold: float = 0.75
    voice_uncertain_threshold: float = 0.65
    voice_guard_enabled: bool = True
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    timezone_offset_minutes: int = 330
    allow_origin_extra: str = ""
    demo_seed: bool = True

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key.strip())

    @property
    def manifest_path(self) -> Path:
        return self.updates_manifest

    @classmethod
    def from_env(cls) -> "Settings":
        root = _project_root()
        return cls(
            root_dir=root,
            db_path=Path(
                os.getenv("STELLY_DB_PATH", str(root / "backend" / "data" / "stelly.db"))
            ).expanduser(),
            updates_manifest=Path(
                os.getenv("STELLY_UPDATES_MANIFEST", str(root / "updates" / "manifest.json"))
            ).expanduser(),
            samples_dir=Path(
                os.getenv("STELLY_SAMPLES_DIR", str(root / "samples"))
            ).expanduser(),
            app_version=os.getenv("STELLY_APP_VERSION", APP_VERSION),
            confidence_threshold=_float(os.getenv("CONFIDENCE_THRESHOLD"), 0.6),
            voice_match_threshold=_float(os.getenv("VOICE_MATCH_THRESHOLD"), 0.75),
            voice_uncertain_threshold=_float(os.getenv("VOICE_UNCERTAIN_THRESHOLD"), 0.65),
            voice_guard_enabled=_bool(os.getenv("VOICE_GUARD_ENABLED"), True),
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
            llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            timezone_offset_minutes=int(os.getenv("STELLY_TIMEZONE_OFFSET_MINUTES", "330")),
            allow_origin_extra=os.getenv("STELLY_ALLOW_ORIGIN_EXTRA", ""),
            demo_seed=_bool(os.getenv("STELLY_DEMO_SEED"), True),
        )


settings = Settings.from_env()

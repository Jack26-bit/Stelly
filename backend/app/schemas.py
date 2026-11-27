"""Pydantic request models. Small, permissive, validated at the edges."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

LANGS = {"auto", "en-IN", "hi-IN", "kn-IN", "ta-IN"}
MODES = {"auto", "approval", "blocked"}


class InteractRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    transcript: str = Field(default="")
    confidence: float | None = Field(default=None)
    language: str = "auto"
    audio: str | None = None
    sos: bool = False
    input_mode: str = Field(default="voice", pattern="^(voice|typed|test|sos)$")
    source: str = Field(default="patient", max_length=30)

    @field_validator("transcript")
    @classmethod
    def clamp_transcript(cls, value: str) -> str:
        return (value or "")[:600]

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, value: float | None) -> float | None:
        if value is None:
            return None
        return max(0.0, min(1.0, float(value)))

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        return value if value in LANGS else "auto"

    @field_validator("audio")
    @classmethod
    def trim_audio(cls, value: str | None) -> str | None:
        if value is not None and len(value) > 18_000_000:
            raise ValueError("audio clip is too large")
        return value


class ConfirmRequest(BaseModel):
    pending_id: str = Field(min_length=4, max_length=64)
    answer: str | bool
    language: str | None = None


class PatientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    preferred_language: str | None = None
    city: str | None = Field(default=None, max_length=80)

    @field_validator("preferred_language")
    @classmethod
    def validate_lang(cls, value: str | None) -> str | None:
        if value is not None and value not in LANGS:
            raise ValueError("unsupported language")
        return value


class CaregiverUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    relation: str | None = Field(default=None, max_length=40)
    phone: str | None = Field(default=None, max_length=30)
    ui_language: str | None = None

    @field_validator("ui_language")
    @classmethod
    def validate_ui_lang(cls, value: str | None) -> str | None:
        if value is not None and value not in LANGS:
            raise ValueError("unsupported language")
        return value


class MedicineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    time: str = Field(min_length=3, max_length=20)
    note: str = Field(default="", max_length=120)


class MedicineUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    time: str | None = Field(default=None, min_length=3, max_length=20)
    note: str | None = Field(default=None, max_length=120)
    taken_today: bool | None = None
    is_active: bool | None = None


class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    relation: str = Field(default="Family", max_length=40)
    phone: str = Field(default="", max_length=30)
    aliases: str = Field(default="", max_length=200)
    is_primary: bool = False


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    relation: str | None = Field(default=None, max_length=40)
    phone: str | None = Field(default=None, max_length=30)
    aliases: str | None = Field(default=None, max_length=200)
    is_primary: bool | None = None


class TopicCreate(BaseModel):
    question: str = Field(min_length=2, max_length=200)
    keywords: str = Field(default="", max_length=300)
    answers: dict[str, str]

    @field_validator("answers")
    @classmethod
    def validate_answers(cls, value: dict[str, str]) -> dict[str, str]:
        cleaned = {key: str(text).strip() for key, text in value.items()}
        if not cleaned.get("en-IN"):
            raise ValueError("an English answer is required")
        return cleaned


class TopicUpdate(BaseModel):
    question: str | None = Field(default=None, min_length=2, max_length=200)
    keywords: str | None = Field(default=None, max_length=300)
    answers: dict[str, str] | None = None


class RuleUpdate(BaseModel):
    mode: str

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in MODES:
            raise ValueError("mode must be auto, approval or blocked")
        return value


class SettingsUpdate(BaseModel):
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    voice_match_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    voice_uncertain_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    voice_guard_enabled: bool | None = None
    response_rate: float | None = Field(default=None, ge=0.5, le=1.2)


class VoiceToggle(BaseModel):
    enabled: bool


class VoiceEnroll(BaseModel):
    speaker: str = Field(pattern="^(patient|caregiver)$")
    clips: list[str] = Field(min_length=3, max_length=3)
    language: str = "auto"


class AlertAction(BaseModel):
    note: str | None = Field(default=None, max_length=200)

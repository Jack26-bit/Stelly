from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from backend.app.config import Settings
from backend.app.database import Database
from backend.app.timeutils import utc_iso
from backend.app.voice_guard import (
    VoiceGuard,
    VoiceGuardError,
    VoiceGuardUnavailable,
    adaptive_update,
    cosine_similarity,
    normalized_mean,
)

AUDIO = "data:audio/wav;base64,AAAA"


@pytest.fixture
def guard(tmp_path):
    db = Database(tmp_path / "guard.db")
    db.init_schema()
    return VoiceGuard(db, Settings.from_env())


def measured(embedding, *, reliable=True):
    return {
        "embedding": embedding,
        "duration_seconds": 2.0,
        "denoised": True,
        "clipped_fraction": 0.0,
        "rms": 0.1,
        "reliable": reliable,
    }


def test_cosine_similarity_and_mean():
    assert cosine_similarity([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine_similarity([], [1]) == 0.0
    mean = normalized_mean([[1.0, 0.0], [0.0, 1.0]])
    assert mean == pytest.approx([0.7071, 0.7071], abs=1e-3)


def test_adaptive_update_stays_normalized():
    updated = adaptive_update([1.0, 0.0], [0.8, 0.6], alpha=0.05)
    assert sum(value * value for value in updated) == pytest.approx(1.0)
    assert updated[0] > updated[1]


def test_no_profiles_means_unverified(guard, monkeypatch):
    monkeypatch.setattr(guard, "_embed_clip", lambda raw, ext: measured([1.0, 0.0]))
    result = guard.process_audio(AUDIO)
    assert result["label"] == "unverified"
    assert result["available"] is False


def test_patient_match_updates_ema_and_records_score(guard, monkeypatch):
    guard.db.execute(
        "INSERT INTO voice_profiles(speaker, embedding_json, sample_count, source, created_at, updated_at)"
        " VALUES('patient', ?, 3, 'test', ?, ?)",
        (json.dumps([1.0, 0.0]), utc_iso(), utc_iso()),
    )
    monkeypatch.setattr(guard, "_embed_clip", lambda raw, ext: measured([1.0, 0.0]))
    result = guard.process_audio(AUDIO, "hello")
    assert result["label"] == "patient"
    assert result["score"] == pytest.approx(1.0)
    assert result["uncertain"] is False
    row = guard.db.query_one("SELECT speaker, score, label FROM voice_matches ORDER BY id DESC LIMIT 1")
    assert row == {"speaker": "patient", "score": pytest.approx(1.0), "label": "patient"}


def test_score_in_uncertain_band_asks_to_confirm(guard, monkeypatch):
    guard.db.execute(
        "INSERT INTO voice_profiles(speaker, embedding_json, sample_count, source, created_at, updated_at)"
        " VALUES('patient', ?, 3, 'test', ?, ?)",
        (json.dumps([1.0, 0.0]), utc_iso(), utc_iso()),
    )
    # cosine([1,0], [0.7,0.714]) ~= 0.7
    monkeypatch.setattr(guard, "_embed_clip", lambda raw, ext: measured([0.7, 0.714]))
    result = guard.process_audio(AUDIO)
    assert result["label"] == "patient"
    assert result["uncertain"] is True
    assert "confirm" in result["reason"]


def test_below_uncertain_threshold_is_unknown(guard, monkeypatch):
    guard.db.execute(
        "INSERT INTO voice_profiles(speaker, embedding_json, sample_count, source, created_at, updated_at)"
        " VALUES('patient', ?, 3, 'test', ?, ?)",
        (json.dumps([1.0, 0.0]), utc_iso(), utc_iso()),
    )
    monkeypatch.setattr(guard, "_embed_clip", lambda raw, ext: measured([0.0, 1.0]))
    result = guard.process_audio(AUDIO)
    assert result["label"] == "unknown"
    assert result["uncertain"] is False


def test_unreliable_audio_makes_patient_match_uncertain(guard, monkeypatch):
    guard.db.execute(
        "INSERT INTO voice_profiles(speaker, embedding_json, sample_count, source, created_at, updated_at)"
        " VALUES('patient', ?, 3, 'test', ?, ?)",
        (json.dumps([1.0, 0.0]), utc_iso(), utc_iso()),
    )
    monkeypatch.setattr(
        guard, "_embed_clip", lambda raw, ext: measured([1.0, 0.0], reliable=False)
    )
    result = guard.process_audio(AUDIO)
    assert result["label"] == "patient"
    assert result["uncertain"] is True
    assert result["quality"]["reliable"] is False


def test_missing_model_falls_back_unavailable(guard, monkeypatch):
    def unavailable(raw, ext):
        raise VoiceGuardUnavailable("model not installed")

    monkeypatch.setattr(guard, "_embed_clip", unavailable)
    result = guard.process_audio(AUDIO)
    assert result["label"] == "unavailable"
    assert result["available"] is False
    assert "model not installed" in result["reason"]


def test_bad_audio_is_an_unknown_voice_not_a_crash(guard):
    result = guard.process_audio("not-base64!!!")
    assert result["label"] in {"unknown", "unavailable"}
    assert result["available"] is not False or result["label"] == "unavailable"


def test_three_phrase_enrollment_stores_only_an_embedding(guard, monkeypatch):
    vectors = iter([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    monkeypatch.setattr(guard, "_load_model", lambda: object())
    monkeypatch.setattr(
        guard,
        "_embed_clip",
        lambda raw, ext: measured(next(vectors)),
    )
    result = guard.enroll("patient", [AUDIO, AUDIO, AUDIO])
    assert result["sample_count"] == 3
    assert result["re_enrolled"] is False
    row = guard.db.query_one("SELECT * FROM voice_profiles WHERE speaker = 'patient'")
    assert row is not None
    assert row["sample_count"] == 3
    assert "data:audio" not in json.dumps(row)
    embedding = json.loads(row["embedding_json"])
    assert sum(value * value for value in embedding) == pytest.approx(1.0)
    assert guard.health()["patient_enrolled"] is True

    # Re-enrollment replaces the profile and reports it.
    vectors = iter([[0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    again = guard.enroll("patient", [AUDIO, AUDIO, AUDIO])
    assert again["re_enrolled"] is True


def test_enrollment_error_for_wrong_clip_count(guard):
    with pytest.raises(VoiceGuardError):
        guard.enroll("patient", [AUDIO])


def test_drift_detects_a_ten_point_drop(guard):
    start = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)
    samples = [
        (start, 0.94),
        (start + timedelta(days=1), 0.92),
        (start + timedelta(days=19), 0.72),
        (start + timedelta(days=20), 0.70),
    ]
    for created, score in samples:
        guard.db.execute(
            "INSERT INTO voice_matches(created_at, speaker, score, label, source) VALUES(?, ?, ?, ?, ?)",
            (utc_iso(created), "patient", score, "patient", "test"),
        )
    drift = guard.compute_drift("patient")
    assert drift["drift"] is True
    assert drift["delta"] > 0.1
    assert drift["status"] == "changed"


def test_drift_needs_history(guard):
    drift = guard.compute_drift("patient")
    assert drift["drift"] is False
    assert drift["status"] == "collecting"


def test_health_reports_missing_model_safely(guard):
    health = guard.health()
    assert health["enabled"] is True
    assert health["available"] is False
    assert health["model_state"] == "not_loaded"
    assert health["threshold"] == pytest.approx(0.75)
    assert health["accuracy_notice"]

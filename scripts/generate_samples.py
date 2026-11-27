#!/usr/bin/env python3
"""Generate synthetic audio clips for the Stelly test lab.

These are deterministic tones/noise, not speech and not speaker-recognition
fixtures. They exercise decoding, basic audio-quality checks and the shared
interaction pipeline only.
"""
from __future__ import annotations

import json
import math
import random
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
RATE = 16_000
DURATION = 1.8


def write_wave(path: Path, *, frequency: float, noise: float = 0.0, amplitude: float = 0.3,
               clipped: bool = False, seed: int = 0) -> None:
    rng = random.Random(seed)
    frames = bytearray()
    total = int(RATE * DURATION)
    for index in range(total):
        time_s = index / RATE
        envelope = min(1.0, index / 400, (total - index) / 400)
        value = amplitude * math.sin(2 * math.pi * frequency * time_s) * envelope
        if noise:
            value += rng.uniform(-noise, noise)
        if clipped:
            value = max(-0.2, min(0.2, value))
        value = max(-1.0, min(1.0, value))
        sample = int(value * 32767)
        frames.extend(sample.to_bytes(2, "little", signed=True))
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(frames)


def main() -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    cases = [
        {
            "id": "tone-clean",
            "file": "tone-clean.wav",
            "label": {
                "en-IN": "Clean reference tone",
                "hi-IN": "साफ़ संदर्भ टोन",
                "kn-IN": "ಸ್ವಚ್ಛ ಉಲ್ಲೇಖ ಧ್ವನಿ",
                "ta-IN": "தெளிவான குறிப்பு ஒலி",
            },
            "description": "A steady synthetic tone; not a voice.",
            "frequency": 440,
            "noise": 0.0,
            "amplitude": 0.24,
            "seed": 1,
            "transcript": "",
            "expected_action": "clarify_repeat",
        },
        {
            "id": "tone-noisy",
            "file": "tone-noisy.wav",
            "label": {
                "en-IN": "Tone with background noise",
                "hi-IN": "पृष्ठभूमि शोर के साथ टोन",
                "kn-IN": "ಹಿನ್ನೆಲೆ ಗದ್ದಲದ ಧ್ವನಿ",
                "ta-IN": "பின்னணி இரைச்சலுடன் ஒலி",
            },
            "description": "A low synthetic tone mixed with deterministic noise.",
            "frequency": 330,
            "noise": 0.018,
            "amplitude": 0.06,
            "seed": 7,
            "transcript": "",
            "expected_action": "clarify_repeat",
        },
        {
            "id": "tone-clipped",
            "file": "tone-clipped.wav",
            "label": {
                "en-IN": "Low-level clipped tone",
                "hi-IN": "कम स्तर की कटी हुई टोन",
                "kn-IN": "ಕಡಿಮೆ ಮಟ್ಟದ ಕ್ಲಿಪ್ ಧ್ವನಿ",
                "ta-IN": "குறைந்த அளவு துண்டிக்கப்பட்ட ஒலி",
            },
            "description": "A deliberately limited waveform for quality-gate inspection.",
            "frequency": 520,
            "noise": 0.0,
            "amplitude": 0.17,
            "clipped": True,
            "seed": 2,
            "transcript": "",
            "expected_action": "clarify_repeat",
        },
        {
            "id": "sos-tone",
            "file": "sos-tone.wav",
            "label": {
                "en-IN": "SOS priority path (synthetic tone)",
                "hi-IN": "SOS प्राथमिकता पथ (कृत्रिम टोन)",
                "kn-IN": "SOS ಆದ್ಯತೆ ಮಾರ್ಗ (ಕೃತಕ ಧ್ವನಿ)",
                "ta-IN": "SOS முன்னுரிமைப் பாதை (செயற்கை ஒலி)",
            },
            "description": "Synthetic audio paired with SOS text to exercise priority handling.",
            "frequency": 660,
            "noise": 0.006,
            "amplitude": 0.2,
            "seed": 11,
            "transcript": "SOS help",
            "expected_action": "sos",
        },
    ]
    for case in cases:
        write_wave(
            SAMPLES / case["file"],
            frequency=case["frequency"],
            noise=case.get("noise", 0),
            amplitude=case.get("amplitude", 0.2),
            clipped=case.get("clipped", False),
            seed=case.get("seed", 0),
        )
        for key in ("frequency", "noise", "amplitude", "clipped", "seed"):
            case.pop(key, None)
    manifest = {
        "generated_by": "scripts/generate_samples.py",
        "warning": "Synthetic tones/noise only; these clips are not speech and do not test speaker recognition accuracy.",
        "clips": cases,
    }
    (SAMPLES / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Generated {len(cases)} synthetic clips in {SAMPLES}")


if __name__ == "__main__":
    main()

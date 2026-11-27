"""Optional OpenAI-compatible LLM helper.

The LLM is never allowed to create a new tool. It may classify into the fixed
toolset or rephrase a harmless calm reply. Any failure or unsafe output falls
back to the deterministic engine. With no LLM_API_KEY this module is inert.
"""
from __future__ import annotations

import json
import logging
import re

import httpx

from .config import INTENTS, Settings

logger = logging.getLogger("stelly.llm")

_LANGUAGE_NAME = {
    "en-IN": "English",
    "hi-IN": "Hindi",
    "kn-IN": "Kannada",
    "ta-IN": "Tamil",
}


class LLMAdvisor:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def available(self) -> bool:
        return self.settings.llm_configured

    def _chat(self, messages: list[dict], max_tokens: int = 160) -> str | None:
        if not self.available:
            return None
        url = self.settings.llm_base_url.rstrip("/") + "/chat/completions"
        try:
            response = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.settings.llm_model,
                    "messages": messages,
                    "temperature": 0.2,
                    "max_tokens": max_tokens,
                },
                timeout=6.0,
            )
            if response.status_code >= 400:
                logger.warning("LLM HTTP %s", response.status_code)
                return None
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        except Exception as exc:  # network, JSON, shape — never crash
            logger.warning("LLM request failed: %s", exc)
            return None

    def suggest_intent(self, transcript: str, language: str, candidate: str) -> str | None:
        if not self.available:
            return None
        prompt = (
            "You classify a short utterance from an older adult in India into exactly one "
            f"intent from this fixed list: {', '.join(INTENTS)}. "
            "Never suggest medical advice or a new action. If unsure return 'unclear'. "
            "Return only JSON like {\"intent\":\"check_medicine\"}. "
            f"Language hint: {_LANGUAGE_NAME.get(language, 'English')}. "
            f"Rule engine candidate: {candidate}. Transcript: {transcript!r}"
        )
        raw = self._chat([
            {"role": "system", "content": "You are a strict intent classifier. Output JSON only."},
            {"role": "user", "content": prompt},
        ], max_tokens=60)
        if not raw:
            return None
        try:
            match = re.search(r"\{.*\}", raw, re.S)
            parsed = json.loads(match.group(0) if match else raw)
            intent = str(parsed.get("intent", "")).strip()
            return intent if intent in INTENTS else None
        except (ValueError, TypeError, AttributeError):
            return None

    def rephrase(self, transcript: str, reply: str, intent: str, language: str) -> str | None:
        if not self.available:
            return None
        if intent not in {"smalltalk_calm", "orientation"}:
            return None
        prompt = (
            "Rewrite Stelly's reply in one or two very short, warm sentences. "
            "Keep exactly the same facts. Never add dates, names, diagnoses or medical advice. "
            "Never say the person already asked. Do not mention being an AI. "
            f"Reply language: {_LANGUAGE_NAME.get(language, 'English')}. "
            f"Original reply: {reply!r}. Patient said: {transcript!r}. "
            "Return only the rewritten reply, no quotes."
        )
        raw = self._chat([
            {"role": "system", "content": "You are a calm companion. Never give medical advice."},
            {"role": "user", "content": prompt},
        ], max_tokens=100)
        if not raw:
            return None
        cleaned = raw.strip().strip('"').strip()
        if not (2 <= len(cleaned) <= 320):
            return None
        forbidden = (
            "dosage", "diagnos", "prescrib", "medical advice", "you should take",
            "increase your", "stop taking", "milligram", " mg", "you have dementia",
        )
        if any(term in cleaned.lower() for term in forbidden):
            return None
        return cleaned

    def badge(self) -> dict:
        if self.available:
            return {
                "configured": True,
                "text": "LLM key set — replies may use the LLM",
                "offline": False,
            }
        return {
            "configured": False,
            "text": "LLM key not set, using offline replies",
            "offline": True,
        }

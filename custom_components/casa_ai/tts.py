"""Text to speech with the same Gemini key."""
from __future__ import annotations

import base64
import logging
import re
import time
from typing import Any

from homeassistant.components.tts import TextToSpeechEntity, TtsAudioType, Voice
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_GEMINI, CONF_VOICE, DEFAULT_VOICE, DOMAIN, LANGUAGES, VOICES
from .providers import ProviderError, gemini_generate, to_wav

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    if entry.data.get(CONF_GEMINI):
        async_add_entities([GeminiTts(entry)])


class GeminiTts(TextToSpeechEntity):
    """Reads the answers aloud. The free quota is small: when it ends the card uses the voice of the device."""

    _attr_has_entity_name = True
    _attr_translation_key = "tts"
    _attr_supported_languages = LANGUAGES
    _attr_default_language = "en-US"
    _attr_supported_options = ["voice"]

    def __init__(self, entry: ConfigEntry) -> None:
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}-tts"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}
        self._resting: dict[str, float] = {}

    @property
    def default_options(self) -> dict[str, Any]:
        return {"voice": self.entry.options.get(CONF_VOICE) or DEFAULT_VOICE}

    @callback
    def async_get_supported_voices(self, language: str) -> list[Voice]:
        return [Voice(v, v) for v in VOICES]

    async def async_get_tts_audio(self, message: str, language: str, options: dict[str, Any]) -> TtsAudioType:
        voice = options.get("voice") or DEFAULT_VOICE
        body = {
            "contents": [{"parts": [{"text": message}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
            },
        }
        session = async_get_clientsession(self.hass)
        err: Exception | None = None
        for model in self.entry.runtime_data.tts_models:
            if self._resting.get(model, 0) > time.monotonic():
                continue
            try:
                parts = await gemini_generate(session, self.entry.data[CONF_GEMINI], model, body, 25)
            except ProviderError as ex:
                err = ex
                self._resting[model] = time.monotonic() + ex.wait
                continue
            for part in parts:
                inline = part.get("inlineData") or {}
                if not inline.get("data"):
                    continue
                data = base64.b64decode(inline["data"])
                mime = inline.get("mimeType", "")
                if "wav" in mime:
                    return "wav", data
                rate = re.search(r"rate=(\d+)", mime)
                return "wav", to_wav(data, int(rate.group(1)) if rate else 24000)
        raise HomeAssistantError(f"Gemini voice not available: {err or 'quota finished'}")

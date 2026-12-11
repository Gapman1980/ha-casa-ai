"""Speech to text with the same Gemini key."""
from __future__ import annotations

import logging
from collections.abc import AsyncIterable

from homeassistant.components import stt
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_GEMINI, DOMAIN, LANGUAGES
from .providers import ProviderError, b64, gemini_generate, to_wav

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    if entry.data.get(CONF_GEMINI):
        async_add_entities([GeminiStt(entry)])


class GeminiStt(stt.SpeechToTextEntity):
    """Turns the voice into text."""

    _attr_has_entity_name = True
    _attr_translation_key = "stt"

    def __init__(self, entry: ConfigEntry) -> None:
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}-stt"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    supported_languages = LANGUAGES
    supported_formats = [stt.AudioFormats.WAV]
    supported_codecs = [stt.AudioCodecs.PCM]
    supported_bit_rates = [stt.AudioBitRates.BITRATE_16]
    supported_sample_rates = [stt.AudioSampleRates.SAMPLERATE_16000]
    supported_channels = [stt.AudioChannels.CHANNEL_MONO]

    async def async_process_audio_stream(
        self, metadata: stt.SpeechMetadata, stream: AsyncIterable[bytes]
    ) -> stt.SpeechResult:
        pcm = b"".join([chunk async for chunk in stream])
        if len(pcm) < 8000:
            return stt.SpeechResult("", stt.SpeechResultState.SUCCESS)
        prompt = (
            f"Transcribe exactly what is said in this audio. The language is {metadata.language}. Answer with the "
            "transcription only, no comments. If nobody speaks answer with exactly: NOSPEECH"
        )
        body = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inlineData": {"mimeType": "audio/wav", "data": b64(to_wav(pcm, int(metadata.sample_rate)))}},
                ]
            }],
            "generationConfig": {"temperature": 0},
        }
        models = [m.name for m in self.entry.runtime_data.chain.models if m.provider == "gemini"]
        session = async_get_clientsession(self.hass)
        for model in models[:3] or ["gemini-2.5-flash"]:
            try:
                parts = await gemini_generate(session, self.entry.data[CONF_GEMINI], model, body, 15)
            except ProviderError as err:
                _LOGGER.debug("STT with %s failed: %s", model, err)
                continue
            text = " ".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if "NOSPEECH" in text:
                text = ""
            return stt.SpeechResult(text, stt.SpeechResultState.SUCCESS)
        return stt.SpeechResult(None, stt.SpeechResultState.ERROR)

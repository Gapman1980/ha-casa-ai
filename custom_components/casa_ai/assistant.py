"""Creates by itself the voice assistant (Assist pipeline) and, on request, the card on a dashboard."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.assist_pipeline import pipeline as ap
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_NAME_AI,
    CONF_PREFERRED,
    CONF_STT,
    CONF_TTS,
    CONF_VOICE,
    DEFAULT_NAME,
    DEFAULT_VOICE,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _store(hass: HomeAssistant):
    key = getattr(ap, "KEY_ASSIST_PIPELINE", None) or "assist_pipeline"
    data = hass.data.get(key)
    return data.pipeline_store if data else None


def own_entity(hass: HomeAssistant, entry: ConfigEntry, platform: str, suffix: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}-{suffix}")


def _language(hass: HomeAssistant, domain: str, entity_id: str | None, lang: str) -> str | None:
    """The spelling of our language used by that engine (it / it-IT / it_IT)."""
    comp = hass.data.get("entity_components", {}).get(domain) or hass.data.get(domain)
    ent = comp.get_entity(entity_id) if entity_id and hasattr(comp, "get_entity") else None
    if ent is None:
        return None
    langs = list(ent.supported_languages or [])
    country = (hass.config.country or lang[:2]).upper()
    for want in (f"{lang[:2]}-{country}", lang, f"{lang[:2]}-{lang[:2].upper()}", lang[:2]):
        for code in langs:
            if code.replace("_", "-").lower() == want.lower():
                return code
    return next((c for c in langs if c.lower().startswith(lang[:2])), None)


def _engine(hass: HomeAssistant, entry: ConfigEntry, domain: str, chosen: str | None) -> str | None:
    """The engine chosen by the user, or the best one available."""
    if chosen and hass.states.get(chosen):
        return chosen
    own = own_entity(hass, entry, domain, domain)
    cloud = f"{domain}.home_assistant_cloud"
    others = [s.entity_id for s in hass.states.async_all(domain) if s.entity_id != own]
    if (st := hass.states.get(cloud)) and st.state != "unavailable":
        return cloud
    # the free Gemini voice has a small quota: a local engine, when there is one, never ends
    local = [e for e in others if any(w in e for w in ("piper", "whisper", "wyoming", "speech_to_phrase"))]
    return (local[:1] or ([own] if own else []) or others[:1] or [None])[0]


async def ensure(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Create the assistant the first time, keep it up to date afterwards."""
    store = _store(hass)
    agent = own_entity(hass, entry, "conversation", "agent")
    if store is None or agent is None:
        _LOGGER.warning("Assist is not available: the voice assistant was not created")
        return
    opts = entry.options
    memory = entry.runtime_data.memory
    lang = hass.config.language
    stt = _engine(hass, entry, "stt", opts.get(CONF_STT))
    stt_lang = _language(hass, "stt", stt, lang)
    tts = _engine(hass, entry, "tts", opts.get(CONF_TTS))
    tts_lang = _language(hass, "tts", tts, lang)
    own_tts = tts and tts == own_entity(hass, entry, "tts", "tts")
    data: dict[str, Any] = {
        "name": opts.get(CONF_NAME_AI) or DEFAULT_NAME,
        "language": lang,
        "conversation_engine": agent,
        "conversation_language": lang,
        "stt_engine": stt if stt_lang else None,
        "stt_language": stt_lang,
        "tts_engine": tts if tts_lang else None,
        "tts_language": tts_lang,
        "tts_voice": (opts.get(CONF_VOICE) or DEFAULT_VOICE) if own_tts else None,
        "wake_word_entity": None,
        "wake_word_id": None,
        "prefer_local_intents": False,
    }
    try:
        old = store.data.get(memory.pipeline_id) if memory.pipeline_id else None
        if old is None:
            created = await store.async_create_item(data)
            memory.pipeline_id = created.id
            await memory.save()
        else:
            # keep what the user changed by hand in the Assist settings
            for key in ("wake_word_entity", "wake_word_id"):
                data[key] = getattr(old, key)
            if data["tts_engine"] == old.tts_engine and not own_tts:
                data["tts_voice"] = old.tts_voice
            await store.async_update_item(memory.pipeline_id, data)
        if opts.get(CONF_PREFERRED):
            store.async_set_preferred_item(memory.pipeline_id)
    except Exception:  # noqa: BLE001 - Assist internals may change: the chat must work anyway
        _LOGGER.exception("The voice assistant could not be created")


async def remove(hass: HomeAssistant, pipeline_id: str | None) -> None:
    store = _store(hass)
    if store is None or not pipeline_id or pipeline_id not in store.data:
        return
    try:
        if store.async_get_preferred_item() == pipeline_id:
            other = next((i for i in store.data if i != pipeline_id), None)
            if other is None:
                return
            store.async_set_preferred_item(other)
        await store.async_delete_item(pipeline_id)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("The voice assistant could not be removed")


def dashboards(hass: HomeAssistant) -> dict[str, str]:
    """Dashboards that can be edited from the interface: address -> title."""
    data = hass.data.get("lovelace")
    out: dict[str, str] = {}
    for url, dash in (getattr(data, "dashboards", None) or {}).items():
        if getattr(dash, "mode", "") == "storage":
            conf = getattr(dash, "config", None) or {}
            out[url or "lovelace"] = conf.get("title") or url or "Overview"
    return out


async def add_card(hass: HomeAssistant, entry: ConfigEntry, url: str) -> bool:
    """Put the small card at the end of the first view. Once only: if the user removes it, it stays removed."""
    memory = entry.runtime_data.memory
    if url in memory.dashboards:
        return False
    dash = getattr(hass.data.get("lovelace"), "dashboards", {}).get(None if url == "lovelace" else url)
    if dash is None:
        dash = getattr(hass.data.get("lovelace"), "dashboards", {}).get(url)
    if dash is None:
        return False
    try:
        conf = await dash.async_load(False)
        views = [v for v in conf.get("views") or [] if isinstance(v, dict) and "strategy" not in v]
        if "strategy" in conf or not views:
            _LOGGER.warning("Dashboard %s is generated automatically: add the card by hand", url)
            return False
        view = views[0]
        card = {"type": "custom:casa-ai-card"}
        if isinstance(view.get("sections"), list):
            view["sections"].append({"type": "grid", "cards": [card]})
        else:
            view.setdefault("cards", []).append(card)
        await dash.async_save(conf)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("The card was not added to %s: %s", url, err)
        return False
    memory.dashboards.append(url)
    await memory.save()
    return True

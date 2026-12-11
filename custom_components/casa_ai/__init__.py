"""Casa AI: a free voice and chat assistant for Home Assistant."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import assistant, websocket
from .const import (
    CONF_DASHBOARD,
    CONF_GEMINI,
    CONF_GROQ,
    CONF_MODELS,
    CONF_NAME_AI,
    CONF_OPENROUTER,
    CONF_PANEL,
    DEFAULT_NAME,
    DOMAIN,
    CONF_VOICE_URL,
    PANEL_URL,
    URL_BASE,
    VERSION,
)
from .memory import Memory
from .voiceid import VoiceId
from .providers import Chain, build_chain, check_key, gemini_native_models

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.CONVERSATION, Platform.SENSOR, Platform.STT, Platform.TTS]
CARD_JS = f"{URL_BASE}/casa-ai-card.js?v={VERSION}"


@dataclass
class Runtime:
    """What lives while the integration is loaded."""

    chain: Chain
    memory: Memory
    tts_models: list[str]
    keys: dict
    options: dict
    voice: VoiceId


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    # A revoked key asks for a new one, but only when no other provider can answer
    states = [
        await check_key(session, prov, entry.data[field].strip())
        for prov, field in (("gemini", CONF_GEMINI), ("groq", CONF_GROQ), ("openrouter", CONF_OPENROUTER))
        if (entry.data.get(field) or "").strip()
    ]
    models = await build_chain(session, dict(entry.data), entry.options.get(CONF_MODELS, ""))
    custom = any(m.provider == "custom" for m in models)
    if states and not custom:
        if all(s == "invalid_auth" for s in states):
            raise ConfigEntryAuthFailed("The API keys are not valid any more")
        if all(s is not None for s in states):
            raise ConfigEntryNotReady("The AI providers cannot be reached")

    memory = Memory(hass)
    await memory.load()
    entry.runtime_data = Runtime(
        Chain(session, models), memory, await _tts_models(hass, entry), dict(entry.data), dict(entry.options),
        VoiceId(session, entry.options.get(CONF_VOICE_URL, "")),
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_updated))

    await _frontend(hass)
    await _panel(hass, entry)
    await assistant.ensure(hass, entry)
    if entry.options.get(CONF_DASHBOARD):
        await assistant.add_card(hass, entry, entry.options[CONF_DASHBOARD])
    return True


async def _tts_models(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    if not entry.data.get(CONF_GEMINI):
        return []
    try:
        names = await gemini_native_models(async_get_clientsession(hass), entry.data[CONF_GEMINI])
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Voice models not read: %s", err)
        names = []
    found = sorted((n for n in names if "flash" in n and "-tts" in n), reverse=True)
    return found[:4] or ["gemini-2.5-flash-preview-tts"]


async def _updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _frontend(hass: HomeAssistant) -> None:
    """The card loads by itself in every dashboard: no resource to add."""
    if hass.data.get(f"{DOMAIN}_frontend"):
        return
    hass.data[f"{DOMAIN}_frontend"] = True
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(Path(__file__).parent / "www"), cache_headers=False)]
    )
    frontend.add_extra_js_url(hass, CARD_JS)
    websocket.register(hass)


async def _panel(hass: HomeAssistant, entry: ConfigEntry) -> None:
    _remove_panel(hass)
    if not entry.options.get(CONF_PANEL, True):
        return
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="casa-ai-panel",
        module_url=CARD_JS,
        sidebar_title=entry.options.get(CONF_NAME_AI) or DEFAULT_NAME,
        sidebar_icon="mdi:creation",
        require_admin=False,
        config={},
    )
    hass.data[f"{DOMAIN}_panel"] = True


@callback
def _remove_panel(hass: HomeAssistant) -> None:
    if hass.data.pop(f"{DOMAIN}_panel", None):
        frontend.async_remove_panel(hass, PANEL_URL)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        _remove_panel(hass)
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Leave nothing behind: assistant and memory go away with the integration."""
    memory = Memory(hass)
    await memory.load()
    await assistant.remove(hass, memory.pipeline_id)
    await memory.delete()

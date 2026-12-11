"""What the card asks to the integration."""
from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .const import CONF_NAME_AI, CONF_PEOPLE, CONF_TABLETS, DEFAULT_NAME, DOMAIN, VERSION

NAME = vol.All(str, vol.Strip, vol.Length(min=1, max=40))
AUDIO = vol.All(str, vol.Length(min=100, max=1_500_000))  # base64 of at most ~30 s


@callback
def register(hass: HomeAssistant) -> None:
    for command in (_info, _voices, _enroll, _delete, _identify, _speaker):
        websocket_api.async_register_command(hass, command)


def _entry(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> ConfigEntry | None:
    entry = next(
        (e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED), None
    )
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Casa AI is not configured")
    return entry


def _shared(entry: ConfigEntry, connection: websocket_api.ActiveConnection) -> bool:
    return connection.user.id in (entry.options.get(CONF_TABLETS) or [])


def _may_enroll(entry: ConfigEntry, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> bool:
    """Voices can be changed by administrators and from the shared tablets."""
    if connection.user.is_admin or _shared(entry, connection):
        return True
    connection.send_error(msg["id"], "unauthorized", "Not allowed")
    return False


def people(entry: ConfigEntry) -> list[str]:
    """The names written in the options, one per line: "Anna, the mother" -> Anna."""
    names = [re.split(r"[,;:(\-\u2013]", x)[0].strip()[:30] for x in (entry.options.get(CONF_PEOPLE) or "").splitlines()]
    return list(dict.fromkeys(n for n in names if n and len(n.split()) <= 3))


@websocket_api.websocket_command({vol.Required("type"): "casa_ai/info"})
@websocket_api.async_response
async def _info(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (entry := _entry(hass, connection, msg)) is None:
        return
    from .assistant import _store, own_entity  # noqa: PLC0415

    pid = entry.runtime_data.memory.pipeline_id
    store = _store(hass)
    pipe = store.data.get(pid) if store and pid else None
    shared = _shared(entry, connection)
    voice = (shared or connection.user.is_admin) and await entry.runtime_data.voice.address() is not None
    connection.send_result(
        msg["id"],
        {
            "version": VERSION,
            "name": entry.options.get(CONF_NAME_AI) or DEFAULT_NAME,
            "pipeline": pid if pipe else None,
            "agent": own_entity(hass, entry, "conversation", "agent"),
            "stt": bool(pipe and pipe.stt_engine),
            "tts": bool(pipe and pipe.tts_engine),
            "shared": shared,
            "voices": bool(voice),
            "people": people(entry) if shared or connection.user.is_admin else [],
        },
    )


@websocket_api.websocket_command({vol.Required("type"): "casa_ai/voices"})
@websocket_api.async_response
async def _voices(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (entry := _entry(hass, connection, msg)) and _may_enroll(entry, connection, msg):
        connection.send_result(msg["id"], await entry.runtime_data.voice.call("voices"))


@websocket_api.websocket_command(
    {vol.Required("type"): "casa_ai/voice_enroll", vol.Required("name"): NAME, vol.Required("audio"): AUDIO}
)
@websocket_api.async_response
async def _enroll(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (entry := _entry(hass, connection, msg)) and _may_enroll(entry, connection, msg):
        res = await entry.runtime_data.voice.call("enroll", {"name": msg["name"], "pcm": msg["audio"]})
        connection.send_result(msg["id"], res)


@websocket_api.websocket_command({vol.Required("type"): "casa_ai/voice_delete", vol.Required("name"): NAME})
@websocket_api.async_response
async def _delete(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (entry := _entry(hass, connection, msg)) and _may_enroll(entry, connection, msg):
        connection.send_result(msg["id"], await entry.runtime_data.voice.call("delete", {"name": msg["name"]}))


@websocket_api.websocket_command({vol.Required("type"): "casa_ai/voice_identify", vol.Required("audio"): AUDIO})
@websocket_api.async_response
async def _identify(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if entry := _entry(hass, connection, msg):
        connection.send_result(msg["id"], await entry.runtime_data.voice.call("identify", {"pcm": msg["audio"]}))


@websocket_api.websocket_command(
    {vol.Required("type"): "casa_ai/speaker", vol.Required("name"): vol.All(str, vol.Strip, vol.Length(max=40))}
)
@callback
def _speaker(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Who is talking on a shared tablet."""
    if entry := _entry(hass, connection, msg):
        if _shared(entry, connection):
            entry.runtime_data.voice.set_speaker(connection.user.id, " ".join(msg["name"].split()))
        connection.send_result(msg["id"])

"""Guided setup: the user only needs an API key, everything else has a ready answer."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector as sel
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import assistant
from .access import CONTROL, READ
from .const import (
    CONF_AREAS,
    CONF_CONFIRM,
    CONF_CUSTOM_KEY,
    CONF_CUSTOM_MODEL,
    CONF_CUSTOM_URL,
    CONF_DASHBOARD,
    CONF_EXCLUDE,
    CONF_GEMINI,
    CONF_GROQ,
    CONF_INCLUDE,
    CONF_INTERNET,
    CONF_MODE,
    CONF_MODELS,
    CONF_NAME_AI,
    CONF_OPENROUTER,
    CONF_PANEL,
    CONF_PEOPLE,
    CONF_PERSONA,
    CONF_PREFERRED,
    CONF_QUICK,
    CONF_READ_ONLY,
    CONF_RULES,
    CONF_SNAPSHOT,
    CONF_STT,
    CONF_TABLETS,
    CONF_TRUSTED,
    CONF_TTS,
    CONF_VOICE,
    CONF_VOICE_URL,
    DEFAULT_NAME,
    DEFAULT_SNAPSHOT,
    DEFAULT_VOICE,
    DOMAIN,
    KEY_FIELDS,
    MODE_ALL,
    MODE_ASSIST,
    MODE_MANUAL,
    VOICES,
)
from .providers import check_key

SECRET = sel.TextSelector(sel.TextSelectorConfig(type=sel.TextSelectorType.PASSWORD, autocomplete="off"))
TEXT = sel.TextSelector()
LONG = sel.TextSelector(sel.TextSelectorConfig(multiline=True))
BOOL = sel.BooleanSelector()
LINKS = {
    "gemini_url": "https://aistudio.google.com/apikey",
    "groq_url": "https://console.groq.com/keys",
    "example_url": "http://192.168.1.50:11434/v1",
    "openrouter_url": "https://openrouter.ai/settings/keys",
}


def _entities(domains: tuple[str, ...]) -> sel.EntitySelector:
    return sel.EntitySelector(sel.EntitySelectorConfig(domain=list(domains), multiple=True))


KEYS = vol.Schema({
    vol.Optional(CONF_GEMINI): SECRET,
    vol.Optional(CONF_GROQ): SECRET,
    vol.Optional(CONF_OPENROUTER): SECRET,
    vol.Optional(CONF_CUSTOM_URL): TEXT,
    vol.Optional(CONF_CUSTOM_KEY): SECRET,
    vol.Optional(CONF_CUSTOM_MODEL): TEXT,
})
HOUSE = vol.Schema({
    vol.Required(CONF_NAME_AI, default=DEFAULT_NAME): TEXT,
    vol.Optional(CONF_PERSONA): LONG,
    vol.Optional(CONF_PEOPLE): LONG,
    vol.Optional(CONF_RULES): LONG,
})
DEVICES = vol.Schema({
    vol.Required(CONF_MODE, default=MODE_ASSIST): sel.SelectSelector(
        sel.SelectSelectorConfig(options=[MODE_ASSIST, MODE_ALL, MODE_MANUAL], translation_key="access_mode")
    ),
    vol.Optional(CONF_AREAS): sel.AreaSelector(sel.AreaSelectorConfig(multiple=True)),
    vol.Optional(CONF_INCLUDE): _entities((*CONTROL, *READ)),
    vol.Optional(CONF_EXCLUDE): _entities((*CONTROL, *READ)),
    vol.Optional(CONF_READ_ONLY): _entities(CONTROL),
    vol.Optional(CONF_CONFIRM): _entities(CONTROL),
    vol.Optional(CONF_TRUSTED): _entities(tuple(d for d in CONTROL if d != "lock")),
})


def _voice() -> vol.Schema:
    return vol.Schema({
        vol.Optional(CONF_STT): sel.EntitySelector(sel.EntitySelectorConfig(domain="stt")),
        vol.Optional(CONF_TTS): sel.EntitySelector(sel.EntitySelectorConfig(domain="tts")),
        vol.Required(CONF_VOICE, default=DEFAULT_VOICE): sel.SelectSelector(
            sel.SelectSelectorConfig(options=VOICES, mode=sel.SelectSelectorMode.DROPDOWN)
        ),
        vol.Required(CONF_PREFERRED, default=False): BOOL,
    })


def _look(hass) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(CONF_PANEL, default=True): BOOL,
        vol.Required(CONF_QUICK, default=True): BOOL,
        vol.Required(CONF_INTERNET, default=True): BOOL,
    }
    if dash := assistant.dashboards(hass):
        fields[vol.Optional(CONF_DASHBOARD)] = sel.SelectSelector(
            sel.SelectSelectorConfig(
                options=[sel.SelectOptionDict(value=k, label=v) for k, v in dash.items()],
                mode=sel.SelectSelectorMode.DROPDOWN,
            )
        )
    return vol.Schema(fields)


async def _tablet(hass, chosen: list[str]) -> vol.Schema:
    users = [u for u in await hass.auth.async_get_users() if not u.system_generated and u.is_active]
    known = [sel.SelectOptionDict(value=u.id, label=u.name or u.id) for u in users]
    # an user deleted from Home Assistant must not block the page
    known += [sel.SelectOptionDict(value=c, label=c) for c in chosen if c not in {u.id for u in users}]
    return vol.Schema({
        vol.Optional(CONF_TABLETS): sel.SelectSelector(
            sel.SelectSelectorConfig(options=known, multiple=True, mode=sel.SelectSelectorMode.LIST)
        ),
        vol.Optional(CONF_VOICE_URL): TEXT,
    })


ADVANCED = vol.Schema({
    vol.Optional(CONF_MODELS): LONG,
    vol.Required(CONF_SNAPSHOT, default=DEFAULT_SNAPSHOT): sel.NumberSelector(
        sel.NumberSelectorConfig(min=20, max=400, step=10, mode=sel.NumberSelectorMode.SLIDER)
    ),
})


async def _check(hass, data: dict[str, Any]) -> dict[str, str]:
    """Try the keys for real, so that a typing mistake is found at once."""
    errors: dict[str, str] = {}
    session = async_get_clientsession(hass)
    one = False
    for prov, field in (("gemini", CONF_GEMINI), ("groq", CONF_GROQ), ("openrouter", CONF_OPENROUTER)):
        if key := (data.get(field) or "").strip():
            one = True
            if err := await check_key(session, prov, key):
                errors[field] = err
    if url := (data.get(CONF_CUSTOM_URL) or "").strip().rstrip("/"):
        one = True
        if not url.startswith(("http://", "https://")):
            errors[CONF_CUSTOM_URL] = "bad_url"
        elif not (data.get(CONF_CUSTOM_MODEL) or "").strip():
            errors[CONF_CUSTOM_MODEL] = "model_missing"
        elif err := await check_key(session, "custom", (data.get(CONF_CUSTOM_KEY) or "").strip(), url):
            errors[CONF_CUSTOM_URL] = err
    if not one:
        errors["base"] = "no_key"
    return errors


def _clean(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v.strip() if isinstance(v, str) else v for k, v in data.items() if v not in (None, "", [])}


class CasaAIConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """keys -> house -> devices -> voice -> shared tablet -> appearance"""

    VERSION = 1

    def __init__(self) -> None:
        self._keys: dict[str, Any] = {}
        self._opts: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> CasaAIOptionsFlow:
        return CasaAIOptionsFlow()

    def _form(self, step: str, schema: vol.Schema, values=None, errors=None, last=None):
        if values:
            schema = self.add_suggested_values_to_schema(schema, values)
        return self.async_show_form(
            step_id=step, data_schema=schema, errors=errors, description_placeholders=LINKS, last_step=last
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _check(self.hass, user_input)
            if not errors:
                self._keys = _clean(user_input)
                return await self.async_step_house()
        return self._form("user", KEYS, user_input, errors, False)

    async def async_step_house(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._opts |= _clean(user_input)
            return await self.async_step_devices()
        return self._form("house", HOUSE, last=False)

    async def async_step_devices(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            errors = _devices_errors(user_input)
            if not errors:
                self._opts |= _clean(user_input)
                return await self.async_step_voice()
        return self._form("devices", DEVICES, user_input, errors, False)

    async def async_step_voice(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._opts |= _clean(user_input)
            return await self.async_step_tablet()
        return self._form("voice", _voice(), last=False)

    async def async_step_tablet(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._opts |= _clean(user_input)
            return await self.async_step_look()
        return self._form("tablet", await _tablet(self.hass, []), last=False)

    async def async_step_look(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._opts |= _clean(user_input)
            return self.async_create_entry(title=DEFAULT_NAME, data=self._keys, options=self._opts)
        return self._form("look", _look(self.hass), last=True)

    async def _change_keys(self, step: str, entry: config_entries.ConfigEntry, user_input):
        errors: dict[str, str] = {}
        if user_input is not None:
            # an empty key means "leave the one I already have"; a single dash deletes it
            data = {k: v for k, v in {**entry.data, **_clean(user_input)}.items() if v != "-"}
            errors = await _check(self.hass, data)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)
        shown = {k: entry.data[k] for k in (CONF_CUSTOM_URL, CONF_CUSTOM_MODEL) if entry.data.get(k)}
        return self._form(step, KEYS, shown, errors, True)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        return await self._change_keys("reconfigure", self._get_reconfigure_entry(), user_input)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None):
        return await self._change_keys("reauth_confirm", self._get_reauth_entry(), user_input)


def _devices_errors(data: dict[str, Any]) -> dict[str, str]:
    if data.get(CONF_MODE) == MODE_MANUAL and not data.get(CONF_AREAS) and not data.get(CONF_INCLUDE):
        return {"base": "nothing_chosen"}
    return {}


class CasaAIOptionsFlow(config_entries.OptionsFlow):
    """The same questions, one at a time, whenever the user wants."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        return self.async_show_menu(
            step_id="init", menu_options=["house", "devices", "voice", "tablet", "look", "memory", "advanced"]
        )

    def _page(self, step: str, schema: vol.Schema, user_input, errors=None):
        if user_input is not None and not errors:
            # the fields of this page that were emptied must disappear from the options
            names = {str(k) for k in schema.schema}
            rest = {k: v for k, v in self.config_entry.options.items() if k not in names}
            return self.async_create_entry(data={**rest, **_clean(user_input)})
        values = user_input or self.config_entry.options
        return self.async_show_form(
            step_id=step, data_schema=self.add_suggested_values_to_schema(schema, values), errors=errors
        )

    async def async_step_house(self, user_input=None):
        return self._page("house", HOUSE, user_input)

    async def async_step_devices(self, user_input=None):
        return self._page("devices", DEVICES, user_input, _devices_errors(user_input) if user_input else None)

    async def async_step_voice(self, user_input=None):
        return self._page("voice", _voice(), user_input)

    async def async_step_tablet(self, user_input=None):
        chosen = list(self.config_entry.options.get(CONF_TABLETS) or [])
        return self._page("tablet", await _tablet(self.hass, chosen), user_input)

    async def async_step_look(self, user_input=None):
        return self._page("look", _look(self.hass), user_input)

    async def async_step_advanced(self, user_input=None):
        return self._page("advanced", ADVANCED, user_input)

    async def async_step_memory(self, user_input=None):
        memory = getattr(getattr(self.config_entry, "runtime_data", None), "memory", None)
        if memory is None:
            return self.async_abort(reason="not_loaded")
        if user_input is not None:
            await memory.replace(user_input.get("notes", ""))
            return self.async_create_entry(data=dict(self.config_entry.options))
        schema = self.add_suggested_values_to_schema(
            vol.Schema({vol.Optional("notes"): LONG}), {"notes": "\n".join(memory.notes)}
        )
        return self.async_show_form(step_id="memory", data_schema=schema)

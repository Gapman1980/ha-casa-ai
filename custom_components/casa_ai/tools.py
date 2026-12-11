"""The tools the AI can use."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from . import web
from .access import Access, Item, find

if TYPE_CHECKING:
    from .memory import Memory

_LOGGER = logging.getLogger(__name__)

ON_OFF = ("turn_on", "turn_off", "toggle")


class ToolError(Exception):
    """Told to the AI, so that it can correct itself."""


@dataclass
class Call:
    """A command ready to be executed."""

    entity_ids: list[str] = field(default_factory=list)
    labels: list[tuple[str, str, Any]] = field(default_factory=list)  # action, name, value: shown to the user
    services: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)


def _num(value: Any, low: float | None = None, high: float | None = None) -> float:
    try:
        num = float(str(value).replace("%", "").replace(",", ".").strip())
    except ValueError as err:
        raise ToolError(f"value must be a number, not {value!r}") from err
    if (low is not None and num < low) or (high is not None and num > high):
        raise ToolError(f"value {num} out of range {low}..{high}")
    return int(num) if num == int(num) else num


def service_for(item: Item, action: str, value: Any) -> tuple[str, str, dict[str, Any]]:
    """Translate an action into a Home Assistant service. Only what is listed here is possible."""
    dom = item.domain
    data: dict[str, Any] = {"entity_id": item.entity_id}
    attr = item.state.attributes

    def bad() -> ToolError:
        return ToolError(f"action {action!r} is not available for {item.entity_id}")

    if dom in ("light", "switch", "fan", "input_boolean", "media_player", "humidifier", "siren") and action in ON_OFF:
        return dom, action, data
    if dom in ("climate", "water_heater") and action in ("turn_on", "turn_off"):
        return dom, action, data
    if dom == "light":
        if action == "set_brightness":
            return dom, "turn_on", {**data, "brightness_pct": _num(value, 0, 100)}
        if action == "set_color":
            return dom, "turn_on", {**data, "color_name": str(value).lower().replace(" ", "")}
        if action == "set_color_temp":
            return dom, "turn_on", {**data, "color_temp_kelvin": _num(value, 1000, 10000)}
    elif dom in ("cover", "valve"):
        if action in ("open", "turn_on"):
            return dom, f"open_{dom}", data
        if action in ("close", "turn_off"):
            return dom, f"close_{dom}", data
        if action == "stop":
            return dom, f"stop_{dom}", data
        if action == "set_position":
            return dom, f"set_{dom}_position", {**data, "position": _num(value, 0, 100)}
    elif dom in ("climate", "water_heater"):
        if action == "set_temperature":
            return dom, action, {**data, "temperature": _num(value, attr.get("min_temp", 5), attr.get("max_temp", 80))}
        if action == "set_mode":
            modes = attr.get("hvac_modes" if dom == "climate" else "operation_list") or []
            if str(value) not in modes:
                raise ToolError(f"mode must be one of {', '.join(map(str, modes))}")
            if dom == "climate":
                return dom, "set_hvac_mode", {**data, "hvac_mode": str(value)}
            return dom, "set_operation_mode", {**data, "operation_mode": str(value)}
    elif dom == "fan" and action == "set_percentage":
        return dom, action, {**data, "percentage": _num(value, 0, 100)}
    elif dom == "humidifier" and action == "set_humidity":
        return dom, action, {**data, "humidity": _num(value, 0, 100)}
    elif dom == "media_player":
        simple = {
            "play": "media_play", "pause": "media_pause", "stop": "media_stop",
            "next": "media_next_track", "previous": "media_previous_track",
        }
        if action in simple:
            return dom, simple[action], data
        if action == "set_volume":
            return dom, "volume_set", {**data, "volume_level": _num(value, 0, 100) / 100}
        if action == "select_source":
            return dom, action, {**data, "source": str(value)}
    elif dom in ("scene", "script") and action in ("turn_on", "run", "start"):
        return dom, "turn_on", data
    elif dom == "script" and action in ("turn_off", "stop"):
        return dom, "turn_off", data
    elif dom == "lock" and action in ("lock", "unlock"):
        return dom, action, data
    elif dom == "alarm_control_panel" and action in ("arm_home", "arm_away", "arm_night"):
        return dom, f"alarm_{action}", data
    elif dom == "vacuum" and action in ("start", "pause", "stop", "return_home", "dock"):
        return dom, "return_to_base" if action in ("return_home", "dock") else action, data
    elif dom == "lawn_mower" and action in ("start", "pause", "dock", "return_home"):
        return dom, {"start": "start_mowing", "pause": "pause"}.get(action, "dock"), data
    elif dom in ("number", "input_number") and action == "set_value":
        return dom, action, {**data, "value": _num(value, attr.get("min"), attr.get("max"))}
    elif dom in ("select", "input_select") and action == "select_option":
        if str(value) not in (attr.get("options") or []):
            raise ToolError(f"option must be one of {', '.join(map(str, attr.get('options') or []))}")
        return dom, action, {**data, "option": str(value)}
    elif dom in ("button", "input_button") and action in ("press", "turn_on", "run"):
        return dom, "press", data
    elif dom == "todo":
        if action == "add_item":
            return dom, action, {**data, "item": str(value)}
        if action == "complete_item":
            return dom, "update_item", {**data, "item": str(value), "status": "completed"}
        if action == "remove_item":
            return dom, action, {**data, "item": str(value)}
    raise bad()


def needs_confirm(item: Item, action: str) -> bool:
    """Opening a lock always asks; what only makes things safer does not."""
    if action == "unlock":
        return True
    if action in ("lock", "arm_home", "arm_away", "arm_night"):
        return False
    return item.sensitive


SPECS: list[dict[str, Any]] = [
    {
        "name": "control",
        "description": "Operate one or more devices of the house. Use exact entity_id values. Devices marked "
        "[asks confirmation] can be called normally: the system itself asks the user.",
        "parameters": {
            "type": "object",
            "properties": {
                "entity_ids": {"type": "array", "items": {"type": "string"}},
                "action": {
                    "type": "string",
                    "description": "turn_on, turn_off, toggle, open, close, stop, set_position (0-100), set_brightness "
                    "(0-100), set_color (english name), set_color_temp (kelvin), set_temperature, set_mode, "
                    "set_percentage, set_humidity, play, pause, next, previous, set_volume (0-100), select_source, "
                    "lock, unlock, arm_home, arm_away, arm_night, start, dock, set_value, select_option, press, run, "
                    "add_item, complete_item, remove_item (to-do lists)",
                },
                "value": {"type": "string", "description": "only for the actions that need one"},
            },
            "required": ["entity_ids", "action"],
        },
    },
    {
        "name": "find_entities",
        "description": "Search the entities of the house by name, room or domain and read their state now. Use it when "
        "what you need is not in the house snapshot.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "words of the name or room"},
                "domain": {"type": "string", "description": "e.g. light, sensor, climate"},
                "area": {"type": "string"},
            },
        },
    },
    {
        "name": "history",
        "description": "Past values of one entity: minimum, maximum, average and changes.",
        "parameters": {
            "type": "object",
            "properties": {
                "entity_id": {"type": "string"},
                "hours": {"type": "number", "description": "how many hours back, 1-168"},
            },
            "required": ["entity_id"],
        },
    },
    {
        "name": "weather_forecast",
        "description": "Weather forecast for the next days.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "agenda",
        "description": "Events of the calendars and open items of the to-do lists.",
        "parameters": {
            "type": "object",
            "properties": {"days": {"type": "number", "description": "how many days ahead, 1-30"}},
        },
    },
    {
        "name": "remember",
        "description": "Save a preference or a fact for good, only when the user asks to remember it. Never passwords, "
        "PINs or bank data.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
    },
    {
        "name": "forget",
        "description": "Delete from memory the notes containing these words.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
    },
]
WEB_SPECS: list[dict[str, Any]] = [
    {
        "name": "web_search",
        "description": "Search the internet (recent news and Wikipedia) for things outside the house: current events, "
        "sport, people, places. Use a few keywords.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "place_weather",
        "description": "Weather of any town in the world. For the weather at home use weather_forecast.",
        "parameters": {"type": "object", "properties": {"place": {"type": "string"}}, "required": ["place"]},
    },
]
WEB_TOOLS = [{"type": "function", "function": s} for s in WEB_SPECS]
OPENAI_TOOLS = [{"type": "function", "function": s} for s in SPECS]


class Toolbox:
    """Runs the tools for one question."""

    def __init__(
        self, hass: HomeAssistant, access: Access, memory: Memory, context: Context, lang: str = "en",
        internet: bool = False,
    ) -> None:
        self.lang = lang
        self.internet = internet
        self.hass = hass
        self.access = access
        self.memory = memory
        self.context = context
        self.pending: Call | None = None  # a command waiting for the user's yes

    async def run(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Run a tool; errors go back to the AI."""
        func = getattr(self, f"_t_{name}", None)
        if func is None:
            return {"error": f"unknown tool {name}"}
        try:
            return await func(**args)
        except ToolError as err:
            return {"error": str(err)}
        except TypeError as err:
            return {"error": f"wrong arguments: {err}"}
        except HomeAssistantError as err:
            return {"error": str(err) or type(err).__name__}
        except Exception as err:  # noqa: BLE001
            _LOGGER.exception("Tool %s failed", name)
            return {"error": type(err).__name__}

    # ------------------------------------------------------------ commands
    async def _t_control(self, entity_ids: list[str] | str, action: str, value: Any = None) -> dict[str, Any]:
        ids = [entity_ids] if isinstance(entity_ids, str) else [str(e) for e in entity_ids]
        items = self.access.items()
        action = action.strip().lower()
        free = Call()
        ask = Call()
        for eid in dict.fromkeys(ids):
            item = items.get(eid)
            if item is None:
                raise ToolError(f"{eid} does not exist or the user has not allowed it")
            if not item.control:
                raise ToolError(f"{eid} is read only")
            target = ask if needs_confirm(item, action) else free
            target.entity_ids.append(eid)
            target.labels.append((action, item.name, value))
            target.services.append(service_for(item, action, value))
        out: dict[str, Any] = {}
        if free.services:
            out = await self.execute(free)
        if ask.services:
            if self.pending:
                self.pending.entity_ids += ask.entity_ids
                self.pending.labels += ask.labels
                self.pending.services += ask.services
            else:
                self.pending = ask
            out["confirmation_required"] = ask.entity_ids
        return out

    async def execute(self, call: Call) -> dict[str, Any]:
        """Run the services with the rights of the user who is talking."""
        for domain, service, data in call.services:
            async with asyncio.timeout(20):
                await self.hass.services.async_call(domain, service, data, blocking=True, context=self.context)
        await asyncio.sleep(0.4)
        return {
            "done": True,
            "states": {e: s.state for e in call.entity_ids if (s := self.hass.states.get(e))},
        }

    # ------------------------------------------------------------ reading
    async def _t_find_entities(self, query: str = "", domain: str = "", area: str = "") -> dict[str, Any]:
        found = find(self.access.items(), query, domain, area)
        if not found:
            return {"result": "nothing found among the entities allowed by the user"}
        return {"entities": [i.line() for i in found]}

    async def _t_history(self, entity_id: str, hours: float = 24) -> dict[str, Any]:
        if entity_id not in self.access.items():
            raise ToolError(f"{entity_id} does not exist or the user has not allowed it")
        if "recorder" not in self.hass.config.components:
            raise ToolError("history is not available in this Home Assistant")
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        end = dt_util.utcnow()
        start = end - timedelta(hours=min(168.0, max(0.5, float(hours))))
        rows = await get_instance(self.hass).async_add_executor_job(
            lambda: history.state_changes_during_period(
                self.hass, start, end, entity_id, include_start_time_state=True, no_attributes=True
            )
        )
        states = [s for s in rows.get(entity_id, []) if s.state not in ("unknown", "unavailable")]
        if not states:
            return {"result": "no data in this period"}
        nums = []
        for s in states:
            try:
                nums.append(float(s.state))
            except ValueError:
                nums = []
                break
        if len(nums) > 1:
            times = [max(s.last_changed, start) for s in states]
            spans = [(b - a).total_seconds() for a, b in zip(times, [*times[1:], end], strict=True)]
            total = sum(spans) or 1
            lo, hi = nums.index(min(nums)), nums.index(max(nums))
            return {
                "min": nums[lo], "min_at": _when(times[lo]), "max": nums[hi], "max_at": _when(times[hi]),
                "average": round(sum(n * w for n, w in zip(nums, spans, strict=True)) / total, 2),
                "first": nums[0], "last": nums[-1], "change": round(nums[-1] - nums[0], 3),
            }
        return {"changes": [f"{_when(max(s.last_changed, start))} {s.state}" for s in states[-30:]], "count": len(states)}

    async def _t_weather_forecast(self) -> dict[str, Any]:
        for item in self.access.items().values():
            if item.domain != "weather":
                continue
            for kind in ("daily", "twice_daily", "hourly"):
                try:
                    res = await self.hass.services.async_call(
                        "weather", "get_forecasts", {"entity_id": item.entity_id, "type": kind},
                        blocking=True, return_response=True, context=self.context,
                    )
                except HomeAssistantError:
                    continue
                rows = (res or {}).get(item.entity_id, {}).get("forecast") or []
                if rows:
                    keep = (
                        "datetime", "condition", "temperature", "templow", "precipitation",
                        "precipitation_probability", "wind_speed",
                    )
                    return {"now": item.line(), kind: [{k: r[k] for k in keep if k in r} for r in rows[:7]]}
            return {"now": item.line()}
        raise ToolError("no weather entity is allowed")

    async def _t_agenda(self, days: float = 7) -> dict[str, Any]:
        out: dict[str, Any] = {}
        now = dt_util.now()
        for item in self.access.items().values():
            try:
                if item.domain == "calendar":
                    res = await self.hass.services.async_call(
                        "calendar", "get_events",
                        {
                            "entity_id": item.entity_id,
                            "start_date_time": now.isoformat(),
                            "end_date_time": (now + timedelta(days=min(30, max(1, days)))).isoformat(),
                        },
                        blocking=True, return_response=True, context=self.context,
                    )
                    rows = (res or {}).get(item.entity_id, {}).get("events") or []
                    out[item.name] = [f"{r.get('start')} {r.get('summary')}" for r in rows[:20]]
                elif item.domain == "todo":
                    res = await self.hass.services.async_call(
                        "todo", "get_items", {"entity_id": item.entity_id, "status": ["needs_action"]},
                        blocking=True, return_response=True, context=self.context,
                    )
                    rows = (res or {}).get(item.entity_id, {}).get("items") or []
                    out[f"{item.name} ({item.entity_id})"] = [r.get("summary") for r in rows[:30]]
            except HomeAssistantError as err:
                out[item.name] = f"error: {err}"
        return out or {"result": "no calendar or list is allowed"}

    # ------------------------------------------------------------ internet
    async def _t_web_search(self, query: str) -> dict[str, Any]:
        if not self.internet:
            raise ToolError("the user has turned off the internet search")
        country = self.hass.config.country or "US"
        return await web.search(async_get_clientsession(self.hass), query[:200], self.lang, country)

    async def _t_place_weather(self, place: str) -> dict[str, Any]:
        if not self.internet:
            raise ToolError("the user has turned off the internet search")
        return await web.weather(async_get_clientsession(self.hass), place[:100], self.lang)

    # ------------------------------------------------------------ memory
    async def _t_remember(self, text: str) -> dict[str, Any]:
        await self.memory.add(text)
        return {"saved": text}

    async def _t_forget(self, text: str) -> dict[str, Any]:
        return {"deleted": await self.memory.remove(text)}


def _when(when: Any) -> str:
    return dt_util.as_local(when).strftime("%d/%m %H:%M")

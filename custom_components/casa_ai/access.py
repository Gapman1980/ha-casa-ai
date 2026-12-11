"""What the AI may see and do. These rules are applied by code: the AI cannot skip them."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from homeassistant.components.homeassistant.exposed_entities import async_should_expose
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .const import (
    CONF_AREAS,
    CONF_CONFIRM,
    CONF_EXCLUDE,
    CONF_INCLUDE,
    CONF_MODE,
    CONF_READ_ONLY,
    CONF_TRUSTED,
    DOMAIN,
    MODE_ALL,
    MODE_ASSIST,
)

# Domains the AI can control, the most useful first
CONTROL = (
    "light", "cover", "climate", "switch", "fan", "media_player", "scene", "script", "lock", "alarm_control_panel",
    "vacuum", "lawn_mower", "humidifier", "water_heater", "valve", "siren", "input_boolean", "input_number",
    "input_select", "number", "select", "button", "input_button", "todo",
)
READ = (
    "sensor", "binary_sensor", "weather", "person", "sun", "calendar", "input_text", "input_datetime", "timer",
    "counter", "zone", "event",
)
# Never shown to the AI, even when exposed
NEVER = ("automation", "update", "camera", "image", "device_tracker", "conversation", "stt", "tts", "notify", "remote")

SENSITIVE_DOMAINS = ("lock", "alarm_control_panel", "valve", "siren", "button", "input_button", "script")
SENSITIVE_CLASSES = ("garage", "gate", "door")
SENSITIVE_WORDS = re.compile(
    r"cancell|portone|porta\b|serranda|basculante|garage|allarm|antifurt|sirena|caldaia|forno|fornell|piano.?cottura"
    r"|stufa|\bgas\b|generale|contatore|frigo|congelator|freezer|router|modem|server|\bnas\b|pozzo|irrigazion"
    r"|gate|front.?door|\bdoor\b|alarm|siren|boiler|oven|stove|cooktop|heater|main.?(switch|breaker|valve)|fridge"
    r"|furnace|sprinkler|pump|pompa",
    re.I,
)


def norm(text: str) -> str:
    """lower case, no accents, no punctuation"""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


@dataclass
class Item:
    """One entity the AI may see."""

    entity_id: str
    name: str
    area: str
    state: State
    aliases: tuple[str, ...]
    control: bool
    sensitive: bool

    @property
    def domain(self) -> str:
        return self.entity_id.partition(".")[0]

    def line(self) -> str:
        """One line of the house snapshot."""
        st, attr = self.state, self.state.attributes
        val = st.state
        if unit := attr.get("unit_of_measurement"):
            val += f" {unit}"
        extra = []
        if (b := attr.get("brightness")) is not None:
            extra.append(f"{round(b / 2.55)}%")
        if (p := attr.get("current_position")) is not None:
            extra.append(f"pos {p}%")
        if (c := attr.get("current_temperature")) is not None:
            extra.append(f"now {c}")
        if self.domain in ("climate", "water_heater", "weather") and (t := attr.get("temperature")) is not None:
            extra.append(f"{'temp' if self.domain == 'weather' else 'target'} {t}")
        if self.domain == "climate" and (a := attr.get("hvac_action")):
            extra.append(str(a))
        if self.domain == "media_player" and (m := attr.get("media_title")):
            extra.append(str(m)[:40])
        if self.domain == "binary_sensor" and (dc := attr.get("device_class")):
            extra.append(str(dc))
        flags = "" if self.control else " [read only]"
        if self.sensitive and self.control:
            flags = " [asks confirmation]"
        return (
            f"{self.entity_id} | {self.name}" + (f" | {self.area}" if self.area else "")
            + f" | {val}" + (f" ({', '.join(extra)})" if extra else "") + flags
        )


class Access:
    """The entities allowed by the user's choices."""

    def __init__(self, hass: HomeAssistant, options: dict[str, Any]) -> None:
        self.hass = hass
        self.mode = options.get(CONF_MODE, MODE_ASSIST)
        self.areas = set(options.get(CONF_AREAS) or [])
        self.include = set(options.get(CONF_INCLUDE) or [])
        self.exclude = set(options.get(CONF_EXCLUDE) or [])
        self.read_only = set(options.get(CONF_READ_ONLY) or [])
        self.confirm = set(options.get(CONF_CONFIRM) or [])
        self.trusted = set(options.get(CONF_TRUSTED) or [])

    @callback
    def items(self) -> dict[str, Item]:
        """All the allowed entities, with state. Recomputed at every question."""
        ent_reg, dev_reg, area_reg = er.async_get(self.hass), dr.async_get(self.hass), ar.async_get(self.hass)
        out: dict[str, Item] = {}
        for state in self.hass.states.async_all():
            eid = state.entity_id
            dom = state.domain
            if eid in self.exclude or dom in NEVER or (dom not in CONTROL and dom not in READ):
                continue
            reg = ent_reg.async_get(eid)
            if reg and reg.platform == DOMAIN:
                continue
            area_id = None
            if reg:
                dev = dev_reg.async_get(reg.device_id) if reg.device_id else None
                area_id = reg.area_id or (dev.area_id if dev else None)
            if eid not in self.include and not self._allowed(eid, reg, area_id):
                continue
            area = area_reg.async_get_area(area_id) if area_id else None
            name = str(state.attributes.get("friendly_name") or eid)
            aliases = tuple(a for a in (reg.aliases if reg else ()) if isinstance(a, str))
            out[eid] = Item(
                eid, name, area.name if area else "", state, aliases,
                dom in CONTROL and eid not in self.read_only, self._sensitive(eid, dom, name, state),
            )
        return out

    def _allowed(self, eid: str, reg: er.RegistryEntry | None, area_id: str | None) -> bool:
        if self.mode == MODE_ASSIST:
            return async_should_expose(self.hass, "conversation", eid)
        if self.mode == MODE_ALL:
            return not (reg and (reg.entity_category or reg.hidden_by))
        return bool(area_id and area_id in self.areas and not (reg and (reg.entity_category or reg.hidden_by)))

    def _sensitive(self, eid: str, dom: str, name: str, state: State) -> bool:
        if eid in self.confirm:
            return True
        if eid in self.trusted:
            return False
        if dom in SENSITIVE_DOMAINS:
            return True
        if dom == "cover" and state.attributes.get("device_class") in SENSITIVE_CLASSES:
            return True
        if dom in ("light", "todo", "climate", "humidifier", "media_player", "vacuum", "lawn_mower"):
            return False
        return bool(SENSITIVE_WORDS.search(f"{name} {eid.partition('.')[2].replace('_', ' ')}"))


def snapshot(items: dict[str, Item], limit: int) -> str:
    """The house in a few lines, so that most questions need a single round trip."""
    order = {d: i for i, d in enumerate((*CONTROL, *READ))}
    good = [i for i in items.values() if i.state.state not in ("unavailable", "unknown")]
    good.sort(key=lambda i: (order.get(i.domain, 99), i.area == "", i.area, i.name))
    if len(good) <= limit:
        shown = good
    else:  # leave at least a third of the room to the sensors
        ctrl = [i for i in good if i.domain in CONTROL]
        read = [i for i in good if i.domain not in CONTROL]
        n_read = min(len(read), max(limit // 3, limit - len(ctrl)))
        shown = ctrl[: limit - n_read] + read[:n_read]
    text = "\n".join(i.line() for i in shown)
    if len(shown) < len(items):
        text += f"\n(+{len(items) - len(shown)} more entities: use the find_entities tool)"
    return text


def find(items: dict[str, Item], query: str = "", domain: str = "", area: str = "", limit: int = 40) -> list[Item]:
    """Search among the allowed entities, best match first."""
    words = norm(query).split()
    out = []
    for it in items.values():
        if domain and it.domain != domain:
            continue
        if area and norm(area) not in norm(it.area):
            continue
        hay = norm(f"{it.entity_id} {it.name} {it.area} {' '.join(it.aliases)}")
        # drop the last letter: kitchen light / kitchen lights, luce / luci
        score = sum((w in hay) or (len(w) > 3 and w[:-1] in hay) for w in words)
        if not words or score:
            out.append((score, it))
    best = max((s for s, _ in out), default=0)
    out = [(s, i) for s, i in out if s >= best - (1 if best > 2 else 0)]
    out.sort(key=lambda x: -x[0])
    return [i for _, i in out[:limit]]

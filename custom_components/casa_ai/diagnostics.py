"""Diagnostics file for problem reports: never keys, rules, people or memory."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .access import Access
from .const import CONF_MODE, VERSION


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    items = Access(hass, dict(entry.options)).items()
    return {
        "version": VERSION,
        "providers": sorted(k for k, v in entry.data.items() if v and k.endswith("_key")),
        "access_mode": entry.options.get(CONF_MODE),
        "entities": len(items),
        "need_confirmation": sum(i.sensitive and i.control for i in items.values()),
        "models": [
            {"model": m.label, "answers": m.answers, "errors": m.errors, "last_error": m.last_error}
            for m in entry.runtime_data.chain.models
        ],
        "notes": len(entry.runtime_data.memory.notes),
        "pipeline": bool(entry.runtime_data.memory.pipeline_id),
    }

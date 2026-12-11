"""Which AI is answering."""
from __future__ import annotations

import time
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    async_add_entities([ModelSensor(entry)])


class ModelSensor(SensorEntity):
    """The last model that answered, with the state of the whole chain."""

    _attr_has_entity_name = True
    _attr_translation_key = "model"
    _attr_icon = "mdi:brain"
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({"models"})

    def __init__(self, entry: ConfigEntry) -> None:
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}-model"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    async def async_added_to_hass(self) -> None:
        chain = self.entry.runtime_data.chain
        chain.listeners.append(self._changed)
        self.async_on_remove(lambda: chain.listeners.remove(self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> str | None:
        last = self.entry.runtime_data.chain.last
        return last.name if last else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        now = time.monotonic()
        return {
            "models": [
                {
                    "model": m.label, "answers": m.answers, "errors": m.errors, "last_error": m.last_error,
                    "resting_seconds": max(0, round(m.ko_until - now)),
                }
                for m in self.entry.runtime_data.chain.models
            ]
        }

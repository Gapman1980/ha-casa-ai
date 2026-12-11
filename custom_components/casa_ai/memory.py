"""Permanent memory: what the family asked to remember, saved inside Home Assistant."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .access import norm
from .const import DOMAIN

MAX_NOTES = 100


class Memory:
    """Notes and the id of the voice assistant we created."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self.notes: list[str] = []
        self.pipeline_id: str | None = None
        self.dashboards: list[str] = []

    async def load(self) -> None:
        data = await self._store.async_load() or {}
        self.notes = list(data.get("notes") or [])
        self.pipeline_id = data.get("pipeline_id")
        self.dashboards = list(data.get("dashboards") or [])

    async def save(self) -> None:
        await self._store.async_save(
            {"notes": self.notes, "pipeline_id": self.pipeline_id, "dashboards": self.dashboards}
        )

    async def add(self, text: str) -> None:
        text = " ".join(text.split())[:300]
        if text and text not in self.notes:
            self.notes = [*self.notes, text][-MAX_NOTES:]
            await self.save()

    async def remove(self, text: str) -> list[str]:
        words = norm(text).split()
        gone = [n for n in self.notes if words and all(w in norm(n) for w in words)]
        if gone:
            self.notes = [n for n in self.notes if n not in gone]
            await self.save()
        return gone

    async def replace(self, text: str) -> None:
        self.notes = [" ".join(x.split())[:300] for x in (text or "").splitlines() if x.strip()][-MAX_NOTES:]
        await self.save()

    async def delete(self) -> None:
        await self._store.async_remove()

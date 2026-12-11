"""Optional: who is talking. Uses the "Casa AI - Voices" add-on, found automatically."""
from __future__ import annotations

import hashlib
import logging
import time
from typing import Any

import aiohttp

from .const import REPOSITORY

_LOGGER = logging.getLogger(__name__)
PORT = 8095
SPEAKER_SECONDS = 600


def addresses(manual: str) -> list[str]:
    """Where the add-on can be. The Supervisor names it after the repository it comes from."""
    if manual.strip():
        return [manual.strip().rstrip("/")]
    repo = hashlib.sha1(REPOSITORY.lower().encode()).hexdigest()[:8]  # noqa: S324 - not for security
    return [f"http://{h}-casa-ai-voice:{PORT}" for h in (repo, "local")]


class VoiceId:
    """Client of the add-on and memory of who is talking on each shared tablet."""

    def __init__(self, session: aiohttp.ClientSession, manual: str) -> None:
        self._session = session
        self._hosts = addresses(manual)
        self._found: tuple[str | None, float] = (None, 0)
        self._speakers: dict[str, tuple[str, float]] = {}

    async def address(self) -> str | None:
        """The add-on, or None. The answer is remembered for a while."""
        host, until = self._found
        if time.monotonic() < until:
            return host
        host = None
        for base in self._hosts:
            try:
                async with self._session.get(f"{base}/health", timeout=aiohttp.ClientTimeout(total=2)) as resp:
                    if resp.status == 200 and (await resp.json()).get("service") == "casa_ai_voice":
                        host = base
                        break
            except (aiohttp.ClientError, TimeoutError, ValueError):
                continue
        self._found = (host, time.monotonic() + (300 if host else 30))
        return host

    async def call(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        base = await self.address()
        if base is None:
            return {"error": "not_available"}
        try:
            async with self._session.request(
                "POST" if body is not None else "GET", f"{base}/{path}", json=body,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                data = await resp.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            _LOGGER.debug("Voice add-on: %s", err)
            self._found = (None, 0)
            return {"error": "not_available"}
        return data if isinstance(data, dict) else {}

    # who is talking: just a courtesy for the answers, it never gives more permissions
    def set_speaker(self, user_id: str, name: str) -> None:
        if name:
            self._speakers[user_id] = (name, time.monotonic() + SPEAKER_SECONDS)
        else:
            self._speakers.pop(user_id, None)

    def speaker(self, user_id: str | None) -> str | None:
        name, until = self._speakers.get(user_id or "", (None, 0))
        return name if time.monotonic() < until else None

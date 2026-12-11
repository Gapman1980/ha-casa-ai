"""AI providers: one OpenAI-compatible client, automatic model choice and automatic switching."""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import (
    CONF_CUSTOM_KEY,
    CONF_CUSTOM_MODEL,
    CONF_CUSTOM_URL,
    CONF_GEMINI,
    CONF_GROQ,
    CONF_OPENROUTER,
)

_LOGGER = logging.getLogger(__name__)

GEMINI_NATIVE = "https://generativelanguage.googleapis.com/v1beta"
BASES = {
    "gemini": GEMINI_NATIVE + "/openai",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}
KEY_OF = {"gemini": CONF_GEMINI, "groq": CONF_GROQ, "openrouter": CONF_OPENROUTER}

# Models that did well in our tests, tried first when the account has them. The rest is chosen automatically.
PREFERRED = {
    "gemini": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3.6-flash"],
    "groq": ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b"],
    "openrouter": [],
}
MAX_MODELS = {"gemini": 5, "groq": 2, "openrouter": 3}
FIRST_TOKEN_TIMEOUT = {"custom": 90}
DEFAULT_FIRST_TOKEN_TIMEOUT = 12
NEXT_TOKEN_TIMEOUT = 25


class ProviderError(Exception):
    """A model did not answer."""

    def __init__(self, message: str, status: int = 0, wait: float = 60) -> None:
        super().__init__(message)
        self.status = status
        self.wait = wait


class AllModelsFailed(Exception):
    """No model of the chain answered."""


@dataclass
class Model:
    """One model of the chain."""

    provider: str
    name: str
    base: str
    key: str
    ko_until: float = 0
    last_error: str = ""
    answers: int = 0
    errors: int = 0

    @property
    def label(self) -> str:
        return f"{self.provider}: {self.name}"


def _headers(key: str) -> dict[str, str]:
    head = {"Content-Type": "application/json"}
    if key:
        head["Authorization"] = f"Bearer {key}"
    return head


async def list_models(session: aiohttp.ClientSession, base: str, key: str) -> list[dict[str, Any]]:
    """Models available to this key. Raises ProviderError (status 400/401/403 = wrong key)."""
    try:
        async with session.get(
            f"{base}/models", headers=_headers(key), timeout=aiohttp.ClientTimeout(total=20)
        ) as resp:
            if resp.status != 200:
                raise ProviderError(f"HTTP {resp.status}", resp.status)
            body = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise ProviderError(str(err) or type(err).__name__) from err
    items = body.get("data") if isinstance(body, dict) else None
    return [m for m in items or [] if isinstance(m, dict) and m.get("id")]


async def check_key(session: aiohttp.ClientSession, provider: str, key: str, base: str = "") -> str | None:
    """None = the key works, otherwise an error code for the config flow."""
    base = base or BASES[provider]
    try:
        if provider == "openrouter":  # its model list is public: ask for the key instead
            async with session.get(
                f"{base}/key", headers=_headers(key), timeout=aiohttp.ClientTimeout(total=20)
            ) as resp:
                if resp.status in (401, 403):
                    return "invalid_auth"
                return None if resp.status == 200 else "cannot_connect"
        await list_models(session, base, key)
    except ProviderError as err:
        return "invalid_auth" if err.status in (400, 401, 403) else "cannot_connect"
    except (aiohttp.ClientError, TimeoutError):
        return "cannot_connect"
    return None


def choose_models(provider: str, items: list[dict[str, Any]]) -> list[str]:
    """Pick the models to use, best first."""
    ids = [str(m["id"]).removeprefix("models/") for m in items]
    chosen = [m for m in PREFERRED[provider] if m in ids]
    if provider == "gemini":
        rest = [m for m in ids if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-lite)?", m)]
        rest.sort(key=lambda m: (m.endswith("-lite"), [int(x) for x in re.findall(r"\d+", m)]), reverse=True)
    elif provider == "groq":
        rest = []
    else:  # openrouter: free models able to use tools, the most capable (longest context) first
        free = [
            m for m in items
            if str(m["id"]).endswith(":free") and "tools" in (m.get("supported_parameters") or [])
        ]
        free.sort(key=lambda m: m.get("context_length") or 0, reverse=True)
        rest = [str(m["id"]) for m in free]
    for m in rest:
        if m not in chosen:
            chosen.append(m)
    return chosen[: MAX_MODELS[provider]]


async def build_chain(session: aiohttp.ClientSession, data: dict[str, Any], manual: str = "") -> list[Model]:
    """Build the chain of models from the keys. `manual`: one `provider: model` per line, replaces the choice."""
    wanted: list[tuple[str, str]] = []
    for line in (manual or "").splitlines():
        prov, _, name = line.partition(":")
        if name.strip() and prov.strip().lower() in (*BASES, "custom"):
            wanted.append((prov.strip().lower(), name.strip()))
    custom_url = (data.get(CONF_CUSTOM_URL) or "").strip().rstrip("/")
    custom_key = (data.get(CONF_CUSTOM_KEY) or "").strip()

    def _make(prov: str, name: str) -> Model | None:
        if prov == "custom":
            return Model(prov, name, custom_url, custom_key) if custom_url else None
        key = (data.get(KEY_OF[prov]) or "").strip()
        return Model(prov, name, BASES[prov], key) if key else None

    if wanted:
        return [m for m in (_make(p, n) for p, n in wanted) if m]

    chain: list[Model] = []
    if custom_url and data.get(CONF_CUSTOM_MODEL):
        chain.append(Model("custom", data[CONF_CUSTOM_MODEL].strip(), custom_url, custom_key))

    async def _provider(prov: str) -> list[str]:
        try:
            return choose_models(prov, await list_models(session, BASES[prov], data[KEY_OF[prov]].strip()))
        except ProviderError as err:
            _LOGGER.warning("Cannot read the models of %s: %s", prov, err)
            return PREFERRED[prov][:2]

    provs = [p for p in BASES if (data.get(KEY_OF[p]) or "").strip()]
    for prov, names in zip(provs, await asyncio.gather(*(_provider(p) for p in provs)), strict=True):
        chain.extend(m for m in (_make(prov, n) for n in names) if m)
    return chain


class Chain:
    """Asks the models in order: the first one that answers wins."""

    def __init__(self, session: aiohttp.ClientSession, models: list[Model]) -> None:
        self.session = session
        self.models = models
        self.last: Model | None = None
        self.listeners: list[Any] = []

    def _mark(self, model: Model, err: ProviderError | None) -> None:
        if err is None:
            model.answers += 1
            model.last_error, model.ko_until = "", 0
            self.last = model
        else:
            model.errors += 1
            model.last_error, model.ko_until = str(err)[:200], time.monotonic() + err.wait
            _LOGGER.debug("%s failed: %s", model.label, err)
        for cb in self.listeners:
            cb()

    async def stream(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncGenerator[tuple[str, Any]]:
        """Yield ("text", str) while it is written and, at the end, ("tools", list)."""
        now = time.monotonic()
        ready = [m for m in self.models if m.ko_until <= now]
        # everything resting: try anyway, the ones closer to recovery first
        order = ready or sorted(self.models, key=lambda m: m.ko_until)
        for model in order:
            started = False
            try:
                async for item in self._call(model, messages, tools):
                    started = True
                    yield item
                if not started:
                    raise ProviderError("empty answer", wait=30)
            except ProviderError as err:
                self._mark(model, err)
                if started:  # half an answer is already on screen: do not start again with another model
                    raise AllModelsFailed(str(err)) from err
                continue
            self._mark(model, None)
            return
        raise AllModelsFailed("; ".join(f"{m.label}: {m.last_error}" for m in order) or "no model configured")

    def _adapt(self, model: Model, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Gemini wants its thought signatures back, the others do not accept them."""
        out = []
        for msg in messages:
            if msg.get("tool_calls"):
                calls = []
                for call in msg["tool_calls"]:
                    call = {k: v for k, v in call.items() if k in ("id", "type", "function", "extra_content")}
                    if model.provider != "gemini":
                        call.pop("extra_content", None)
                    elif "extra_content" not in call:
                        call["extra_content"] = {
                            "google": {"thought_signature": "skip_thought_signature_validator"}
                        }
                    calls.append(call)
                msg = {**msg, "tool_calls": calls}
            out.append(msg)
        return out

    async def _call(
        self, model: Model, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncGenerator[tuple[str, Any]]:
        body: dict[str, Any] = {"model": model.name, "messages": self._adapt(model, messages), "stream": True}
        if tools:
            body["tools"] = tools
        if model.provider == "gemini":
            body["reasoning_effort"] = "low"
        first = FIRST_TOKEN_TIMEOUT.get(model.provider, DEFAULT_FIRST_TOKEN_TIMEOUT)
        resp: aiohttp.ClientResponse | None = None
        calls: dict[int, dict[str, Any]] = {}
        try:
            async with asyncio.timeout(first):
                resp = await self.session.post(
                    f"{model.base}/chat/completions",
                    json=body,
                    headers=_headers(model.key),
                    timeout=aiohttp.ClientTimeout(total=None, sock_connect=10),
                )
            if resp.status != 200:
                async with asyncio.timeout(10):
                    text = (await resp.text())[:500]
                raise ProviderError(f"HTTP {resp.status} {_short(text)}", resp.status, _wait(resp, text))
            got = False
            end = time.monotonic() + first
            while True:
                async with asyncio.timeout(NEXT_TOKEN_TIMEOUT if got else max(1, end - time.monotonic())):
                    raw = await resp.content.readline()
                if not raw:
                    break
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                except ValueError:
                    continue
                if isinstance(chunk, dict) and chunk.get("error"):
                    raise ProviderError(_short(json.dumps(chunk["error"])), wait=45)
                choice = ((chunk.get("choices") or [None])[0] if isinstance(chunk, dict) else None) or {}
                delta = choice.get("delta") or {}
                for call in delta.get("tool_calls") or []:
                    got = True
                    self._merge(calls, call)
                if delta.get("content"):
                    got = True
                    yield "text", delta["content"]
        except TimeoutError as err:
            raise ProviderError("no answer in time", wait=180) from err
        except (aiohttp.ClientError, ValueError) as err:
            # a line longer than the buffer raises ValueError
            raise ProviderError(str(err) or type(err).__name__) from err
        finally:
            if resp is not None:
                resp.close()
        if calls:
            yield "tools", [calls[i] for i in sorted(calls)]

    @staticmethod
    def _merge(calls: dict[int, dict[str, Any]], part: dict[str, Any]) -> None:
        idx = part.get("index")
        func = part.get("function") or {}
        if idx is None:  # some servers do not number the calls
            idx = len(calls) if func.get("name") or not calls else max(calls)
        elif idx in calls and part.get("id") and calls[idx]["id"] != part["id"] and func.get("name"):
            idx = max(calls) + 1  # same number for two different calls
        cur = calls.setdefault(
            idx, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}}
        )
        if part.get("id"):
            cur["id"] = part["id"]
        if func.get("name"):
            cur["function"]["name"] = func["name"]
        if func.get("arguments"):
            args = func["arguments"]
            cur["function"]["arguments"] += args if isinstance(args, str) else json.dumps(args)
        if part.get("extra_content"):
            cur["extra_content"] = part["extra_content"]


def _short(text: str) -> str:
    found = re.search(r'"message"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    return (found.group(1) if found else text).replace("\\n", " ").strip()[:200]


def _wait(resp: aiohttp.ClientResponse, text: str) -> float:
    """How long to leave the model alone after an error."""
    if resp.status in (401, 403):
        return 1800
    if resp.status == 404:
        return 86400
    if resp.status == 429:
        try:
            return min(3600.0, max(10.0, float(resp.headers.get("Retry-After", ""))))
        except ValueError:
            pass
        return 1800 if re.search(r"per.?day|daily", text, re.I) else 60
    return 60


# ---------------------------------------------------------------- Gemini voice (same key as the chat)
async def gemini_native_models(session: aiohttp.ClientSession, key: str) -> list[str]:
    """All the models of the key, voice included."""
    async with session.get(
        f"{GEMINI_NATIVE}/models?pageSize=1000",
        headers={"x-goog-api-key": key},
        timeout=aiohttp.ClientTimeout(total=20),
    ) as resp:
        resp.raise_for_status()
        body = await resp.json()
    return [str(m["name"]).removeprefix("models/") for m in body.get("models", [])]


async def gemini_generate(
    session: aiohttp.ClientSession, key: str, model: str, body: dict[str, Any], timeout: float = 30
) -> list[dict[str, Any]]:
    """Native call, returns the parts of the answer."""
    try:
        async with session.post(
            f"{GEMINI_NATIVE}/models/{model}:generateContent",
            json=body,
            headers={"x-goog-api-key": key},
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as resp:
            if resp.status != 200:
                text = (await resp.text())[:500]
                raise ProviderError(f"HTTP {resp.status} {_short(text)}", resp.status, _wait(resp, text))
            data = await resp.json()
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise ProviderError(str(err) or type(err).__name__) from err
    cands = data.get("candidates") or [{}]
    return (cands[0].get("content") or {}).get("parts") or []


def to_wav(pcm: bytes, rate: int) -> bytes:
    """Raw PCM 16 bit mono -> WAV."""
    size = len(pcm)

    def n(value: int, length: int) -> bytes:
        return value.to_bytes(length, "little")

    return (
        b"RIFF" + n(36 + size, 4) + b"WAVEfmt " + n(16, 4) + n(1, 2) + n(1, 2) + n(rate, 4) + n(rate * 2, 4)
        + n(2, 2) + n(16, 2) + b"data" + n(size, 4) + pcm
    )


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()

"""Casa AI - Voices: who is talking.

Small HTTP service on the internal network of Home Assistant. Audio: PCM 16 bit mono 16 kHz in base64.
  GET  /health    -> {"service": "casa_ai_voice"}
  GET  /voices    -> {"people": {"Anna": 4}}            samples of each person
  POST /enroll    {"name", "pcm"} -> {"samples": 4}     adds a sample
  POST /identify  {"pcm"} -> {"name": "Anna" | null, "score": 0.71}
  POST /delete    {"name"} -> {"deleted": true}
Only the voice prints (numbers) are saved, in /data/voices.json. Never the audio.
"""
import asyncio
import base64
import json
import os
import threading
import time

import numpy as np
import sherpa_onnx
from aiohttp import web

DB = os.environ.get("VOICES_DB", "/data/voices.json")
try:
    with open("/data/options.json", encoding="utf-8") as fh:
        OPT = json.load(fh)
except (OSError, ValueError):
    OPT = {}
THRESHOLD, MARGIN = float(OPT.get("threshold", 0.5)), float(OPT.get("margin", 0.08))
MAX_SAMPLES, MAX_PEOPLE = 40, 30
EXTRACTOR = sherpa_onnx.SpeakerEmbeddingExtractor(
    sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=os.environ.get("VOICES_MODEL", "/model.onnx"), num_threads=2)
)
LOCK = threading.Lock()
DB_LOCK = asyncio.Lock()
# Home Assistant reaches the add-on from here; the other add-ons have no business with the voices
ALLOWED = {"127.0.0.1", "172.30.32.1", "172.30.32.2"}


def load() -> dict:
    try:
        with open(DB, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save(db: dict) -> None:
    with open(DB + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(db, fh)
    os.replace(DB + ".tmp", DB)


def only_voice(audio: np.ndarray) -> np.ndarray:
    """Drop the silence (30 ms windows)."""
    n = 480
    if len(audio) < n * 4:
        return audio
    frames = audio[: len(audio) // n * n].reshape(-1, n)
    energy = np.sqrt((frames**2).mean(axis=1))
    loud = energy > max(0.008, energy.max() * 0.08)
    return frames[loud].reshape(-1) if loud.sum() >= 10 else audio


def print_of(pcm: str) -> np.ndarray:
    try:
        raw = base64.b64decode(pcm)
    except ValueError as err:
        raise ValueError("bad_audio") from err
    audio = np.frombuffer(raw[: len(raw) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768.0
    audio = only_voice(audio)
    if len(audio) < 16000 * 0.7:
        raise ValueError("too_short")
    with LOCK:
        stream = EXTRACTOR.create_stream()
        stream.accept_waveform(16000, audio)
        stream.input_finished()
        if not EXTRACTOR.is_ready(stream):
            raise ValueError("too_short")
        emb = np.array(EXTRACTOR.compute(stream), dtype=np.float32)
    return emb / (np.linalg.norm(emb) + 1e-9)


async def body_of(request: web.Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise web.HTTPBadRequest(text="json expected")
    return body


async def enroll(request: web.Request) -> web.Response:
    body = await body_of(request)
    name = str(body.get("name", "")).strip()[:40]
    if not name:
        return web.json_response({"error": "no_name"}, status=400)
    try:
        emb = await asyncio.to_thread(print_of, str(body.get("pcm", "")))
    except ValueError as err:
        return web.json_response({"error": str(err)}, status=400)
    async with DB_LOCK:
        db = load()
        if name not in db and len(db) >= MAX_PEOPLE:
            return web.json_response({"error": "too_many"}, status=400)
        db[name] = [*db.get(name, []), [round(float(x), 6) for x in emb]][-MAX_SAMPLES:]
        save(db)
    print(time.strftime("%H:%M:%S"), "enrolled", name, len(db[name]))
    return web.json_response({"name": name, "samples": len(db[name])})


async def identify(request: web.Request) -> web.Response:
    body = await body_of(request)
    try:
        emb = await asyncio.to_thread(print_of, str(body.get("pcm", "")))
    except ValueError as err:
        return web.json_response({"name": None, "error": str(err)})
    scores = {}
    for name, samples in load().items():
        m = np.array(samples, dtype=np.float32)
        center = m.mean(axis=0)
        center /= np.linalg.norm(center) + 1e-9
        scores[name] = round(float(0.6 * center.dot(emb) + 0.4 * (m @ emb).max()), 3)
    order = sorted(scores.items(), key=lambda x: -x[1])
    found = None
    if order and order[0][1] >= THRESHOLD and (len(order) == 1 or order[0][1] - order[1][1] >= MARGIN):
        found = order[0][0]
    print(time.strftime("%H:%M:%S"), "identified", found, order[:3])
    return web.json_response({"name": found, "score": order[0][1] if order else 0})


async def delete(request: web.Request) -> web.Response:
    body = await body_of(request)
    async with DB_LOCK:
        db = load()
        gone = db.pop(str(body.get("name", "")), None)
        save(db)
    return web.json_response({"deleted": gone is not None})


async def voices(request: web.Request) -> web.Response:
    return web.json_response({"people": {k: len(v) for k, v in load().items()}})


async def health(request: web.Request) -> web.Response:
    return web.json_response({"service": "casa_ai_voice"})


@web.middleware
async def guard(request: web.Request, handler):
    if request.remote not in ALLOWED:
        print("refused", request.remote)
        raise web.HTTPForbidden
    return await handler(request)


app = web.Application(client_max_size=4 * 1024 * 1024, middlewares=[guard])
app.add_routes([
    web.get("/health", health), web.get("/voices", voices), web.post("/enroll", enroll),
    web.post("/identify", identify), web.post("/delete", delete),
])
if __name__ == "__main__":
    print("Casa AI Voices ready, threshold", THRESHOLD, "margin", MARGIN, "people", list(load()))
    web.run_app(app, host="0.0.0.0", port=int(os.environ.get("VOICES_PORT", "8095")), print=None)

"""News, encyclopedia and weather of any place: free sources, no key."""
from __future__ import annotations

import asyncio
import html
import re
from typing import Any

import aiohttp

HEADERS = {"User-Agent": "ha-casa-ai/1.0 (Home Assistant integration)"}
TIMEOUT = aiohttp.ClientTimeout(total=10)
SKY = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "freezing fog", 51: "light drizzle",
    53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain",
    67: "heavy freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers",
    81: "showers", 82: "violent showers", 85: "snow showers", 86: "heavy snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}


def _clean(text: str) -> str:
    text = re.sub(r"^<!\[CDATA\[|\]\]>$", "", text.strip())
    return re.sub(r"<[^>]+>", "", html.unescape(text)).strip()


async def _news(session: aiohttp.ClientSession, query: str, lang: str, country: str) -> list[str]:
    params = {"q": f"{query} when:14d", "hl": lang, "gl": country, "ceid": f"{country}:{lang}"}
    async with session.get(
        "https://news.google.com/rss/search", params=params, headers=HEADERS, timeout=TIMEOUT
    ) as resp:
        resp.raise_for_status()
        body = await resp.text()
    out = []
    for item in re.findall(r"<item>(.*?)</item>", body, re.S)[:8]:
        title = re.search(r"<title>(.*?)</title>", item, re.S)
        date = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
        if title:
            out.append(f"[news {date.group(1)[5:16] if date else ''}] {_clean(title.group(1))}")
    return out


async def _wiki(session: aiohttp.ClientSession, query: str, lang: str) -> list[str]:
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrsearch": query, "gsrlimit": "2",
        "prop": "extracts", "exintro": "1", "explaintext": "1", "exchars": "900", "exlimit": "2",
    }
    async with session.get(
        f"https://{lang}.wikipedia.org/w/api.php", params=params, headers=HEADERS, timeout=TIMEOUT
    ) as resp:
        resp.raise_for_status()
        body = await resp.json()
    pages = sorted(((body.get("query") or {}).get("pages") or {}).values(), key=lambda p: p.get("index", 9))
    return [f"[Wikipedia: {p.get('title')}] {p.get('extract', '')}" for p in pages]


async def search(session: aiohttp.ClientSession, query: str, lang: str, country: str) -> dict[str, Any]:
    lang = lang if re.fullmatch("[a-z]{2}", lang) else "en"
    found = await asyncio.gather(
        _news(session, query, lang, country), _wiki(session, query, lang), return_exceptions=True
    )
    rows = [r for part in found if not isinstance(part, BaseException) for r in part]
    if not rows and all(isinstance(p, BaseException) for p in found):
        return {"error": "internet search is not available now"}
    return {"results": rows or ["nothing found"]}


async def weather(session: aiohttp.ClientSession, place: str, lang: str) -> dict[str, Any]:
    try:
        async with session.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": place, "count": "1", "language": lang}, headers=HEADERS, timeout=TIMEOUT,
        ) as resp:
            resp.raise_for_status()
            spots = (await resp.json()).get("results")
        if not spots:
            return {"error": f"place {place!r} not found"}
        spot = spots[0]
        params = {
            "latitude": str(spot["latitude"]), "longitude": str(spot["longitude"]), "timezone": "auto",
            "forecast_days": "5", "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        }
        async with session.get(
            "https://api.open-meteo.com/v1/forecast", params=params, headers=HEADERS, timeout=TIMEOUT
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
    except (aiohttp.ClientError, TimeoutError, ValueError, KeyError) as err:
        return {"error": f"weather not available: {type(err).__name__}"}
    now, days = data["current"], data["daily"]
    return {
        "place": f"{spot.get('name')}, {spot.get('admin1', '')}, {spot.get('country', '')}",
        "now": f"{SKY.get(now['weather_code'], '?')}, {now['temperature_2m']} C, humidity "
        f"{now['relative_humidity_2m']}%, wind {now['wind_speed_10m']} km/h",
        "days": [
            f"{day}: {SKY.get(days['weather_code'][i], '?')}, {days['temperature_2m_min'][i]}..."
            f"{days['temperature_2m_max'][i]} C, rain {days['precipitation_probability_max'][i]}%"
            for i, day in enumerate(days["time"])
        ],
    }

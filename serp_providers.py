"""Keyless/open-source SERP adapters.

These adapters only collect public search-result metadata. They do not store
raw page content. Each response keeps its provider and engine labels so the
scanner never presents a metasearch result as a Google rank.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlparse

from scanner_core import classify_site

USER_AGENT = "LocalOpportunityScanner/1.1 (research; contact via repository)"


@dataclass
class SerpResponse:
    provider: str
    source: str
    query: str
    observed_at: str
    results: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)
    error: str = ""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_json(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read(4_000_001)
    if len(body) > 4_000_000:
        raise ValueError("response too large")
    return json.loads(body.decode("utf-8", errors="replace"))


def _domain(url: str) -> str:
    return (urlparse(url).netloc or "").lower().replace("www.", "")


def _row(position, url, title, snippet, engine, extra=None):
    domain = _domain(url)
    row = {
        "position": position,
        "domain": domain,
        "url": url,
        "title": title or "",
        "snippet": (snippet or "")[:500],
        "engine": engine or "unknown",
        "kind": classify_site(domain, title or ""),
    }
    if extra:
        row.update(extra)
    return row


def fetch_searxng(base_url: str, query: str, count: int = 10) -> SerpResponse:
    """Fetch SearXNG JSON. Public instances may disable JSON or mix engines."""
    base_url = (base_url or "").rstrip("/")
    source = f"searxng:{base_url}" if base_url else "searxng"
    out = SerpResponse("searxng", source, query, _now())
    if not base_url:
        out.error = "no SearXNG base URL"
        return out
    params = urllib.parse.urlencode({"q": query, "format": "json", "count": max(1, min(count, 20))})
    url = f"{base_url}/search?{params}"
    try:
        data = _get_json(url)
    except Exception as exc:
        out.error = f"request failed: {exc}"
        return out
    if not isinstance(data, dict):
        out.error = "unexpected JSON shape"
        return out
    items = data.get("results") or []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        positions = item.get("positions") or []
        pos = positions[0] if positions else i + 1
        out.results.append(_row(
            pos,
            item.get("url", ""),
            item.get("title", ""),
            item.get("content", ""),
            item.get("engine", "unknown"),
            {"engines": item.get("engines") or [], "score": item.get("score")},
        ))
    out.meta = {
        "number_of_results": data.get("number_of_results"),
        "unresponsive_engines": data.get("unresponsive_engines") or [],
        "answers": data.get("answers") or [],
        "suggestions": data.get("suggestions") or [],
    }
    out.raw = data
    return out


def fetch_openserp(base_url: str, query: str, engine: str = "google", limit: int = 10) -> SerpResponse:
    """Fetch a self-hosted OpenSERP server (MIT). No API key or per-search fee."""
    base_url = (base_url or "").rstrip("/")
    engine = (engine or "google").lower()
    source = f"openserp:{base_url}/{engine}" if base_url else "openserp"
    out = SerpResponse("openserp", source, query, _now())
    if not base_url:
        out.error = "no OpenSERP base URL"
        return out
    params = urllib.parse.urlencode({"text": query, "limit": max(1, min(limit, 20)), "format": "json"})
    url = f"{base_url}/{engine}/search?{params}"
    try:
        data = _get_json(url)
    except Exception as exc:
        out.error = f"request failed: {exc}"
        return out
    if not isinstance(data, dict):
        out.error = "unexpected JSON shape"
        return out
    for i, item in enumerate(data.get("results") or []):
        if not isinstance(item, dict):
            continue
        if item.get("type") not in (None, "organic"):
            continue
        pos = item.get("rank")
        if not pos:
            pos = (item.get("position") or {}).get("absolute") or i + 1
        out.results.append(_row(
            pos,
            item.get("url", ""),
            item.get("title", ""),
            item.get("snippet", ""),
            item.get("engine", engine),
            {"type": item.get("type", "organic"), "position_absolute": pos},
        ))
    out.meta = {"query": data.get("query"), "meta": data.get("meta")}
    out.raw = data
    return out

"""Command-line entry point for the Local Opportunity Scanner.

Phase 1: research only. No outreach, no spending, no contact.
Use --collect for public sources or --live for optional Treg access.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from scanner_core import (
    MISSING, MEASURED, NEEDS_KEY,
    Fact, Market, classify_site, summarize_competition,
    competition_label, evidence_score, decide,
    load_volumes, load_businesses, _to_float,
)

TREG_BASE = "https://treg.to"
SERP_ENDPOINT = "treg.google.serp.organic:free"
LOCAL_ENDPOINT = "treg.google.serp.local:free"


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- network

def treg_call(endpoint: str, payload: dict, token: str) -> dict:
    """Call a single Treg free endpoint. Returns parsed JSON or raises."""
    url = f"{TREG_BASE}/call/{endpoint}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={"X-Treg-Token": token, "content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


# ---------------------------------------------------------------- enrich

def enrich_market(m: Market, volumes: dict, businesses: dict,
                  live: bool, token: str, limit: int = 2,
                  serp_provider: str = "none", searx_url: str = "",
                  openserp_url: str = "", serp_engine: str = "google",
                  serp_count: int = 10) -> None:
    """Fill facts from local files first, then optional SERP providers."""
    serp_provider = (serp_provider or "none").lower()
    city_key = m.city.strip().lower()
    service_key = m.service.strip().lower()

    # 1. Imported volume / CPC (only real numbers; missing stays missing)
    row = volumes.get(f"{m.phrase.lower()}|{city_key}")
    if row:
        vol = _to_float(row.get("monthly_searches", ""))
        if vol is not None:
            m.volume = Fact(vol, MEASURED, row.get("source", "import"), row.get("observed_at", ""))
        cpc = _to_float(row.get("avg_cpc", ""))
        if cpc is not None:
            m.cpc = Fact(cpc, MEASURED, row.get("source", "import"), row.get("observed_at", ""))
    else:
        m.volume = Fact(None, MISSING, "", "", "no keyword row for this phrase and city")

    # 2. Imported businesses
    for b in businesses.get(f"{city_key}|{service_key}", []):
        m.businesses.append(b)
    if m.businesses:
        m.businesses_source = Fact(len(m.businesses), MEASURED, "import", "")

    # 3. Live Treg (only when explicitly asked, or provider=treg)
    use_treg = (live or serp_provider == "treg") and bool(token) and serp_provider in ("none", "treg")
    if use_treg and limit > 0:
        try:
            res = treg_call(SERP_ENDPOINT, {"q": m.phrase}, token)
            limit -= 1
            results = _extract_list(res, "results")
            if results:
                m.rankings = [
                    {"position": i + 1, "domain": r.get("domain") or _domain(r.get("url", "")),
                     "url": r.get("url", ""), "title": r.get("title", "")}
                    for i, r in enumerate(results)
                ]
                for r in m.rankings:
                    r["kind"] = classify_site(r["domain"], r["title"])
                m.rankings_source = Fact(len(m.rankings), MEASURED, SERP_ENDPOINT, now_utc())
                m.competition = Fact(summarize_competition(m.rankings), MEASURED,
                                     SERP_ENDPOINT, now_utc())
        except Exception as exc:  # network/quota errors must not fabricate data
            m.rankings_source = Fact(None, MISSING, SERP_ENDPOINT, "", f"call failed: {exc}")

        if limit > 0:
            try:
                res = treg_call(LOCAL_ENDPOINT, {"q": f"{m.service} {m.city}"}, token)
                limit -= 1
                places = _extract_list(res, "results")
                for p in places:
                    m.businesses.append({
                        "name": p.get("name") or p.get("title", ""),
                        "website": p.get("website", ""),
                        "phone": p.get("phone", ""),
                        "source": LOCAL_ENDPOINT,
                        "verified": False,  # needs human/website confirmation
                    })
                if places:
                    m.businesses_source = Fact(len(places), MEASURED, LOCAL_ENDPOINT, now_utc())
            except Exception as exc:
                m.businesses_source = Fact(None, MISSING, LOCAL_ENDPOINT, "", f"call failed: {exc}")

    # 3b. Keyless/open-source SERP providers (one call per market)
    if serp_provider in ("searxng", "openserp"):
        from serp_providers import fetch_searxng, fetch_openserp
        if serp_provider == "searxng":
            resp = fetch_searxng(searx_url, m.phrase, serp_count)
        else:
            resp = fetch_openserp(openserp_url, m.phrase, serp_engine, serp_count)
        if resp.results:
            m.rankings = resp.results
            m.rankings_source = Fact(len(resp.results), MEASURED, resp.source, resp.observed_at)
            m.competition = Fact(summarize_competition(resp.results), MEASURED,
                                 resp.source, resp.observed_at)
        else:
            m.rankings_source = Fact(None, MISSING, resp.source, resp.observed_at,
                                     resp.error or "no results returned")
    elif serp_provider == "treg" and not token:
        m.rankings_source = Fact(None, NEEDS_KEY, SERP_ENDPOINT, "", "TREG_TOKEN not set")

    # 4. Derive competition from manually supplied rankings if present
    if not m.competition.known and m.rankings:
        m.competition = Fact(summarize_competition(m.rankings), MEASURED, "manual", "")


def _domain(url: str) -> str:
    try:
        from urllib.parse import urlparse
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def _extract_list(res, key: str) -> list:
    """Best-effort extraction of a result list from a Treg response."""
    if isinstance(res, list):
        return res
    if not isinstance(res, dict):
        return []
    for k in (key, "data", "items", "results", "places"):
        v = res.get(k)
        if isinstance(v, list):
            return v
        if isinstance(v, dict):
            inner = _extract_list(v, key)
            if inner:
                return inner
    return []


# ---------------------------------------------------------------- report

def render(m: Market) -> str:
    ev = evidence_score(m)
    decision, reason = decide(m)
    comp = competition_label(m.competition.value) if m.competition.known else "unknown"

    def cell(f: Fact) -> str:
        if f.known:
            return f"{f.value} ({f.source}{', ' + f.observed_at if f.observed_at else ''})"
        return f"*{f.status}*" + (f" — {f.note}" if f.note else "")

    lines = [
        f"# {m.service.title()} — {m.city}",
        "",
        f"**Phrase:** `{m.phrase}`  ",
        f"**Decision:** **{decision}**  ",
        f"**Reason:** {reason}  ",
        f"**Evidence:** {ev['known']}/{ev['of']} required signals known",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Monthly searches | {cell(m.volume)} |",
        f"| Average CPC | {cell(m.cpc)} |",
        f"| Rankings | {cell(m.rankings_source)} |",
        f"| Competition | {comp} |",
        f"| Job value | {cell(m.job_value)} |",
        f"| Local businesses | {cell(m.businesses_source)} |",
        "",
    ]
    if m.rankings:
        lines += ["## Ranking sites", "", "| # | Domain | Kind | Engine |", "|---:|---|---|---|"]
        for r in m.rankings:
            lines.append(f"| {r.get('position', '')} | {r.get('domain', '')} | {r.get('kind', 'unknown')} | {r.get('engine', 'unknown')} |")
        lines.append("")
    if m.businesses:
        lines += ["## Local businesses", "", "| Name | Website | Verified |", "|---|---|---|"]
        for b in m.businesses:
            lines.append(f"| {b.get('name', '')} | {b.get('website', '')} | {bool(b.get('verified'))} |")
        lines.append("")
    if m.public_sources:
        lines += ['## Public business signals (unverified)', '',
                  'Listings are not proof of service coverage or customer intake. Names may overlap across sources.', '']
        for source in m.public_sources:
            lines += [source.get('source', ''), '',
                      f"{source.get('observed_at', '')} — {source['status']}", '']
            if source['records']:
                lines += ['| Business | Listings | Contact signal | Source |', '|---|---:|---|---|']
                for row in source['records']:
                    name = row['name'].replace('|', '\\|').replace('\n', ' ')
                    signal = 'listed' if row['contact_listed'] else 'unknown'
                    lines.append(f"| {name} | {row['listings']} | {signal} | {row['profile']} |")
                lines.append('')
    return "\n".join(lines)


# ---------------------------------------------------------------- main

def build_market(city: str, service: str, volumes: dict, businesses: dict,
                 live: bool, token: str, collect_public: bool = False,
                 serp_provider: str = "none", searx_url: str = "",
                 openserp_url: str = "", serp_engine: str = "google",
                 serp_count: int = 10) -> Market:
    m = Market(city=city.strip(), service=service.strip())
    if collect_public:
        from public_sources import collect
        m.public_sources = collect(m.city, m.service)
    enrich_market(m, volumes, businesses, live, token,
                  serp_provider=serp_provider, searx_url=searx_url,
                  openserp_url=openserp_url, serp_engine=serp_engine,
                  serp_count=serp_count)
    return m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Local Opportunity Scanner (Phase 1 research only)")
    ap.add_argument("city", nargs="?", help='e.g. "Ocala, FL"')
    ap.add_argument("service", nargs="?", help='e.g. "well drilling"')
    ap.add_argument("--batch", help="CSV with city,service columns")
    ap.add_argument("--out", default="reports", help="output directory for batch mode")
    ap.add_argument("--volumes", default="data/volumes.csv")
    ap.add_argument("--businesses", default="data/businesses.csv")
    ap.add_argument("--live", action="store_true", help="make live Treg calls (needs TREG_TOKEN)")
    ap.add_argument("--json", action="store_true", help="also print JSON")
    ap.add_argument('--collect', action='store_true', help='collect keyless public business signals')
    ap.add_argument("--serp-provider", choices=["none", "searxng", "openserp", "treg"], default="none",
                    help="SERP source: searxng/openserp need no key; treg needs TREG_TOKEN")
    ap.add_argument("--searx-url", default="https://searxng.world", help="SearXNG base URL")
    ap.add_argument("--openserp-url", default="http://127.0.0.1:7000", help="self-hosted OpenSERP base URL")
    ap.add_argument("--serp-engine", default="google", help="OpenSERP engine (google, bing, duckduckgo...)")
    ap.add_argument("--serp-count", type=int, default=10, help="max results (capped at 20)")
    args = ap.parse_args(argv)

    token = os.environ.get("TREG_TOKEN", "")
    volumes = load_volumes(args.volumes)
    businesses = load_businesses(args.businesses)

    if args.batch:
        outdir = Path(args.out)
        outdir.mkdir(parents=True, exist_ok=True)
        with open(args.batch, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                m = build_market(row["city"], row["service"], volumes, businesses,
                                 args.live, token, args.collect,
                                 args.serp_provider, args.searx_url, args.openserp_url,
                                 args.serp_engine, args.serp_count)
                slug = f"{row['city']}-{row['service']}".lower().replace(" ", "-").replace(",", "")
                (outdir / f"{slug}.md").write_text(render(m), encoding="utf-8")
                print(f"wrote {outdir / (slug + '.md')}")
        return 0

    if not args.city or not args.service:
        ap.error("provide city and service, or --batch markets.csv")

    m = build_market(args.city, args.service, volumes, businesses, args.live, token, args.collect,
                     args.serp_provider, args.searx_url, args.openserp_url,
                     args.serp_engine, args.serp_count)
    print(render(m))
    if args.json:
        print(json.dumps({
            "city": m.city, "service": m.service, "phrase": m.phrase,
            "decision": decide(m)[0], "reason": decide(m)[1],
            "evidence": evidence_score(m), "public_sources": m.public_sources,
            "rankings": m.rankings,
            "rankings_source": {"status": m.rankings_source.status,
                                "source": m.rankings_source.source,
                                "observed_at": m.rankings_source.observed_at,
                                "note": m.rankings_source.note},
        }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

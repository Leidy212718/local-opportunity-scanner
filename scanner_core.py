"""Pure logic for the Local Opportunity Scanner.

Every function here is side-effect free and unit-testable. No network calls.
Missing data is represented as None and never coerced to 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# Confidence levels used everywhere.
MEASURED = "measured"
MISSING = "missing"
NEEDS_KEY = "needs key"


@dataclass
class Fact:
    """A single claim with provenance."""
    value: object = None
    status: str = MISSING
    source: str = ""
    observed_at: str = ""
    note: str = ""

    @property
    def known(self) -> bool:
        return self.value is not None and self.status == MEASURED


@dataclass
class Market:
    city: str
    service: str
    phrase: str = ""
    volume: Fact = field(default_factory=Fact)
    cpc: Fact = field(default_factory=Fact)
    rankings: list = field(default_factory=list)      # list[dict]
    rankings_source: Fact = field(default_factory=Fact)
    competition: Fact = field(default_factory=Fact)    # dict with counts
    job_value: Fact = field(default_factory=Fact)
    businesses: list = field(default_factory=list)    # list[dict]
    businesses_source: Fact = field(default_factory=Fact)
    public_sources: list = field(default_factory=list)

    def __post_init__(self):
        if not self.phrase:
            self.phrase = f"{self.service} {self.city}"


# ---------------------------------------------------------------- competition

DIRECTORY_HINTS = (
    "yelp", "yellowpages", "bbb.org", "angi", "homeadvisor", "thumbtack",
    "nextdoor", "facebook", "mapquest", "chamberofcommerce", "manta",
    "porch", "houzz", "birdeye", "bbb",
)
FRANCHISE_HINTS = (
    "servpro", "roto-rooter", "terminix", "orkin", "aire-serv", "mrrooter",
    "chemdry", "stanley-steemer", "the-joist", "1-800", "1800",
)


def classify_site(domain: str, title: str = "") -> str:
    d = (domain or "").lower()
    t = (title or "").lower()
    for h in DIRECTORY_HINTS:
        if h in d:
            return "directory"
    for h in FRANCHISE_HINTS:
        if h in d or h in t:
            return "franchise"
    if any(x in d for x in (".gov", ".edu", "wikipedia.org")):
        return "informational"
    return "unknown"


def summarize_competition(rankings: list[dict]) -> dict:
    """Classify a ranking list. Empty in -> empty out (not zeros)."""
    if not rankings:
        return {}
    counts = {"directory": 0, "franchise": 0, "informational": 0, "unknown": 0}
    for row in rankings:
        kind = row.get("kind") or classify_site(row.get("domain", ""), row.get("title", ""))
        counts[kind] = counts.get(kind, 0) + 1
    counts["total"] = len(rankings)
    counts["independent"] = counts["unknown"]
    return counts


def competition_label(summary: dict) -> str:
    if not summary:
        return "unknown"
    total = summary.get("total", 0) or 1
    indie = summary.get("independent", 0)
    share = indie / total
    if share >= 0.6:
        return "weak (mostly independent/unknown)"
    if share >= 0.3:
        return "moderate"
    return "strong (directories/franchises dominate)"


# ---------------------------------------------------------------- scoring

def evidence_score(m: Market) -> dict:
    """Return per-requirement status and a 0..5 completeness count.

    This measures how much is *known*, never how good the market is.
    """
    checks = {
        "demand": m.volume.known,
        "rankings": bool(m.rankings),
        "competition": bool(m.competition.known),
        "job_value": m.job_value.known,
        "businesses": bool(m.businesses),
    }
    return {"checks": checks, "known": sum(checks.values()), "of": len(checks)}


def decide(m: Market) -> tuple[str, str]:
    """Return (decision, reason). Never promotes on missing data."""
    ev = evidence_score(m)
    if ev["known"] < 5:
        missing = [k for k, v in ev["checks"].items() if not v]
        return "skip", f"insufficient evidence — missing: {', '.join(missing)}"

    vol = m.volume.value or 0
    if vol < 100:
        return "skip", f"low demand ({vol}/mo)"

    comp = competition_label(m.competition.value)
    strong = comp.startswith("strong")
    weak = comp.startswith("weak")

    businesses = m.businesses
    verified = [b for b in businesses if b.get("verified")]
    if not verified:
        return "skip", "no verified reachable operator"

    if weak and len(verified) >= 2:
        return "sell leads", f"weak competition, {len(verified)} verified operators, {vol}/mo"
    if weak or comp.startswith("moderate"):
        if strong:
            return "pitch iLocal SEO", "strong incumbents; sell SEO to an operator"
        return "rent leads", f"plausible opening, {len(verified)} verified operator(s), {vol}/mo"
    return "pitch iLocal SEO", "operator exists but incumbents dominate"


# ---------------------------------------------------------------- import

def _to_float(s: str) -> Optional[float]:
    s = (s or "").strip().replace(",", "").replace("$", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def load_volumes(path: str) -> dict:
    """Load real keyword rows keyed by lowercase 'phrase|city'."""
    import csv
    out: dict[str, dict] = {}
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                key = f"{(row.get('phrase') or '').strip().lower()}|{(row.get('city') or '').strip().lower()}"
                out[key] = row
    except FileNotFoundError:
        pass
    return out


def load_businesses(path: str) -> dict:
    import csv
    out: dict[str, list[dict]] = {}
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                key = f"{(row.get('city') or '').strip().lower()}|{(row.get('service') or '').strip().lower()}"
                verified = str(row.get("verified", "")).strip().lower() in ("1", "true", "yes", "y")
                row["verified"] = verified
                out.setdefault(key, []).append(row)
    except FileNotFoundError:
        pass
    return out

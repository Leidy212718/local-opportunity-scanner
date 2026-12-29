# Local Opportunity Scanner

A private research scanner. It finds **city × service** opportunities where people search, competition looks weak, jobs are worth money, and a real local business could pay. It labels each one **rent leads**, **sell leads**, **pitch iLocal SEO**, or **skip**.

This is Phase 1: **research only.** No websites, domains, leads, outreach, sending, spending, or client contact.

## Quick start

Requires Python 3.10+ and nothing else.

```bash
python3 scanner.py "Ocala, FL" "well drilling" --collect
```

`--collect` queries public data without keys, also in small `--batch` runs. Use exact US city capitalization and two-letter state. Florida well drilling checks the [Southwest Florida district registry](https://www.swfwmd.state.fl.us/epermitting/well-contractors) for matching business addresses, not statewide coverage. All markets query [OpenStreetMap](https://www.openstreetmap.org/copyright) via Overpass (up to 50 named features within a unique level-8 city boundary). Common trades use category tags; other services use a business-name match. Coverage is incomplete. Respect public service limits; avoid bulk scans.

Reports include dates, business names grouped within source, listing counts, links and contact presence, not phone numbers. Results are unverified, excluded from scoring, and do not establish demand. Source failures are distinct from empty results. No flag means offline; see [`sample-report.md`](sample-report.md).

## What it needs, and where it comes from

| # | Data | Free source | Key needed? | Without a key |
|---|---|---|---|---|
| 1 | Monthly search volume | Google Ads Keyword Planner (manual export) or DataForSEO | Yes | **Missing** |
| 2 | Who ranks on Google | Manual entry, or Treg free `treg.google.serp.organic:free` | Optional | **Missing** |
| 3 | Competition | Basic domain classification of Treg rankings only | Yes | Missing |
| 4 | Job value clues | CPC import; job ticket not implemented so decisions stay on hold (skip) | No | Import only |
| 5 | Business evidence | Public sources with `--collect`, verified CSV or optional Treg | No | Public signals |

**Nothing is ever zero or guessed.** Missing stays missing.

### Why some things need a key

- **Search volume** is Google's private data. No free API gives it. Export it once from Keyword Planner, or connect a provider.
- **Rankings and local businesses** can be checked by hand or through a free Treg key (10,000 calls/month advertised; 350/day, 50/hour; 30/day per endpoint).

## Usage

```bash
# Scan one market (offline: only uses data you imported)
python3 scanner.py "Ocala, FL" "well drilling"

# Scan a batch from a CSV (city,service)
python3 scanner.py --batch markets.csv --out reports/

# Optional: keyless SearXNG fallback (mixed engines; not Google-only)
python3 scanner.py "Ocala, FL" "well drilling" --serp-provider searxng --searx-url https://searxng.world

# Optional: self-hosted OpenSERP (Google/Bing/etc; no API key)
python3 scanner.py "Ocala, FL" "well drilling" --serp-provider openserp --openserp-url http://127.0.0.1:7000

# Optional: Treg free endpoints
export TREG_TOKEN="your-key"
python3 scanner.py "Ocala, FL" "well drilling" --serp-provider treg
```

Run it on GitHub without a VPS: **Actions → "scan a market" → Run workflow**, enter a city and service, then download the `market-report` artifact. The workflow uses `--collect` only. Treg remains optional via CLI.

## Files

| File | Purpose |
|---|---|
| `scanner.py` | CLI and report output |
| `scanner_core.py` | Pure logic: facts, competition, decisions |
| `test_scanner_core.py` | Unit tests (`python -m unittest discover -v`) |
| `markets.csv` | Example batch list |
| `data/volumes.csv` | Template for imported real search volume |
| `data/businesses.csv` | Template for verified local operators |
| `serp_providers.py` | Keyless SearXNG and self-hosted OpenSERP adapters |
| `docs/DATA_ROUTES.md` | Treg/DataForSEO/open-source audit, limits, proof, import rules |
| `proof/searxng-5-phrases.json` | Live five-phrase SearXNG proof (mixed engines, not Google) |
| `proof/treg-unauth.txt` | Treg token-gate probe |
| `sample-report.md` | Example output |
| `SCANNER-BRIEF.md` | The original Phase 1 brief |

## Decisions

Each market gets a label and a confidence based on **evidence present**:

- **rent leads** — recurring demand, plausible ranking opportunity, economic signal, and one credible operator.
- **sell leads** — same, with multiple independent operators overlapping the area.
- **pitch iLocal SEO** — a verified operator exists but has a documented visibility gap.
- **skip** — poor fit, or not enough evidence. A missing-data market is never promoted.

## License

MIT. Use it privately or commercially.

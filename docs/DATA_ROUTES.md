# Phase 1 data routes — audit and proof

Date: 2026-12-29. Scope: Local Opportunity Scanner, Phase 1 research only. No spending, cards, paid calls, private/client data, or unreviewed installs.

## Bottom line

- **Treg free does not provide monthly search volume or CPC.** Its free SEO tools expose SERP results, local/maps results, keyword ideas, trends, and authority metrics. Keyword ideas are not volume. The free endpoint is token-gated; an unauthenticated probe returned `401 not authenticated`, so no live Treg payload was collected here. See `proof/treg-unauth.txt`.
- **SearXNG works keyless** and returned real JSON for five test phrases. It is open source, but the public instance is a mixed-engine metasearch: results are not Google rankings. The scanner now supports it as a clearly labelled fallback.
- **OpenSERP (MIT) is the best self-hosted SERP route** for a VPS: no API key, no per-search fee, Google/Bing/DuckDuckGo/etc. It is wired in but was not live-tested here because no OpenSERP server was installed.
- **UpgradeSEO (MIT) is the best open-source keyword-research reference** for a free-first stack. It uses free/self-service sources, not DataForSEO as its default. Its own docs are honest: no free source gives vendor-style keyword difficulty, search intent, or third-party traffic estimates.
- **Microsoft Advertising API is the most credible official volume/CPC route** with a free developer token, but it requires a Microsoft Advertising account and OAuth; its volumes are Bing/Microsoft demand, not Google. Not tested here.
- **Google Keyword Planner/Ads API** has the exact fields we want, but requires account access/Basic Access and billing setup. Not used in Phase 1.
- **DataForSEO, Semrush, and Ahrefs are not the base.** They are paid/trial comparisons only.

## 1. Treg free audit

Source: [Treg free catalog](https://treg.to/free), [terms](https://treg.to/terms), and the live unauthenticated probe.

| Endpoint | Input | Documented output | Free limit shown | Real volume? | Real Google SERP? |
|---|---|---|---|---|---:|---:|
| `treg.google.serp.organic:free` | `q` | `results, count` | 900/month | No | Yes, routed organic SERP |
| `treg.google.serp.local:free` | `q` | `results, count` | 900/month | No | Local Finder pack |
| `treg.google.serp.maps:free` | `q` | `places, count` | 900/month | No | Maps results |
| `treg.google.keywords.ideas:free` | `keyword` | `keywords, count` | 900/month | No | No |
| `treg.google.keywords.trends:free` | `keywords` | `series` | 900/month | No (relative trend) | No |
| `treg.web.url.metrics:free` | `target` | `metrics` | 900/month | No | Authority metrics |

The organic SERP card lists providers including AnyAPI, Crawl4AI, DataForSEO, and ScrapeCreators. The keyword-ideas card lists AnyAPI and SE Ranking. The local card lists DataForSEO. That means Treg can route a Google SERP through DataForSEO, but **the free keyword-ideas endpoint is not a keyword-volume endpoint**.

Free limits from the FAQ: 10,000 calls/month advertised; 350/day per team; 50/hour overall; 30/day per endpoint; 200/day combined for the relevant non-social/non-people group. Daily reset is 00:00 UTC. Calls count even when they find nothing. Free capacity is shared and can run out. A `:free` call stops at its limit and does not become a paid call.

Terms: §05 makes upstream provider terms apply. There is no blanket permission to store SERP, Maps, reviews, or keyword data. The hosted service is early access with no uptime commitment. Self-hosting is governed by the source licence, not the hosted terms.

## 2. Open-source and free-first routes

| Route | Licence / cost | What it can give | Limits / caveats | Storage / terms |
|---|---|---|---|---|
| **SearXNG** | Open source; self-host free; public instance free but not guaranteed | JSON results: `url`, `title`, `content`, `engine`, `engines`, `positions`, `score`, `category` | Public instances may disable JSON or block; mixed engines; not Google-only; rate limits unknown | Use a self-hosted instance or check the instance's rules. Store only metadata and provenance, not raw pages. |
| **OpenSERP** | MIT; self-host free; compute/proxies cost money | Google/Bing/Yandex/Baidu/DuckDuckGo/Ecosia results; `rank`, `type`, `engine`, `title`, `url`, `domain`, `snippet`, `position.absolute` | Needs Docker/Go + Chromium; engines can CAPTCHA/rate-limit; no per-search fee | Self-hosted. Upstream engine terms still apply; do not treat scraped results as licensed Google data. |
| **UpgradeSEO** | MIT; self-host free; bring free keys | Keyword ideas via Google Autocomplete; volume/CPC via Microsoft Advertising or Google Ads; Bing Webmaster impressions; OpenPageRank authority; Common Crawl competitor pages; own crawler + PageSpeed audit | No free source for vendor keyword difficulty, intent, or third-party traffic; Microsoft volumes are Bing demand; Google Ads Basic Access is hard to get | Self-hosted. Each source's terms apply; its docs say numbers no free source can supply show as “no data”, never zero. |
| **OpenSEO** | MIT code; requires DataForSEO API key | Keyword research, rank tracking, backlinks, audits | Not free: DataForSEO key and usage cost; hosted plan $10/month | Not selected for Phase 1. |
| **OpenPageRank** | Free API key (Keywords Everywhere/OPR) | 0–10 authority score and rank from Common Crawl link data | Free key IP-bound; coverage gaps for sites blocking CCBot | Check OPR terms; use as a competition signal only, not truth. |
| **Microsoft Advertising API** | Free developer token; account required | `KeywordIdea`: `Keyword`, `Competition`, `MonthlySearchCounts` (12 months), `SuggestedBid`, `AdImpressionShare`, `Relevance`; up to 3,000 ideas | Requires Microsoft Advertising account + OAuth; Bing/Microsoft demand, not Google; date range and location matter; no card-free confirmation | Microsoft terms apply; check storage/retention. Not live-tested. |
| **Google Ads Keyword Planner / API** | Free tool/API but account/Basic Access and billing setup | `avg_monthly_searches`, `monthly_search_volumes`, `competition`, `competition_index`, low/high top-of-page bids, optional `average_cpc_micros`; up to 10,000 keywords and 10 geo targets per request | Basic Access is manual and often refused; billing setup needed for basic Keyword Planner features; close variants deduplicated | Google Ads terms; not used in Phase 1. |
| **DataForSEO direct** | Paid; no Phase 1 trial/card use | Google Ads search volume for up to 1,000 keywords/request; 4 years history; CPC; SERP | Pricing seen: $0.06 standard / $0.09 live per request at full batch; not used | Paid provider terms; not the base. |
| **Semrush / Ahrefs** | Paid; no general free API for this use | Volume, CPC, difficulty, backlinks, rank data | Paid plans; Ahrefs has limited free test queries but not a free production feed | Not selected. |

### Why SearXNG is only a fallback

The live test below shows why: the public instance returned a mix of Yandex, Wikipedia, and MWMBL rows, with Wikipedia results appearing for local commercial queries. It is useful for discovery and for proving the plumbing, but it is not a Google rank tracker. For Google-specific SERP data, use self-hosted OpenSERP with `--serp-engine google` and verify the returned `engine` field, or an authorized Google SERP provider.

## 3. Five-phrase live proof (SearXNG)

Instance: `https://searxng.world`; date 2026-12-29. Raw top results and fields are in `proof/searxng-5-phrases.json`.

| Phrase | Results returned | Top result (engine) | What the output shows |
|---|---:|---|---|
| well drilling Ocala FL | 20 | ocalawelldrilling.com (yandex) | Local result, but mixed with Wikipedia/GKToday |
| water well drilling Gainesville FL | 5 | welldrillingcosts.com (yandex) | Local cost page; Wikipedia/GKToday also present |
| emergency plumber Tampa FL | 5 | plumbingcompanies.online (yandex) | Directory/lead page; NYC plumber and Wikipedia also present |
| roof replacement Austin TX | 5 | austinroofingcompany.com (yandex) | Local roofer; Wikipedia also present |
| teeth whitening Denver CO | 5 | 5280teethwhitening.com (yandex) | Local service; Wikipedia/NHS also present |

Raw fields returned included `url`, `title`, `content`, `engine`, `engines`, `positions`, `score`, `category`, `parsed_url`, `template`, plus top-level `number_of_results` and `unresponsive_engines`. `unresponsive_engines` reported rate limits for Yahoo Japan, Seznam, and Right Dao. This is real output, not sample data. It is not a Google ranking.

## 4. Scanner wiring

New flags in `scanner.py`:

```bash
# Live keyless SearXNG fallback (mixed engines; clearly labelled)
python3 scanner.py "Ocala, FL" "well drilling" \
  --serp-provider searxng --searx-url https://searxng.world --serp-count 10

# Self-hosted OpenSERP (Google engine; no API key)
python3 scanner.py "Ocala, FL" "well drilling" \
  --serp-provider openserp --openserp-url http://127.0.0.1:7000 --serp-engine google

# Optional Treg free route (needs TREG_TOKEN; one call per market)
python3 scanner.py "Ocala, FL" "well drilling" --serp-provider treg
```

Limits enforced in the adapter: `--serp-count` is capped at 20 per query; one SERP request per market; no automatic retries; no paid fallback. Treg remains limited to two calls per market (SERP + local) and only runs when explicitly requested with a token. Missing/error results stay `missing` with the provider's source label and error note.

Each ranking row stores: `position`, `domain`, `url`, `title`, `snippet` (capped at 500 chars), `engine`, `kind`. Competition counts are derived only from returned rows; unknown sites are counted as `independent/unknown`, not silently treated as weak local businesses.

## 5. Scanner import format

### Keyword volume / CPC: `data/volumes.csv`

Header:

```csv
city,service,phrase,monthly_searches,avg_cpc,currency,source,observed_at,provider,location,language,network,window,note
```

Example row (illustrative only; replace with a real authorized export):

```csv
Ocala FL,well drilling,well drilling Ocala FL,320,4.25,USD,https://example-provider.test/keywords,2026-12-20,microsoft_ads,"Ocala, FL",en-US,Google,2025-12-01/2026-11-30,provider-reported average
```

Rules:

- `monthly_searches` and `avg_cpc` are numbers only when the provider returned a number. Leave blank when missing.
- A provider-reported zero is `0` and must have `source`, `provider`, `observed_at`, and `window`.
- Ranges are not converted to a midpoint. Put the range in `note` and leave the numeric field blank.
- `location` must be the provider's geo target, not just words in the phrase. `language`, `network`, and `window` preserve the measurement context.
- `provider` labels the actual source, e.g. `microsoft_ads`, `google_ads_export`, `manual_export`, `treg`, `dataforseo`.
- The scanner keys rows by `phrase` + `city`; overlapping city/county/national datasets are not automatically summed.

### Local business evidence: `data/businesses.csv`

Header:

```csv
city,service,name,website,phone,verified,source,observed_at
```

`verified` is `true` only after confirming service + area served + public business channel + customer intake. A listing alone is not verified. The scanner does not treat public listings as scoring evidence.

### SERP proof / raw output

`proof/searxng-5-phrases.json` records the actual top-result fields for the five phrases. Use it as the format for a provider proof, not as production data.

## 6. What is still missing

- **Monthly search volume and CPC** for the five phrases: missing. No free/open-source route tested here returned them. Use Microsoft Advertising if an account is available, or import an authorized Google Ads export.
- **Google SERP** for the five phrases: missing. Treg needs a token; OpenSERP needs a VPS; SearXNG is mixed-engine.
- **Competition strength**: partial. SearXNG rows can be classified, but the mixed-engine output is not a Google competitive analysis. OpenPageRank/PageSpeed/Common Crawl can add signals later.
- **Job value**: missing. No sourced local ticket data was collected; CPC is not job value.
- **Reachable local business evidence**: Ocala well drillers exist in the SWFWMD registry (previous Phase 1 check), but service coverage and customer intake still need verification. No outreach.

## 7. Recommended next step

1. Deploy OpenSERP on the VPS with `docker run --rm --init -p 127.0.0.1:7000:7000 karust/openserp serve -a 0.0.0.0 -p 7000` and run the five phrases with `--serp-engine google`. Verify every row's `engine` field.
2. If a Microsoft Advertising account is available, wire `GetKeywordIdeas` for the five phrases and compare `MonthlySearchCounts` and `SuggestedBid` with the import schema. Keep them labelled as Microsoft demand, not Google.
3. Until then, leave volume and CPC blank. Do not substitute keyword-idea counts, Trends indexes, or AI estimates.

#!/usr/bin/env python3
"""Run the five Phase 1 phrases against a self-hosted OpenSERP Google route.

Fails hard on any non-Google row, missing result, provider error, or reported
engine failure. Never silently falls back to another engine.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from serp_providers import fetch_openserp


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:7000")
    ap.add_argument("--engine", default="google")
    ap.add_argument("--phrases", default="proof/phrases.csv")
    ap.add_argument("--out", default="proof/openserp-5-phrases.json")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args(argv)

    records = []
    errors = []
    with open(args.phrases, newline="", encoding="utf-8") as fh:
        phrases = list(csv.DictReader(fh))

    for row in phrases:
        phrase = row["phrase"].strip()
        resp = fetch_openserp(args.base_url, phrase, args.engine, args.limit)
        record = {
            "city": row.get("city", ""),
            "service": row.get("service", ""),
            "phrase": phrase,
            "source": resp.source,
            "observed_at": resp.observed_at,
            "error": resp.error,
            "meta": resp.meta,
            "results": resp.results,
            "raw": resp.raw,
        }
        records.append(record)

        if resp.error:
            errors.append(f"{phrase}: {resp.error}")
            continue
        if not resp.results:
            errors.append(f"{phrase}: no results returned")
            continue
        if f"/{args.engine}" not in resp.source:
            errors.append(f"{phrase}: wrong source {resp.source}")
        for i, r in enumerate(resp.results, 1):
            if r.get("engine") != args.engine:
                errors.append(f"{phrase}: row {i} engine={r.get('engine')!r}, expected {args.engine!r}")
        raw_rows = resp.raw.get("results") if isinstance(resp.raw, dict) else None
        for i, r in enumerate(raw_rows or [], 1):
            if isinstance(r, dict) and r.get("engine") != args.engine:
                errors.append(f"{phrase}: raw row {i} engine={r.get('engine')!r}, expected {args.engine!r}")
        failed = ((resp.meta.get("meta") or {}).get("engines_failed") if isinstance(resp.meta, dict) else None)
        if failed:
            errors.append(f"{phrase}: OpenSERP reported engines_failed={failed!r}")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "provider": "openserp",
        "engine_requested": args.engine,
        "base_url": args.base_url,
        "phrase_count": len(records),
        "validation_errors": errors,
        "phrases": records,
    }, indent=2), encoding="utf-8")

    print(f"wrote {out}")
    print(f"phrases={len(records)} errors={len(errors)}")
    if errors:
        for e in errors[:20]:
            print("ERROR:", e)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

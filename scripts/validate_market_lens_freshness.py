#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAILY_DIR = ROOT / "docs/data/daily"
ROLLING_PATH = ROOT / "docs/data/trends/rolling-30d.json"
ARCHIVE_PATH = ROOT / "docs/data/archive.json"


def load_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected object: {path}")
    return value


def main() -> int:
    errors: list[str] = []
    rolling = load_json(ROLLING_PATH)
    archive = load_json(ARCHIVE_PATH)
    archive_dates = {
        str(entry.get("date"))
        for entry in (archive.get("entries") or [])
        if isinstance(entry, dict) and entry.get("date")
    }

    eligible: set[str] = set()
    for path in DAILY_DIR.glob("*.json"):
        try:
            report = load_json(path)
        except Exception:
            continue
        cycle = report.get("publication_cycle") or {}
        if cycle.get("is_final") is True and cycle.get("market_lens_native_eligible") is True:
            day = str(report.get("date", ""))
            if day:
                eligible.add(day)
                if day not in archive_dates:
                    errors.append(f"native-eligible final {day} is missing from formal archive")

    if not eligible:
        errors.append("no native-eligible final daily reports found")
    else:
        expected_latest = max(eligible)
        as_of = str(rolling.get("as_of", ""))
        window_start = str(rolling.get("window_start", ""))
        window_end = str(rolling.get("window_end", ""))
        native_dates = {
            str(day.get("date"))
            for day in (rolling.get("days") or [])
            if isinstance(day, dict) and day.get("source_mode") == "native_daily"
        }
        if not as_of or as_of < expected_latest:
            errors.append(f"rolling-30d stale: as_of={as_of!r}, latest native-eligible final={expected_latest}")
        if window_start <= expected_latest <= window_end and expected_latest not in native_dates:
            errors.append(f"latest native-eligible final {expected_latest} missing from rolling-30d native days")
        for day in sorted(eligible):
            if window_start <= day <= window_end and day not in native_dates:
                errors.append(f"formal native day {day} is inside the lens window but missing from native_daily days")

    if rolling.get("days"):
        latest=rolling["days"][-1]
        signals=latest.get("signals",{})
        if latest.get("source_mode")=="native_daily":
            if len(signals)!=6 or all(v=="?" for v in signals.values()):
                errors.append("Latest native edition lacks readable signals. Review signal_panel.current and provenance.")
            if latest.get("date")!=rolling["as_of"]:
                errors.append("Latest signal date does not match lens")
        for sid in ("SP500","NASDAQCOM","VIXCLS","DGS2","DGS10","DCOILBRENTEU","DTWEXBGS","BAMLH0A0HYM2"):
            points=rolling.get("series",{}).get(sid,{}).get("points",[])
            dates=[p["date"] for p in points]
            if not dates or dates!=sorted(set(dates)) or dates[-1]>rolling["as_of"]:
                errors.append(f"{sid} missing, unordered or future observations")
    days=rolling.get('days',[])
    end=date.fromisoformat(rolling['as_of'])
    required_dates=[(end-timedelta(days=n)).isoformat() for n in reversed(range(30))]
    if [d['date'] for d in days]!=required_dates:
        errors.append('Expected 30 consecutive dates in ascending order')
    keys={'growth','inflation','rates','earnings','liquidity','geopolitics'}
    missing=[]
    for day in days:
        signals=day.get('signals',{})
        if set(signals)!=keys or any(v not in ('↑','↓','→','↕','↔','?') for v in signals.values()):
            errors.append(f"Invalid signal keys/values on {day['date']}")
        for key,val in signals.items():
            if val=='?':
                missing.append({'date':day['date'],'metric':key})
            info=day.get('signal_context',{}).get(key,{})
            if info.get('supplemented') and not (info.get('url','').startswith('https://') and info.get('evidence')):
                errors.append(f"Missing supplemental source: {day['date']} {key}")
    audit=rolling.get('signal_audit',{})
    if audit.get('unresolved')!=missing or audit.get('cells')!=180:
        errors.append('Signal audit does not match the full matrix')
    if missing:
        print(f'::warning::Unresolved signal evidence: {missing}')
    if days and days[-1].get('source_mode')=='native_daily':
        if len(days[-1].get('catalysts',[]))!=3:
            errors.append('Latest native edition needs three catalysts')
        if rolling.get('cross_asset_confirmation',{}).get('unavailable'):
            print('::warning::Missing cross-asset evidence; review the matching equity session')
    print(f"30D signals: {180-len(missing)}/180, supplemental={audit.get('supplemented')}")
    if errors:
        print("MARKET LENS FRESHNESS FAILED")
        for error in errors:
            print(f" - {error}")
        return 1
    print(f"MARKET LENS FRESHNESS PASSED — rolling as_of={rolling.get('as_of')} includes latest native final={max(eligible)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


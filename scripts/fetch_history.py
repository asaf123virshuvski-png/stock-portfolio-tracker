#!/usr/bin/env python3
"""Weekly closing prices for the chart of portfolio value over time.

Writes history.json: {"updated", "d": [week dates], "s": {SYMBOL: [close or null, ...]}, "fx": [USD->ILS ...]}.
Every series is aligned to the same weekly dates (SPY's). Closes are the prices that were actually
traded that week (stock splits are undone), so they match the quantities and prices typed into the site.
Only US symbols from symbols.txt are included, plus SPY for the S&P 500 comparison.
"""
import json, sys, time
from datetime import datetime, timezone

START = "2015-01-01"


def weekly(symbol):
    import yfinance as yf
    t = yf.Ticker(symbol)
    h = t.history(start=START, interval="1wk", auto_adjust=False)
    close = h["Close"].dropna()
    if close.empty:
        raise RuntimeError("no data")
    close.index = close.index.tz_localize(None).normalize()
    try:
        splits = t.splits
        splits.index = splits.index.tz_localize(None)
    except Exception:
        splits = None
    if splits is not None and len(splits):
        # Yahoo divides old prices by every later split; multiply back to get the traded price.
        factor = close.copy() * 0 + 1.0
        for when, ratio in splits.items():
            if ratio and ratio > 0:
                factor[close.index < when.normalize()] *= ratio
        close = close * factor
    return close


def main(src, dst):
    with open(src, encoding="utf-8") as f:
        symbols = sorted({ln.split("#")[0].strip().upper() for ln in f} - {""})
    symbols = [s for s in symbols if not s.endswith(".TA")]
    spy = weekly("SPY")
    dates = spy.index
    out = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "d": [d.strftime("%Y-%m-%d") for d in dates], "s": {}, "failed": []}

    def aligned(series):
        s = series[~series.index.duplicated(keep="last")].reindex(dates, method="ffill", tolerance="6D")
        return [None if v != v else round(float(v), 4) for v in s.tolist()]

    out["s"]["SPY"] = aligned(spy)
    for sym in symbols:
        if sym == "SPY":
            continue
        try:
            out["s"][sym] = aligned(weekly(sym))
        except Exception as e:
            out["failed"].append(sym)
            print(f"failed {sym}: {e}", file=sys.stderr)
        time.sleep(0.4)
    try:
        out["fx"] = aligned(weekly("ILS=X"))
    except Exception as e:
        print(f"failed fx: {e}", file=sys.stderr)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"{len(out['s'])} series, {len(dates)} weeks, {len(out['failed'])} failed")


if __name__ == "__main__":
    main(*sys.argv[1:3])

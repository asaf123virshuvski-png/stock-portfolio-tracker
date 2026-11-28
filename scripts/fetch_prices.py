#!/usr/bin/env python3
"""Fetch delayed quotes from Yahoo Finance for the symbols in symbols.txt.

Writes prices.json: {"updated": ISO time, "fx": USD->ILS, "quotes": {SYMBOL: {...}}}.
Tel Aviv symbols end with .TA; Yahoo quotes them in agorot (ILA), converted here to shekels.
"""
import json, sys, time, urllib.request, urllib.parse
from datetime import datetime, timezone

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def chart(symbol):
    last = None
    for host in ("query2", "query1"):
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=5d&interval=1d"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.load(r)
            res = data["chart"]["result"][0]
            m = res["meta"]
            price = m["regularMarketPrice"]
            div, cur = 1, m.get("currency")
            if cur == "ILA":
                div, cur = 100, "ILS"
            closes = [c for c in ((res.get("indicators", {}).get("quote") or [{}])[0].get("close") or []) if isinstance(c, (int, float))]
            prev = closes[-2] if len(closes) >= 2 else m.get("chartPreviousClose")
            return {
                "price": price / div,
                "prev": prev / div if prev is not None else None,
                "cur": cur,
                "name": m.get("longName") or m.get("shortName") or "",
                "t": int(m.get("regularMarketTime") or 0) * 1000,
            }
        except Exception as e:  # try the other host
            last = e
    raise last


def main(src, dst):
    with open(src, encoding="utf-8") as f:
        symbols = sorted({ln.split("#")[0].strip().upper() for ln in f} - {""})
    quotes, failed = {}, []
    for s in symbols:
        try:
            quotes[s] = chart(s)
        except Exception as e:
            failed.append(s)
            print(f"failed {s}: {e}", file=sys.stderr)
        time.sleep(0.3)
    fx = None
    try:
        fx = chart("ILS=X")["price"]
    except Exception as e:
        print(f"failed fx: {e}", file=sys.stderr)
    out = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fx": fx, "quotes": quotes, "failed": failed}
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(quotes)} quotes, {len(failed)} failed, fx={fx}")
    if symbols and not quotes:
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:3])

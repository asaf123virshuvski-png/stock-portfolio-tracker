#!/usr/bin/env python3
"""Fetch delayed quotes from Yahoo Finance for the symbols in symbols.txt.

Writes prices.json: {"updated": ISO time, "fx": USD->ILS, "eur": EUR->ILS, "quotes": {SYMBOL: {...}}}.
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


def yf_quote(symbol):
    """yfinance handles Yahoo's cookie/crumb and browser impersonation, which avoids most 429s."""
    import yfinance as yf
    t = yf.Ticker(symbol)
    h = t.history(period="5d", interval="1d", auto_adjust=False)
    closes = [float(c) for c in h["Close"].dropna().tolist()]
    if not closes:
        raise RuntimeError("no data")
    fi = t.fast_info
    price = float(fi.get("lastPrice") or closes[-1])
    prev = closes[-2] if len(closes) >= 2 else fi.get("previousClose")
    cur = fi.get("currency")
    div = 1
    if cur == "ILA":
        div, cur = 100, "ILS"
    name, ts = "", int(h.index[-1].timestamp() * 1000)
    try:
        info = t.get_info()
        name = info.get("longName") or info.get("shortName") or ""
        if info.get("regularMarketTime"):
            ts = int(info["regularMarketTime"]) * 1000  # time of the last trade, not the daily bar
    except Exception:
        pass
    return {"price": price / div, "prev": float(prev) / div if prev is not None else None, "cur": cur, "name": name, "t": ts}


def quote(symbol):
    try:
        return yf_quote(symbol)
    except Exception as e:
        print(f"yfinance {symbol}: {e}", file=sys.stderr)
    return chart(symbol)


def read_symbols(path):
    try:
        with open(path, encoding="utf-8") as f:
            return {w.upper() for ln in f for w in ln.split("#")[0].split()}
    except FileNotFoundError:
        return set()


def batch_quotes(symbols):
    """Last price and previous close for many symbols in one yfinance call (no names; used for universe.txt)."""
    import yfinance as yf
    out = {}
    for i in range(0, len(symbols), 200):
        chunk = symbols[i:i + 200]
        data = yf.download(chunk, period="5d", interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
        for sym in chunk:
            try:
                try:
                    closes = data[sym]["Close"]
                except KeyError:
                    closes = data["Close"]
                if hasattr(closes, "columns"):  # single-ticker frames can still carry a ticker level
                    closes = closes.iloc[:, 0]
                closes = closes.dropna()
                if not len(closes):
                    continue
                price = float(closes.iloc[-1])
                prev = float(closes.iloc[-2]) if len(closes) >= 2 else None
                out[sym] = {"price": price, "prev": prev, "cur": "USD", "name": "", "t": int(closes.index[-1].timestamp() * 1000), "u": 1}
            except Exception:
                pass
    return out


def main(src, dst, universe=None):
    with open(src, encoding="utf-8") as f:
        symbols = sorted({ln.split("#")[0].strip().upper() for ln in f} - {""} | {"SPY"})  # SPY: S&P 500 comparison
    quotes, failed = {}, []
    for s in symbols:
        try:
            quotes[s] = quote(s)
        except Exception as e:
            failed.append(s)
            print(f"failed {s}: {e}", file=sys.stderr)
        time.sleep(0.3)
    # everyone else's symbols (universe.txt): one batch, never replacing a symbol from symbols.txt
    extra = sorted(read_symbols(universe) - set(symbols)) if universe else []
    if extra:
        try:
            got = batch_quotes(extra)
            quotes.update({k: v for k, v in got.items() if k not in quotes})
            print(f"universe: {len(got)}/{len(extra)} quotes")
        except Exception as e:
            print(f"universe failed: {e}", file=sys.stderr)
    fx = None
    try:
        fx = quote("ILS=X")["price"]
    except Exception as e:
        print(f"failed fx: {e}", file=sys.stderr)
    eur = None
    try:
        eur = quote("EURILS=X")["price"]
    except Exception as e:
        print(f"failed eur: {e}", file=sys.stderr)
    out = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fx": fx, "eur": eur, "quotes": quotes, "failed": failed}
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(quotes)} quotes, {len(failed)} failed, fx={fx}")
    if symbols and not quotes:
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:4])

import yfinance as yf
for s in ["5124516.TA","5119508.TA","5131925.TA","5127329.TA","1159250.TA","TEVA.TA","230011.TA","BEZQ.TA"]:
    try:
        h=yf.Ticker(s).history(period="5d")
        print(s, "rows", len(h), (h["Close"].iloc[-1] if len(h) else None))
    except Exception as e:
        print(s,"ERR",e)
t=yf.Ticker("SOXX"); h=t.history(start="2023-01-01",interval="1wk",auto_adjust=False)
print("SOXX weekly", len(h), h.index[0], h["Close"].iloc[0]); print("splits", t.splits.tail(3).to_dict())

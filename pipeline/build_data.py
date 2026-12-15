"""Sammelt Nachrichten, Kurse und Makrodaten und schreibt docs/data/*.json fuer die Web-App.

Laeuft automatisch ueber GitHub Actions (siehe .github/workflows/update.yml).
"""
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from core import analysis, sources  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data"
cfg = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
assets = cfg["assets"]


def clean(o):
    """NaN/Inf -> None, numpy -> python, damit gueltiges JSON entsteht."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if math.isnan(f) or math.isinf(f) else round(f, 6)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return o


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fh = os.environ.get("FINNHUB_KEY", "") or (cfg.get("api_keys") or {}).get("finnhub", "")
    print("Nachrichten …", flush=True)
    news, feed_status = sources.load_news(cfg["feeds"], assets, fh)
    print(f"  {len(news)} Artikel", flush=True)
    print("Kurse …", flush=True)
    tickers = list(dict.fromkeys([a["t"] for a in assets] + ["^VIX", "^TNX", "^IRX", "IEF"]))
    close, _, missing = sources.load_prices(tickers)
    print(f"  {close.shape}", flush=True)
    print("Makro …", flush=True)
    macro, macro_status = sources.load_macro(cfg["macro"])

    m = analysis.metrics(close, assets)
    m = m[m["Ticker"].isin([a["t"] for a in assets])]
    scored = analysis.score_assets(m, news)
    regime = analysis.market_regime(close, macro, news, m)
    topics = {h: analysis.topic_table(news, hours=h).to_dict("records") for h in (24, 72)}

    cut = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7)
    nw = news[news["Zeit"] >= cut].head(1500).copy()
    nw["Zeit"] = nw["Zeit"].map(lambda t: t.isoformat())
    news_rows = nw[["Zeit", "Titel", "Quelle", "Region", "Sprache", "Link", "Stimmung", "Tendenz", "Themen", "Werte"]]

    now = datetime.now(timezone.utc).isoformat()
    main_json = {
        "stand": now,
        "regime": {"Ampel": regime["Ampel"], "Score": regime["Score"],
                   "Signale": [{"name": n, "wert": v, "punkte": p, "info": w} for n, v, p, w in regime["Signale"]]},
        "werte": scored.to_dict("records"),
        "themen": topics,
        "news": news_rows.to_dict("records"),
        "quellen": feed_status.to_dict("records"),
        "makro_status": macro_status.to_dict("records"),
        "fehlend": missing,
        "anzahl_news_gesamt": int(len(news)),
    }
    (OUT / "data.json").write_text(json.dumps(clean(main_json), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Kursverlauf: 2 Jahre taeglich, auf 4 signifikante Stellen gerundet
    c = close[[t for t in close.columns if t in set(m["Ticker"])]].iloc[-504:]
    prices = {"d": [d.strftime("%Y-%m-%d") for d in c.index],
              "s": {t: [None if pd.isna(v) else float(f"{v:.5g}") for v in c[t]] for t in c.columns}}
    (OUT / "prices.json").write_text(json.dumps(prices, separators=(",", ":")), encoding="utf-8")

    names = {x["id"]: x for x in cfg["macro"]}
    mac = {}
    start = pd.Timestamp.now() - pd.DateOffset(years=5)
    for sid, s in macro.items():
        info = names.get(sid, {"n": sid})
        title = info["n"]
        if info.get("yoy"):
            s = (s.pct_change(12) * 100).dropna()
            title = title.replace("(Index)", "– Inflation ggü. Vorjahr (%)")
        s = s[s.index >= start]
        if len(s) > 400:  # taegliche Reihen auf Wochenwerte verdichten
            s = s.resample("W").last().dropna()
        mac[sid] = {"n": title, "d": [d.strftime("%Y-%m-%d") for d in s.index], "v": [round(float(v), 3) for v in s]}
    (OUT / "macro.json").write_text(json.dumps(mac, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for f in OUT.iterdir():
        print(f"  {f.name}: {f.stat().st_size / 1024:.0f} KB")
    if len(news) < 50 or close.empty:
        print("WARNUNG: zu wenige Daten", flush=True)


if __name__ == "__main__":
    main()

"""Datenquellen: Nachrichten (RSS), Kurse (Yahoo Finance), Makrodaten (FRED).

Alle Quellen sind frei zugaenglich und brauchen keinen API-Key. Jede Quelle
wird einzeln abgefragt; faellt eine aus, laeuft der Rest weiter und der Status
wird im Tool angezeigt.
"""
from __future__ import annotations

import html
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import feedparser
import numpy as np
import pandas as pd
import requests

from . import sentiment

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0 Safari/537.36 Finanzanalyse-Tool"}
_TAG = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", s or ""))).strip()


def _entry_time(e) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        t = e.get(key)
        if t:
            try:
                return datetime(*t[:6], tzinfo=timezone.utc)
            except Exception:
                pass
    return None


def fetch_feed(feed: dict, timeout: int = 12) -> tuple[list, dict]:
    t0 = time.time()
    status = {"Quelle": feed["n"], "Region": feed.get("r", ""), "Sprache": feed.get("l", ""), "Artikel": 0,
              "Status": "ok", "Dauer (s)": 0.0}
    rows = []
    try:
        r = requests.get(feed["u"], headers=UA, timeout=timeout)
        r.raise_for_status()
        parsed = feedparser.parse(r.content)
        for e in parsed.entries[:80]:
            title = _clean(e.get("title", ""))
            if not title:
                continue
            src = feed["n"]
            # Google News haengt die Redaktion an den Titel an ("... - Reuters")
            if "news.google.com" in feed["u"] and " - " in title:
                title, publisher = title.rsplit(" - ", 1)
                src = f"{publisher} (via Google News)"
            summary = _clean(e.get("summary", ""))[:400]
            if "news.google.com" in feed["u"]:
                summary = ""
            rows.append({"Zeit": _entry_time(e), "Titel": title, "Text": summary, "Quelle": src,
                         "Feed": feed["n"], "Region": feed.get("r", ""), "Sprache": feed.get("l", ""),
                         "Link": e.get("link", "")})
        status["Artikel"] = len(rows)
        if not rows:
            status["Status"] = "leer"
    except Exception as ex:  # noqa: BLE001
        status["Status"] = f"Fehler: {type(ex).__name__}"
    status["Dauer (s)"] = round(time.time() - t0, 1)
    return rows, status


def fetch_finnhub_news(key: str) -> tuple[list, dict]:
    status = {"Quelle": "Finnhub (API-Key)", "Region": "Global", "Sprache": "en", "Artikel": 0, "Status": "ok",
              "Dauer (s)": 0.0}
    rows = []
    t0 = time.time()
    try:
        r = requests.get("https://finnhub.io/api/v1/news", params={"category": "general", "token": key}, timeout=12)
        r.raise_for_status()
        for it in r.json()[:100]:
            rows.append({"Zeit": datetime.fromtimestamp(it.get("datetime", 0), tz=timezone.utc),
                         "Titel": _clean(it.get("headline", "")), "Text": _clean(it.get("summary", ""))[:400],
                         "Quelle": f"{it.get('source', 'Finnhub')} (via Finnhub)", "Feed": "Finnhub",
                         "Region": "Global", "Sprache": "en", "Link": it.get("url", "")})
        status["Artikel"] = len(rows)
    except Exception as ex:  # noqa: BLE001
        status["Status"] = f"Fehler: {type(ex).__name__}"
    status["Dauer (s)"] = round(time.time() - t0, 1)
    return rows, status


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", " ", t.lower()).strip()[:90]


def load_news(feeds: list, assets: list, finnhub_key: str = "") -> tuple[pd.DataFrame, pd.DataFrame]:
    jobs = list(feeds)
    with ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(fetch_feed, jobs))
        if finnhub_key:
            results.append(fetch_finnhub_news(finnhub_key))
    rows, stats = [], []
    for r, s in results:
        rows.extend(r)
        stats.append(s)
    status = pd.DataFrame(stats)
    if not rows:
        return pd.DataFrame(columns=["Zeit", "Titel", "Text", "Quelle", "Feed", "Region", "Sprache", "Link",
                                     "Stimmung", "Tendenz", "Themen", "Werte"]), status
    df = pd.DataFrame(rows)
    df["key"] = df["Titel"].map(_norm_title)
    df = df.sort_values("Zeit", ascending=False, na_position="last").drop_duplicates("key").drop(columns="key")
    now = datetime.now(timezone.utc)
    df["Zeit"] = df["Zeit"].fillna(now)
    df = df[df["Zeit"] <= now + pd.Timedelta(hours=2)]
    full = (df["Titel"] + ". " + df["Text"].fillna(""))
    # Titel zaehlt doppelt, weil er die Kernaussage traegt
    df["Stimmung"] = [round(0.65 * sentiment.score(t) + 0.35 * sentiment.score(f), 3)
                      for t, f in zip(df["Titel"], full)]
    df["Tendenz"] = df["Stimmung"].map(sentiment.label)
    df["Themen"] = full.map(sentiment.topics)
    df["Werte"] = full.map(lambda s: match_assets(s, assets))
    return df.reset_index(drop=True), status


def _kw_pattern(kw: str) -> re.Pattern:
    kw = kw.strip()
    # kurze/grossgeschriebene Keywords (DAX, SAP, Gold) exakt als Wort, sonst ohne Gross-/Kleinschreibung
    flags = 0 if (kw.isupper() and len(kw) <= 5) else re.IGNORECASE
    return re.compile(r"(?<![\wÄÖÜäöüß])" + re.escape(kw) + r"(?![\wÄÖÜäöüß])", flags)


_PAT_CACHE: dict = {}


def match_assets(text: str, assets: list) -> list:
    out = []
    for a in assets:
        pats = _PAT_CACHE.get(a["t"])
        if pats is None:
            pats = [_kw_pattern(k) for k in a.get("kw", []) if k.strip()]
            _PAT_CACHE[a["t"]] = pats
        if any(p.search(text) for p in pats):
            out.append(a["t"])
    return out


def load_prices(tickers: list, period: str = "2y") -> tuple[pd.DataFrame, pd.DataFrame, list]:
    """Tagesschlusskurse und Volumen. Gibt (close, volume, fehlende_ticker) zurueck."""
    import yfinance as yf

    data = yf.download(tickers, period=period, interval="1d", auto_adjust=True, progress=False,
                       group_by="column", threads=True)
    if data is None or data.empty:
        return pd.DataFrame(), pd.DataFrame(), list(tickers)
    if isinstance(data.columns, pd.MultiIndex):
        close = data["Close"].copy()
        vol = data["Volume"].copy() if "Volume" in data.columns.get_level_values(0) else pd.DataFrame()
    else:  # nur ein Ticker
        close = data[["Close"]].rename(columns={"Close": tickers[0]})
        vol = data[["Volume"]].rename(columns={"Volume": tickers[0]})
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close = close.dropna(how="all")
    # Wochenenden/Feiertage einzelner Boersen auffuellen, damit Vergleiche gleich lange Reihen haben
    close = close.ffill(limit=5)
    missing = [t for t in tickers if t not in close.columns or close[t].dropna().shape[0] < 30]
    return close, vol, missing


def fetch_fred(series_id: str) -> pd.Series:
    """Mit FRED_API_KEY ueber die offizielle API (zuverlaessig), sonst ueber den CSV-Export."""
    import os
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                         params={"series_id": series_id, "api_key": key, "file_type": "json",
                                 "observation_start": "2018-01-01"}, timeout=30)
        r.raise_for_status()
        obs = r.json()["observations"]
        s = pd.Series([pd.to_numeric(o["value"], errors="coerce") for o in obs],
                      index=pd.to_datetime([o["date"] for o in obs]))
        return s.dropna().rename(series_id)
    r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}",
                     headers={"User-Agent": "Mozilla/5.0", "Accept": "text/csv"}, timeout=12)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    s = pd.to_numeric(df[df.columns[1]], errors="coerce")
    s.index = pd.to_datetime(df[df.columns[0]])
    return s.dropna().rename(series_id)


def load_macro(series: list) -> tuple[dict, pd.DataFrame]:
    def one(m):
        try:
            s = fetch_fred(m["id"])
            return m["id"], s, "ok"
        except Exception as ex:  # noqa: BLE001
            return m["id"], None, f"Fehler: {type(ex).__name__}"

    # erst eine Reihe testen; ist FRED nicht erreichbar, nicht alle einzeln abwarten
    first = one(series[0])
    if first[1] is None:
        return {}, pd.DataFrame([{"Reihe": m["id"], "Status": first[2]} for m in series])
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = [first] + list(ex.map(one, series[1:]))
    data = {sid: s for sid, s, _ in res if s is not None}
    status = pd.DataFrame([{"Reihe": sid, "Status": st} for sid, _, st in res])
    return data, status

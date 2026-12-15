"""Kennzahlen, Chancen- und Risiko-Bewertung, Marktlage.

Alle Bewertungen sind regelbasiert und werden mit Begruendung ausgegeben,
damit jede Einstufung nachvollziehbar ist. Das ist Analyse, keine Anlageberatung.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def rsi(series: pd.Series, n: int = 14) -> float:
    d = series.diff().dropna()
    if len(d) < n + 1:
        return np.nan
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up.iloc[-1] / dn.iloc[-1] if dn.iloc[-1] > 0 else np.inf
    return float(100 - 100 / (1 + rs))


def _ret(s: pd.Series, days: int) -> float:
    if len(s) <= days:
        return np.nan
    return float(s.iloc[-1] / s.iloc[-1 - days] - 1)


def metrics(close: pd.DataFrame, assets: list, bench: str = "^GSPC") -> pd.DataFrame:
    meta = {a["t"]: a for a in assets}
    bret = close[bench].pct_change() if bench in close else None
    rows = []
    for t in close.columns:
        s = close[t].dropna()
        if len(s) < 60:
            continue
        r = s.pct_change().dropna()
        last = s.iloc[-1]
        year = s.iloc[-TRADING_DAYS:]
        ytd_start = s[s.index.year == s.index[-1].year]
        sma50 = s.rolling(50).mean().iloc[-1]
        sma200 = s.rolling(200).mean().iloc[-1] if len(s) >= 200 else np.nan
        vol20 = r.iloc[-20:].std() * np.sqrt(TRADING_DAYS)
        vol1y = r.iloc[-TRADING_DAYS:].std() * np.sqrt(TRADING_DAYS)
        dd = (year / year.cummax() - 1)
        beta = np.nan
        if bret is not None and t != bench:
            j = pd.concat([r, bret], axis=1, join="inner").dropna().iloc[-TRADING_DAYS:]
            if len(j) > 60 and j.iloc[:, 1].var() > 0:
                beta = j.cov().iloc[0, 1] / j.iloc[:, 1].var()
        a = meta.get(t, {"n": t, "k": "Sonstige", "r": ""})
        rows.append({
            "Ticker": t, "Name": a["n"], "Klasse": a.get("k", ""), "Region": a.get("r", ""),
            "Kurs": last,
            "1T": _ret(s, 1), "1W": _ret(s, 5), "1M": _ret(s, 21), "3M": _ret(s, 63), "6M": _ret(s, 126),
            "1J": _ret(s, 252),
            "YTD": float(last / ytd_start.iloc[0] - 1) if len(ytd_start) > 1 else np.nan,
            "Vola 20T": vol20, "Vola 1J": vol1y,
            "Vola-Anstieg": vol20 / vol1y if vol1y > 0 else np.nan,
            "Max. Rückgang 1J": float(dd.min()),
            "Abstand 52W-Hoch": float(last / year.max() - 1),
            "RSI 14": rsi(s),
            "über SMA50": bool(last > sma50), "über SMA200": bool(last > sma200) if not np.isnan(sma200) else None,
            "SMA50 > SMA200": bool(sma50 > sma200) if not np.isnan(sma200) else None,
            "Abstand SMA200": float(last / sma200 - 1) if not np.isnan(sma200) else np.nan,
            "Beta": beta,
            "Stand": s.index[-1].date(),
        })
    return pd.DataFrame(rows)


def _rank(x: pd.Series, ascending=True) -> pd.Series:
    """Perzentil-Rang 0..1 innerhalb der Vergleichsgruppe (NaN -> 0.5)."""
    return x.rank(pct=True, ascending=ascending).fillna(0.5)


def score_assets(m: pd.DataFrame, news: pd.DataFrame) -> pd.DataFrame:
    """Chancen- und Risiko-Score 0..100 mit Begruendungen."""
    if m.empty:
        return m
    m = m.copy()
    # Nachrichtenlage je Wert der letzten 72 Stunden
    sent, cnt = {}, {}
    if not news.empty:
        cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=72)
        recent = news[news["Zeit"] >= cutoff].explode("Werte").dropna(subset=["Werte"])
        g = recent.groupby("Werte")["Stimmung"]
        sent, cnt = g.mean().to_dict(), g.size().to_dict()
    m["News 72h"] = m["Ticker"].map(cnt).fillna(0).astype(int)
    m["News-Stimmung"] = m["Ticker"].map(sent)
    # mit wenigen Artikeln nur gedaempft werten
    news_s = (m["News-Stimmung"].fillna(0) * np.minimum(m["News 72h"], 5) / 5)

    mom = 0.5 * m["6M"].fillna(m["3M"]) + 0.3 * m["3M"] + 0.2 * m["1M"]
    trend = (m["über SMA200"].fillna(False).astype(float) * 0.5 + m["SMA50 > SMA200"].fillna(False).astype(float) * 0.3
             + m["über SMA50"].astype(float) * 0.2)
    rsi_v = m["RSI 14"]
    pullback_in_uptrend = ((m["über SMA200"] == True) & (rsi_v < 40)).astype(float)  # noqa: E712
    overbought = (rsi_v > 75).astype(float)

    # Risiko-adjustiertes Momentum innerhalb der eigenen Anlageklasse vergleichen
    m["_mom_adj"] = mom / m["Vola 1J"].replace(0, np.nan)
    m["_mom_rank"] = m.groupby("Klasse")["_mom_adj"].transform(lambda x: _rank(x))
    m["_vol_rank"] = m.groupby("Klasse")["Vola 1J"].transform(lambda x: _rank(x))

    chance = (0.35 * m["_mom_rank"] + 0.25 * trend + 0.15 * pullback_in_uptrend
              + 0.15 * (news_s + 1) / 2 + 0.10 * (1 - overbought))
    risk = (0.25 * m["_vol_rank"]
            + 0.20 * np.clip(-m["Max. Rückgang 1J"] / 0.5, 0, 1)
            + 0.15 * (m["über SMA200"] == False).astype(float)  # noqa: E712
            + 0.10 * np.clip((m["Vola-Anstieg"].fillna(1) - 1) / 1.0, 0, 1)
            + 0.10 * np.clip(m["Beta"].fillna(1) / 2, 0, 1)
            + 0.10 * overbought
            + 0.10 * (1 - news_s) / 2)
    m["Chance"] = (chance * 100).round(0)
    m["Risiko"] = (risk * 100).round(0)

    def verdict(r):
        if r["Chance"] >= 62 and r["Risiko"] < 50:
            return "Chance"
        if r["Risiko"] >= 58 or (r["Chance"] < 35):
            return "Vorsicht"
        return "Beobachten"

    m["Einstufung"] = m.apply(verdict, axis=1)
    m["Begründung"] = m.apply(_reasons, axis=1)
    return m.drop(columns=["_mom_adj", "_mom_rank", "_vol_rank"])


def _pct(x):
    return f"{x * 100:+.1f} %"


def _reasons(r) -> str:
    pos, neg = [], []
    if r["über SMA200"] and r["SMA50 > SMA200"]:
        pos.append("intakter Aufwärtstrend (über 200-Tage-Linie, 50 über 200)")
    elif r["über SMA200"] is False:
        neg.append(f"unter 200-Tage-Linie ({_pct(r['Abstand SMA200'])})")
    if pd.notna(r["6M"]):
        if r["6M"] > 0.15:
            pos.append(f"starkes 6-Monats-Momentum ({_pct(r['6M'])})")
        elif r["6M"] < -0.10:
            neg.append(f"schwaches 6-Monats-Momentum ({_pct(r['6M'])})")
    if pd.notna(r["RSI 14"]):
        if r["RSI 14"] < 30:
            (pos if r["über SMA200"] else neg).append(
                f"überverkauft (RSI {r['RSI 14']:.0f})" + (" im Aufwärtstrend = mögliche Einstiegsgelegenheit" if r["über SMA200"] else ", Abwärtsdruck"))
        elif r["RSI 14"] < 40 and r["über SMA200"]:
            pos.append(f"Rücksetzer im Aufwärtstrend (RSI {r['RSI 14']:.0f})")
        elif r["RSI 14"] > 75:
            neg.append(f"überkauft (RSI {r['RSI 14']:.0f}), Rückschlaggefahr")
    if pd.notna(r["Vola-Anstieg"]) and r["Vola-Anstieg"] > 1.4:
        neg.append(f"Schwankungen steigen deutlich (20-Tage-Vola {r['Vola 20T'] * 100:.0f} % vs. Jahr {r['Vola 1J'] * 100:.0f} %)")
    if r["Max. Rückgang 1J"] < -0.30:
        neg.append(f"hoher Verlust vom Hoch im letzten Jahr ({_pct(r['Max. Rückgang 1J'])})")
    if pd.notna(r["Beta"]) and r["Beta"] > 1.5:
        neg.append(f"reagiert stark auf den Gesamtmarkt (Beta {r['Beta']:.1f})")
    if r["Abstand 52W-Hoch"] > -0.02:
        pos.append("nahe 52-Wochen-Hoch")
    if r["News 72h"] >= 3 and pd.notna(r["News-Stimmung"]):
        if r["News-Stimmung"] > 0.15:
            pos.append(f"positive Nachrichtenlage ({r['News 72h']} Artikel, Stimmung {r['News-Stimmung']:+.2f})")
        elif r["News-Stimmung"] < -0.15:
            neg.append(f"negative Nachrichtenlage ({r['News 72h']} Artikel, Stimmung {r['News-Stimmung']:+.2f})")
    out = []
    if pos:
        out.append("➕ " + "; ".join(pos))
    if neg:
        out.append("➖ " + "; ".join(neg))
    return "  ".join(out) if out else "keine auffälligen Signale"


def market_regime(close: pd.DataFrame, macro: dict, news: pd.DataFrame, m: pd.DataFrame) -> dict:
    """Gesamtbild: Risikoampel aus Volatilitaet, Zinskurve, Kreditrisiko, Marktbreite und Nachrichten."""
    signals = []  # (Name, Wert-Text, Punkte -1 gut .. +1 schlecht, Erklaerung)

    if "^VIX" in close and close["^VIX"].dropna().size:
        v = float(close["^VIX"].dropna().iloc[-1])
        pts = -1 if v < 15 else (0 if v < 20 else (0.5 if v < 25 else 1))
        signals.append(("Angstbarometer VIX", f"{v:.1f}", pts,
                        "unter 15 ruhig, über 25 Stress an den US-Börsen"))
    if "T10Y2Y" in macro and len(macro["T10Y2Y"]):
        c = float(macro["T10Y2Y"].iloc[-1])
        pts = 0.6 if c < 0 else (0 if c < 0.5 else -0.3)
        signals.append(("US-Zinskurve 10J–2J", f"{c:+.2f} Pp", pts,
                        "negativ (invertiert) gilt historisch als Rezessionswarnung"))
    elif "^TNX" in close and "^IRX" in close and close["^TNX"].dropna().size and close["^IRX"].dropna().size:
        c = float(close["^TNX"].dropna().iloc[-1] - close["^IRX"].dropna().iloc[-1])
        pts = 0.6 if c < 0 else (0 if c < 0.5 else -0.3)
        signals.append(("US-Zinskurve 10J–3M", f"{c:+.2f} Pp", pts,
                        "negativ (invertiert) gilt historisch als Rezessionswarnung"))
    if "BAMLH0A0HYM2" in macro and len(macro["BAMLH0A0HYM2"]):
        h = macro["BAMLH0A0HYM2"]
        lv = float(h.iloc[-1])
        chg = float(lv - h.iloc[-64]) if len(h) > 64 else 0.0
        pts = -0.5 if lv < 3.5 else (0 if lv < 5 else 1)
        if chg > 0.75:
            pts = min(1, pts + 0.5)
        signals.append(("Hochzins-Risikoaufschlag", f"{lv:.2f} % ({chg:+.2f} in 3 Mon.)", pts,
                        "steigt, wenn Anleger Pleiten fürchten; über 5 % ist angespannt"))
    elif "HYG" in close and "IEF" in close:
        ratio = (close["HYG"] / close["IEF"]).dropna()
        if len(ratio) > 64:
            chg = float(ratio.iloc[-1] / ratio.iloc[-64] - 1)
            pts = -0.3 if chg > 0.01 else (0 if chg > -0.02 else 1)
            signals.append(("Kreditrisiko (Hochzins vs. Staatsanleihen)", f"{chg * 100:+.1f} % in 3 Mon.", pts,
                            "fällt, wenn Anleger bei riskanten Anleihen nervös werden"))
    if "STLFSI4" in macro and len(macro["STLFSI4"]):
        f = float(macro["STLFSI4"].iloc[-1])
        signals.append(("Finanzstress-Index", f"{f:+.2f}", -0.5 if f < 0 else (0.3 if f < 1 else 1),
                        "über 0 bedeutet mehr Stress als im Durchschnitt"))
    idx = m[m["Klasse"] == "Indizes"] if not m.empty else m
    if len(idx):
        share = float(idx["über SMA200"].fillna(False).mean())
        pts = -1 if share > 0.7 else (0 if share > 0.45 else 1)
        signals.append(("Marktbreite weltweit", f"{share * 100:.0f} % der Indizes über 200-Tage-Linie", pts,
                        "viele Märkte im Aufwärtstrend = breite, gesunde Bewegung"))
    if not news.empty:
        cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=24)
        n24 = news[news["Zeit"] >= cutoff]
        if len(n24) >= 10:
            s = float(n24["Stimmung"].mean())
            neg_share = float((n24["Tendenz"] == "negativ").mean())
            pts = -0.5 if s > 0.08 else (0 if s > -0.05 else (0.6 if s > -0.15 else 1))
            signals.append(("Nachrichtenstimmung 24h", f"{s:+.2f} ({neg_share * 100:.0f} % negativ, {len(n24)} Artikel)",
                            pts, "Durchschnitt aller Schlagzeilen der letzten 24 Stunden"))
    if not signals:
        return {"Ampel": "unbekannt", "Score": None, "Signale": []}
    score = float(np.mean([p for _, _, p, _ in signals]))
    ampel = "grün" if score < -0.2 else ("gelb" if score < 0.35 else "rot")
    return {"Ampel": ampel, "Score": score, "Signale": signals}


def topic_table(news: pd.DataFrame, hours: int = 72) -> pd.DataFrame:
    if news.empty:
        return pd.DataFrame()
    now = pd.Timestamp.now(tz="UTC")
    cut = now - pd.Timedelta(hours=hours)
    half = now - pd.Timedelta(hours=hours / 2)
    x = news[news["Zeit"] >= cut].explode("Themen").dropna(subset=["Themen"])
    if x.empty:
        return pd.DataFrame()
    g = x.groupby("Themen").agg(Artikel=("Titel", "size"), Stimmung=("Stimmung", "mean"),
                                 neu=("Zeit", lambda z: int((z >= half).sum())))
    g["Dynamik"] = (g["neu"] / (g["Artikel"] - g["neu"]).clip(lower=1)).round(2)
    return g.drop(columns="neu").sort_values("Artikel", ascending=False).reset_index()

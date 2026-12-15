"""Finanz-Stimmungsanalyse fuer Schlagzeilen (Deutsch + Englisch).

Lexikonbasiert und bewusst nachvollziehbar: jedes Wort hat ein Gewicht,
Verneinungen kehren das folgende Wort um. Ergebnis zwischen -1 und +1.
"""
import re

POS = {
    # englisch
    "surge": 2, "surges": 2, "surged": 2, "soar": 2, "soars": 2, "soared": 2, "rally": 2, "rallies": 2,
    "rallied": 2, "jump": 1.5, "jumps": 1.5, "jumped": 1.5, "gain": 1, "gains": 1, "gained": 1,
    "rise": 1, "rises": 1, "rose": 1, "climb": 1, "climbs": 1, "climbed": 1, "rebound": 1.5,
    "rebounds": 1.5, "record": 1, "high": 0.5, "highs": 1, "beat": 1.5, "beats": 1.5, "tops": 1,
    "upgrade": 2, "upgrades": 2, "upgraded": 2, "outperform": 1.5, "bullish": 2, "boom": 1.5,
    "strong": 1, "stronger": 1, "growth": 1, "grow": 1, "grows": 1, "profit": 1, "profits": 1,
    "optimism": 1.5, "optimistic": 1.5, "recovery": 1.5, "recover": 1, "recovers": 1, "easing": 1,
    "eases": 0.5, "cut": 0.3, "cuts": 0.3, "deal": 0.5, "approval": 1, "approved": 1, "buyback": 1.5,
    "dividend": 0.5, "expand": 1, "expands": 1, "expansion": 1, "upbeat": 1.5, "robust": 1.5,
    "resilient": 1, "beats estimates": 2, "raises guidance": 2, "raises": 0.5, "boost": 1.5,
    "boosts": 1.5, "boosted": 1.5, "win": 1, "wins": 1, "breakthrough": 1.5, "accelerate": 1,
    "momentum": 0.5, "best": 1, "hire": 0.5, "hiring": 0.5, "stimulus": 1, "ceasefire": 1.5, "truce": 1,
    # deutsch
    "steigt": 1, "steigen": 1, "stieg": 1, "gestiegen": 1, "legt zu": 1, "legen zu": 1, "zulegen": 1,
    "plus": 0.5, "gewinn": 1, "gewinne": 1, "gewinnt": 1, "rekord": 1, "rekordhoch": 1.5,
    "allzeithoch": 1.5, "hoch": 0.3, "erholung": 1.5, "erholt": 1.5, "erholen": 1, "aufschwung": 2,
    "wachstum": 1, "wächst": 1, "wachsen": 1, "stark": 1, "starke": 1, "starker": 1, "stärker": 1,
    "optimismus": 1.5, "optimistisch": 1.5, "hochgestuft": 2, "kaufempfehlung": 2, "kursziel erhöht": 2,
    "übertrifft": 1.5, "übertroffen": 1.5, "zuversicht": 1.5, "zuversichtlich": 1.5, "rally": 2,
    "höhenflug": 2, "springt": 1.5, "sprung": 1, "klettert": 1, "klettern": 1, "dividende": 0.5,
    "aktienrückkauf": 1.5, "auftrag": 1, "aufträge": 1, "großauftrag": 2, "entspannung": 1.5,
    "lockerung": 1, "zinssenkung": 1, "einigung": 1, "durchbruch": 1.5, "boom": 1.5, "überraschend gut": 2,
    "waffenruhe": 1.5, "anhebung prognose": 2, "prognose angehoben": 2, "erhöht prognose": 2,
}
NEG = {
    # englisch
    "plunge": 2.5, "plunges": 2.5, "plunged": 2.5, "crash": 3, "crashes": 3, "tumble": 2, "tumbles": 2,
    "tumbled": 2, "slump": 2, "slumps": 2, "slumped": 2, "sink": 1.5, "sinks": 1.5, "sank": 1.5,
    "fall": 1, "falls": 1, "fell": 1, "drop": 1, "drops": 1, "dropped": 1, "decline": 1, "declines": 1,
    "declined": 1, "slide": 1.5, "slides": 1.5, "slid": 1.5, "loss": 1.5, "losses": 1.5, "lose": 1,
    "miss": 1.5, "misses": 1.5, "missed": 1.5, "downgrade": 2, "downgrades": 2, "downgraded": 2,
    "bearish": 2, "recession": 2.5, "slowdown": 1.5, "weak": 1, "weaker": 1, "weakness": 1.5,
    "fear": 1.5, "fears": 1.5, "worry": 1.5, "worries": 1.5, "worried": 1.5, "concern": 1, "concerns": 1, "risk": 0.7,
    "risks": 0.7, "inflation": 0.7, "tariff": 1, "tariffs": 1, "sanctions": 1, "war": 1.5, "conflict": 1,
    "default": 2.5, "bankruptcy": 3, "bankrupt": 3, "layoffs": 1.5, "layoff": 1.5, "cuts jobs": 2,
    "probe": 1, "lawsuit": 1, "fraud": 2.5, "selloff": 2, "sell-off": 2, "volatile": 1, "volatility": 1,
    "turmoil": 2, "crisis": 2.5, "warns": 1.5, "warning": 1.5, "profit warning": 3, "lowers guidance": 2.5,
    "cuts forecast": 2.5, "shortfall": 1.5, "slowing": 1, "contraction": 1.5, "shrink": 1.5,
    "shrinks": 1.5, "stagflation": 2.5, "bubble": 1.5, "uncertainty": 1.5, "strike": 1, "hack": 1.5,
    "recall": 1.5, "investigation": 1.5, "fine": 0.7, "fined": 1.5, "plummet": 2.5, "plummets": 2.5,
    "lowest": 1, "worst": 1.5, "escalation": 2, "escalates": 2, "hike": 0.7, "hikes": 0.7,
    # deutsch
    "fällt": 1, "fallen": 1, "fiel": 1, "gefallen": 1, "sinkt": 1, "sinken": 1, "sank": 1, "minus": 0.5,
    "verlust": 1.5, "verluste": 1.5, "verliert": 1.2, "verlieren": 1.2, "einbruch": 2, "bricht ein": 2.5,
    "brechen ein": 2.5, "absturz": 2.5, "stürzt": 2.5, "crash": 3, "rezession": 2.5, "abschwung": 2,
    "schwach": 1, "schwäche": 1.5, "schwächer": 1, "sorge": 1.5, "sorgen": 1.5, "angst": 1.5, "ängste": 1.5,
    "risiko": 0.7, "risiken": 0.7, "zölle": 1, "zoll": 0.7, "sanktionen": 1, "krieg": 1.5, "konflikt": 1,
    "insolvenz": 3, "pleite": 3, "stellenabbau": 1.5, "entlassungen": 1.5, "herabgestuft": 2,
    "verkaufsempfehlung": 2, "kursziel gesenkt": 2, "gewinnwarnung": 3, "prognose gesenkt": 2.5,
    "senkt prognose": 2.5, "enttäuscht": 1.5, "enttäuschend": 1.5, "krise": 2.5, "turbulenzen": 2,
    "ausverkauf": 2, "kursrutsch": 2, "rutscht": 1.5, "rutschen": 1.5, "talfahrt": 2, "unsicherheit": 1.5,
    "inflation": 0.7, "teuerung": 1, "warnt": 1.5, "warnung": 1.5, "ermittlungen": 1.5, "klage": 1,
    "betrug": 2.5, "streik": 1, "stagnation": 1.5, "stagniert": 1, "flaute": 1.5, "eskalation": 2,
    "zinserhöhung": 0.7, "blase": 1.5, "rückgang": 1, "gesunken": 1, "tief": 0.5, "tiefststand": 1.5,
}
NEGATORS = {"not", "no", "never", "without", "nicht", "kein", "keine", "keinen", "ohne", "fails", "failed"}

_LEX = {**{k: v for k, v in POS.items()}, **{k: -v for k, v in NEG.items()}}
_PHRASES = sorted([k for k in _LEX if " " in k], key=len, reverse=True)
_SUFFIX_KEYS = sorted([k for k in _LEX if " " not in k and len(k) >= 5], key=len, reverse=True)
_WORD = re.compile(r"[a-zäöüß\-]+")


def score(text: str) -> float:
    """Stimmung einer Schlagzeile von -1 (sehr negativ) bis +1 (sehr positiv)."""
    if not text:
        return 0.0
    t = text.lower()
    total = 0.0
    hits = 0
    for p in _PHRASES:
        if p in t:
            total += _LEX[p]
            hits += 1
            t = t.replace(p, " ")
    words = _WORD.findall(t)
    for i, w in enumerate(words):
        v = _LEX.get(w)
        if v is None and len(w) > 7:
            # deutsche Komposita, z.B. "rezessionsangst" -> "angst"
            for k in _SUFFIX_KEYS:
                if w.endswith(k):
                    v = _LEX[k]
                    break
        if v is None:
            continue
        if i > 0 and words[i - 1] in NEGATORS or i > 1 and words[i - 2] in NEGATORS:
            v = -v * 0.7
        total += v
        hits += 1
    if hits == 0:
        return 0.0
    # sanft auf -1..1 begrenzen
    return max(-1.0, min(1.0, total / (abs(total) + 2.0) * (1 + min(hits, 4) * 0.1)))


TOPICS = {
    "Zinsen & Notenbanken": ["fed", "fomc", "ecb", "ezb", "powell", "lagarde", "rate cut", "rate hike", "interest rate",
                             "leitzins", "zinsen", "zins", "notenbank", "zentralbank", "central bank", "bank of japan",
                             "boj", "bank of england", "yields", "rendite", "treasur", "anleihe", "bond"],
    "Inflation": ["inflation", "cpi", "pce", "teuerung", "verbraucherpreise", "preise steigen", "prices", "deflation"],
    "Konjunktur & Arbeitsmarkt": ["gdp", "bip", "recession", "rezession", "konjunktur", "economy", "wirtschaft",
                                  "jobs report", "payrolls", "unemployment", "arbeitslos", "pmi", "ifo", "einkaufsmanager",
                                  "industrieproduktion", "retail sales", "consumer confidence", "verbraucherstimmung"],
    "Unternehmenszahlen": ["earnings", "quarter", "quartal", "results", "revenue", "umsatz", "gewinn", "profit",
                           "guidance", "prognose", "bilanz", "zahlen", "outlook", "ausblick", "eps"],
    "KI & Technologie": [" ai ", "a.i.", "artificial intelligence", "künstliche intelligenz", " ki ", "chip", "semiconductor",
                         "halbleiter", "nvidia", "openai", "data center", "rechenzentrum", "cloud", "software"],
    "Energie & Rohstoffe": ["oil", "öl", "opec", "gas", "lng", "energy", "energie", "gold", "copper", "kupfer",
                            "commodit", "rohstoff", "lithium", "strompreis"],
    "Geopolitik & Handel": ["tariff", "zoll", "zölle", "trade war", "handelsstreit", "sanction", "sanktion", "war ",
                            "krieg", "ukraine", "russia", "russland", "israel", "iran", "taiwan", "nato", "election",
                            "wahl", "trump", "white house", "weißes haus", "geopolit"],
    "China & Asien": ["china", "chinese", "chines", "beijing", "peking", "japan", "yen", "india", "indien", "hong kong",
                      "hongkong", "korea", "asia", "asien"],
    "Banken & Finanzsystem": ["bank", "banken", "credit", "kredit", "lending", "liquidity", "liquidität", "default",
                              "private credit", "hedge fund", "insolvenz", "bankruptcy"],
    "Immobilien": ["real estate", "immobilie", "housing", "mortgage", "hypothek", "wohnungsbau", "home sales", "reit"],
    "Krypto": ["bitcoin", "crypto", "krypto", "ethereum", "stablecoin", "blockchain", "etf flows"],
    "Fusionen & Übernahmen": ["merger", "acquisition", "acquire", "takeover", "übernahme", "fusion", "buyout", "deal to buy",
                              "bid for", "kauft", "übernimmt"],
}


def topics(text: str) -> list:
    t = f" {text.lower()} "
    return [name for name, kws in TOPICS.items() if any(k in t for k in kws)]


def label(s: float) -> str:
    if s >= 0.25:
        return "positiv"
    if s <= -0.25:
        return "negativ"
    return "neutral"

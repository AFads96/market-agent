"""Mengumpulkan berita: feed umum (untuk menemukan aset yang diberitakan)
dan Google News per aset (untuk konteks analisis)."""
from __future__ import annotations

import calendar
import logging
import re
import time
from urllib.parse import quote_plus

import feedparser

from .universe import Asset

log = logging.getLogger(__name__)
TAG_RE = re.compile(r"<[^>]+>")
# Simbol crypto yang juga kata umum: jangan dicocokkan tanpa tanda $.
AMBIGUOUS = {"ONE", "GAS", "SAND", "NEAR", "FLOW", "MASK", "BLUR", "GALA", "HOT", "CAKE",
             "BOND", "KEY", "SUN", "ROSE", "TRUMP", "PEOPLE", "ACE", "TON", "SUI", "OP", "ID"}


def _age_hours(entry) -> float | None:
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    if not t:
        return None
    return (time.time() - calendar.timegm(t)) / 3600


def _clean(s: str, n: int = 280) -> str:
    s = TAG_RE.sub(" ", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n]


def fetch_feed(url: str, max_age_hours: float) -> list[dict]:
    try:
        f = feedparser.parse(url, agent="Mozilla/5.0 (market-agent)")
    except Exception as e:
        log.warning("Feed gagal %s: %s", url, e)
        return []
    items = []
    for e in f.entries:
        age = _age_hours(e)
        if age is not None and age > max_age_hours:
            continue
        items.append({
            "title": _clean(e.get("title", ""), 200),
            "summary": _clean(e.get("summary", "")),
            "link": e.get("link", ""),
            "source": _clean((e.get("source") or {}).get("title", "") or f.feed.get("title", ""), 60),
            "age_hours": round(age, 1) if age is not None else None,
        })
    return items


def match_assets(items: list[dict], assets: list[Asset]) -> dict[str, list[dict]]:
    """Cocokkan judul berita umum ke aset (kode saham 4 huruf / nama crypto)."""
    by_code = {a.symbol: a for a in assets if a.market == "idx"}
    crypto = [a for a in assets if a.is_crypto]
    commodities = [a for a in assets if a.market == "commodity"]
    hits: dict[str, list[dict]] = {}
    for it in items:
        text = f"{it['title']} {it['summary']}"
        low_text = text.lower()
        for a in commodities:   # emas / gold, perak / silver, minyak / crude oil
            if any(re.search(rf"\b{re.escape(al.lower())}\b", low_text) for al in a.aliases[1:]):
                hits.setdefault(a.yf_symbol, []).append(it)
        for code in set(re.findall(r"\b[A-Z]{4}\b", text)):
            if code in by_code:
                hits.setdefault(by_code[code].yf_symbol, []).append(it)
        low = text.lower()
        for a in crypto:
            names = [n.lower() for n in a.aliases if len(n) >= 4]
            b = a.base or a.symbol
            sym_hit = (f"${b}" in text) or (
                b not in AMBIGUOUS and len(b) >= 3 and re.search(rf"\b{re.escape(b)}\b", text)
            )
            if sym_hit or any(re.search(rf"\b{re.escape(n)}\b", low) for n in names):
                hits.setdefault(a.yf_symbol, []).append(it)
    return hits


def asset_news(a: Asset, max_items: int, max_age_hours: float) -> list[dict]:
    if a.market == "idx":
        q, hl, gl, ceid = f"saham {a.symbol}", "id", "ID", "ID:id"
    elif a.is_crypto and getattr(a, "tokenized_stock", ""):
        q, hl, gl, ceid = f"{a.tokenized_stock} stock", "en-US", "US", "US:en"   # berita saham dasarnya
    elif a.is_crypto:
        base = a.base or a.symbol.split("/")[0]
        # nama lengkap + tiker: "SENT crypto" saja sering tidak relevan / kosong
        q = (f'"{a.name}" OR "{base} token" crypto' if a.name and a.name.upper() != base
             else f'"{base} token" OR "{base} coin" OR "{base} crypto"')
        hl, gl, ceid = "en-US", "US", "US:en"
    elif a.market == "commodity":
        q, hl, gl, ceid = a.name, "en-US", "US", "US:en"     # mis. "gold price", "crude oil price"
    else:
        q, hl, gl, ceid = f"{a.symbol} stock", "en-US", "US", "US:en"
    days = max(1, -(-int(max_age_hours) // 24))   # jendela pencarian Google News mengikuti batas umur berita
    url = f"https://news.google.com/rss/search?q={quote_plus(q)}+when:{days}d&hl={hl}&gl={gl}&ceid={ceid}"
    items = fetch_feed(url, max_age_hours)
    if a.is_crypto and not getattr(a, "tokenized_stock", ""):
        items = [it for it in items if _mentions(it, a)]   # buang berita yang tidak menyebut koin ini
    return items[:max_items]


def _mentions(it: dict, a: Asset) -> bool:
    """Judul/ringkasan benar-benar menyebut koin: nama lengkapnya, atau tiker sebagai kata utuh (huruf besar)."""
    text = f"{it.get('title', '')} {it.get('summary', '')}"
    base = (a.base or a.symbol.split("/")[0]).upper()
    if a.name and len(a.name) >= 3 and a.name.lower() in text.lower():
        return True
    return re.search(rf"(?<![A-Za-z0-9$]){re.escape(base)}(?![A-Za-z0-9])", text) is not None \
        or f"${base}" in text

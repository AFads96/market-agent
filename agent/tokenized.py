"""Saham tokenisasi di daftar crypto (rTokens Bitget "rIBM", xStocks "TSLAX", Ondo "AAPLON", stock perps OKX "NKE").

Hanya yang saham dasarnya berkapitalisasi besar dan umum ditradingkan yang dipertahankan; sisanya dibuang
agar slot kandidat crypto tidak habis untuk saham kecil yang tidak likuid.
"""
from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

STOCK_NAME = re.compile(r"xstock|rstock|tokeni[sz]ed|stock token|\(ondo\)|ondo tokeni|\bbstock", re.I)


@lru_cache(maxsize=1)
def _caps() -> dict[str, float]:
    p = Path(__file__).resolve().parent.parent / "data" / "us_stocks.json"
    try:
        return json.loads(p.read_text())["caps"]
    except Exception as e:
        log.warning("Data saham AS untuk deteksi saham tokenisasi tidak terbaca (%s)", e)
        return {}


def underlying(base: str, name: str = "", known_crypto: bool = False, perp: bool = True,
               exchange: str = "") -> str | None:
    """Ticker saham dasar jika `base` adalah saham tokenisasi, selain itu None.
    known_crypto=True: CoinGecko mengenal koin ini dengan nama crypto biasa -> hanya nama yang menentukan.
    perp=False: tiker polos (tanpa awalan r / akhiran x/on) hanya dianggap saham jika kontrak perpetual
    (stock perps), karena koin spot dengan tiker mirip saham jauh lebih sering crypto asli (mis. TEL)."""
    caps, b = _caps(), base.upper()
    stocky = bool(name and STOCK_NAME.search(name))
    cands = []
    if b.startswith("R") and len(b) >= 3:
        cands.append(b[1:])                      # Bitget / Reality: rAAPL
    if b.endswith("ON") and len(b) >= 4:
        cands.append(b[:-2])                     # Ondo: AAPLON
    if b.endswith("X") and len(b) >= 3:
        cands.append(b[:-1])                     # xStocks: TSLAX
    if stocky or perp:
        cands.append(b)                          # stock perps / Robinhood: ticker sama dengan saham
    if stocky:
        return next((c for c in cands if c in caps), cands[0])
    if known_crypto:
        return None                              # mis. TON, STX, RSR, COMP: crypto asli
    hit = next((c for c in cands if c in caps), None)
    if hit is None and exchange == "bitget" and b.startswith("R") and 2 <= len(b) - 1 <= 4 and b[1:].isalpha():
        hit = b[1:]                              # rToken Bitget yang sahamnya tidak ada di data (mis. rAES)
    return hit


def keep(ticker: str, cfg: dict) -> bool:
    if ticker in set(cfg.get("always_keep", [])):
        return True
    return _caps().get(ticker, 0) * 1e9 >= float(cfg.get("min_market_cap_usd", 1e11))


def filter_assets(assets: list, names: dict[str, str], cfg: dict) -> list:
    """Buang saham tokenisasi berkapitalisasi kecil. Tanpa nama CoinGecko filter hanya memakai pola nama,
    karena banyak tiker crypto sama dengan tiker saham (COMP, CAKE, AI, TON...)."""
    if not cfg.get("enabled", True):
        return assets
    us = set(cfg.get("_us_symbols") or [])
    skip_us = cfg.get("skip_if_in_us_universe", True)
    out, kept, dropped, dup = [], [], [], []
    chosen: dict[str, object] = {}
    for a in assets:
        base = (a.base or a.symbol.split("/")[0]).upper()
        nm = names.get(base, "")
        if not names and not (nm and STOCK_NAME.search(nm)):
            out.append(a)
            continue
        t = underlying(base, nm, known_crypto=bool(nm) and not STOCK_NAME.search(nm),
                       perp=bool(getattr(a, "has_perp", False)), exchange=getattr(a, "exchange", "") or "")
        if t is None:
            out.append(a)
            continue
        if not keep(t, cfg):
            dropped.append(base)
            continue
        if skip_us and t in us:
            dup.append(base)            # sudah dipindai sebagai saham AS -> jangan dobel sinyal
            continue
        prev = chosen.get(t)            # satu aset per saham dasar: utamakan perpetual, lalu volume terbesar
        if prev is not None:
            better = (a.has_perp, a.vol_24h) > (prev.has_perp, prev.vol_24h)
            dup.append(prev.base if better else base)
            if not better:
                continue
            out.remove(prev)
        a.tokenized_stock = t
        chosen[t] = a
        out.append(a)
    kept = [f"{a.base}({t})" for t, a in chosen.items()]
    if kept or dropped or dup:
        log.info("Saham tokenisasi: %d dipertahankan %s | %d dibuang (cap kecil)%s | %d dilewati (dobel / sudah "
                 "dipindai sebagai saham AS)", len(kept), ", ".join(kept[:30]) + (" …" if len(kept) > 30 else ""),
                 len(dropped), ": " + ", ".join(dropped[:30]) + (" …" if len(dropped) > 30 else "") if dropped else "",
                 len(dup))
    return out

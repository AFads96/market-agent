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

STOCK_NAME = re.compile(r"xstock|rstock|tokeni[sz]ed|stock token|\bondo\b|\(ondo\)|\bbstock", re.I)


@lru_cache(maxsize=1)
def _caps() -> dict[str, float]:
    p = Path(__file__).resolve().parent.parent / "data" / "us_stocks.json"
    try:
        return json.loads(p.read_text())["caps"]
    except Exception as e:
        log.warning("Data saham AS untuk deteksi saham tokenisasi tidak terbaca (%s)", e)
        return {}


def underlying(base: str, name: str = "", known_crypto: bool = False) -> str | None:
    """Ticker saham dasar jika `base` adalah saham tokenisasi, selain itu None.
    known_crypto=True: CoinGecko mengenal koin ini dengan nama crypto biasa -> hanya nama yang menentukan."""
    caps, b = _caps(), base.upper()
    stocky = bool(name and STOCK_NAME.search(name))
    cands = []
    if b.startswith("R") and len(b) >= 3:
        cands.append(b[1:])                      # Bitget / Reality: rAAPL
    if b.endswith("ON") and len(b) >= 4:
        cands.append(b[:-2])                     # Ondo: AAPLON
    if b.endswith("X") and len(b) >= 3:
        cands.append(b[:-1])                     # xStocks: TSLAX
    cands.append(b)                              # stock perps / Robinhood: ticker sama dengan saham
    if stocky:
        return next((c for c in cands if c in caps), cands[0])
    if known_crypto:
        return None                              # mis. TON, STX, RSR, COMP: crypto asli
    return next((c for c in cands if c in caps), None)


def keep(ticker: str, cfg: dict) -> bool:
    if ticker in set(cfg.get("always_keep", [])):
        return True
    return _caps().get(ticker, 0) * 1e9 >= float(cfg.get("min_market_cap_usd", 1e11))


def filter_assets(assets: list, names: dict[str, str], cfg: dict) -> list:
    """Buang saham tokenisasi berkapitalisasi kecil. Tanpa nama CoinGecko filter hanya memakai pola nama,
    karena banyak tiker crypto sama dengan tiker saham (COMP, CAKE, AI, TON...)."""
    if not cfg.get("enabled", True):
        return assets
    out, kept, dropped = [], [], []
    for a in assets:
        base = (a.base or a.symbol.split("/")[0]).upper()
        nm = names.get(base, "")
        if not names and not (nm and STOCK_NAME.search(nm)):
            out.append(a)
            continue
        t = underlying(base, nm, known_crypto=bool(nm))
        if t is None:
            out.append(a)
        elif keep(t, cfg):
            a.tokenized_stock = t
            out.append(a)
            kept.append(f"{base}({t})")
        else:
            dropped.append(base)
    if kept or dropped:
        log.info("Saham tokenisasi: %d dipertahankan (big cap) %s | %d dibuang (cap kecil)%s",
                 len(kept), ", ".join(kept[:25]), len(dropped),
                 ": " + ", ".join(dropped[:30]) + (" …" if len(dropped) > 30 else "") if dropped else "")
    return out

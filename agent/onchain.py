"""Data on-chain gratis dari DefiLlama (tanpa API key).

TVL (Total Value Locked) = nilai aset yang benar-benar dikunci di smart contract sebuah protokol DeFi
(mis. Aave, Uniswap) atau di sebuah blockchain (mis. Solana, Sui). Perubahan TVL menunjukkan uang yang
MASUK atau KELUAR dari ekosistem koin itu di blockchain.

Karena TVL dihitung dalam USD, TVL ikut naik/turun saat seluruh pasar crypto naik/turun. Maka yang dipakai
adalah TVL BERSIH: perubahan TVL koin dikurangi perubahan TVL seluruh DeFi pada periode yang sama.
  TVL bersih 7 hari >= +5%  -> uang masuk  (mendukung BUY,  melawan SELL)
  TVL bersih 7 hari <= -5%  -> uang keluar (mendukung SELL, melawan BUY)
Hanya koin dengan TVL >= $5 juta yang dinilai (di bawah itu terlalu kecil / mudah berubah acak).
"""
from __future__ import annotations

import logging

import requests

log = logging.getLogger(__name__)
API = "https://api.llama.fi"


def _get(path: str, timeout: int = 30):
    r = requests.get(f"{API}{path}", timeout=timeout, headers={"User-Agent": "market-agent"})
    r.raise_for_status()
    return r.json()


def _chg(series: list[dict], days: int = 7) -> float | None:
    """Perubahan % TVL dari deret harian [{date, tvl}]."""
    s = [x for x in series if x.get("tvl")]
    if len(s) <= days:
        return None
    now, then = float(s[-1]["tvl"]), float(s[-1 - days]["tvl"])
    return (now / then - 1) * 100 if then else None


def load(bases: set[str], cfg: dict) -> dict[str, dict]:
    """TVL & perubahan 7 hari untuk koin (simbol) yang diminta. Kosong jika DefiLlama tidak bisa diakses."""
    min_tvl = float(cfg.get("min_tvl_usd", 5_000_000))
    out: dict[str, dict] = {}
    try:
        market = _chg(_get("/v2/historicalChainTvl"))
    except Exception as e:
        log.warning("On-chain (DefiLlama) tidak bisa diakses: %s", str(e)[:100])
        return out

    # 1) protokol DeFi: TVL protokol dengan simbol token yang sama dijumlahkan (mis. Uniswap V2 + V3)
    try:
        protos = _get("/protocols")
    except Exception as e:
        log.warning("Daftar protokol DefiLlama gagal: %s", str(e)[:100])
        protos = []
    agg: dict[str, dict] = {}
    for p in protos:
        sym = (p.get("symbol") or "").upper()
        if sym not in bases or (p.get("category") or "") in ("CEX", "Chain"):
            continue
        tvl, c7 = p.get("tvl") or 0, p.get("change_7d")
        if not tvl or c7 is None or c7 <= -99:
            continue
        a = agg.setdefault(sym, {"tvl": 0.0, "tvl_7d_ago": 0.0, "names": []})
        a["tvl"] += tvl
        a["tvl_7d_ago"] += tvl / (1 + c7 / 100)
        a["names"].append((tvl, p.get("name", sym)))
    for sym, a in agg.items():
        if a["tvl"] >= min_tvl and a["tvl_7d_ago"]:
            main = max(a["names"])[1]
            more = len(a["names"]) - 1
            out[sym] = {"source": "protokol", "name": main + (f" +{more}" if more else ""),
                        "tvl": a["tvl"], "chg_7d": (a["tvl"] / a["tvl_7d_ago"] - 1) * 100}

    # 2) blockchain (koin L1/L2): TVL seluruh chain
    try:
        chains = _get("/v2/chains")
    except Exception as e:
        log.warning("Daftar chain DefiLlama gagal: %s", str(e)[:100])
        chains = []
    best: dict[str, dict] = {}
    for c in chains:
        sym = (c.get("tokenSymbol") or "").upper()
        if sym in bases and (c.get("tvl") or 0) >= min_tvl:
            if sym not in best or c["tvl"] > best[sym]["tvl"]:
                best[sym] = c
    for sym, c in best.items():
        if sym in out and out[sym]["tvl"] >= c["tvl"]:
            continue
        try:
            ch = _chg(_get(f"/v2/historicalChainTvl/{c['name']}"))
        except Exception:
            ch = None
        if ch is not None:
            out[sym] = {"source": "blockchain", "name": c["name"], "tvl": float(c["tvl"]), "chg_7d": ch}

    for v in out.values():
        v["market_7d"] = market
        v["net_7d"] = v["chg_7d"] - (market or 0.0)
    log.info("Data on-chain (DefiLlama TVL): %d dari %d koin kandidat%s", len(out), len(bases),
             f" | TVL seluruh DeFi 7h {market:+.1f}%" if market is not None else "")
    return out


def _usd(v: float) -> str:
    for d, s in ((1e9, " miliar"), (1e6, " juta")):
        if v >= d:
            return f"${v / d:.1f}{s}"
    return f"${v:,.0f}"


def vote(oc: dict | None, d: str, cfg: dict) -> tuple[bool | None, str]:
    """Suara TVL untuk arah d. None jika tidak ada data."""
    if not oc:
        return None, ""
    th = float(cfg.get("tvl_net_threshold", 5))
    n = oc["net_7d"]
    txt = (f"TVL {oc['source']} {oc['name']} {_usd(oc['tvl'])}, 7 hari {oc['chg_7d']:+.1f}% "
           f"(bersih vs pasar DeFi {n:+.1f}%)")
    if n >= th:
        return (True if d == "bullish" else False), txt + " → uang masuk"
    if n <= -th:
        return (True if d == "bearish" else False), txt + " → uang keluar"
    return None, txt + " → netral"

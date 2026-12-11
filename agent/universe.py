"""Menyusun daftar aset dan mengunduh data harga."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (market-agent)"}
STABLES = {"usdt", "usdc", "dai", "fdusd", "tusd", "usde", "usds", "pyusd", "busd", "usdd",
           "frax", "gusd", "usdp", "lusd", "eurc", "eurt", "xaut", "paxg", "susde", "usd1", "rlusd"}


@dataclass
class Asset:
    symbol: str            # kode tampilan, mis. BBCA atau BTC
    yf_symbol: str         # kode Yahoo Finance, mis. BBCA.JK atau BTC-USD
    market: str            # idx | us | crypto
    name: str = ""
    aliases: list[str] = field(default_factory=list)
    base: str = ""          # crypto: simbol dasar, mis. BTC
    has_perp: bool = False  # crypto: punya kontrak perpetual (ada OI & funding)
    vol_24h: float = 0.0    # crypto: volume 24 jam (USD)
    exchange: str = ""      # crypto: exchange sumber data (kosong = exchange utama)
    tokenized_stock: str = ""  # crypto: ticker saham dasar jika ini saham tokenisasi (mis. rAAPL -> AAPL)

    @property
    def is_crypto(self) -> bool:
        return self.market == "crypto"


def _read_list(path: str) -> list[str]:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        line = line.split("#", 1)[0].strip().upper()
        if line:
            out.append(line)
    return out


def _fetch_idx_list() -> list[str]:
    url = "https://www.idx.co.id/primary/StockData/GetSecuritiesStock?start=0&length=9999"
    try:
        r = requests.get(url, headers={**UA, "Accept": "application/json"}, timeout=20)
        r.raise_for_status()
        rows = r.json().get("data", [])
        codes = sorted({row["Code"].strip().upper() for row in rows if row.get("Code")})
        if len(codes) > 300:
            log.info("Daftar IDX diambil dari situs IDX: %d emiten", len(codes))
            return codes
    except Exception as e:  # situs IDX sering memblokir bot
        log.warning("Gagal mengambil daftar IDX (%s), memakai file lokal", e)
    return []


def _fetch_idx_from_yahoo() -> list[str]:
    """Semua saham di bursa Jakarta (JKT) lewat screener Yahoo Finance, 250 per halaman."""
    try:
        import yfinance as yf
        from yfinance import EquityQuery

        q = EquityQuery("eq", ["exchange", "JKT"])
        codes, offset = set(), 0
        while offset < 3000:
            res = yf.screen(q, offset=offset, size=250, sortField="intradaymarketcap", sortAsc=False)
            quotes = res.get("quotes", []) if isinstance(res, dict) else []
            for x in quotes:
                s = (x.get("symbol") or "").upper()
                if s.endswith(".JK"):
                    codes.add(s[:-3])
            if len(quotes) < 250:
                break
            offset += 250
        if len(codes) > 300:
            log.info("Daftar IDX dari Yahoo screener: %d emiten", len(codes))
            return sorted(codes)
        log.warning("Yahoo screener hanya mengembalikan %d emiten", len(codes))
    except Exception as e:
        log.warning("Yahoo screener gagal (%s)", str(e)[:150])
    return []


def idx_assets(cfg: dict) -> list[Asset]:
    """Urutan sumber: situs IDX -> Yahoo screener -> file lokal. File lokal selalu ikut digabung."""
    codes = _fetch_idx_list() if cfg.get("try_fetch_from_idx") else []
    if not codes and cfg.get("try_yahoo_screener", True):
        codes = _fetch_idx_from_yahoo()
    local = _read_list(cfg["tickers_file"])
    codes = sorted(set(codes) | set(local))
    if len(codes) == len(local):
        log.warning("Hanya memakai daftar lokal %s (%d emiten)", cfg["tickers_file"], len(codes))
    return [Asset(c, f"{c}.JK", "idx") for c in codes]


def _company_key(name: str) -> str:
    """Nama perusahaan yang dinormalisasi: 'Alphabet Inc. Class C' -> 'alphabet'."""
    import re

    n = re.sub(r"\b(class|cl)\s+[a-z]\b", " ", name.lower())
    n = re.sub(r"\b(inc|corp|corporation|co|ltd|plc|company|holdings?|group|the|n\.?v|s\.?a|ag|se)\b\.?", " ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    return " ".join(n.split()[:3])   # 3 kata: "bank of america" != "bank of new york"


def _us_big_caps(min_cap: float, top_n: int) -> list[str]:
    """Saham AS berkapitalisasi besar dari screener Yahoo Finance, urut market cap terbesar."""
    try:
        import yfinance as yf
        from yfinance import EquityQuery

        q = EquityQuery("and", [EquityQuery("eq", ["region", "us"]),
                                EquityQuery("gte", ["intradaymarketcap", min_cap])])
        res = yf.screen(q, size=min(250, top_n * 2), sortField="intradaymarketcap", sortAsc=False)
        quotes = res.get("quotes", []) if isinstance(res, dict) else []
        # Hanya bursa utama AS (NYSE, Nasdaq, NYSE American, Cboe). Saham OTC/pink sheet (mis. ASMLF,
        # salinan OTC dari ASML) dibuang: datanya kurang andal dan sering duplikat perusahaan yang sama.
        major = {"NMS", "NGM", "NCM", "NYQ", "ASE", "PCX", "BTS", "NAS", "NYS"}
        syms, skipped, dupes, prefs, seen = [], [], [], [], set()
        for x in quotes:
            s = x.get("symbol")
            if not s or x.get("quoteType", "EQUITY") != "EQUITY":
                continue
            if x.get("exchange") and x["exchange"] not in major:
                skipped.append(s)
                continue
            # saham preferen (JPM-PC, BAC-PK, BML-PG ...) bukan saham biasa: market cap-nya ikut
            # perusahaan induk sehingga bisa "menang" dari saham biasanya. Selalu dibuang.
            if re.search(r"-P[A-Z]?$", s):
                prefs.append(s)
                continue
            # satu perusahaan cukup satu saham: GOOG/GOOGL, BRK-A/BRK-B -> ambil yang pertama (market cap terbesar)
            company = _company_key(x.get("longName") or x.get("shortName") or s)
            if company in seen:
                dupes.append(s)
                continue
            seen.add(company)
            syms.append(s)
        if skipped:
            log.info("Saham AS di luar bursa utama dilewati (OTC): %s", ", ".join(skipped[:10]))
        if prefs:
            log.info("Saham preferen dilewati: %s", ", ".join(prefs))
        if dupes:
            log.info("Kelas saham ganda dilewati (perusahaan sama): %s", ", ".join(dupes))
        if len(syms) >= 10:
            log.info("Saham AS big cap dari Yahoo screener: %d lolos, dipakai %d teratas (market cap >= $%.0f miliar)",
                     len(syms), min(top_n, len(syms)), min_cap / 1e9)
            return syms[:top_n]
    except Exception as e:
        log.warning("Screener saham AS gagal (%s), memakai file lokal", str(e)[:100])
    return []


def us_assets(cfg: dict) -> list[Asset]:
    syms = _us_big_caps(cfg.get("min_market_cap_usd", 2e11), cfg.get("top_n", 50)) if cfg.get("use_screener", True) else []
    syms = syms or _read_list(cfg["tickers_file"])
    return [Asset(c, c.replace(".", "-"), "us") for c in syms]


def commodity_assets(cfg: dict) -> list[Asset]:
    out = []
    for c in cfg.get("items", []):
        a = Asset(c["symbol"], c["yahoo"], "commodity", c["name"], [c["name"]] + c.get("aliases", []))
        a.base = c.get("cftc_code", "")    # kode kontrak CFTC untuk data COT
        out.append(a)
    return out


def crypto_assets(cfg: dict) -> list[Asset]:
    out, page, per_page = [], 1, 250
    while len(out) < cfg["top_n"] and page <= 4:
        r = requests.get(
            "https://api.coingecko.com/api/v3/coins/markets",
            params={"vs_currency": "usd", "order": "market_cap_desc", "per_page": per_page, "page": page},
            headers=UA, timeout=30,
        )
        r.raise_for_status()
        rows = r.json()
        if not rows:
            break
        for c in rows:
            sym = c["symbol"].upper()
            if cfg.get("exclude_stablecoins") and c["symbol"].lower() in STABLES:
                continue
            if (c.get("total_volume") or 0) < cfg["min_volume_usd"]:
                continue
            out.append(Asset(sym, f"{sym}-USD", "crypto", c["name"], [c["name"], c["id"]]))
        page += 1
    return out[: cfg["top_n"]]


def stock_universe(cfg: dict, idx_open: bool = True) -> list[Asset]:
    """Saham IDX (hanya saat jam bursa), saham AS big cap, dan komoditas (selalu)."""
    u = cfg["universe"]
    assets: list[Asset] = []
    if u["idx"]["enabled"] and idx_open:
        assets += idx_assets(u["idx"])
    if u["us"]["enabled"]:
        assets += us_assets(u["us"])
    if u.get("commodity", {}).get("enabled"):
        assets += commodity_assets(u["commodity"])
    log.info("Universe non-crypto: %d (IDX %d, AS %d, komoditas %d)", len(assets),
             sum(a.market == "idx" for a in assets), sum(a.market == "us" for a in assets),
             sum(a.market == "commodity" for a in assets))
    return assets


def coingecko_crypto(cfg: dict) -> list[Asset]:
    """Cadangan bila tidak ada exchange yang bisa diakses."""
    try:
        out = crypto_assets(cfg)
    except Exception as e:
        log.error("Gagal mengambil daftar crypto dari CoinGecko: %s", e)
        return []
    for a in out:
        a.base = a.symbol
        a.symbol = f"{a.base}/USD"
    return out


def download_prices(assets: list[Asset], period: str = "1y", chunk: int = 150) -> dict[str, pd.DataFrame]:
    """Unduh OHLCV harian dari Yahoo Finance, dalam beberapa batch."""
    import yfinance as yf

    data: dict[str, pd.DataFrame] = {}
    syms = [a.yf_symbol for a in assets]
    for i in range(0, len(syms), chunk):
        part = syms[i : i + chunk]
        try:
            raw = yf.download(part, period=period, interval="1d", group_by="ticker",
                              auto_adjust=False, threads=True, progress=False)
        except Exception as e:
            log.warning("Batch %d gagal: %s", i // chunk, e)
            continue
        for s in part:
            try:
                df = raw[s] if isinstance(raw.columns, pd.MultiIndex) else raw
                # buang baris yang tidak lengkap (data futures Yahoo kadang tanpa Open/High/Low)
                df = df.dropna(subset=[c for c in ("Open", "High", "Low", "Close") if c in df.columns])
                if len(df):
                    data[s] = df
            except KeyError:
                pass
    log.info("Data harga didapat untuk %d/%d aset", len(data), len(syms))
    miss = [s for s in syms if s not in data]
    if miss and len(miss) <= 20:
        log.info("Tanpa data harga (dilewati): %s", ", ".join(miss))
    return data

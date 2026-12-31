"""Unduh data harian untuk backtest (dijalankan di GitHub Actions; butuh akses internet).

Crypto  : OKX (ccxt), pasangan USDT spot dengan volume terbesar, sejak START_CRYPTO.
Saham AS: Yahoo Finance (big cap tetap, lihat US).
IDX     : Yahoo Finance (saham likuid, lihat IDX).
Komoditas: emas, perak, minyak (Yahoo futures).
Acuan rezim: BTC, ^GSPC, ^JKSE.

Catatan bias: daftar crypto diambil dari volume HARI INI (survivorship bias: koin yang sudah mati tidak
ikut). Hasil crypto karena itu cenderung sedikit terlalu bagus; pakai sebagai batas atas, bukan janji.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

START = "2010-01-01"          # saham & komoditas (Yahoo)
START_CRYPTO = "2019-01-01"   # crypto (OKX); sebelum ini likuiditas/daftar koin terlalu berbeda
CACHE = Path("backtest/cache")

US = ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "AVGO", "BRK-B", "JPM", "V", "MA", "LLY", "UNH",
      "XOM", "JNJ", "WMT", "PG", "HD", "COST", "ORCL", "NFLX", "AMD", "CRM", "BAC", "KO", "PEP", "ABBV", "MRK",
      "CVX", "ADBE", "TMO", "CSCO", "ACN", "MCD", "LIN", "ABT", "QCOM", "INTC", "IBM", "CAT", "GE", "PLTR",
      "COIN", "MSTR", "UBER", "NOW", "INTU", "AMAT", "MU"]
IDX = ["BBCA.JK", "BBRI.JK", "BMRI.JK", "TLKM.JK", "ASII.JK", "BBNI.JK", "UNVR.JK", "ICBP.JK", "ADRO.JK",
       "ANTM.JK", "MDKA.JK", "PGAS.JK", "PTBA.JK", "INCO.JK", "UNTR.JK", "KLBF.JK", "GOTO.JK", "AMRT.JK",
       "CPIN.JK", "INDF.JK"]
COMMODITY = {"GC=F": "EMAS (XAU)", "SI=F": "PERAK (XAG)", "CL=F": "MINYAK (WTI)"}
BENCH = ["^GSPC", "^JKSE"]
STABLE = {"USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "PYUSD", "USDD", "EUR", "BUSD", "USD1", "RLUSD", "USDG",
          "XAUT", "PAXG", "WBTC", "STETH", "WETH"}


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[["Open", "High", "Low", "Close", "Volume"]].astype(float)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna(subset=["Close"])


def yahoo(symbols: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    out = {}
    for i in range(0, len(symbols), 20):
        chunk = symbols[i:i + 20]
        for attempt in range(3):
            try:
                raw = yf.download(chunk, start=START, interval="1d", auto_adjust=True, progress=False,
                                  group_by="ticker", threads=True)
                break
            except Exception as e:
                log.warning("Yahoo gagal (%s), coba lagi", e)
                time.sleep(10 * (attempt + 1))
        else:
            continue
        for s in chunk:
            try:
                df = raw[s] if isinstance(raw.columns, pd.MultiIndex) else raw
                df = _clean(df)
                if len(df) > 250:
                    df.index = pd.to_datetime(df.index).tz_localize(None)
                    out[s] = df
            except Exception:
                pass
    log.info("Yahoo: %d/%d simbol", len(out), len(symbols))
    return out


def okx_universe(n: int = 70) -> list[str]:
    import ccxt

    ex = ccxt.okx({"enableRateLimit": True})
    ex.load_markets()
    tick = ex.fetch_tickers()
    rows = []
    for sym, t in tick.items():
        m = ex.markets.get(sym)
        if not m or not m.get("spot") or m.get("quote") != "USDT" or m.get("base") in STABLE:
            continue
        qv = t.get("quoteVolume") or 0
        rows.append((qv, sym))
    rows.sort(reverse=True)
    syms = [s for _, s in rows[:n]]
    if "BTC/USDT" not in syms:
        syms.insert(0, "BTC/USDT")
    return syms


def okx_daily(symbols: list[str]) -> dict[str, pd.DataFrame]:
    import ccxt

    ex = ccxt.okx({"enableRateLimit": True})
    since0 = ex.parse8601(START_CRYPTO + "T00:00:00Z")
    out = {}
    for k, sym in enumerate(symbols):
        rows, since, now = [], since0, ex.milliseconds()
        for _ in range(80):
            if since > now:
                break
            try:
                batch = ex.fetch_ohlcv(sym, "1d", since=since, limit=100)
            except Exception as e:
                log.warning("OKX %s gagal: %s", sym, str(e)[:120])
                time.sleep(2)
                break
            if not batch:
                since += 100 * 86_400_000     # koin belum listing pada periode ini -> lompat ke depan
                continue
            rows += batch
            nxt = batch[-1][0] + 86_400_000
            if nxt <= since or len(batch) < 2:
                break
            since = nxt
        if rows:
            df = pd.DataFrame(rows, columns=["ts", "Open", "High", "Low", "Close", "Volume"])
            df.index = pd.to_datetime(df.ts, unit="ms")
            df = _clean(df)
            if len(df) > 150:
                out[sym] = df
        if (k + 1) % 10 == 0:
            log.info("OKX: %d/%d", k + 1, len(symbols))
    log.info("OKX: %d/%d simbol", len(out), len(symbols))
    return out


def load_all(n_crypto: int = 70, use_cache: bool = True) -> dict:
    """{'crypto': {sym: df}, 'us': {...}, 'idx': {...}, 'commodity': {...}, 'bench': {...}}"""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "data.pkl"
    if use_cache and f.exists():
        return pd.read_pickle(f)
    data = {"crypto": okx_daily(okx_universe(n_crypto))}
    ys = yahoo(US + IDX + list(COMMODITY) + BENCH)
    data["us"] = {s: ys[s] for s in US if s in ys}
    data["idx"] = {s: ys[s] for s in IDX if s in ys}
    data["commodity"] = {COMMODITY[s]: ys[s] for s in COMMODITY if s in ys}
    data["bench"] = {"us": ys.get("^GSPC"), "idx": ys.get("^JKSE"), "crypto": data["crypto"].get("BTC/USDT")}
    pd.to_pickle(data, f)
    return data

"""Data aliran dana (smart money) dari sumber resmi, per pasar.

KOMODITAS (emas, perak, minyak) - CFTC Commitments of Traders (Disaggregated), resmi pemerintah AS:
    posisi "Managed Money" (hedge fund / CTA): net long, perubahan mingguan & 4 minggu, open interest.
    Terbit tiap Jumat untuk posisi Selasa (terlambat 3-10 hari).
SAHAM AS - dari laporan resmi (diambil lewat Yahoo Finance):
    * Pembelian insider di pasar terbuka 90 hari (SEC Form 4). Penjualan insider diabaikan karena
      di saham big cap kebanyakan terjadwal (10b5-1) dan tidak bermakna.
    * Perubahan kepemilikan institusi besar (SEC 13F, per kuartal, terlambat s.d. 45 hari).
    * Perubahan short interest (FINRA, 2x sebulan).
SAHAM IDX - net beli/jual investor asing harian dari situs BEI (jika situs bisa diakses; server di
    luar Indonesia seperti GitHub biasanya diblokir -> otomatis memakai proxy volume saja).
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

import requests

log = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0 Safari/537.36", "Accept": "application/json"}
CFTC = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"


# ------------------------------------------------------------------ komoditas: CFTC COT
def cot(code: str, weeks: int = 6) -> dict:
    try:
        r = requests.get(CFTC, params={"cftc_contract_market_code": code, "$limit": weeks,
                                       "$order": "report_date_as_yyyy_mm_dd DESC"}, headers=UA, timeout=25)
        r.raise_for_status()
        rows = r.json()
    except Exception as e:
        log.warning("CFTC COT %s gagal: %s", code, str(e)[:120])
        return {}
    if len(rows) < 2:
        return {}
    net = [float(x["m_money_positions_long_all"]) - float(x["m_money_positions_short_all"]) for x in rows]
    oi = [float(x["open_interest_all"]) for x in rows]
    k = min(4, len(rows) - 1)
    return {
        "cot_date": rows[0]["report_date_as_yyyy_mm_dd"][:10],
        "cot_mm_net": net[0],
        "cot_mm_net_chg_1w": net[0] - net[1],
        "cot_mm_net_chg_4w": net[0] - net[k],
        "cot_oi": oi[0],
        "cot_oi_chg_1w_pct": round((oi[0] / oi[1] - 1) * 100, 2) if oi[1] else None,
        "cot_mm_net_pct_oi": round(net[0] / oi[0] * 100, 1) if oi[0] else None,
    }


# ------------------------------------------------------------------ saham AS
def us(symbol: str) -> dict:
    import pandas as pd
    import yfinance as yf

    out = {}
    tk = yf.Ticker(symbol)
    try:   # pembelian insider 90 hari (SEC Form 4)
        df = tk.insider_transactions
        if df is not None and not df.empty:
            cutoff = pd.Timestamp.now() - pd.Timedelta(days=90)
            df = df[pd.to_datetime(df["Start Date"]) >= cutoff]
            txt = df.get("Text", pd.Series([""] * len(df))).fillna("").str.lower()
            buys = df[txt.str.contains("purchase") | txt.str.contains("buy")]
            out["insider_buy_count_90d"] = int(len(buys))
            out["insider_buy_value_90d"] = float(pd.to_numeric(buys.get("Value"), errors="coerce").fillna(0).sum())
    except Exception as e:
        log.debug("insider %s: %s", symbol, e)
    try:   # perubahan kepemilikan institusi besar (13F)
        ih = tk.institutional_holders
        if ih is not None and not ih.empty and "pctChange" in ih:
            w = pd.to_numeric(ih["Value"], errors="coerce").fillna(0)
            ch = pd.to_numeric(ih["pctChange"], errors="coerce").fillna(0)
            if w.sum() > 0:
                out["inst_change_pct"] = round(float((w * ch).sum() / w.sum() * 100), 2)
                out["inst_report_date"] = str(pd.to_datetime(ih["Date Reported"]).max().date())
    except Exception as e:
        log.debug("13F %s: %s", symbol, e)
    try:   # short interest (FINRA)
        info = tk.info or {}
        now_s, prev_s = info.get("sharesShort"), info.get("sharesShortPriorMonth")
        if now_s and prev_s:
            out["short_change_pct"] = round((now_s / prev_s - 1) * 100, 1)
        if info.get("shortPercentOfFloat") is not None:
            out["short_pct_float"] = round(info["shortPercentOfFloat"] * 100, 2)
    except Exception as e:
        log.debug("short %s: %s", symbol, e)
    return out


# ------------------------------------------------------------------ saham IDX: asing
def idx_foreign(codes: set[str], days: int = 5) -> dict[str, dict]:
    """Net asing (lembar) N hari bursa terakhir dari BEI. Kosong jika situs memblokir."""
    url = "https://www.idx.co.id/primary/TradingSummary/GetStockSummary"
    wib = timezone(timedelta(hours=7))
    d = datetime.now(wib)
    acc: dict[str, dict] = {}
    got = tried = 0
    while got < days and tried < days + 6:
        tried += 1
        if d.weekday() < 5:
            try:
                r = requests.get(url, params={"length": 9999, "start": 0, "date": d.strftime("%Y%m%d")},
                                 headers={**UA, "Referer": "https://www.idx.co.id/"}, timeout=20)
                r.raise_for_status()
                rows = r.json().get("data", [])
            except Exception as e:
                if got == 0 and tried == 1:
                    log.warning("Data asing BEI tidak bisa diakses (%s); smart money saham IDX memakai proxy volume",
                                str(e)[:80])
                    return {}
                rows = []
            if rows:
                got += 1
                for x in rows:
                    c = (x.get("StockCode") or "").upper()
                    if c in codes:
                        a = acc.setdefault(c, {"foreign_net_shares": 0.0, "foreign_days": 0, "foreign_buy_days": 0})
                        net = float(x.get("ForeignBuy") or 0) - float(x.get("ForeignSell") or 0)
                        a["foreign_net_shares"] += net
                        a["foreign_days"] += 1
                        a["foreign_buy_days"] += int(net > 0)
        d -= timedelta(days=1)
        time.sleep(0.3)
    if acc:
        log.info("Data asing BEI: %d hari, %d saham", got, len(acc))
    return acc

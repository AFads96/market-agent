"""Strategi v3: setup yang TERBUKTI di backtest (backtest/REPORT.md), dipakai untuk memutuskan sinyal live.

Logika sinyal & SL diambil LANGSUNG dari backtest/engine.py (satu sumber kebenaran), sehingga yang dikirim
bot sama dengan yang diuji. Hasil backtest walk-forward (data 2022-2026, OOS = Jul 2025-Des 2026):

  pasar      masuk                      SL                arah        OOS
  saham AS   core (pemicu+tren+RS)      struktur          BUY         +0,28R/trade, PF 1,5 (289 trade)
  komoditas  core                       struktur          BUY         +3,1R/trade (14 trade, sampel kecil)
  crypto     core ATAU breakout 55 hr   3x ATR            BUY & SELL  +0,25..+0,34R/trade, PF 1,6-2,2
  IDX        (tidak ada varian yang konsisten untung -> nonaktif)

Keluar (studi win rate 1 Jan 2027, 15 tahun data): ambil 1/3 posisi di +1R, SL ke entry setelah harga TUTUP
>= +1R, sisa 2/3 trailing 4x ATR dari harga tutup terbaik. Win rate naik dari ±31% ke ±49% dengan rata-rata R
hampir sama (saham AS +0,27R/trade, t 7,9, 3.250 trade 2010-2026). Crypto hanya BUY: SELL crypto rugi di
15 tahun data (-0,15R/trade). Filter machine learning (meta-labeling) diuji dan TIDAK membantu (AUC 0,50).

Sinyal dinilai pada candle harian TERAKHIR YANG SUDAH TUTUP (sama seperti backtest), entry di harga sekarang.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

import pandas as pd

from backtest import engine as E

log = logging.getLogger(__name__)

DEFAULT = {
    "crypto": {"enabled": True, "families": ["core", "breakout"], "sl": 3.0, "sides": "long", "regime": False,
               "top_n": 80,
               # SELL crypto KETAT: hanya breakdown 55 hari saat BTC turun 30 hari (backtest 2019-2026: 41 trade,
               # menang 73%, +0,35R, sampel kecil) + syarat live: pilar tidak condong melawan & berita negatif kuat.
               "short": {"enabled": True, "families": ["breakout"], "btc_ret30_max": 0.0, "min_score": 0.0, "max_bad": 1,
                         "require_news": True, "news_min_score": 2.0}},
    "us": {"enabled": True, "families": ["core"], "sl": "struct", "sides": "long", "regime": True},
    "commodity": {"enabled": True, "families": ["core"], "sl": "struct", "sides": "long", "regime": False},
    "idx": {"enabled": False, "families": ["core"], "sl": "struct", "sides": "long", "regime": True},
}
ET = timezone(timedelta(hours=-5))
# token logam/komoditas & indeks di exchange crypto: bukan crypto (emas/perak sudah dipantau di pasar komoditas)
NOT_CRYPTO = {"XAU", "XAG", "XPT", "XPD", "XCU", "PAXG", "XAUT", "US500", "XEWY", "XEWT", "EWY", "EWZ",
              "EWT", "SPCX", "QQQ", "SPY", "USDY", "EUR"}


def mcfg(cfg: dict, market: str) -> dict:
    return {**DEFAULT[market], **((cfg.get("strategy") or {}).get(market) or {})}


def completed(df: pd.DataFrame, market: str, now: datetime | None = None) -> pd.DataFrame:
    """Buang candle hari ini yang belum tutup (backtest hanya memakai candle harian yang sudah selesai)."""
    if df is None or not len(df):
        return df
    now = now or datetime.now(timezone.utc)
    last = pd.Timestamp(df.index[-1])
    last_day = last.tz_convert("UTC").date() if last.tzinfo else last.date()
    if market in ("us", "idx"):
        local = now.astimezone(ET if market == "us" else timezone(timedelta(hours=7)))
        close_h = 16 if market == "us" else 16
        if last_day >= local.date() and local.hour < close_h:
            return df.iloc[:-1]
        return df
    return df.iloc[:-1] if last_day >= now.date() else df


def _plain(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    idx = pd.to_datetime(df.index)
    df.index = idx.tz_convert(None) if idx.tz is not None else idx
    return df[["Open", "High", "Low", "Close", "Volume"]].astype(float).dropna(subset=["Close"])


BASELINE = {"enabled": True, "families": ["core"], "sl": "struct", "sides": "both", "regime": False}
BASELINE_REASON = "pembanding: strategi lama (TP 1/2/3R)"


def evaluate(asset, df: pd.DataFrame, bench: pd.DataFrame | None, cfg: dict, price_now: float | None = None,
             now: datetime | None = None, override: dict | None = None) -> dict | None:
    """Setup untuk satu aset pada candle harian terakhir yang sudah tutup, atau None.
    override: konfigurasi pasar lain (dipakai untuk strategi pembanding yang dilacak diam-diam)."""
    m = asset.market
    c = override or mcfg(cfg, m)
    if not c.get("enabled", True) or df is None or len(df) < 230:
        return None
    if m == "crypto" and (getattr(asset, "tokenized_stock", "") or
                          (asset.base or "").upper() in NOT_CRYPTO):
        return None   # saham / logam tokenisasi tidak termasuk data uji crypto
    d = completed(_plain(df), m, now)
    b = completed(_plain(bench), "us" if m == "us" else m, now) if bench is not None and len(bench) else None
    if d is None or len(d) < 230:
        return None
    x = E.indicators(d, b)
    fams = []
    side = 0
    for fam in c["families"]:
        lg, sh = E.signals(x, fam, m)
        if c.get("regime"):
            ok_l, ok_s = E.regime_ok(x, m)
            lg, sh = lg & ok_l, sh & ok_s
        if bool(lg.iloc[-1]):
            fams.append(fam)
            side = side or 1
        elif c.get("sides") == "both" and bool(sh.iloc[-1]):
            fams.append(fam)
            side = side or -1
    short_gate = None
    sc = c.get("short") or {}
    if not side and m == "crypto" and sc.get("enabled"):
        # kandidat SELL crypto: dinilai terpisah dengan syarat ketat
        raw = [fam for fam in ("core", "breakout") if bool(E.signals(x, fam, m)[1].iloc[-1])]
        if raw:
            strict = [f for f in raw if f in sc.get("families", ["breakout"])]
            btc30 = float(x.b_ret30.iloc[-1]) if x.b_ret30.iloc[-1] == x.b_ret30.iloc[-1] else None
            btc_ok = btc30 is not None and btc30 < float(sc.get("btc_ret30_max", 0.0))
            side, fams = -1, raw
            if strict and btc_ok:
                short_gate = "strict"
                fams = strict
            else:
                why = ("bukan breakdown 55 hari" if not strict else
                       f"BTC tidak sedang turun 30 hari ({btc30:+.1f}%)" if btc30 is not None else "data BTC kosong")
                short_gate = "shadow:" + why
    if not side:
        return None
    row = x.iloc[-1]
    atr = float(row.atr)
    sig_close = float(row.c)
    if c["sl"] == "struct":
        sl = float(E.struct_sl(row, side > 0))
    else:
        sl = sig_close - side * float(c["sl"]) * atr
    p = float(price_now or sig_close)
    bull = side > 0
    # harga sudah bergerak sejak candle sinyal tutup
    if (p <= sl) if bull else (p >= sl):
        return {"skip": "harga sekarang sudah melewati SL setup"}
    if side * (p - sig_close) > 1.0 * atr:
        return {"skip": f"harga sudah lari {side * (p - sig_close) / atr:.1f}x ATR dari penutupan candle sinyal"}
    return {"direction": "bullish" if bull else "bearish", "families": fams, "sl": sl, "atr": atr,
            "short_gate": short_gate, "btc_ret30": float(x.b_ret30.iloc[-1]) if m == "crypto" else None,
            "atr_pct": atr / p * 100, "signal_close": sig_close, "signal_date": str(x.index[-1].date()),
            "trail_atr": float((cfg.get("strategy") or {}).get("trail_atr", 4.0)),
            "partial_r": float((cfg.get("strategy") or {}).get("partial_r", 1.0)),
            "partial_frac": float((cfg.get("strategy") or {}).get("partial_frac", 1 / 3)), "price": p,
            "sl_kind": "struktur" if c["sl"] == "struct" else f"{c['sl']:g}x ATR"}


FAM_SHORT = {"core": "momentum searah tren", "breakout": "breakout 55 hari"}
FAM_SHORT_SELL = {"core": "momentum turun searah tren", "breakout": "breakdown 55 hari (low terendah)"}
FAM_TXT = {"core": "momentum searah tren (pemicu teknikal + tren 12 bulan + kekuatan relatif)",
           "breakout": "breakout 55 hari searah tren MA200"}


def plan(setup: dict, market: str, pcfg: dict) -> dict:
    """Rencana trading v3 (kompatibel dengan notifier/tracker/chart). TP = penanda +1R/+2R/+3R saja."""
    e, sl = setup["price"], setup["sl"]
    bull = setup["direction"] == "bullish"
    risk = abs(e - sl)
    sgn = 1 if bull else -1
    tps = []
    for k, lab in ((1, "TP1 +1R: ambil 1/3"), (2, "+2R"), (3, "+3R")):
        v = e + sgn * k * risk
        tps.append({"price": v, "label": lab, "pct": (v / e - 1) * 100, "rr": float(k)})
    cap = pcfg.get("max_sl_pct", {})
    cap = float(cap.get(market, 15)) if isinstance(cap, dict) else float(cap or 15)
    sl_pct = (sl / e - 1) * 100
    return {"exit": "trail", "trail_atr": setup["trail_atr"], "atr": setup["atr"], "entry_mode": "market",
            "partial_r": setup.get("partial_r", 1.0), "partial_frac": setup.get("partial_frac", 1 / 3),
            "market_price": e, "market_sl_pct": sl_pct, "zone_rr": None, "zone_sl_pct": None,
            "direction": setup["direction"], "market": market, "max_sl_pct": cap, "entry": e,
            "entry_zone": (e, "harga sekarang"), "sl": sl, "sl_pct": sl_pct, "tps": tps,
            "size_pct_for_1pct_risk": min(100.0, 1 / (abs(sl_pct) / 100)) if sl_pct else None,
            "sl_kind": setup["sl_kind"]}


def signal(setup: dict, cand: dict, conviction: str) -> dict:
    """Dict sinyal untuk notifier (pengganti keluaran analis)."""
    a, t = cand["asset"], cand["tech"]
    bull = setup["direction"] == "bullish"
    fams = " + ".join(FAM_TXT[f] for f in setup["families"])
    top = next(iter(cand.get("news") or []), None)
    reason = f"Setup terbukti backtest: {fams} (candle {setup['signal_date']})."
    if top:
        reason += f" Berita terkait: \"{top['title'][:120]}\""
    risks = []
    if bull and (t.get("rsi14") or 0) >= 75:
        risks.append("RSI tinggi, wajar ada koreksi; SL & trailing yang melindungi")
    if not bull and (t.get("rsi14") or 100) <= 25:
        risks.append("RSI rendah, rawan pantulan tajam")
    risks.append("win rate backtest ±50%: separuh trade kena SL; untung dari TP1 + sisa posisi yang dibiarkan berjalan")
    return {
        "symbol": a.symbol, "direction": setup["direction"], "conviction": conviction, "engine": "strategy",
        "headline": ("Setup BUY terbukti backtest: " + " + ".join(FAM_SHORT[f] for f in setup["families"]) if bull
                     else "Setup SELL (syarat ketat): " + " + ".join(FAM_SHORT_SELL[f] for f in setup["families"])),
        "reason": reason,
        "news_potential": "TP1 di +1R (ambil 1/3), sisa posisi ikut tren selama trailing stop belum tersentuh.",
        "technical": f"Tren {t.get('trend')}, RSI {t.get('rsi14')}, ATR {setup['atr_pct']:.1f}%"
                     + (f", volume {t['volume_ratio']}x" if t.get("volume_ratio") else ""),
        "key_levels": f"Invalid (SL {setup['sl_kind']}) di {setup['sl']:.6g}",
        "risk": "; ".join(risks)[:1].upper() + "; ".join(risks)[1:],
        "source_link": (top or {}).get("link", "") if top else "",
        "setup": setup,
    }


def plan_fixed(setup: dict, market: str, pcfg: dict) -> dict:
    """Rencana strategi lama (pembanding): TP tetap 1R/2R/3R, keluar 1/3 di tiap TP, time stop."""
    p = plan(setup, market, pcfg)
    p.pop("exit", None)
    for tp, k in zip(p["tps"], (1, 2, 3)):
        tp["label"] = f"TP{k}"
    return p

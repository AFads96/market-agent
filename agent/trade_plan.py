"""Rencana trading: Entry, Stop Loss, TP1/TP2/TP3 dengan standar yang umum dipakai trader profesional.

  * SL   : di balik support/resisten terdekat yang berjarak 1x-2x ATR harian + buffer 0,2x ATR
           (jika tidak ada struktur: 1,5x ATR). Dibatasi per pasar (crypto 12%, saham 8%, komoditas 7%).
           Lebih lebar dari batas -> sinyal tidak dikirim.
  * Entry: posisi dieksekusi di harga saat sinyal dikirim. Recommended Entry (pullback/pantulan)
           ditampilkan sebagai saran untuk entry lebih baik, tidak memengaruhi pelacakan.
  * TP   : kelipatan risiko (R) klasik 1R / 2R / 3R. Jika ada level struktur (Fibonacci, MA, swing
           high/low) dekat target (-0,2R s/d +0,3R), TP diletakkan SEDIKIT SEBELUM level itu
           (front-run 0,1x ATR), karena harga sering berbalik tepat sebelum level besar.
  * Kelola: keluar bertahap 1/3 di tiap TP. Setelah TP1 SL ke entry (break-even), setelah TP2 SL ke TP1.
  * Ukuran posisi: risiko maks 1% modal per sinyal.
"""
from __future__ import annotations

import math

import pandas as pd

from .technicals import key_levels

FIB_RET = [0.236, 0.382, 0.5, 0.618, 0.786]
FIB_EXT = [1.272, 1.618, 2.0, 2.618]


def _ok(v) -> bool:
    return v is not None and not (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) and v > 0


def fib_levels(df: pd.DataFrame, lookback: int = 90) -> dict:
    d = df.dropna(subset=["Close"]).tail(lookback)
    hi, lo = float(d["High"].max()), float(d["Low"].min())
    rng = hi - lo
    if rng <= 0:
        return {}
    up = d["High"].idxmax() > d["Low"].idxmin()       # swing terakhir naik (low dulu, lalu high)?
    levels = {}
    for f in FIB_RET:   # retracement diukur dari high ke bawah (dan dari low ke atas)
        levels[f"Fib {f}"] = hi - f * rng if up else lo + f * rng
    for f in FIB_EXT:   # extension ke atas & ke bawah
        levels[f"Fib ext {f}"] = lo + f * rng
        levels[f"Fib ext {f} (bawah)"] = hi - f * rng
    levels["Swing high"], levels["Swing low"] = hi, lo
    return {"levels": levels, "high": hi, "low": lo, "up": up}


def _targets(p: float, sl: float, cands: list, bull: bool, atr: float, tp_r=(1.0, 2.0, 3.0),
             window=(0.2, 0.3)) -> list[tuple[float, str]]:
    """TP1-TP3 = 1R/2R/3R dari entry p. Level struktur dalam jendela -0,2R..+0,3R dari target dipakai
    (dikurangi 0,1x ATR agar tereksekusi sebelum level). Urutan dijaga dan jarak antar-TP >= 0,5R."""
    risk = abs(p - sl)
    if not risk:
        return []
    sign = 1 if bull else -1
    front = 0.1 * atr * p
    rr = lambda v: abs(v - p) / risk
    tps: list[tuple[float, str]] = []
    for i, r in enumerate(tp_r):
        lo_r, hi_r = r - window[0], r + window[1]
        if i == 0:
            lo_r = max(lo_r, 0.9)   # TP1 minimal 0,9R setelah front-run
        floor = rr(tps[-1][0]) + 0.5 if tps else 0
        lo_r = max(lo_r, floor)
        best = None
        for v, n in cands:
            vv = v - sign * front           # sedikit sebelum level
            if sign * (vv - p) <= 0:
                continue
            x = rr(vv)
            if lo_r <= x <= hi_r and (best is None or abs(x - r) < abs(rr(best[0]) - r)):
                best = (vv, n)
        if best:
            tps.append((best[0], f"{rr(best[0]):.1f}R · sebelum {best[1]}"))
        else:
            v = p + sign * max(r, lo_r) * risk
            v = max(v, p * 0.05) if not bull else v
            tps.append((v, f"{max(r, lo_r):.1f}R"))
    return tps


def tick(price: float, market: str | None) -> float | None:
    """Fraksi harga yang sah. IDX (aturan BEI): <200: 1, 200-<500: 2, 500-<2.000: 5, 2.000-<5.000: 10,
    >=5.000: 25. Saham AS: 0,01. Lainnya (crypto/komoditas): tidak dibulatkan."""
    if market == "idx":
        return 1 if price < 200 else 2 if price < 500 else 5 if price < 2000 else 10 if price < 5000 else 25
    if market == "us":
        return 0.01
    return None


def snap(price: float, market: str | None, up: bool) -> float:
    """Bulatkan ke fraksi harga yang sah, ke atas (up=True) atau ke bawah."""
    tk = tick(price, market)
    if not tk:
        return price
    n = price / tk
    n = math.ceil(n - 1e-9) if up else math.floor(n + 1e-9)
    return round(n * tk, 2)


def _cap(max_sl_pct, market: str | None) -> float:
    if isinstance(max_sl_pct, dict):
        return float(max_sl_pct.get(market or "crypto", max_sl_pct.get("crypto", 12)))
    return float(max_sl_pct)


def build(df: pd.DataFrame, t: dict, direction: str, lookback: int = 90, max_sl_pct=15.0,
          market: str | None = None, pcfg: dict | None = None) -> dict | None:
    """Rencana trading. Jika SL dari harga sekarang > max_sl_pct, rencana memakai ENTRY LIMIT
    di area entry ideal (pullback/pantulan), sehingga SL lebih sempit dan target lebih realistis."""
    p = t.get("price")
    if not _ok(p) or df is None or len(df) < 30:
        return None
    bull = direction == "bullish"
    pcfg = pcfg or {}
    max_sl_pct = _cap(pcfg.get("max_sl_pct", max_sl_pct), market)
    kl = key_levels(t, direction, tuple(pcfg.get("sl_atr", (1.0, 2.0))), pcfg.get("sl_buffer_atr", 0.2))
    sl = kl.get("invalid")
    atr = (t.get("atr_pct") or 5) / 100
    if not _ok(sl) or (bull and sl >= p) or (not bull and sl <= p):
        sl = p * (1 - 1.5 * atr) if bull else p * (1 + 1.5 * atr)

    fib = fib_levels(df, lookback)
    cands = [(v, n) for n, v in fib.get("levels", {}).items()]
    cands += [(t.get(k), n) for k, n in (("sma20", "MA20"), ("sma50", "MA50"), ("sma200", "MA200"),
                                         ("resistance", "high 20 hari"), ("support", "low 20 hari"))]
    cands = [(float(v), n) for v, n in cands if _ok(v)]

    # area entry ideal: pullback ke level terdekat di sisi bawah (BUY) / atas (SELL) dalam 1,5 ATR
    zone = None
    for v, n in kl.get("below" if bull else "above", []):
        if abs(v / p - 1) <= 1.5 * atr:
            zone = (v, n)
            break
    if zone is None:
        zone = (p * (1 - 0.5 * atr) if bull else p * (1 + 0.5 * atr), "0,5x ATR")
    ze = zone[0]
    # zona harus di antara harga dan SL, DAN SL harus cukup jauh di balik zona (>= 0,5x ATR dan >= 2%).
    # Tanpa syarat kedua, entry limit dan SL bisa menempel di level yang sama -> TP tidak bermakna.
    zone_ok = ((sl < ze < p) if bull else (p < ze < sl)) and abs(sl / ze - 1) >= max(0.5 * atr, 0.02)

    market_sl_pct = (sl / p - 1) * 100
    mode, entry = "market", p   # selalu dieksekusi di harga saat sinyal dikirim

    risk = abs(entry - sl)
    tps = _targets(entry, sl, cands, bull, atr, tuple(pcfg.get("tp_r", (1.0, 2.0, 3.0))),
                   tuple(pcfg.get("snap_window_r", (0.2, 0.3))))
    if tick(entry, market):
        # harga order harus sesuai fraksi bursa. SL dibulatkan menjauh dari entry (tidak lebih sempit
        # dari hasil hitungan), TP ke fraksi terdekat dengan R:R tetap.
        old_risk = abs(entry - sl)
        sl = snap(sl, market, up=not bull)
        k = abs(entry - sl) / old_risk if old_risk else 1   # TP ikut skala risiko baru -> R:R tetap
        out, prev = [], entry
        for v, n in tps:
            v = entry + (v - entry) * k
            tk = tick(v, market)
            v = round(round(v / tk) * tk, 2)
            if (v <= prev) if bull else (v >= prev):   # harga sangat kecil: jaga urutan TP
                v = round(prev + (1 if bull else -1) * tick(prev, market), 2)
            out.append((v, n))
            prev = v
        tps = out
        zone = (snap(zone[0], market, up=bull), zone[1])
        ze = zone[0]
        risk = abs(entry - sl)
    rr = lambda v: abs(v - entry) / risk if risk else 0
    sl_pct = (sl / entry - 1) * 100
    zone_rr = None
    if mode == "market" and zone_ok and abs(ze - sl):
        zone_rr = [abs(v - ze) / abs(ze - sl) for v, _ in tps]
    return {
        "entry_mode": mode, "market_price": p, "market_sl_pct": market_sl_pct,
        "zone_rr": zone_rr, "zone_sl_pct": (sl / ze - 1) * 100 if zone_rr else None,
        "direction": direction, "market": market, "max_sl_pct": max_sl_pct, "entry": entry, "entry_zone": zone, "sl": sl, "sl_pct": sl_pct,
        "tps": [{"price": v, "label": n, "pct": (v / entry - 1) * 100, "rr": rr(v)} for v, n in tps],
        "fib_high": fib.get("high"), "fib_low": fib.get("low"),
        "size_pct_for_1pct_risk": min(100.0, 1 / (abs(sl_pct) / 100)) if sl_pct else None,
    }


from .fmt import price as _f  # noqa: E402


def format_html(plan: dict, esc) -> list[str]:
    if not plan:
        return []
    if plan.get("exit") == "trail":
        return _format_trail(plan, esc)
    bull = plan["direction"] == "bullish"
    tf = lambda v: _f(v, "." if plan.get("market") == "idx" else ",")
    z = plan["entry_zone"]
    lines = ["", "📐 <b>Rencana Trading</b>",
             f"   ▶️ <b>Entry (dieksekusi):</b> {tf(plan['entry'])}, harga saat sinyal dikirim",
             f"   🛑 <b>SL:</b> {tf(plan['sl'])} ({plan['sl_pct']:+.1f}%)"]
    for i, tp in enumerate(plan["tps"], 1):
        lines.append(f"   🎯 <b>TP{i}:</b> {tf(tp['price'])} ({tp['pct']:+.1f}%, R:R 1:{tp['rr']:.1f}) · {esc(tp['label'])}")
    if plan.get("zone_rr"):
        zr = plan["zone_rr"]
        lines.append(f"   ⭐ <b>Recommended Entry:</b> {tf(z[0])} ({esc(z[1])}, saat {'pullback' if bull else 'pantulan'})"
                     f" · SL {plan['zone_sl_pct']:+.1f}% · R:R TP1 1:{zr[0]:.1f} · TP2 1:{zr[1]:.1f} · TP3 1:{zr[2]:.1f}")
    tips = ["keluar bertahap: 1/3 di TP1 lalu SL ke entry, 1/3 di TP2 lalu SL ke TP1, sisa di TP3"]
    risk_pct = plan.get("risk_pct") or 1.0
    size = plan.get("size_pct_for_risk") or (plan["size_pct_for_1pct_risk"] * risk_pct
                                             if plan.get("size_pct_for_1pct_risk") else None)
    if size:
        tips.append(f"risiko maks {risk_pct:g}% modal untuk kelas ini, ukuran posisi ±{size:.0f}% modal")
    tip = "; ".join(tips)
    lines.append("   💡 " + esc(tip[:1].upper() + tip[1:]))
    return lines


def _format_trail(plan: dict, esc) -> list[str]:
    """Rencana strategi v3: tanpa TP tetap, keluar dengan trailing stop (terbukti di backtest)."""
    bull = plan["direction"] == "bullish"
    tf = lambda v: _f(v, "." if plan.get("market") == "idx" else ",")
    k = plan.get("trail_atr", 4.0)
    lines = ["", "📐 <b>Rencana Trading</b> (TP1 + trailing stop)",
             f"   ▶️ <b>Entry (dieksekusi):</b> {tf(plan['entry'])}, harga saat sinyal dikirim",
             f"   🛑 <b>SL awal:</b> {tf(plan['sl'])} ({plan['sl_pct']:+.1f}%, {esc(plan.get('sl_kind', ''))}) = 1R"]
    marks = " · ".join(f"+{int(tp['rr'])}R {tf(tp['price'])} ({tp['pct']:+.1f}%)" for tp in plan["tps"])
    lines.append(f"   📏 <b>Penanda:</b> {marks}")
    tp1 = plan["tps"][0]
    lines.append(f"   🎯 <b>TP1:</b> {tf(tp1['price'])} ({tp1['pct']:+.1f}%, +1R) → ambil 1/3 posisi")
    lines.append(f"   🔒 <b>Kelola sisa 2/3:</b> harga TUTUP harian ≥ +1R → SL ke entry. Sesudah itu SL mengikuti "
                 f"{k:g}x ATR dari harga tutup {'tertinggi' if bull else 'terendah'} (trailing), tanpa batas atas target.")
    risk_pct = plan.get("risk_pct") or 1.0
    size = plan.get("size_pct_for_risk") or (plan["size_pct_for_1pct_risk"] * risk_pct
                                             if plan.get("size_pct_for_1pct_risk") else None)
    if size:
        lines.append(f"   💡 Risiko maks {risk_pct:g}% modal untuk kelas ini → ukuran posisi ±{size:.0f}% modal. "
                     f"Bot akan mengabari setiap SL dipindah.")
    return lines

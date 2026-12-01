"""Rencana trading: Entry, Stop Loss, TP1/TP2/TP3.

Cara menghitung:
  * SL   : di balik support/resisten kuat terdekat yang berjarak minimal 1,5x ATR (agar tidak kena "noise").
  * TP   : kandidat = level Fibonacci (retracement & extension dari swing 90 hari) + level struktur
           (MA20/MA50/MA200, high/low 20 hari, high/low swing). Dipilih bertingkat:
             TP1 = level pertama dengan Risk:Reward >= 1
             TP2, TP3 = level BERIKUTNYA secara berurutan (tidak melompati resisten/support besar
                        seperti MA50/MA200), berjarak minimal 0,5R dari TP sebelumnya
             Jika level tidak cukup: proyeksi kelipatan risiko (2R, 3R).
  * Entry: harga sekarang, plus area entry ideal saat pullback (berguna jika harga sudah lari jauh).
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


def _targets(p: float, sl: float, cands: list, bull: bool, atr: float) -> list[tuple[float, str]]:
    """TP1-TP3 dari harga entry p dan SL. Mengikuti urutan level yang sebenarnya, dibatasi volatilitas:
    TP1 <= 4x ATR, TP2 <= 6x ATR, TP3 <= 8x ATR dari entry (target lebih jauh jarang tercapai dalam satu
    swing). TP1 tetap minimal 1R, dan tiap TP berjarak minimal 0,5R dari TP sebelumnya."""
    risk = abs(p - sl)
    sign = 1 if bull else -1
    side = [c for c in cands if (c[0] > p * 1.003 if bull else c[0] < p * 0.997)]
    side.sort(key=lambda c: c[0] if bull else -c[0])
    merged = []   # gabungkan level yang berdekatan (<1,5%) menjadi satu "zona"
    for v, n in side:
        if merged and abs(v / merged[-1][0] - 1) < 0.015:
            merged[-1] = (merged[-1][0], merged[-1][1] + " / " + n)
        else:
            merged.append((v, n))
    rr = lambda v: abs(v - p) / risk if risk else 0
    merged = [(v, n) for v, n in merged if (-60 <= (v / p - 1) * 100 <= 200)]
    caps = [max(4 * atr * p, 1.0 * risk), 6 * atr * p, 8 * atr * p]   # jarak maksimum dari entry
    need = [1.0, 2.0, 3.0]
    tps: list[tuple[float, str]] = []
    for v, n in merged:
        if len(tps) == 3:
            break
        i = len(tps)
        if abs(v - p) > max(caps[i], (abs(tps[-1][0] - p) + 0.5 * risk) if tps else 0):
            break   # level berikutnya terlalu jauh -> sisanya pakai proyeksi terbatas
        if not tps:
            if rr(v) >= 1.0:
                tps.append((v, n))
        elif abs(v - tps[-1][0]) >= 0.5 * risk:
            tps.append((v, n))
    while len(tps) < 3:   # proyeksi kelipatan risiko, dibatasi ATR, tetap >= 0,5R dari TP sebelumnya
        i = len(tps)
        dist = min(need[i] * risk, caps[i])
        if tps:
            dist = max(dist, abs(tps[-1][0] - p) + 0.5 * risk)
        else:
            dist = max(dist, 1.0 * risk)
        v = p + sign * dist
        v = min(v, p * 3.0) if bull else max(v, p * 0.4)
        tps.append((v, f"{rr(v):.1f}R (proyeksi)"))
    return tps


def build(df: pd.DataFrame, t: dict, direction: str, lookback: int = 90, max_sl_pct: float = 15.0) -> dict | None:
    """Rencana trading. Jika SL dari harga sekarang > max_sl_pct, rencana memakai ENTRY LIMIT
    di area entry ideal (pullback/pantulan), sehingga SL lebih sempit dan target lebih realistis."""
    p = t.get("price")
    if not _ok(p) or df is None or len(df) < 30:
        return None
    bull = direction == "bullish"
    kl = key_levels(t, direction)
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
    mode, entry = "market", p
    # Entry limit hanya dipakai jika benar-benar memperbaiki: SL dari harga sekarang terlalu lebar,
    # dan SL dari entry limit <= max_sl_pct.
    if abs(market_sl_pct) > max_sl_pct and zone_ok and abs(sl / ze - 1) * 100 <= max_sl_pct:
        mode, entry = "limit", ze

    risk = abs(entry - sl)
    tps = _targets(entry, sl, cands, bull, atr)
    rr = lambda v: abs(v - entry) / risk if risk else 0
    sl_pct = (sl / entry - 1) * 100
    zone_rr = None
    if mode == "market" and zone_ok and abs(ze - sl):
        zone_rr = [abs(v - ze) / abs(ze - sl) for v, _ in tps]
    return {
        "entry_mode": mode, "market_price": p, "market_sl_pct": market_sl_pct,
        "zone_rr": zone_rr, "zone_sl_pct": (sl / ze - 1) * 100 if zone_rr else None,
        "direction": direction, "entry": entry, "entry_zone": zone, "sl": sl, "sl_pct": sl_pct,
        "tps": [{"price": v, "label": n, "pct": (v / entry - 1) * 100, "rr": rr(v)} for v, n in tps],
        "fib_high": fib.get("high"), "fib_low": fib.get("low"),
        "size_pct_for_1pct_risk": min(100.0, 1 / (abs(sl_pct) / 100)) if sl_pct else None,
    }


from .fmt import price as _f  # noqa: E402


def format_html(plan: dict, esc) -> list[str]:
    if not plan:
        return []
    bull = plan["direction"] == "bullish"
    tf = lambda v: _f(v, "." if plan.get("market") == "idx" else ",")
    z = plan["entry_zone"]
    if plan.get("entry_mode") == "limit":
        lines = ["", "📐 <b>Rencana Trading (ENTRY LIMIT)</b>",
                 f"   ⏳ <b>Entry limit:</b> {tf(plan['entry'])} ({esc(z[1])}), tunggu harga "
                 f"{'turun' if bull else 'naik'} ke level ini",
                 f"   ⚠️ <i>Jangan entry di harga sekarang {tf(plan['market_price'])}: SL akan "
                 f"{plan['market_sl_pct']:+.1f}% (terlalu lebar)</i>",
                 f"   🛑 <b>SL:</b> {tf(plan['sl'])} ({plan['sl_pct']:+.1f}% dari entry limit)"]
    else:
        lines = ["", "📐 <b>Rencana Trading</b>",
                 f"   ▶️ <b>Entry:</b> {tf(plan['entry'])} (harga sekarang)"
                 f" · ideal saat {'pullback' if bull else 'pantulan'} ke {tf(z[0])} ({esc(z[1])})",
                 f"   🛑 <b>SL:</b> {tf(plan['sl'])} ({plan['sl_pct']:+.1f}%)"]
    for i, tp in enumerate(plan["tps"], 1):
        lines.append(f"   🎯 <b>TP{i}:</b> {tf(tp['price'])} ({tp['pct']:+.1f}%, R:R 1:{tp['rr']:.1f}) · {esc(tp['label'])}")
    if plan.get("zone_rr"):
        zr = plan["zone_rr"]
        lines.append(f"   🔁 <b>Jika entry di {tf(z[0])}:</b> SL {plan['zone_sl_pct']:+.1f}% · R:R TP1 1:{zr[0]:.1f}"
                     f" · TP2 1:{zr[1]:.1f} · TP3 1:{zr[2]:.1f}")
    tips = ["ambil sebagian profit di TP1 lalu geser SL ke entry (break-even)"]
    if plan.get("entry_mode") == "limit":
        tips.insert(0, "sinyal aktif setelah harga menyentuh entry limit; dibatalkan otomatis jika tidak tercapai")
    elif plan["tps"][0]["rr"] < 1.5:
        tips.insert(0, "R:R dari harga sekarang kurang menarik, lebih baik tunggu entry ideal")
    if abs(plan["sl_pct"]) >= 15:
        tips.insert(0, f"⚠️ volatilitas sangat tinggi: SL {plan['sl_pct']:+.0f}%. Kecilkan ukuran posisi atau lewati sinyal ini")
    elif abs(plan["sl_pct"]) >= 12:
        tips.append(f"SL lebar ({plan['sl_pct']:+.0f}%), kecilkan ukuran posisi")
    if plan.get("size_pct_for_1pct_risk"):
        tips.append(f"jika risiko maks 1% modal, ukuran posisi ±{plan['size_pct_for_1pct_risk']:.0f}% modal")
    tip = "; ".join(tips)
    lines.append("   💡 " + esc(tip[:1].upper() + tip[1:]))
    return lines

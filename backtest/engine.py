"""Mesin backtest harian: sinyal masuk (beberapa keluarga strategi) x cara keluar x lebar SL x arah x filter rezim.

Semua hasil dalam satuan R (1R = jarak entry ke SL awal), sudah dipotong biaya (komisi + slip) dua sisi.
Eksekusi: masuk di harga TUTUP candle sinyal (mirip bot live yang masuk di harga pasar). Dalam satu candle,
jika SL dan TP sama-sama tersentuh, dianggap SL dulu (konservatif). Gap melewati SL diisi di harga buka.
Satu posisi per aset pada satu waktu.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

FEE = {"crypto": 0.001, "us": 0.0005, "idx": 0.0015, "commodity": 0.0005}     # per sisi (komisi + slip)
MAX_SL = {"crypto": 15.0, "us": 8.0, "idx": 8.0, "commodity": 7.0}           # % (sama dengan bot live)
TIME_STOP = {"crypto": 7, "us": 14, "idx": 14, "commodity": 14}             # hari, exit "live"
BIG = {"crypto": 7.0, "us": 4.0, "idx": 4.0, "commodity": 2.0}


# ----------------------------------------------------------------- indikator
def _rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def _atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df.Close.shift(1)
    tr = pd.concat([df.High - df.Low, (df.High - pc).abs(), (df.Low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def indicators(df: pd.DataFrame, bench: pd.DataFrame | None) -> pd.DataFrame:
    c, h, l, v = df.Close, df.High, df.Low, df.Volume.fillna(0)
    x = pd.DataFrame(index=df.index)
    x["o"], x["h"], x["l"], x["c"] = df.Open, h, l, c
    x["rsi"] = _rsi(c)
    x["rsi_p"] = x.rsi.shift(1)
    ema = lambda s, n: s.ewm(span=n, adjust=False).mean()
    macd = ema(c, 12) - ema(c, 26)
    x["mh"] = macd - ema(macd, 9)
    x["mh_p"] = x.mh.shift(1)
    for n in (20, 50, 200):
        x[f"sma{n}"] = c.rolling(n).mean()
    x["atr"] = _atr(df)
    x["vr"] = v / v.shift(1).rolling(20).mean()
    x["chg"] = c.pct_change() * 100
    x["hi20"] = h.shift(1).rolling(20).max()
    x["lo20"] = l.shift(1).rolling(20).min()
    x["hi55"] = h.shift(1).rolling(55).max()
    x["lo55"] = l.shift(1).rolling(55).min()
    x["hi52"] = h.rolling(252, min_periods=60).max()
    x["lo52"] = l.rolling(252, min_periods=60).min()
    x["ret_long"] = (c / c.shift(252) - 1).fillna(c / c.iloc[0] - 1) * 100
    x["ret30"] = (c / c.shift(30) - 1) * 100
    x["ret63"] = (c / c.shift(63) - 1) * 100
    x["sma50_p"], x["sma200_p"] = x.sma50.shift(1), x.sma200.shift(1)
    x["lo3"] = l.rolling(3).min()
    x["hi3"] = h.rolling(3).max()
    x["swing_lo"] = l.rolling(5).min()
    x["swing_hi"] = h.rolling(5).max()
    if bench is not None and len(bench):
        b = bench.Close.reindex(df.index, method="ffill")
        x["b_c"] = b
        x["b_sma200"] = bench.Close.rolling(200).mean().reindex(df.index, method="ffill")
        x["b_ret_long"] = (bench.Close / bench.Close.shift(252) - 1).reindex(df.index, method="ffill") * 100
        x["b_ret30"] = (bench.Close / bench.Close.shift(30) - 1).reindex(df.index, method="ffill") * 100
        x["b_ret63"] = (bench.Close / bench.Close.shift(63) - 1).reindex(df.index, method="ffill") * 100
    else:
        for k in ("b_c", "b_sma200", "b_ret_long", "b_ret30", "b_ret63"):
            x[k] = np.nan
    return x


# ----------------------------------------------------------------- sinyal masuk
def _confirm(x: pd.DataFrame, bull: bool) -> pd.DataFrame:
    """RSI / MACD / MA seperti technicals.confirmation di bot live."""
    r, rp = x.rsi, x.rsi_p
    if bull:
        rsi_ok = r.between(50, 75) | ((rp < 30) & (r >= 30)) | (r.between(40, 50, inclusive="left") & (r > rp + 1))
        macd_ok = (x.mh > 0) | ((x.mh_p <= 0) & (x.mh > 0))
        ma_ok = ((x.c > x.sma20) & (x.sma20 > x.sma50)) | ((x.sma50_p <= x.sma200_p) & (x.sma50 > x.sma200))
    else:
        rsi_ok = r.between(25, 50) | ((rp > 70) & (r <= 70)) | ((r > 50) & (r <= 60) & (r < rp - 1))
        macd_ok = (x.mh < 0) | ((x.mh_p >= 0) & (x.mh < 0))
        ma_ok = ((x.c < x.sma20) & (x.sma20 < x.sma50)) | ((x.sma50_p >= x.sma200_p) & (x.sma50 < x.sma200))
    return pd.DataFrame({"rsi": rsi_ok, "macd": macd_ok, "ma": ma_ok}).fillna(False)


def _trigger(x: pd.DataFrame, market: str) -> pd.Series:
    if market == "commodity":
        return pd.Series(True, index=x.index)
    vr = x.vr.fillna(0)
    t = (vr >= 2.5) | (x.chg.abs() >= BIG[market])
    t |= (x.c > x.hi20) & (vr >= 1.5)
    t |= (x.c < x.lo20) & (vr >= 1.5)
    t |= (x.rsi_p < 30) & (x.rsi >= 30)
    t |= (x.rsi >= 72) & (vr >= 1.5)
    t |= np.sign(x.mh) != np.sign(x.mh_p)
    t |= np.sign(x.sma50 - x.sma200) != np.sign(x.sma50_p - x.sma200_p)
    return t.fillna(False)


def signals(x: pd.DataFrame, family: str, market: str, is_btc: bool = False) -> tuple[pd.Series, pd.Series]:
    """(long, short) boolean per candle."""
    c = x.c
    up_trend = (c > x.sma200) & (x.ret_long > 0)
    dn_trend = (c < x.sma200) & (x.ret_long < 0)
    if family == "core":
        # replika bagian TEKNIKAL bot live: pemicu + arah dari RSI/MACD/MA + pilar Tren + Kekuatan relatif
        # + Rezim tidak berlawanan + anti-chase 3,5 ATR (berita/on-chain/smart money tidak ada datanya historis)
        cb, cs = _confirm(x, True), _confirm(x, False)
        nb, ns = cb.sum(axis=1), cs.sum(axis=1)
        trig = _trigger(x, market)
        lim = 5 if market == "crypto" else 3
        rs_b = x.ret30 - x.b_ret30 if market == "crypto" else x.ret63 - x.b_ret63
        near_hi, near_lo = c >= 0.9 * x.hi52, c <= 1.1 * x.lo52
        rs_long = near_hi | (rs_b >= lim)
        rs_short = near_lo | (rs_b <= -lim)
        if market in ("us", "idx"):
            b_up = (x.b_c > x.b_sma200) & (x.b_ret_long > 0)
            b_dn = (x.b_c < x.b_sma200) & (x.b_ret_long < 0)
        else:
            b_up = b_dn = pd.Series(False, index=x.index)
        ext = (c - x.sma20) / x.atr
        long = trig & (nb >= 2) & (nb > ns) & up_trend & rs_long & ~b_dn & (ext <= 3.5)
        short = trig & (ns >= 2) & (ns > nb) & dn_trend & rs_short & ~b_up & (ext >= -3.5)
    elif family == "breakout":
        # tren mengikuti breakout Donchian 55 hari searah MA200
        long = (c > x.hi55) & (c > x.sma200) & (x.sma50 > x.sma200)
        short = (c < x.lo55) & (c < x.sma200) & (x.sma50 < x.sma200)
    elif family == "pullback":
        # koreksi ke MA20 di dalam tren besar, lalu candle berbalik (tutup di atas high kemarin)
        long = (up_trend & (x.sma50 > x.sma200) & (x.lo3 <= x.sma20) & (c > x.sma20)
                & (c > x.h.shift(1)) & x.rsi.between(40, 65))
        short = (dn_trend & (x.sma50 < x.sma200) & (x.hi3 >= x.sma20) & (c < x.sma20)
                 & (c < x.l.shift(1)) & x.rsi.between(35, 60))
    else:
        raise ValueError(family)
    return long.fillna(False), short.fillna(False)


def regime_ok(x: pd.DataFrame, market: str) -> tuple[pd.Series, pd.Series]:
    """Filter rezim pasar: long hanya saat acuan (BTC / indeks) di atas MA200; short hanya di bawahnya."""
    if market == "commodity" or x.b_c.isna().all():
        t = pd.Series(True, index=x.index)
        return t, t
    return (x.b_c > x.b_sma200).fillna(False), (x.b_c < x.b_sma200).fillna(False)


# ----------------------------------------------------------------- SL
def struct_sl(row, bull: bool) -> float:
    """SL seperti bot live: di balik MA20/50/200 / low-high 20 hari yang berjarak 1-2 ATR (+0,2 ATR), else 1,5 ATR."""
    p, a = row.c, row.atr
    lv = [row.sma20, row.sma50, row.sma200, row.lo20 if bull else row.hi20]
    lv = [v for v in lv if v == v]
    if bull:
        ok = sorted([v for v in lv if p - 1.8 * a <= v <= p - 1.0 * a], reverse=True)
        return ok[0] - 0.2 * a if ok else p - 1.5 * a
    ok = sorted([v for v in lv if p + 1.0 * a <= v <= p + 1.8 * a])
    return ok[0] + 0.2 * a if ok else p + 1.5 * a


# ----------------------------------------------------------------- simulasi
@dataclass
class Trade:
    sym: str
    market: str
    side: int
    t_in: pd.Timestamp
    t_out: pd.Timestamp
    entry: float
    sl: float
    r: float
    bars: int
    why: str


def simulate(sym: str, market: str, x: pd.DataFrame, long: pd.Series, short: pd.Series, exit_kind: str,
             sl_kind, start_i: int = 200) -> list[Trade]:
    o, h, l, c, atr = (x[k].to_numpy(float) for k in ("o", "h", "l", "c", "atr"))
    L, S = long.to_numpy(bool), short.to_numpy(bool)
    idx = x.index
    fee = FEE[market]
    cap = MAX_SL[market] / 100
    tstop = TIME_STOP[market]
    out: list[Trade] = []
    i, n = max(start_i, 1), len(x)
    rows = None
    while i < n - 1:
        side = 1 if L[i] else -1 if S[i] else 0
        if side == 0 or not (atr[i] > 0):
            i += 1
            continue
        e = c[i]
        if sl_kind == "struct":
            if rows is None:
                rows = x[["c", "atr", "sma20", "sma50", "sma200", "lo20", "hi20"]]
            sl = struct_sl(rows.iloc[i], side > 0)
        else:
            sl = e - side * float(sl_kind) * atr[i]
        risk = abs(e - sl)
        if risk <= 0 or risk / e > cap:
            i += 1
            continue
        r_val, j, why = _run(o, h, l, c, atr, i, side, e, sl, risk, exit_kind, tstop)
        cost_r = 2 * fee / (risk / e)
        out.append(Trade(sym, market, side, idx[i], idx[j], e, sl, r_val - cost_r, j - i, why))
        i = j + 1
    return out


def _run(o, h, l, c, atr, i, side, e, sl0, risk, kind, tstop):
    """Jalankan satu trade dari candle i+1. Kembalikan (R kotor, indeks keluar, alasan)."""
    n = len(c)
    sl = sl0
    rem = 1.0          # porsi posisi yang masih terbuka
    got = 0.0          # R yang sudah direalisasi
    tp_hit = 0
    best = e
    be = False
    lvl = lambda k: e + side * k * risk
    tps = {"live": [(1, 1 / 3), (2, 1 / 3), (3, 1 / 3)], "hybrid": [(2, 1 / 3)], "trail": [], "v3": [(1, 1 / 3)]}[kind]
    k_trail = 4.0 if kind == "v3" else 3.0
    max_bars = 90 if kind == "live" else 120
    for j in range(i + 1, min(n, i + 1 + max_bars)):
        # 1) SL (gap: isi di harga buka)
        hit_sl = (l[j] <= sl) if side > 0 else (h[j] >= sl)
        if hit_sl:
            px = min(o[j], sl) if side > 0 else max(o[j], sl)
            got += rem * side * (px - e) / risk
            why = "SL awal" if (tp_hit == 0 and not be) else "SL dipindah"
            return got, j, why
        # 2) TP bertahap
        while tp_hit < len(tps):
            k, frac = tps[tp_hit]
            t = lvl(k)
            if (h[j] >= t) if side > 0 else (l[j] <= t):
                got += frac * k
                rem -= frac
                tp_hit += 1
                if kind == "live":
                    sl = e if tp_hit == 1 else lvl(1) if tp_hit == 2 else sl
                if rem <= 1e-9:
                    return got, j, "TP3"
            else:
                break
        # 3) trailing / break-even
        best = max(best, c[j]) if side > 0 else min(best, c[j])
        if kind in ("trail", "hybrid", "v3"):
            if not be and side * (best - e) >= risk:
                be = True
                sl = max(sl, e) if side > 0 else min(sl, e)
            trail = best - side * k_trail * atr[i]   # ATR saat masuk (sama dengan pelacak live)
            sl = max(sl, trail) if side > 0 else min(sl, trail)
        # 4) time stop (hanya exit live, jika belum ada TP)
        if kind == "live" and tp_hit == 0 and j - i >= tstop:
            got += rem * side * (c[j] - e) / risk
            return got, j, "time stop"
    j = min(n - 1, i + max_bars)
    got += rem * side * (c[j] - e) / risk
    return got, j, "akhir data/maks hari"


# ----------------------------------------------------------------- statistik
def stats(trades: list[Trade]) -> dict:
    if not trades:
        return {"n": 0}
    r = np.array([t.r for t in trades])
    order = np.argsort([t.t_out.value for t in trades])
    eq = np.cumsum(r[order])
    dd = float((np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])).max())
    gw, gl = r[r > 0].sum(), -r[r < 0].sum()
    sd = float(r.std(ddof=1)) if len(r) > 1 else 0.0
    tstat = round(float(r.mean()) / (sd / math.sqrt(len(r))), 2) if sd > 0 else None
    return {"n": int(len(r)), "win": round(float((r > 0).mean() * 100), 1), "avg_r": round(float(r.mean()), 3),
            "t": tstat,
            "sum_r": round(float(r.sum()), 1), "pf": round(float(gw / gl), 2) if gl > 0 else None,
            "max_dd_r": round(dd, 1), "avg_bars": round(float(np.mean([t.bars for t in trades])), 1)}


def by(trades: list[Trade], key) -> dict:
    g: dict = {}
    for t in trades:
        g.setdefault(key(t), []).append(t)
    return {str(k): stats(v) for k, v in sorted(g.items(), key=lambda kv: str(kv[0]))}

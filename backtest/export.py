"""Ekspor SEMUA sinyal masuk + jalur harga 80 hari sesudahnya (dalam satuan ATR) untuk studi lanjutan
(mis. cara menaikkan win rate) tanpa harus menjalankan ulang backtest.

Keluaran: backtest/paths.npz
  meta    : tabel per sinyal (aset, pasar, arah, keluarga, tanggal, fitur saat masuk)
  path    : float16 [n_sinyal, 80, 4] = (open, high, low, close) hari ke-1..80 sesudah masuk,
            harga dalam satuan ATR saat masuk relatif terhadap entry dan SUDAH dikali arah (+ = menguntungkan;
            kolom high = gerak paling menguntungkan, low = paling merugikan). NaN bila data habis.
Fitur dihitung hanya dari data sampai candle sinyal (tanpa melihat masa depan).
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from . import engine as E

log = logging.getLogger("backtest.export")
H = 80
SETS = [("crypto", "core"), ("crypto", "breakout"), ("us", "core"), ("us", "breakout"),
        ("commodity", "core"), ("commodity", "breakout"), ("idx", "core")]


def _adx(x: pd.DataFrame, n: int = 14) -> pd.Series:
    h, l, c = x.h, x.l, x.c
    up, dn = h.diff(), -l.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    ndm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    a = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    ndi = 100 * ndm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def features(x: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=x.index)
    a = x.atr
    f["rsi"] = x.rsi
    f["ext_atr"] = (x.c - x.sma20) / a
    f["ext50_atr"] = (x.c - x.sma50) / a
    f["ext200_pct"] = (x.c / x.sma200 - 1) * 100
    f["atr_pct"] = a / x.c * 100
    f["vr"] = x.vr
    f["chg_pct"] = x.chg
    f["chg5_pct"] = (x.c / x.c.shift(5) - 1) * 100
    f["ret30"] = x.ret30
    f["ret_long"] = x.ret_long
    f["rs30"] = x.ret30 - x.b_ret30
    f["rs63"] = x.ret63 - x.b_ret63
    f["dist_hi52"] = (x.c / x.hi52 - 1) * 100
    f["dist_lo52"] = (x.c / x.lo52 - 1) * 100
    f["clv"] = ((x.c - x.l) - (x.h - x.c)) / (x.h - x.l).replace(0, np.nan)   # -1 tutup di low .. +1 di high
    f["adx"] = _adx(x)
    f["sma50_slope"] = (x.sma50 / x.sma50.shift(10) - 1) * 100
    f["sma200_slope"] = (x.sma200 / x.sma200.shift(20) - 1) * 100
    f["wk_up"] = (x.c > x.c.rolling(100).mean()).astype(float)        # ~20 minggu
    f["b_up"] = (x.b_c > x.b_sma200).astype(float).where(x.b_c.notna())
    f["b_ret30"] = x.b_ret30
    f["vol_cmp"] = a / a.rolling(100).mean()                            # volatilitas sekarang vs biasanya
    f["dow"] = pd.Series(x.index.dayofweek, index=x.index)
    f["struct_sl_atr"] = np.nan
    return f


def export(assets, out_path="backtest/paths.npz", dedupe=10):
    metas, paths = [], []
    for sym, market, x in assets:
        o, h, l, c, atr = (x[k].to_numpy(float) for k in ("o", "h", "l", "c", "atr"))
        n = len(x)
        F = features(x)
        for m, fam in SETS:
            if m != market:
                continue
            lg, sh = E.signals(x, fam, market)
            for side, sig in ((1, lg.to_numpy(bool)), (-1, sh.to_numpy(bool))):
                last = -10 ** 9
                for i in np.flatnonzero(sig):
                    if i < 200 or i >= n - 1 or not (atr[i] > 0):
                        continue
                    if i - last <= dedupe and sig[i - 1]:
                        last = i
                        continue
                    last = i
                    e, a0 = c[i], atr[i]
                    j1, j2 = i + 1, min(n, i + 1 + H)
                    p = np.full((H, 4), np.nan, dtype=np.float32)
                    k = j2 - j1
                    for col, arr in enumerate((o, h, l, c)):
                        p[:k, col] = side * (arr[j1:j2] - e) / a0
                    if side < 0:   # untuk short, "high" yang merugikan adalah low harga -> tukar
                        p[:k, [1, 2]] = p[:k, [2, 1]]
                    row = x.iloc[i]
                    sl_s = E.struct_sl(row, side > 0)
                    fr = F.iloc[i].to_dict()
                    fr["struct_sl_atr"] = abs(e - sl_s) / a0
                    metas.append({"sym": sym, "market": market, "family": fam, "side": side,
                                  "date": x.index[i].date().isoformat(), "entry": e, "atr": a0, **fr})
                    paths.append(p.astype(np.float16))
    meta = pd.DataFrame(metas)
    arr = np.stack(paths) if paths else np.zeros((0, H, 4), dtype=np.float16)
    np.savez_compressed(out_path, path=arr, meta=meta.to_csv(index=False))
    log.info("Ekspor jalur: %d sinyal -> %s", len(meta), out_path)
    return meta, arr

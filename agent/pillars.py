"""Data untuk sistem 7 pilar: tren jangka panjang, rezim pasar (indeks / BTC / makro emas),
kekuatan relatif, dan laporan laba.

Dasar penelitian:
  * Tren (time-series momentum): return 1-12 bulan cenderung berlanjut di semua kelas aset
    (Moskowitz, Ooi & Pedersen 2012).
  * Dekat high 52 minggu memprediksi return saham lebih baik daripada return masa lalu (George & Hwang 2004).
  * Kejutan laba: harga cenderung terus bergerak searah kejutan (post-earnings announcement drift).
  * Emas: imbal hasil riil AS & dolar (DXY) adalah penggerak jangka pendek utama.
"""
from __future__ import annotations

import io
import logging
import math
from datetime import datetime, timedelta, timezone

import pandas as pd

log = logging.getLogger(__name__)


def _num(v):
    try:
        v = float(v)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def trend_state(df: pd.DataFrame | None, min_days: int = 60) -> dict | None:
    """Tren jangka panjang dari OHLCV harian: harga vs MA200 (MA100 bila riwayat < 200 hari, MA50 bila
    < 120 hari, mis. koin baru), MA50 vs MA panjang, dan return ~12 bulan (atau sepanjang riwayat)."""
    if df is None or len(df) < min_days:
        return None
    c = df["Close"].dropna()
    if len(c) < min_days:
        return None
    n_long = 200 if len(c) >= 200 else 100 if len(c) >= 120 else 50
    ma_long = c.rolling(n_long).mean().iloc[-1]
    ma50 = c.rolling(50).mean().iloc[-1]
    look = min(252, len(c) - 1)
    ret = (c.iloc[-1] / c.iloc[-1 - look] - 1) * 100
    r63 = float((c.iloc[-1] / c.iloc[-64] - 1) * 100) if len(c) > 64 else None
    r30 = float((c.iloc[-1] / c.iloc[-31] - 1) * 100) if len(c) > 31 else None
    r20 = float((c.iloc[-1] / c.iloc[-21] - 1) * 100) if len(c) > 21 else None
    try:
        months = max(1, round((c.index[-1] - c.index[-1 - look]).days / 30.4))
    except Exception:
        months = max(1, round(look / 21))
    win = df.tail(252)
    return {"price": float(c.iloc[-1]), "ma_long": float(ma_long), "ma_long_n": n_long, "ma50": float(ma50),
            "ret_long": float(ret), "ret_long_days": int(look), "ret_long_months": months, "ret_63d": r63, "ret_30d": r30, "ret_20d": r20,
            "high_52w": float(win["High"].max()), "low_52w": float(win["Low"].min())}


def trend_vote(ts: dict | None, d: str) -> tuple[bool | None, str]:
    """Pilar Tren untuk satu aset / indeks."""
    if not ts:
        return None, "riwayat harga kurang dari 60 hari"
    p, ml, r = ts["price"], ts["ma_long"], ts["ret_long"]
    above, up = p > ml, r > 0
    mth = ts.get("ret_long_months") or max(1, round(ts["ret_long_days"] / 21))
    txt = (f"harga {'di atas' if above else 'di bawah'} MA{ts['ma_long_n']} ({(p / ml - 1) * 100:+.1f}%), "
           f"return {mth} bln {r:+.1f}%"
           + (f", MA50 {'>' if ts['ma50'] > ml else '<'} MA{ts['ma_long_n']}" if ts["ma_long_n"] != 50
              else " (riwayat pendek)"))
    bull = d == "bullish"
    if (above and up) if bull else (not above and not up):
        return True, txt + (" → tren naik" if bull else " → tren turun")
    if (not above and not up) if bull else (above and up):
        return False, txt + (" → tren turun, melawan arah" if bull else " → tren naik, melawan arah")
    return None, txt + " → tren campuran"


# ---------------- rezim pasar ----------------
def _yf_close(symbols: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf
    out = {}
    try:
        raw = yf.download(symbols, period="1y", interval="1d", group_by="ticker", progress=False,
                          auto_adjust=False, threads=True)
    except Exception as e:
        log.warning("Data rezim (Yahoo) gagal: %s", str(e)[:100])
        return out
    for s in symbols:
        try:
            df = raw[s] if len(symbols) > 1 else raw
            df = df.dropna(subset=["Close"])
            if len(df) >= 60:
                out[s] = df
        except Exception:
            continue
    return out


def real_yield_10y() -> dict | None:
    """Imbal hasil riil 10 tahun AS (TIPS, FRED DFII10): level & perubahan 20 hari kerja (basis poin)."""
    import requests
    try:
        r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10", timeout=20)
        df = pd.read_csv(io.StringIO(r.text))
        col = df.columns[-1]
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(s) < 25:
            return None
        return {"level": float(s.iloc[-1]), "chg_20d_bp": round(float((s.iloc[-1] - s.iloc[-21]) * 100), 1),
                "date": str(df.iloc[s.index[-1]][df.columns[0]])}
    except Exception as e:
        log.warning("Imbal hasil riil (FRED) gagal: %s", str(e)[:100])
        return None


def load_regime(need: set[str], btc_df: pd.DataFrame | None = None) -> dict:
    """need: pasar yang punya kandidat ({'idx','us','commodity','crypto'})."""
    reg: dict = {}
    syms = []
    if "idx" in need:
        syms.append("^JKSE")
    if "us" in need:
        syms.append("^GSPC")
    if "commodity" in need:
        syms.append("DX-Y.NYB")
    data = _yf_close(syms) if syms else {}
    for sym, key, nm in (("^JKSE", "idx", "IHSG"), ("^GSPC", "us", "S&P 500")):
        ts = trend_state(data.get(sym))
        if ts:
            reg[key] = ts | {"name": nm}
    if "DX-Y.NYB" in data:
        reg["dxy"] = trend_state(data["DX-Y.NYB"])
    if "commodity" in need:
        reg["real_yield"] = real_yield_10y()
    if "crypto" in need and btc_df is not None:
        ts = trend_state(btc_df)
        if ts:
            reg["btc"] = ts | {"name": "BTC"}
    log.info("Data rezim: %s", ", ".join(
        f"{k} {'ok' if v else '-'}" for k, v in reg.items()) or "tidak ada")
    return reg


def regime_vote(market: str, base: str, reg: dict, d: str, symbol: str = "") -> tuple[bool | None, str, bool]:
    """Pilar Rezim. Hasil: (ok, teks, berlaku?). berlaku=False -> tidak dihitung di penyebut."""
    bull = d == "bullish"
    if market in ("idx", "us"):
        ix = reg.get(market)
        if not ix:
            return None, "data indeks tidak tersedia", True
        ok, txt = trend_vote(ix, d)
        return ok, f"{ix['name']}: {txt}", True
    if market == "commodity":
        if base not in ("088691", "084691"):   # emas & perak; minyak tidak memakai rezim makro ini
            return None, "tidak dipakai untuk minyak", False
        ry, dx = reg.get("real_yield"), reg.get("dxy")
        if not ry and not dx:
            return None, "data imbal hasil riil & DXY tidak tersedia", True
        score, parts = 0, []
        if ry:
            ch = ry["chg_20d_bp"]
            score += (1 if ch <= -10 else -1 if ch >= 10 else 0)
            parts.append(f"imbal hasil riil 10th {ry['level']:.2f}% ({ch:+.0f} bp/1 bln)")
        if dx and dx.get("ret_20d") is not None:
            ch = dx["ret_20d"]
            score += (1 if ch <= -1 else -1 if ch >= 1 else 0)
            parts.append(f"DXY {ch:+.1f}%/1 bln")
        score = score if bull else -score
        txt = ", ".join(parts)
        if score >= 1:
            return True, txt + (" → mendukung emas/perak naik" if bull else " → menekan emas/perak"), True
        if score <= -1:
            return False, txt + " → melawan arah", True
        return None, txt + " → netral", True
    if market == "crypto":
        if base == "BTC":
            return None, "aset acuan (BTC)", False
        b = reg.get("btc")
        if not b:
            return None, "data BTC tidak tersedia (tidak dihitung)", False
        ok, txt = trend_vote(b, d)
        if ok is True:
            return True, f"BTC: {txt} (bonus)", False
        return None, f"BTC: {txt} (altcoin tidak wajib mengikuti BTC)", False
    return None, "-", False


def relative_vote(market: str, base: str, ts: dict | None, reg: dict, d: str) -> tuple[bool | None, str]:
    """Pilar Kekuatan Relatif: dekat high/low 52 minggu dan kinerja vs acuan (indeks / BTC)."""
    if not ts:
        return None, "riwayat harga kurang"
    bull = d == "bullish"
    p, hi, lo = ts["price"], ts["high_52w"], ts["low_52w"]
    near = (p >= 0.9 * hi) if bull else (p <= 1.1 * lo)
    far = (p < 0.7 * hi) if bull else (p > 1.4 * lo)
    pos = f"{(p / hi - 1) * 100:+.0f}% dari high 52 mgg" if bull else f"{(p / lo - 1) * 100:+.0f}% dari low 52 mgg"
    bench, rs = None, None
    if market in ("idx", "us") and reg.get(market) and ts.get("ret_63d") is not None and reg[market].get("ret_63d") is not None:
        bench, rs = reg[market]["name"], ts["ret_63d"] - reg[market]["ret_63d"]
        per = "3 bln"
    elif market == "crypto" and base != "BTC" and reg.get("btc") and ts.get("ret_30d") is not None \
            and reg["btc"].get("ret_30d") is not None:
        bench, rs = "BTC", ts["ret_30d"] - reg["btc"]["ret_30d"]
        per = "1 bln"
    parts = [pos]
    strong = weak = False
    if rs is not None:
        parts.append(f"vs {bench} {rs:+.1f}% ({per})")
        lim = 5 if market == "crypto" else 3
        strong = rs >= lim if bull else rs <= -lim
        weak = rs <= -2 * lim if bull else rs >= 2 * lim
    txt = ", ".join(parts)
    if near or strong:
        why = []
        if near:
            why.append("dekat high 52 minggu" if bull else "dekat low 52 minggu")
        if strong:
            why.append(f"{'lebih kuat' if bull else 'lebih lemah'} dari {bench}")
        return True, txt + " → " + " & ".join(why)
    if far and (weak or rs is None):
        return False, txt + " → melawan arah"
    return None, txt + " → biasa saja"


# ---------------- laporan laba ----------------
def earnings(yf_symbol: str) -> dict:
    """Kejutan laba terakhir (<= 90 hari) & jadwal laporan berikutnya (Yahoo Finance)."""
    import yfinance as yf
    try:
        ed = yf.Ticker(yf_symbol).get_earnings_dates(limit=8)
    except Exception:
        return {}
    if ed is None or not len(ed):
        return {}
    now = datetime.now(timezone.utc)
    out = {}
    idx = pd.to_datetime(ed.index, utc=True)
    fut = [i for i in idx if i > now]
    if fut:
        out["next_days"] = (min(fut) - now).total_seconds() / 86400
    col = next((c for c in ed.columns if "surprise" in c.lower()), None)
    if col:
        for i, row in zip(idx, ed.itertuples(index=False)):
            v = _num(row[ed.columns.get_loc(col)])
            if i <= now and v is not None and (now - i) <= timedelta(days=90):
                out["surprise_pct"], out["date"] = v, i.strftime("%d %b")
                break
    return out

"""Pelacak sinyal: memantau setiap sinyal yang sudah dikirim sampai menyentuh TP3 atau SL.

Setiap putaran bot:
  1. Ambil candle 15 menit sejak pengecekan terakhir (crypto dari exchange, saham dari Yahoo Finance).
  2. Telusuri candle satu per satu secara berurutan:
       - SL dicek lebih dulu (konservatif): jika dalam satu candle SL dan TP sama-sama tersentuh,
         dianggap SL yang kena duluan.
       - TP1 -> TP2 -> TP3 berurutan.
       - Setelah TP1, SL digeser ke entry (break-even). Setelah TP2, SL digeser ke TP1. (bisa diatur)
  3. Kirim update ke Telegram sebagai BALASAN pesan sinyal aslinya.
  4. Setelah TP3 / SL / kedaluwarsa / sinyal berbalik arah: sinyal ditutup, tidak ada update lanjutan.
"""
from __future__ import annotations

import html
import json
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger(__name__)
WIB = timezone(timedelta(hours=7))
TF_MS = 15 * 60 * 1000


from .fmt import action_label, price as _fp  # noqa: E402
_f = _fp


def _when(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, WIB).strftime("%d %b %H:%M WIB")


def _age(ms_from: int, ms_to: int) -> str:
    mins = max(0, (ms_to - ms_from) // 60000)
    d, h, m = mins // 1440, (mins % 1440) // 60, mins % 60
    return (f"{d} hari " if d else "") + (f"{h} jam" if h or d else f"{m} menit")


def _journal(sig: dict, cand: dict) -> dict:
    """Catatan kondisi saat sinyal dikirim, untuk evaluasi: pilar mana yang benar-benar memprediksi hasil."""
    cf = sig.get("confluence") or {}
    p = sig.get("plan") or {}
    t = cand.get("tech") or {}
    return {
        "pillars": {name: ok for name, ok, *_ in cf.get("checks", [])},
        "ok": cf.get("ok"), "total": cf.get("total"), "bad": cf.get("bad"), "bonus": cf.get("bonus"),
        "filters": cf.get("filters") or {}, "engine": sig.get("engine"),
        "missing_mandatory": cf.get("missing_mandatory") or [],
        "regime": cf.get("regime_state"), "score": cf.get("score"),
        "risk_pct": (sig.get("plan") or {}).get("risk_pct"), "rr_room": sig.get("rr_room"),
        "sub": cf.get("sub") or {},
        "sl_pct": p.get("sl_pct"), "atr_pct": t.get("atr_pct"), "rsi": t.get("rsi14"),
        "kind": ("perp" if getattr(cand.get("asset"), "has_perp", False) else "spot")
        if getattr(cand.get("asset"), "is_crypto", False) else None,
    }


class TradeBook:
    def __init__(self, path: str = "state/trades.json"):
        self.path = Path(path)
        self.data: dict = json.loads(self.path.read_text()) if self.path.exists() else {"open": [], "closed": []}
        self._dedupe()

    def _dedupe(self):
        """Buang posisi ganda: simbol & arah sama, dikirim < 3 jam satu sama lain (terjadi jika dua putaran
        membaca state lama bersamaan). Yang paling awal (balasan sinyal pertama) dipertahankan."""
        keep, seen = [], {}
        for t in sorted(self.data.get("open", []), key=lambda x: x.get("sent_ms") or 0):
            k = (t["symbol"], t["direction"])
            first = seen.get(k)
            if first and abs((t.get("sent_ms") or 0) - (first.get("sent_ms") or 0)) < 3 * 3600 * 1000:
                log.info("Posisi ganda dibuang: %s %s (dikirim %d menit setelah yang pertama)", t["symbol"],
                         t["direction"], abs((t.get("sent_ms") or 0) - (first.get("sent_ms") or 0)) // 60000)
                continue
            seen.setdefault(k, t)
            keep.append(t)
        if len(keep) != len(self.data.get("open", [])):
            order = {id(t): i for i, t in enumerate(self.data["open"])}
            self.data["open"] = sorted(keep, key=lambda x: order[id(x)])

    # ---------- daftar ----------
    def open_for(self, symbol: str) -> list[dict]:
        return [t for t in self.data["open"] if t["symbol"] == symbol]

    def add(self, sig: dict, cand: dict, msg_id: int | None, exchange: str | None):
        p = sig["plan"]
        a = cand["asset"]
        now = int(time.time() * 1000)
        self.data["open"].append({
            "id": uuid.uuid4().hex[:8], "symbol": a.symbol, "market": a.market, "data_symbol": a.yf_symbol,
            "exchange": exchange if a.is_crypto else None,
            "direction": sig["direction"], "conviction": sig["conviction"],
            "entry": p["entry"], "sl_initial": p["sl"], "sl": p["sl"], "sl_kind": "awal",
            "tps": [tp["price"] for tp in p["tps"]], "tp_rr": [tp["rr"] for tp in p["tps"]],
            "hit": [False, False, False], "sent_ms": now, "checked_ms": now, "msg_id": msg_id,
            "entry_mode": "market", "filled": True,   # dieksekusi di harga saat sinyal dikirim
            "plan_v": PLAN_V,
            "journal": _journal(sig, cand),
        })
        if p.get("exit") == "trail":   # strategi v3: tanpa TP tetap, SL -> entry di +1R lalu trailing k x ATR
            self.data["open"][-1].update({"exit": "trail", "trail_atr": p.get("trail_atr", 3.0), "atr": p["atr"],
                                          "risk_pct": p.get("risk_pct"), "partial_frac": p.get("partial_frac"),
                                          "partial_r": p.get("partial_r"), "partial_done": False,
                                          "best": p["entry"], "day": None, "day_close": None,
                                          "families": (sig.get("setup") or {}).get("families")})

    def close(self, t: dict, reason: str, price: float | None, when_ms: int):
        t.update({"closed_reason": reason, "closed_price": price, "closed_ms": when_ms})
        self.data["open"] = [x for x in self.data["open"] if x["id"] != t["id"]]
        self.data["closed"] = (self.data["closed"] + [t])[-1000:]   # simpan 1000 riwayat terakhir (jurnal)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=1))


# ---------- logika TP / SL ----------
def walk_trail(t: dict, bars: list[list]) -> list[dict]:
    """Keluar strategi v3 (sama dengan backtest): SL dicek dulu tiap candle; setiap pergantian hari, harga TUTUP
    hari sebelumnya memperbarui harga terbaik -> SL naik ke entry setelah +1R, lalu trailing k x ATR.
    Penanda +1R/+2R/+3R hanya pemberitahuan (tidak ada penutupan sebagian)."""
    bull = t["direction"] == "bullish"
    sg = 1 if bull else -1
    risk = abs(t["entry"] - t["sl_initial"])
    events = []
    first_full = -(-int(t["sent_ms"]) // TF_MS) * TF_MS
    for b in bars:
        ts, hi, lo, cl = int(b[0]), float(b[2]), float(b[3]), float(b[4])
        if ts < first_full:
            continue
        day = datetime.fromtimestamp(ts / 1000, timezone.utc).strftime("%Y-%m-%d")
        if t.get("day") and day != t["day"] and t.get("day_close") is not None:
            # hari sebelumnya selesai: perbarui harga terbaik & trailing stop
            dc = float(t["day_close"])
            t["best"] = max(t["best"], dc) if bull else min(t["best"], dc)
            new_sl = t["sl"]
            if sg * (t["best"] - t["entry"]) >= risk:
                new_sl = max(new_sl, t["entry"]) if bull else min(new_sl, t["entry"])
            trail = t["best"] - sg * float(t.get("trail_atr", 3.0)) * float(t["atr"])
            new_sl = max(new_sl, trail) if bull else min(new_sl, trail)
            if sg * (new_sl - t["sl"]) > 1e-12:
                old = t["sl"]
                t["sl"] = new_sl
                t["sl_kind"] = "break-even" if abs(new_sl - t["entry"]) < 1e-12 else \
                    ("trailing" if sg * (new_sl - t["entry"]) > 0 else "trailing (masih rugi)")
                # kabari hanya saat SL pertama kali sampai entry (bebas risiko), lalu tiap naik >= 1R lagi
                last_n = t.get("sl_notified")
                first_be = sg * (old - t["entry"]) < 0 <= sg * (new_sl - t["entry"])
                if first_be or (last_n is not None and sg * (new_sl - last_n) >= 1.0 * risk):
                    t["sl_notified"] = new_sl
                    events.append({"type": "trail", "price": new_sl, "old": old, "ts": ts, "best": t["best"],
                                   "snap": {"hit": list(t["hit"]), "sl": t["sl"]}})
        t["day"] = day
        # SL lebih dulu (konservatif)
        if (lo <= t["sl"]) if bull else (hi >= t["sl"]):
            kind = "awal" if t["sl"] == t["sl_initial"] else t.get("sl_kind", "trailing")
            events.append({"type": "sl", "price": t["sl"], "kind": kind, "ts": ts, "same_bar_tp": False,
                           "snap": {"hit": list(t["hit"]), "sl": t["sl"]}})
            return events
        for i, lv in enumerate(t["tps"]):
            if not t["hit"][i] and ((hi >= lv) if bull else (lo <= lv)):
                t["hit"][i] = True
                if i == 0 and t.get("partial_frac"):
                    t["partial_done"] = True     # 1/3 posisi diambil di TP1 (+1R)
                events.append({"type": "mile", "n": i + 1, "price": lv, "ts": ts,
                               "snap": {"hit": list(t["hit"]), "sl": t["sl"]}})
        t["day_close"] = cl
    return events


def walk(t: dict, bars: list[list], cfg: dict) -> list[dict]:
    """bars = [[ts_ms, open, high, low, close, ...], ...] berurutan. Mengubah t, mengembalikan daftar kejadian."""
    if t.get("exit") == "trail":
        return walk_trail(t, bars)
    bull = t["direction"] == "bullish"
    events = []
    start = max(int(t["sent_ms"]), int(t.get("plan_ms") or 0))   # rencana diperbarui -> hitung dari saat itu
    first_full = -(-start // TF_MS) * TF_MS   # candle pertama yang dimulai SETELAH sinyal/rencana dikirim
    for b in bars:
        ts, hi, lo = int(b[0]), float(b[2]), float(b[3])
        if ts < first_full:   # candle ini memuat harga sebelum sinyal ada: lewati
            continue
        if not t.get("filled", True):   # ENTRY LIMIT: tunggu harga menyentuh entry
            tp1 = t["tps"][0]
            if (hi >= t["entry"]) if not bull else (lo <= t["entry"]):
                t["filled"], t["filled_ms"] = True, ts
                events.append({"type": "filled", "price": t["entry"], "ts": ts,
                               "snap": {"hit": list(t["hit"]), "sl": t["sl"]}})
                if (hi >= t["sl"]) if not bull else (lo <= t["sl"]):   # SL kena di candle yang sama
                    events.append({"type": "sl", "price": t["sl"], "kind": "awal", "ts": ts, "same_bar_tp": False,
                                   "snap": {"hit": list(t["hit"]), "sl": t["sl"]}})
                    return events
                continue   # TP mulai dicek dari candle berikutnya
            if (hi >= tp1) if bull else (lo <= tp1):
                events.append({"type": "cancelled", "why": "tp1_before_fill", "price": tp1, "ts": ts})
                return events
            continue
        nxt = next((i for i, h in enumerate(t["hit"]) if not h), None)
        sl_hit = lo <= t["sl"] if bull else hi >= t["sl"]
        tp_touch = nxt is not None and (hi >= t["tps"][nxt] if bull else lo <= t["tps"][nxt])
        if sl_hit:
            events.append({"type": "sl", "price": t["sl"], "kind": t["sl_kind"], "ts": ts,
                           "same_bar_tp": tp_touch, "snap": {"hit": list(t["hit"]), "sl": t["sl"]}})
            return events
        while nxt is not None and (hi >= t["tps"][nxt] if bull else lo <= t["tps"][nxt]):
            t["hit"][nxt] = True
            ev = {"type": "tp", "n": nxt + 1, "price": t["tps"][nxt], "ts": ts}
            if nxt == 0 and cfg.get("move_sl_to_entry_after_tp1", True):
                t["sl"], t["sl_kind"] = t["entry"], "break-even"
                ev["new_sl"] = (t["sl"], "entry (break-even)")
            elif nxt == 1 and cfg.get("move_sl_to_tp1_after_tp2", True):
                t["sl"], t["sl_kind"] = t["tps"][0], "trailing TP1"
                ev["new_sl"] = (t["sl"], "TP1")
            ev["snap"] = {"hit": list(t["hit"]), "sl": t["sl"]}   # status PADA SAAT kejadian ini
            events.append(ev)
            if nxt == 2:
                return events
            nxt = next((i for i, h in enumerate(t["hit"]) if not h), None)
    return events


# ---------- data harga ----------
def _crypto_ohlcv(t: dict, cx, tf: str, **kw) -> list[list]:
    """Candle dari exchange tempat sinyal dicatat. Jika exchange itu tidak bisa diakses lagi (mis. Binance
    diblokir dari server GitHub), pindah PERMANEN ke exchange utama putaran ini bila pasangan yang sama ada."""
    try:
        if cx is not None and cx.name == t.get("exchange"):
            ex = cx.ex
        else:
            import ccxt
            ex = getattr(ccxt, t["exchange"])({"enableRateLimit": True, "timeout": 20000})
            ex.load_markets()
        return ex.fetch_ohlcv(t["data_symbol"], tf, **kw) or []
    except Exception as e:
        if cx is None or cx.name == t.get("exchange"):
            raise
        mk = getattr(cx.ex, "markets", None) or {}
        sym = next((s for s in (t["data_symbol"], t["symbol"], t["symbol"] + ":USDT") if s in mk), None)
        if sym is None:
            raise
        rows = cx.ex.fetch_ohlcv(sym, tf, **kw) or []
        if rows:
            log.warning("Pelacak %s: %s tidak bisa diakses (%s); pindah ke %s %s", t["symbol"], t.get("exchange"),
                        str(e)[:60], cx.name, sym)
            t["exchange"], t["data_symbol"] = cx.name, sym
        return rows


def fetch_bars(t: dict, cx=None) -> list[list]:
    since = int(t["checked_ms"]) - TF_MS   # candle terakhir diproses ulang (bisa belum selesai saat itu)
    if t["market"] == "crypto":
        return _crypto_ohlcv(t, cx, "15m", since=since, limit=1000)
    import yfinance as yf
    days = max(2, min(59, int((time.time() * 1000 - since) / 86400000) + 2))
    df = yf.download(t["data_symbol"], period=f"{days}d", interval="15m", progress=False, auto_adjust=False)
    if df is None or df.empty:
        return []
    if hasattr(df.columns, "levels"):
        df.columns = df.columns.get_level_values(0)
    idx = df.index.tz_convert("UTC") if df.index.tz is not None else df.index.tz_localize("UTC")
    rows = []
    for ts, (_, r) in zip(idx, df.iterrows()):
        ms = int(ts.timestamp() * 1000)
        if ms >= since:
            rows.append([ms, float(r["Open"]), float(r["High"]), float(r["Low"]), float(r["Close"])])
    return rows


# ---------- pesan ----------
def _pct(t: dict, price: float) -> float:
    return ((price / t["entry"] - 1) if t["direction"] == "bullish" else (1 - price / t["entry"])) * 100


def _status(t: dict, snap: dict | None = None) -> str:
    _f = lambda v: _fp(v, "." if t.get("market") == "idx" else ",")
    hit, sl = (snap["hit"], snap["sl"]) if snap else (t["hit"], t["sl"])
    tag = (lambda i: f"+{i + 1}R") if t.get("exit") == "trail" else (lambda i: f"TP{i + 1}")
    parts = [("✅" if h else "⏳") + f" {tag(i)} {_f(p)}" for i, (h, p) in enumerate(zip(hit, t["tps"]))]
    head = "" if t.get("filled", True) else f"⏳ Entry {_f(t['entry'])} · "
    return head + " · ".join(parts) + f" · 🛑 SL {_f(sl)}"


def total_result(t: dict, ev: dict) -> float | None:
    """Total hasil posisi (%) dengan keluar bertahap 1/3 di setiap TP. Sisa posisi dihitung di harga kejadian."""
    if t.get("exit") == "trail":
        if ev.get("price") is None:
            return None
        f = float(t.get("partial_frac") or 0) if t.get("partial_done") else 0.0
        return f * _pct(t, t["tps"][0]) + (1 - f) * _pct(t, ev["price"])
    hit = (ev.get("snap") or {}).get("hit") or t["hit"]
    tp_pct = [_pct(t, p) for p in t["tps"]]
    done = [tp_pct[i] for i, h in enumerate(hit) if h]
    if ev["type"] == "tp":
        return sum(done) / 3 if len(done) < 3 else sum(tp_pct) / 3
    if ev.get("price") is None:
        return None
    rest = (3 - len(done)) / 3
    return sum(done) / 3 + rest * _pct(t, ev["price"])


def _r_of(t: dict, price: float) -> float:
    risk = abs(t["entry"] - t["sl_initial"]) or 1e-12
    return (price - t["entry"]) / risk * (1 if t["direction"] == "bullish" else -1)


def _total_line(t: dict, ev: dict) -> str | None:
    tot = total_result(t, ev)
    if tot is None:
        return None
    if t.get("exit") == "trail":
        icon = "💰" if tot > 0 else "📉" if tot < 0 else "⚖️"
        f = float(t.get("partial_frac") or 0) if t.get("partial_done") else 0.0
        rr = f * _r_of(t, t["tps"][0]) + (1 - f) * _r_of(t, ev["price"])
        note = f" (1/3 diambil di TP1, sisa keluar di {_f(ev['price'])})" if f else " (seluruh posisi)"
        return f"{icon} <b>Hasil posisi: {tot:+.2f}% ({rr:+.2f}R)</b>{note}"
    n = sum((ev.get("snap") or {}).get("hit") or t["hit"])
    icon = "💰" if tot > 0 else "📉" if tot < 0 else "⚖️"
    if ev["type"] == "tp" and ev["n"] < 3:
        return f"{icon} <b>Total profit terkunci: {tot:+.2f}%</b> (keluar 1/3 di {', '.join(f'TP{i + 1}' for i in range(n))})"
    if ev["type"] == "sl" and ev["kind"] == "awal":
        return f"{icon} <b>Total hasil posisi: {tot:+.2f}%</b> (seluruh posisi keluar di SL)"
    if n == 0 and ev.get("price") is not None:
        return f"{icon} <b>Total hasil posisi: {tot:+.2f}%</b> (seluruh posisi keluar di {_f_any(t, ev['price'])})"
    return f"{icon} <b>Total hasil posisi: {tot:+.2f}%</b> (1/3 per TP tercapai + sisa posisi di {_f_any(t, ev['price'])})"


def _f_any(t: dict, v: float) -> str:
    return _fp(v, "." if t.get("market") == "idx" else ",")


def format_event(t: dict, ev: dict, now_ms: int) -> str:
    _f = lambda v: _fp(v, "." if t.get("market") == "idx" else ",")
    label = action_label(t["conviction"], t["direction"])
    sym = html.escape(t["symbol"])
    age = _age(t["sent_ms"], ev.get("ts", now_ms))
    if ev["type"] == "mile":
        n = ev["n"]
        lines = [(f"🎯 <b>TP1 (+1R) TERCAPAI</b> · <b>{sym}</b> · {label}" if n == 1 else
                  f"📈 <b>+{n}R TERCAPAI</b> · <b>{sym}</b> · {label}"),
                 f"Harga menyentuh {_f(ev['price'])} ({_pct(t, ev['price']):+.1f}% dari entry {_f(t['entry'])}) "
                 f"{_when(ev['ts'])}",
                 ("💰 <b>Ambil 1/3 posisi sekarang</b> (TP1). Jika harga TUTUP hari ini di "
                  + ("atas" if t["direction"] == "bullish" else "bawah")
                  + " level ini, SL sisa posisi dipindah ke entry (bebas risiko)."
                  if n == 1 else "💡 Sisa 2/3 posisi dibiarkan berjalan; trailing stop yang menutupnya."),
                 f"🛑 SL sekarang: <b>{_f(t['sl'])}</b> ({_pct(t, t['sl']):+.1f}%)"]
    elif ev["type"] == "trail":
        locked = _pct(t, ev["price"])
        lines = [f"🔒 <b>SL DINAIKKAN</b> · <b>{sym}</b> · {label}" if t["direction"] == "bullish"
                 else f"🔒 <b>SL DITURUNKAN</b> · <b>{sym}</b> · {label}",
                 f"SL {_f(ev['old'])} ➜ <b>{_f(ev['price'])}</b> "
                 f"({'trailing ' + format(t.get('trail_atr', 3), 'g') + 'x ATR dari harga tutup terbaik ' + _f(ev['best']) if abs(ev['price'] - t['entry']) > 1e-12 else 'break-even, di entry'})",
                 (f"💰 Profit terkunci minimal <b>{locked:+.1f}% ({_r_of(t, ev['price']):+.2f}R)</b>" if locked > 0
                  else "⚖️ Posisi sekarang bebas risiko (SL di entry)" if abs(locked) < 1e-9
                  else f"Risiko berkurang: kerugian maksimal sekarang {locked:+.1f}% ({_r_of(t, ev['price']):+.2f}R)")]
    elif ev["type"] == "sl" and t.get("exit") == "trail":
        pct = _pct(t, ev["price"])
        head = ("🛑 <b>STOP LOSS TERSENTUH</b>" if ev["kind"] == "awal" else
                "⚖️ <b>KELUAR DI BREAK-EVEN</b>" if ev["kind"] == "break-even" else
                "🏁 <b>KELUAR DI TRAILING STOP</b>")
        lines = [f"{head} · <b>{sym}</b> · {label}", f"SL {_f(ev['price'])} tersentuh {_when(ev['ts'])}",
                 f"{'📈' if pct > 0 else '📉' if pct < 0 else '➖'} <b>{pct:+.1f}%</b> dari entry {_f(t['entry'])}",
                 _total_line(t, ev), "", "⛔ <b>Sinyal ditutup.</b> Tidak ada update lanjutan untuk sinyal ini."]
    elif ev["type"] == "tp":
        n = ev["n"]
        lines = [f"🎯 <b>TP{n} TERCAPAI</b> · <b>{sym}</b> · {label}",
                 f"Target {_f(ev['price'])} tersentuh {_when(ev['ts'])}",
                 f"📈 <b>{_pct(t, ev['price']):+.1f}%</b> dari entry {_f(t['entry'])} (R:R 1:{t['tp_rr'][n - 1]:.1f})"]
        if n == 3:
            lines += ["💡 Tutup sisa 1/3 posisi.", _total_line(t, ev), "",
                      "🏁 <b>Semua target tercapai. Sinyal selesai.</b>",
                      "Tidak ada update lanjutan untuk sinyal ini."]
        else:
            if ev.get("new_sl"):
                lines.append(f"🔒 SL digeser ke {ev['new_sl'][1]}: <b>{_f(ev['new_sl'][0])}</b>")
            lines.append("💡 " + ("Tutup 1/3 posisi, sisakan 2/3 untuk TP2 & TP3." if n == 1
                                  else "Tutup 1/3 posisi lagi, sisakan 1/3 terakhir untuk TP3."))
            lines.append(_total_line(t, ev))
            lines.append(f"📋 {_status(t, ev.get('snap'))}")
    elif ev["type"] == "sl":
        pct = _pct(t, ev["price"])
        if ev["kind"] == "awal":
            head = "🛑 <b>STOP LOSS TERSENTUH</b>"
            res = f"📉 <b>{pct:+.1f}%</b> dari entry {_f(t['entry'])}"
        elif ev["kind"] == "break-even":
            head = "🔒 <b>KELUAR DI BREAK-EVEN</b> (SL di entry tersentuh)"
            res = f"Sisa posisi keluar di entry {_f(t['entry'])}, setelah TP1 ✅ tercapai"
        else:
            head = "🔒 <b>KELUAR DI TRAILING STOP</b> (SL di TP1 tersentuh)"
            res = f"📈 Sisa posisi keluar di <b>{pct:+.1f}%</b>, setelah TP1 ✅ dan TP2 ✅ tercapai"
        lines = [f"{head} · <b>{sym}</b> · {label}", f"SL {_f(ev['price'])} tersentuh {_when(ev['ts'])}", res,
                 _total_line(t, ev)]
        if ev.get("same_bar_tp"):
            lines.append("<i>Catatan: TP dan SL tersentuh dalam candle 15 menit yang sama; dianggap SL lebih dulu.</i>")
        lines += ["", "⛔ <b>Sinyal ditutup.</b> Tidak ada update lanjutan untuk sinyal ini."]
    elif ev["type"] == "filled":
        lines = [f"✅ <b>ENTRY LIMIT TERISI</b> · <b>{sym}</b> · {label}",
                 f"Harga menyentuh entry {_f(ev['price'])} pada {_when(ev['ts'])}. Sinyal sekarang AKTIF.",
                 f"📋 {_status(t, ev.get('snap'))}"]
    elif ev["type"] == "cancelled":
        why = ("harga sudah mencapai TP1 tanpa menyentuh entry limit" if ev["why"] == "tp1_before_fill"
               else f"entry limit {_f(t['entry'])} tidak tersentuh dalam {ev.get('days')} hari")
        lines = [f"❎ <b>SINYAL DIBATALKAN</b> · <b>{sym}</b> · {label}",
                 f"Alasan: {why}.", "Tidak ada posisi yang terbuka dari sinyal ini.",
                 "", "⛔ <b>Pelacakan dihentikan.</b>"]
    elif ev["type"] == "expired":
        lines = [f"⌛ <b>SINYAL KEDALUWARSA</b> · <b>{sym}</b> · {label}",
                 f"Sudah {ev['days']} hari tanpa menyentuh TP3 atau SL.",
                 f"Harga terakhir {_f(ev['price'])} ({_pct(t, ev['price']):+.1f}% dari entry)",
                 _total_line(t, ev), f"📋 {_status(t)}", "", "⛔ <b>Pelacakan dihentikan.</b>"]
    elif ev["type"] == "time":
        pct = _pct(t, ev["price"])
        icon = "📈" if pct > 0 else "📉" if pct < 0 else "➖"
        lines = [f"⌛ <b>TIME STOP</b> · <b>{sym}</b> · {label}",
                 f"TP1 belum tercapai dalam {ev['days']:g} hari, posisi ditutup di harga sekarang {_f(ev['price'])}",
                 f"{icon} <b>{pct:+.1f}%</b> dari entry {_f(t['entry'])}",
                 _total_line(t, ev),
                 "💡 Harga tidak bergerak sesuai rencana; modal dipindahkan ke peluang lain.",
                 f"📋 {_status(t)}", "", "⛔ <b>Pelacakan dihentikan.</b>"]
    elif ev["type"] == "replan":
        o = ev["old"]
        lines = [f"📐 <b>RENCANA DIPERBARUI</b> · <b>{sym}</b> · {label}",
                 "Standar baru: SL 1-2x ATR di balik struktur, TP di 1R / 2R / 3R, keluar bertahap 1/3.",
                 f"▶️ Entry tetap {_f(t['entry'])}",
                 f"🛑 SL: {_f(o['sl'])} ({_pct(t, o['sl']):+.1f}%) ➜ <b>{_f(t['sl'])}</b> ({_pct(t, t['sl']):+.1f}%)"]
        for i, (a, b) in enumerate(zip(o["tps"], t["tps"])):
            lines.append(f"🎯 TP{i + 1}: {_f(a)} ({_pct(t, a):+.1f}%) ➜ <b>{_f(b)}</b> ({_pct(t, b):+.1f}%, R:R 1:{t['tp_rr'][i]:.1f})")
        if ev.get("price") is not None:
            lines.append(f"💹 Harga sekarang {_f(ev['price'])} ({_pct(t, ev['price']):+.1f}% dari entry)")
        if ev.get("closed"):
            lines += ["", f"⛔ <b>Harga sekarang sudah melewati SL baru.</b> Sinyal ditutup di harga sekarang "
                          f"({_pct(t, ev['price']):+.1f}% dari entry). Tidak ada update lanjutan."]
        else:
            lines.append("💡 Keluar bertahap: 1/3 di TP1 lalu SL ke entry, 1/3 di TP2 lalu SL ke TP1, sisa di TP3.")
            lines.append(f"📋 {_status(t)}")
    elif ev["type"] == "invalid":
        lines = [f"⛔ <b>SINYAL DIBATALKAN</b> · <b>{sym}</b> · {label}", f"Alasan: {ev['why']}.",
                 "", "⛔ <b>Pelacakan dihentikan.</b>"]
    else:   # reversed
        lines = [f"🔄 <b>SINYAL BERBALIK ARAH</b> · <b>{sym}</b> · {label}",
                 f"Muncul sinyal baru ke arah sebaliknya. Harga sekarang {_f(ev['price'])} "
                 f"({_pct(t, ev['price']):+.1f}% dari entry).",
                 _total_line(t, ev), f"📋 {_status(t)}", "", "⛔ <b>Sinyal lama ditutup.</b> Lihat sinyal baru."]
    lines.append(f"<i>⏱️ {age} sejak sinyal dikirim</i>")
    return "\n".join(x for x in lines if x is not None)


# ---------- putaran pelacakan ----------
def _time_stop_days(t: dict, cfg: dict) -> float | None:
    ts = cfg.get("time_stop_days")
    if isinstance(ts, dict):
        v = ts.get(t.get("market"))
        return float(v) if v else None
    return float(ts) if ts else None


def run(book: TradeBook, cfg: dict, send, cx=None, charts: bool = True) -> dict:
    """send(text, reply_to, png=None) -> message_id|None. Update TP/SL dikirim bersama foto chart.
    Mengembalikan ringkasan untuk log."""
    stats = {"dicek": 0, "update": 0, "ditutup": 0, "gagal": 0}
    now = int(time.time() * 1000)
    for t in list(book.data["open"]):
        stats["dicek"] += 1
        try:
            bars = fetch_bars(t, cx)
        except Exception as e:
            stats["gagal"] += 1
            log.warning("Pelacak %s: data harga gagal (%s)", t["symbol"], str(e)[:120])
            continue
        events = walk(t, bars, cfg)
        if bars:
            t["checked_ms"] = int(bars[-1][0])
        last_price = float(bars[-1][4]) if bars else None
        if not events and not t.get("filled", True) and \
                now - t["sent_ms"] > cfg.get("limit_fill_days", 3) * 86400000:
            events = [{"type": "cancelled", "why": "not_filled", "days": cfg.get("limit_fill_days", 3), "ts": now,
                       "price": last_price}]
        elif not events and last_price is not None and t.get("filled", True) and not any(t["hit"]) \
                and t.get("exit") != "trail" \
                and _time_stop_days(t, cfg) and now - t["sent_ms"] > _time_stop_days(t, cfg) * 86400000:
            # time stop: TP1 belum tercapai dalam batas waktu -> keluar di harga sekarang (modal berputar)
            events = [{"type": "time", "price": last_price, "days": _time_stop_days(t, cfg), "ts": now}]
        elif not events and last_price is not None and now - t["sent_ms"] > (
                cfg.get("trail_max_days", 120) if t.get("exit") == "trail" else cfg.get("max_days", 30)) * 86400000:
            md = cfg.get("trail_max_days", 120) if t.get("exit") == "trail" else cfg.get("max_days", 30)
            events = [{"type": "expired", "price": last_price, "days": md, "ts": now}]
        for ev in events:
            text = format_event(t, ev, now)
            png = event_chart(t, ev, cx) if charts and ev["type"] in ("tp", "sl", "time", "mile") else None
            send(text, t.get("msg_id"), png)
            stats["update"] += 1
            log.info("PELACAK %s: %s%s", t["symbol"], ev["type"].upper(), f" {ev['n']}" if ev.get("n") else
                     f" ({ev.get('kind', '')})")
        final = next((e for e in events if e["type"] in ("sl", "expired", "cancelled", "time")
                      or (e["type"] == "tp" and e["n"] == 3)), None)
        if final:
            reason = {"tp": "TP3", "expired": "kedaluwarsa", "cancelled": "dibatalkan",
                      "time": "time stop"}.get(final["type"]) \
                or "SL " + final["kind"]
            if t.get("exit") == "trail" and final["type"] == "sl" and final["kind"] != "awal":
                reason = "trailing stop" if final["kind"] != "break-even" else "SL break-even"
            book.close(t, reason, final["price"], final.get("ts", now))
            stats["ditutup"] += 1
    return stats


def close_reversed(book: TradeBook, symbol: str, new_direction: str, price: float, send) -> bool:
    """Sinyal baru berlawanan arah: tutup sinyal lama dengan pemberitahuan."""
    closed = False
    for t in book.open_for(symbol):
        if t["direction"] != new_direction:
            now = int(time.time() * 1000)
            send(format_event(t, {"type": "reversed", "price": price, "ts": now}, now), t.get("msg_id"))
            book.close(t, "berbalik arah", price, now)
            closed = True
    return closed


# ---------- pembaruan rencana untuk sinyal lama (sekali jalan) ----------
PLAN_V = 2


def daily_df(t: dict, cx=None, days: int = 200):
    """OHLCV harian (index tanggal) untuk chart & ATR."""
    import pandas as pd
    if t["market"] == "crypto":
        rows = _crypto_ohlcv(t, cx, "1d", limit=min(days, 300))
        df = pd.DataFrame(rows, columns=["ts", "Open", "High", "Low", "Close", "Volume"])
        df.index = pd.to_datetime(df["ts"], unit="ms")
        df = df.drop(columns="ts")
    else:
        import yfinance as yf
        df = yf.download(t["data_symbol"], period="1y", interval="1d", progress=False, auto_adjust=False)
        if df is not None and hasattr(df.columns, "levels"):
            df.columns = df.columns.get_level_values(0)
    if df is None or not len(df):
        return None
    return df.dropna(subset=["Open", "High", "Low", "Close"])


def _daily_atr(t: dict, cx=None) -> tuple[float | None, float | None]:
    """(ATR14 harian dalam %, harga terakhir)."""
    from .technicals import atr
    df = daily_df(t, cx, 60)
    if df is None or len(df) < 20:
        return None, None
    last = float(df["Close"].iloc[-1])
    return float(atr(df).iloc[-1]) / last * 100, last


def event_chart(t: dict, ev: dict, cx=None, df=None) -> bytes | None:
    """Foto chart untuk update TP/SL: candle harian + MA + RSI/MACD, garis Entry/SL/TP, titik kejadian."""
    try:
        from . import chart
        df = daily_df(t, cx) if df is None else df
        if df is None or len(df) < 30:
            return None
        import pandas as pd
        snap = ev.get("snap") or {"hit": t["hit"], "sl": t["sl"]}
        label = action_label(t["conviction"], t["direction"])
        if ev["type"] == "tp":
            what, col = f"TP{ev['n']} TERCAPAI", "#00e676"
            mark = f"TP{ev['n']} {_pct(t, ev['price']):+.1f}%"
        elif ev["type"] == "time":
            what, col = f"TIME STOP {ev['days']:g} HARI", "#ffb74d"
            mark = f"Keluar {_pct(t, ev['price']):+.1f}%"
        else:
            what = {"awal": "STOP LOSS", "break-even": "KELUAR BREAK-EVEN"}.get(ev["kind"], "TRAILING STOP")
            col = "#ff5252" if ev["kind"] == "awal" else "#ffb74d"
            mark = {"awal": "SL", "break-even": "Break-even"}.get(ev["kind"], "Trailing stop") + \
                f" {_pct(t, ev['price']):+.1f}%"
        tot = total_result(t, ev)
        sub = (f"{label} · entry {_f_any(t, t['entry'])} · {mark}"
               + (f" · total posisi {tot:+.2f}%" if tot is not None else "")
               + f" · {_when(ev['ts'])}")
        plan = {"exit": t.get("exit"), "sl": snap["sl"] if ev["type"] in ("tp", "time", "mile") else ev["price"], "sl_initial": t.get("sl_initial"),
                "tps": [{"price": p} for p in t["tps"]], "hit": snap["hit"], "entry": t["entry"], "show_entry": True,
                "sl_label": "SL baru" if (any(snap["hit"]) and ev["type"] == "tp") else "SL"}
        when = pd.Timestamp(ev["ts"], unit="ms")
        return chart.render(df, f"{t['symbol']} · {what}", sub,
                            {"plan": plan, "event": (ev["price"], mark, col, when)}, bars=120)
    except Exception as e:
        log.warning("Chart update %s gagal: %s", t["symbol"], str(e)[:120])
        return None


def replan(t: dict, atr_pct: float, pcfg: dict) -> dict | None:
    """Hitung ulang SL/TP sinyal lama dengan standar baru dari ENTRY ASLINYA. Mengubah t."""
    e, bull = t["entry"], t["direction"] == "bullish"
    caps = pcfg.get("max_sl_pct", {})
    cap = float(caps.get(t["market"], 12)) if isinstance(caps, dict) else float(caps or 12)
    old_risk = abs(e - t["sl"])
    risk = min(old_risk, 2.0 * atr_pct / 100 * e, cap / 100 * e)
    if risk <= 0:
        return None
    sign = 1 if bull else -1
    old = {"sl": t["sl"], "tps": list(t["tps"])}
    rs = list(pcfg.get("tp_r", (1.0, 2.0, 3.0)))
    t["sl"] = t["sl_initial"] = e - sign * risk
    t["tps"] = [e + sign * r * risk for r in rs]
    t["tp_rr"] = rs
    return old


def migrate(book: TradeBook, pcfg: dict, send, cx=None) -> dict:
    """Sinyal lama (sebelum standar baru) yang BELUM menyentuh TP diperbarui SL/TP-nya, dengan pemberitahuan
    sebagai balasan sinyal aslinya. Sinyal yang sudah TP1 dibiarkan (sudah dikelola break-even).
    Sinyal SELL saham IDX (tidak bisa short) dibatalkan."""
    st = {"diperbarui": 0, "dibatalkan": 0, "tetap": 0, "gagal": 0}
    now = int(time.time() * 1000)
    for t in list(book.data["open"]):
        if t.get("plan_v", 1) >= PLAN_V:
            continue
        if t["market"] == "idx" and t["direction"] == "bearish":
            send(format_event(t, {"type": "invalid", "why": "saham IDX tidak bisa short (hanya sinyal HIGH BUY)",
                                  "ts": now}, now), t.get("msg_id"))
            book.close(t, "dibatalkan (IDX tidak bisa short)", None, now)
            st["dibatalkan"] += 1
            log.info("PELACAK %s: DIBATALKAN (SELL saham IDX)", t["symbol"])
            continue
        if any(t["hit"]):
            t["plan_v"] = PLAN_V
            st["tetap"] += 1
            continue
        try:
            atr_pct, last = _daily_atr(t, cx)
        except Exception as ex:
            log.warning("Pelacak %s: pembaruan rencana gagal (%s)", t["symbol"], str(ex)[:100])
            st["gagal"] += 1
            continue
        if not atr_pct:
            st["gagal"] += 1
            continue
        old = replan(t, atr_pct, pcfg)
        if old is None:
            st["gagal"] += 1
            continue
        t["plan_v"], t["plan_ms"], t["checked_ms"] = PLAN_V, now, now
        bull = t["direction"] == "bullish"
        past_sl = last is not None and (last <= t["sl"] if bull else last >= t["sl"])
        send(format_event(t, {"type": "replan", "old": old, "price": last, "ts": now, "closed": past_sl}, now),
             t.get("msg_id"))
        st["diperbarui"] += 1
        if past_sl:
            book.close(t, "SL rencana baru (harga sudah di luar SL)", last, now)
            log.info("PELACAK %s: DITUTUP (harga sudah melewati SL rencana baru)", t["symbol"])
            continue
        log.info("PELACAK %s: RENCANA DIPERBARUI (SL %+.1f%%, TP1 %+.1f%%)", t["symbol"],
                 _pct(t, t["sl"]), _pct(t, t["tps"][0]))
    return st

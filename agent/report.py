"""Jurnal & laporan kinerja (mingguan, otomatis ke Telegram).

Hasil setiap trade dihitung dalam satuan R (1R = jarak entry ke SL awal) dengan aturan keluar bertahap:
1/3 posisi di TP1, 1/3 di TP2, 1/3 di TP3; sisa posisi keluar di harga penutupan (SL, break-even,
trailing, time stop, berbalik arah, kedaluwarsa).
"""
from __future__ import annotations

import html
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from .fmt import conv_label

WIB = timezone(timedelta(hours=7))
PILLARS = ["Tren", "Aliran uang", "On-chain", "Rezim", "Katalis", "Kekuatan relatif", "Posisi", "Timing"]
MARKETS = {"crypto": "Crypto", "us": "Saham AS", "idx": "Saham IDX", "commodity": "Komoditas"}


def _risk(t: dict) -> float:
    return abs(t["entry"] - t.get("sl_initial", t["sl"])) or 0.0


def _rr(t: dict) -> list[float]:
    r = _risk(t)
    return [abs(x - t["entry"]) / r for x in t["tps"]] if r else [0, 0, 0]


def _move_r(t: dict, price: float) -> float:
    r = _risk(t)
    s = 1 if t["direction"] == "bullish" else -1
    return s * (price - t["entry"]) / r if r else 0.0


def trade_r(t: dict) -> float | None:
    """Hasil trade tertutup dalam R. None = tidak dihitung (dibatalkan / tanpa harga penutupan)."""
    why = t.get("closed_reason") or ""
    if why.startswith("dibatalkan") or t.get("closed_price") is None:
        return None
    if t.get("exit") == "trail":   # strategi v3: 1/3 di TP1 (bila tercapai), sisanya di harga keluar
        f = float(t.get("partial_frac") or 0) if t.get("partial_done") else 0.0
        return f * _move_r(t, t["tps"][0]) + (1 - f) * _move_r(t, t["closed_price"])
    rr, hit = _rr(t), t["hit"]
    n = sum(hit)
    realized = sum(rr[i] for i in range(3) if hit[i]) / 3
    return realized + (3 - n) / 3 * _move_r(t, t["closed_price"])


def trade_pct(t: dict) -> float | None:
    """Hasil trade tertutup dalam % (dengan keluar bertahap 1/3)."""
    r = trade_r(t)
    if r is None:
        return None
    return r * _risk(t) / t["entry"] * 100


def locked_r(t: dict) -> float:
    """Hasil MINIMUM yang sudah terkunci untuk posisi terbuka (SL sudah digeser)."""
    if t.get("exit") == "trail":
        f = float(t.get("partial_frac") or 0) if t.get("partial_done") else 0.0
        return f * _move_r(t, t["tps"][0]) + (1 - f) * _move_r(t, t["sl"])
    rr, hit = _rr(t), t["hit"]
    n = sum(hit)
    if n == 0:
        return -1.0
    return sum(rr[i] for i in range(3) if hit[i]) / 3 + (3 - n) / 3 * _move_r(t, t["sl"])


def _outcome(t: dict) -> str:
    why = t.get("closed_reason") or ""
    if why == "TP3":
        return "TP3"
    if why.startswith("SL awal"):
        return "SL"
    if "break-even" in why:
        return "TP1 → BE"
    if "trailing" in why:
        return "TP2 → trailing"
    if why == "time stop":
        return "time stop"
    if why == "trailing stop":
        return "trailing stop"
    return why or "-"


class Stat:
    def __init__(self):
        self.n = self.win = self.loss = 0
        self.r = 0.0

    def add(self, r: float):
        self.n += 1
        self.r += r
        self.win += r > 1e-9
        self.loss += r < -1e-9

    def wr(self) -> float | None:
        d = self.win + self.loss
        return self.win / d * 100 if d else None

    def line(self) -> str:
        wr = self.wr()
        return (f"{self.n} trade · menang {self.win} · kalah {self.loss} · win rate "
                f"{'-' if wr is None else f'{wr:.0f}%'} · total {self.r:+.2f}R · rata-rata {self.r / self.n if self.n else 0:+.2f}R")


def _key_md(t: dict) -> str:
    return f"{MARKETS.get(t['market'], t['market'])} {'BUY' if t['direction'] == 'bullish' else 'SELL'}"


def build(book_data: dict, now: datetime | None = None, days: int = 7) -> str:
    now = now or datetime.now(WIB)
    since_ms = (now - timedelta(days=days)).timestamp() * 1000
    closed = [t for t in book_data.get("closed", []) if trade_r(t) is not None]
    week = [t for t in closed if (t.get("closed_ms") or 0) >= since_ms]
    opn = book_data.get("open", [])

    L = [f"📊 <b>LAPORAN KINERJA MINGGUAN</b>",
         f"<i>{(now - timedelta(days=days)).strftime('%d %b')} – {now.strftime('%d %b %Y')} · hasil dalam R "
         f"(1R = jarak entry ke SL), keluar bertahap 1/3 per TP</i>", ""]

    # ---- minggu ini ----
    ws = Stat()
    for t in week:
        ws.add(trade_r(t))
    L.append(f"🗓️ <b>Minggu ini (ditutup {days} hari terakhir)</b>")
    if ws.n:
        L.append(ws.line())
        best = max(week, key=trade_r)
        worst = min(week, key=trade_r)
        L.append(f"🏆 Terbaik: {html.escape(best['symbol'])} {trade_r(best):+.2f}R ({trade_pct(best):+.1f}%, {_outcome(best)})")
        L.append(f"🩸 Terburuk: {html.escape(worst['symbol'])} {trade_r(worst):+.2f}R ({trade_pct(worst):+.1f}%, {_outcome(worst)})")
        oc = defaultdict(int)
        for t in week:
            oc[_outcome(t)] += 1
        L.append("Hasil: " + " · ".join(f"{k} {v}" for k, v in sorted(oc.items(), key=lambda x: -x[1])))
    else:
        L.append("Belum ada trade yang ditutup.")
    L.append("")

    # ---- sepanjang waktu ----
    al = Stat()
    for t in closed:
        al.add(trade_r(t))
    L.append("📈 <b>Sepanjang waktu (trade tertutup)</b>")
    L.append(al.line() if al.n else "Belum ada data.")
    # gambaran yang adil: posisi terbuka yang sudah TP ikut dihitung dengan profit MINIMUM yang terkunci
    free_now = [t for t in opn if any(t["hit"])]
    comb = Stat()
    for t in closed:
        comb.add(trade_r(t))
    for t in free_now:
        comb.add(locked_r(t))
    if free_now:
        L.append(f"➕ Termasuk {len(free_now)} posisi terbuka yang sudah TP (profit terkunci minimum): "
                 f"{comb.line()}")
    if comb.n:
        L.append(f"Ekspektasi per trade {comb.r / comb.n:+.2f}R "
                 + ("✅ positif." if comb.r > 0 else "⚠️ negatif.")
                 + " Dengan target 1R/2R/3R dan keluar bertahap, win rate ±40% sudah cukup untuk impas.")
    L.append("")

    # ---- per pasar & arah / per tingkat ----
    for title, keyf in (("🧭 <b>Per pasar & arah</b>", _key_md),
                        ("🎚️ <b>Per tingkat sinyal</b>", lambda t: conv_label(t["conviction"])),
                        ("🌦️ <b>Per rezim pasar</b>",
                         lambda t: {"bullish": "Bullish", "bearish": "Bearish", "sideways": "Sideways"}.get(
                             (t.get("journal") or {}).get("regime"), "tidak tercatat")),
                        ("⚙️ <b>Per versi sistem</b>",
                         lambda t: "7 pilar (dengan jurnal)" if t.get("journal") else "sebelum jurnal pilar")):
        g = defaultdict(Stat)
        for t in closed:
            g[keyf(t)].add(trade_r(t))
        if g:
            L.append(title)
            for k, s in sorted(g.items(), key=lambda x: -x[1].n):
                wr = s.wr()
                L.append(f"• {html.escape(k)}: {s.n} trade, win {'-' if wr is None else f'{wr:.0f}%'}, {s.r:+.2f}R")
            L.append("")

    # ---- per pilar (jurnal) ----
    j = [t for t in closed if (t.get("journal") or {}).get("pillars")]
    if j:
        L.append("🔬 <b>Pilar mana yang paling sering benar?</b> (win rate saat pilar ✅ vs tidak)")
        for p in PILLARS:
            yes, no = Stat(), Stat()
            for t in j:
                pil = t["journal"]["pillars"]
                if p not in pil:            # pilar tidak berlaku untuk trade ini (mis. Posisi untuk saham)
                    continue
                (yes if pil[p] is True else no).add(trade_r(t))
            if yes.n + no.n == 0:
                continue
            wy, wn = yes.wr(), no.wr()
            ty = f"✅ {yes.n} trade win {'-' if wy is None else f'{wy:.0f}%'} ({yes.r:+.1f}R)"
            if no.n == 0:
                L.append(f"• {p}: {ty} (selalu ✅{', pilar wajib' if p in ('Tren', 'Aliran uang', 'On-chain') else ''})")
            else:
                L.append(f"• {p}: {ty} · ➖/❌ {no.n} trade win {'-' if wn is None else f'{wn:.0f}%'} ({no.r:+.1f}R)")
        L.append("")
    else:
        L.append("🔬 <i>Analisis per pilar muncul setelah ada trade bersinyal 7 pilar yang ditutup.</i>")
        L.append("")

    # ---- posisi terbuka ----
    risk = [t for t in opn if not any(t["hit"])]
    free = [t for t in opn if any(t["hit"])]
    lk = sum(locked_r(t) for t in free)
    L.append("📂 <b>Posisi terbuka</b>")
    L.append(f"{len(opn)} posisi · {len(free)} bebas risiko (sudah TP, terkunci min. {lk:+.2f}R) · "
             f"{len(risk)} masih berisiko")
    if risk:
        L.append("Berisiko: " + ", ".join(html.escape(t["symbol"]) for t in risk[:20]) +
                 (" …" if len(risk) > 20 else ""))
    L.append("")
    n7 = len(j)
    L.append(f"<i>Catatan: {n7} trade tertutup dengan jurnal pilar. "
             + ("Sampel masih kecil (kurang dari 30), kesimpulan belum kuat." if n7 < 30 else "Sampel cukup untuk evaluasi.")
             + " Bukan nasihat keuangan.</i>")
    return "\n".join(L)


def due(book_data: dict, cfg: dict, now: datetime | None = None) -> bool:
    """Laporan minggu ini sudah waktunya dan BELUM terkirim. Jika jadwal (mis. Senin 08:00) terlewat
    karena putaran gagal / pengiriman gagal, laporan dikirim di putaran berikutnya (susulan)."""
    rc = cfg.get("report", {})
    if not rc.get("enabled", True):
        return False
    now = now or datetime.now(WIB)
    wd, hr = int(rc.get("weekday", 0)), int(rc.get("hour_wib", 8))
    slot = (now - timedelta(days=(now.weekday() - wd) % 7)).replace(hour=hr, minute=0, second=0, microsecond=0)
    if now < slot:                         # hari jadwal, tapi belum jamnya -> jadwal minggu lalu
        slot -= timedelta(days=7)
    last = (book_data.get("meta") or {}).get("last_report") or ""
    return last < slot.strftime("%Y-%m-%d")


def mark_sent(book_data: dict, now: datetime | None = None):
    now = now or datetime.now(WIB)
    book_data.setdefault("meta", {})["last_report"] = now.strftime("%Y-%m-%d")


def shadow_section(shadow_data: dict, real_data: dict | None = None, now: datetime | None = None,
                   days: int = 30) -> str:
    """Sinyal bayangan: setup yang TIDAK dikirim karena tepat satu filter/pilar, tetapi dilacak diam-diam.
    Jika sinyal yang diblokir suatu filter ternyata rata-rata menang, filter itu terlalu ketat (dan sebaliknya)."""
    now = now or datetime.now(WIB)
    since = (now - timedelta(days=days)).timestamp() * 1000
    closed = [t for t in (shadow_data or {}).get("closed", []) if (t.get("closed_ms") or 0) >= since]
    rows = {}
    for t in closed:
        r = trade_r(t)
        if r is None:
            continue
        rows.setdefault(t.get("shadow_reason") or "lainnya", []).append(r)
    n_open = len((shadow_data or {}).get("open", []))
    L = [f"🧪 <b>Sinyal bayangan</b> (tidak dikirim, dilacak diam-diam; {days} hari)"]
    if not rows:
        L.append(f"Belum ada yang selesai dilacak ({n_open} masih berjalan).")
        return "\n".join(L)
    real = [trade_r(t) for t in (real_data or {}).get("closed", []) if (t.get("closed_ms") or 0) >= since]
    real = [r for r in real if r is not None]
    base = sum(real) / len(real) if real else None
    if base is not None:
        L.append(f"Pembanding sinyal terkirim: rata-rata {base:+.2f}R per trade ({len(real)} trade)")
    for why, rs in sorted(rows.items(), key=lambda kv: -len(kv[1])):
        avg, wr = sum(rs) / len(rs), sum(r > 0 for r in rs) / len(rs) * 100
        if why.startswith("pembanding"):
            verdict = ("sampel kecil" if len(rs) < 20 or base is None else
                       "lebih baik dari sinyal terkirim" if avg > base else "lebih buruk dari sinyal terkirim")
        elif len(rs) < 5:
            verdict = "sampel kecil"
        elif avg > max(0.2, (base or 0)):
            verdict = "⚠️ filter membuang pemenang, pertimbangkan dilonggarkan"
        elif avg < 0:
            verdict = "✅ filter bekerja (yang diblokir rugi)"
        else:
            verdict = "netral"
        L.append(f"• {html.escape(why)}: {len(rs)} trade, menang {wr:.0f}%, {sum(rs):+.1f}R "
                 f"(rata {avg:+.2f}R) → {verdict}")
    L.append(f"<i>{n_open} sinyal bayangan masih berjalan.</i>")
    return "\n".join(L)


def skip_section(skip_data: dict | None = None) -> str:
    """Hasil evaluasi SKIP: berapa persen yang ternyata bergerak searah setelah 24 jam / 7 hari."""
    from .skip_log import summary
    sk = summary(skip_data) if skip_data is not None else summary()
    L = ["🚫 <b>Evaluasi SKIP</b> (semua kandidat yang tidak dikirim)"]
    if not sk["n_7d"] and not sk["n_24h"]:
        L.append(f"Belum ada yang teramati 24 jam/7 hari ({sk['n_records']} tercatat).")
        return "\n".join(L)
    if sk["n_24h"]:
        L.append(f"• 24 jam: {sk['n_24h']} teramati, {sk['profitable_24h_pct']:.0f}% bergerak searah (untung)")
    if sk["n_7d"]:
        verdict = ("⚠️ di atas 40%: filter terlalu ketat, threshold layak dilonggarkan satu tingkat"
                   if sk["profitable_7d_pct"] > 40 else "✅ filter bekerja")
        L.append(f"• 7 hari: {sk['n_7d']} teramati, {sk['profitable_7d_pct']:.0f}% untung, "
                 f"rata-rata {sk['avg_7d_pct']:+.2f}% → {verdict}")
    return "\n".join(L)

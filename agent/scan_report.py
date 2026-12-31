"""Laporan 'kenapa tidak ada sinyal': dikirim ke Telegram saat sebuah putaran tidak menghasilkan sinyal,
agar trader tahu apa yang sedang ditunggu bot (bukan diam tanpa kabar)."""
from __future__ import annotations

import html
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7))
MK = {True: "✅", False: "❌", None: "➖"}
MKT = {"crypto": "crypto", "us": "AS", "idx": "IDX", "commodity": "komoditas"}


def _veto_kind(v: str) -> str:
    return ("smart money berlawanan" if v.startswith("Smart money") else
            "funding terlalu ramai" if v.startswith("funding") else
            "laporan laba dekat" if v.startswith("laporan laba") else
            "filter BTC" if v.startswith("BTC") else
            "harga sudah lari (anti-chase)" if "lari" in v else v[:40])


def _lack(res: dict) -> str:
    """Ringkas apa yang kurang dari satu setup."""
    if res.get("veto"):
        return "veto " + "; ".join(_veto_kind(v) for v in res["veto"])
    bad_key = [n for n, ok, _t, key in res["checks"] if key and ok is not True]
    other = [f"{n} {MK[ok]}" for n, ok, _t, key in res["checks"] if not key and ok is not True and n != "Rezim"]
    parts = []
    if bad_key:
        parts.append("wajib " + ", ".join(f"{n} {MK[ok]}" for n, ok, _t, key in res["checks"] if n in bad_key))
    if other:
        parts.append("lainnya " + ", ".join(other[:3]))
    return "; ".join(parts) or "jumlah pilar ✅ kurang"


def due(meta: dict, cfg: dict, now_ms: int | None = None) -> bool:
    rc = cfg.get("no_signal_report", {})
    if not rc.get("enabled", True):
        return False
    now_ms = now_ms or int(time.time() * 1000)
    return now_ms - int(meta.get("last_nosignal_ms") or 0) >= float(rc.get("every_hours", 4)) * 3600 * 1000 - 120000


def build(signals: list[dict], by_sym: dict, n_assets: int, cands: list[dict], blocked: list[tuple],
          n_shadow_open: int = 0, context: dict | None = None, now: datetime | None = None) -> str:
    now = now or datetime.now(WIB)
    per_mkt = Counter(c["asset"].market for c in cands)
    rated = [s for s in signals if s.get("confluence")]
    stg = (context or {}).get("strategy")
    if stg is not None:
        MKN = {"crypto": "crypto", "us": "saham AS", "idx": "IDX", "commodity": "komoditas"}
        L = [f"📭 <b>Tidak ada sinyal</b> · {now.strftime('%d %b %H:%M')} WIB",
             f"Strategi v3 (lolos backtest) menilai {sum((stg.get('checked') or {}).values())} aset ("
             + ", ".join(f"{MKN.get(k, k)} {v}" for k, v in (stg.get('checked') or {}).items())
             + f") → {stg.get('setups', 0)} setup."]
        if stg.get("skipped"):
            L.append("Setup dilewati: " + ", ".join(f"{html.escape(k)} ({v})" for k, v in stg["skipped"].items()))
        for why, n in Counter(b[1] for b in blocked).most_common(5):
            L.append(f"• {html.escape(why)}: {n}")
        for s in rated:
            if s.get("conviction") == "skip" and (s["confluence"].get("veto")):
                L.append(f"• {html.escape(s['symbol'])} ditahan: {html.escape(s['confluence']['veto'][0])}")
        L += ["", "<i>Setup hanya muncul bila syarat yang terbukti di backtest terpenuhi pada candle harian yang "
                  "sudah tutup. Hari tanpa sinyal itu normal: di backtest strategi ini rata-rata ±4-5 sinyal per minggu. "
                  "Bukan nasihat keuangan.</i>"]
        return "\n".join(L)
    L = [f"📭 <b>Tidak ada sinyal</b> · {now.strftime('%d %b %H:%M')} WIB",
         f"Dipindai {n_assets} aset → {len(cands)} kandidat ("
         + ", ".join(f"{MKT.get(m, m)} {n}" for m, n in per_mkt.items()) + f") → {len(rated)} dinilai 7 pilar"]

    reasons = Counter()
    missing = Counter()
    for s in rated:
        res = s["confluence"]
        if res.get("conviction") in ("high", "low") and s.get("conviction") in ("high", "low"):
            continue
        if s.get("conviction") == "skip" and res.get("conviction") in ("high", "low"):
            reasons["aturan pasar (mis. IDX hanya BUY + smart money ✅)"] += 1
            continue
        if res.get("veto"):
            for v in res["veto"]:
                reasons["veto: " + _veto_kind(v)] += 1
            continue
        keys = [(n, ok) for n, ok, _t, key in res["checks"] if key and ok is not True]
        if keys:
            reasons["pilar wajib belum terpenuhi"] += 1
            for n, ok in keys:
                missing[f"{n} {MK[ok]}"] += 1
        else:
            reasons["jumlah pilar ✅ kurang / Katalis & Kekuatan relatif kosong"] += 1
    for _s, why in blocked:
        reasons[why] += 1
    if reasons:
        L.append("")
        L.append("<b>Alasan tidak dikirim</b>")
        for why, n in reasons.most_common(7):
            line = f"• {html.escape(why)}: {n}"
            if why == "pilar wajib belum terpenuhi" and missing:
                line += " (" + ", ".join(f"{html.escape(k)} {v}" for k, v in missing.most_common(4)) + ")"
            L.append(line)

    # setup yang paling dekat lolos: near-miss dulu, lalu jumlah pilar ✅ terbanyak
    pool = [s for s in rated if s.get("conviction") not in ("high", "low") or any(s is b[0] for b in blocked)]
    pool.sort(key=lambda s: (bool(s["confluence"].get("near_miss")), s["confluence"]["ok"] - s["confluence"]["bad"]
                             - len(s["confluence"].get("veto") or [])), reverse=True)
    if pool:
        L.append("")
        L.append("🔎 <b>Paling dekat lolos</b>")
        for s in pool[:5]:
            res = s["confluence"]
            c = by_sym.get(s["symbol"])
            mkt = MKT.get(c["asset"].market, "") if c else ""
            side = "BUY" if s["direction"] == "bullish" else "SELL"
            why = next((b[1] for b in blocked if b[0] is s), None) or res.get("near_miss") or _lack(res)
            L.append(f"• <b>{html.escape(s['symbol'])}</b> {side} ({mkt}) {res['ok']}/{res['total']} ✅ — "
                     f"{html.escape(why)}")
    ctx = context or {}
    extra = []
    if ctx.get("defi_tvl_7d") is not None:
        extra.append(f"TVL DeFi 7h {ctx['defi_tvl_7d']:+.1f}%")
    if ctx.get("crypto_fear_greed"):
        fg = ctx["crypto_fear_greed"]
        extra.append(f"Fear &amp; Greed {fg.get('value')} ({html.escape(str(fg.get('label', '')))})"
                     if isinstance(fg, dict) else f"Fear &amp; Greed {html.escape(str(fg))}")
    if extra:
        L.append("")
        L.append("🌡 " + " · ".join(extra))
    L.append("")
    L.append(f"<i>Bot menunggu setup yang memenuhi pilar. {n_shadow_open} setup nyaris-lolos sedang dilacak diam-diam "
             f"(sinyal bayangan) untuk evaluasi filter. Bukan nasihat keuangan.</i>")
    return "\n".join(L)

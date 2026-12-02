"""Mode tes: kirim CONTOH sinyal + simulasi update TP1/TP2/TP3 dan SL ke Telegram.

Memakai data pasar sungguhan (BTC dari exchange; cadangan: BBCA dari Yahoo Finance) agar chart,
konfluensi, dan rencana trading tampil persis seperti sinyal asli. Tidak menyimpan apa pun ke state/,
jadi tidak mengganggu cooldown maupun pelacakan sinyal sungguhan.
"""
from __future__ import annotations

import copy
import logging
import time

from . import confluence, notifier, rules_analyst, smart_money, technicals, trade_plan, tracker, universe

log = logging.getLogger(__name__)
TES = "🧪 <b>PESAN TES</b>: contoh tampilan, <b>bukan sinyal sungguhan</b>\n\n"


def _load_sample(cfg: dict):
    """Kembalikan kandidat siap pakai: crypto BTC (dengan OI, funding, whale) atau saham BBCA."""
    try:
        from .crypto_market import CryptoExchange, OISnapshots

        ex = CryptoExchange(cfg["universe"]["crypto"])
        base = "BTC" if ("BTC" in ex.perp or "BTC" in ex.spot) else next(iter(ex.perp or ex.spot))
        sym = ex.perp.get(base) or ex.spot.get(base)
        quote = sym.split("/")[1].split(":")[0]
        a = universe.Asset(f"{base}/{quote}", sym, "crypto", base, [], base, base in ex.perp)
        df = ex.ohlcv([a])[sym]
        t = technicals.snapshot(df)
        fr = ex.funding_rates()
        if base in fr:
            t["funding"] = fr[base]
        oi = ex.open_interest(base, OISnapshots("/tmp/oi_test.json"))
        if oi:
            t.update(oi)
        sm = smart_money.volume_flow(df)
        sm.update(smart_money.exchange_flow(ex, a, cfg["smart_money"]))
        return {"asset": a, "tech": t, "df": df, "smart": sm, "news": [], "triggers": ["mode tes"]}, ex
    except Exception as e:
        log.warning("Contoh crypto gagal (%s); memakai saham BBCA", str(e)[:120])
    a = universe.Asset("BBCA", "BBCA.JK", "idx")
    df = universe.download_prices([a])["BBCA.JK"]
    t = technicals.snapshot(df)
    return {"asset": a, "tech": t, "df": df, "smart": smart_money.volume_flow(df), "news": [],
            "triggers": ["mode tes"]}, None


def _bars_through(levels: list[float], start_ms: int) -> list[list]:
    """Candle 15 menit tiruan yang bergerak melewati level-level yang diberikan, berurutan."""
    bars, ts = [], start_ms
    for lv in levels:
        ts += tracker.TF_MS
        bars.append([ts, lv, lv * 1.0005, lv * 0.9995, lv])
    return bars


def run(cfg: dict, dry_run: bool = False) -> None:
    cand, ex = _load_sample(cfg)
    a, t = cand["asset"], cand["tech"]
    dcfg = cfg["derivatives"]

    # arah yang paling didukung data saat ini
    best = None
    for d in ("bullish", "bearish"):
        sig = rules_analyst.analyze_one(cand, dcfg) or {}
        if sig.get("direction") not in (None, d):
            sig = {}
        sig = {**{"symbol": a.symbol, "conviction": "low", "direction": d, "engine": "rules",
                  "headline": "Contoh sinyal untuk menguji tampilan Telegram",
                  "reason": "Pesan ini dibuat oleh mode tes dari data pasar saat ini.",
                  "news_potential": "-", "technical": f"Tren {t.get('trend')}, RSI {t.get('rsi14')}",
                  "key_levels": "-", "risk": "Ini pesan tes, jangan dipakai untuk trading."}, **sig, "direction": d}
        res = confluence.evaluate(sig, cand, cfg)
        if best is None or res["ok"] > best[1]["ok"]:
            best = (sig, res)
    sig, res = best
    sig["confluence"] = res
    sig["conviction"] = res["conviction"] if res["conviction"] in ("high", "low") else "low"
    sig["plan"] = trade_plan.build(cand["df"], t, sig["direction"], market=cand["asset"].market,
                                   pcfg=cfg.get("trade_plan", {}))
    sig["plan"]["market"] = a.market

    def send(text: str, reply_to=None, png=None):
        if dry_run:
            print(("[+FOTO CHART] " if png else "") + text, "\n" + "-" * 40)
            return -1
        if png and len(text) <= 1000:
            mid = notifier.send_telegram_photo(png, text, reply_to=reply_to)
            if mid:
                return mid
        return notifier.send_telegram(text, reply_to=reply_to)

    # 1) sinyal contoh: chart + analisis
    from run import make_chart   # noqa: E402  (fungsi chart yang sama dengan sinyal asli)
    png = make_chart(sig, cand, cfg)
    caption = "🧪 TES · " + notifier.photo_caption(sig, cand)
    msg_id = None
    if png and not dry_run:
        msg_id = notifier.send_telegram_photo(png, caption)
    text_id = send(TES + notifier.format_message(sig, cand, {}), reply_to=msg_id)
    anchor = msg_id or (text_id if text_id and text_id > 0 else None)
    log.info("TES: sinyal contoh %s %s terkirim", a.symbol, sig["direction"])

    # 2) simulasi update memakai logika pelacak yang SAMA dengan sinyal sungguhan
    p = sig["plan"]
    now = int(time.time() * 1000)
    base_trade = {"id": "tes", "symbol": a.symbol, "market": a.market, "direction": sig["direction"],
                  "conviction": sig["conviction"], "entry": p["entry"], "sl_initial": p["sl"], "sl": p["sl"],
                  "sl_kind": "awal", "tps": [x["price"] for x in p["tps"]], "tp_rr": [x["rr"] for x in p["tps"]],
                  "hit": [False] * 3, "sent_ms": now - 10 * tracker.TF_MS, "checked_ms": now - 10 * tracker.TF_MS,
                  "entry_mode": "market", "filled": True}
    tcfg = cfg.get("tracking", {})
    start = now - 8 * tracker.TF_MS

    # skenario A: TP1 -> TP2 -> TP3 (setiap update disertai foto chart)
    tA = copy.deepcopy(base_trade)
    for ev in tracker.walk(tA, _bars_through([x["price"] for x in p["tps"]], start), tcfg):
        send("🧪 <b>TES · Skenario A</b>\n" + tracker.format_event(tA, ev, now), reply_to=anchor,
             png=tracker.event_chart(tA, ev, df=cand["df"]))

    # skenario B: langsung SL
    tB = copy.deepcopy(base_trade)
    for ev in tracker.walk(tB, _bars_through([p["sl"]], start), tcfg):
        send("🧪 <b>TES · Skenario B</b>\n" + tracker.format_event(tB, ev, now), reply_to=anchor,
             png=tracker.event_chart(tB, ev, df=cand["df"]))

    send("🧪 <b>Tes selesai.</b> Semua pesan di atas hanya contoh. Pelacakan dan cooldown sinyal "
         "sungguhan tidak terpengaruh.", reply_to=anchor)
    log.info("TES selesai")

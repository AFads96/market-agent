"""Market Agent: pindai -> saring -> berita + X + derivatif -> analisis Claude -> Telegram.

  python run.py              # jalan normal, kirim ke Telegram
  python run.py --dry-run    # analisis lengkap, pesan dicetak (tidak dikirim)
  python run.py --no-llm     # hanya screener (teknikal, berita, derivatif), tanpa Claude
"""
from __future__ import annotations

import argparse
import json
import logging
import sys

import yaml

from agent.fmt import action_label, conv_label
from agent import analyst, confluence, rules_analyst, news, notifier, skip_log, smart_money, technicals, trade_plan, tracker, universe, x_sentiment
from agent.state import AlertState

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
for noisy in ("yfinance", "peewee", "ccxt"):
    logging.getLogger(noisy).setLevel(logging.CRITICAL)
log = logging.getLogger("market-agent")


def liquid_enough(a: universe.Asset, tech: dict, cfg: dict) -> bool:
    val = tech.get("avg_value_20d") or 0
    u = cfg["universe"]
    if a.market == "idx":
        return val >= u["idx"]["min_avg_value_idr"]
    if a.market == "us":
        return val >= u["us"]["min_avg_value_usd"]
    return True  # crypto sudah disaring berdasarkan volume 24 jam


LAST_EXCHANGE = None   # exchange crypto yang dipakai putaran ini (dipakai ulang oleh pelacak sinyal)


def load_crypto(cfg: dict):
    """Kembalikan (assets, prices, exchange|None, funding)."""
    ccfg = cfg["universe"]["crypto"]
    if not ccfg["enabled"]:
        return [], {}, None, {}
    if ccfg.get("source", "exchange") == "exchange":
        try:
            from agent.crypto_market import CryptoExchange, coin_names

            ex = CryptoExchange(ccfg)
            global LAST_EXCHANGE
            LAST_EXCHANGE = ex
            assets = ex.assets(coin_names())
            prices = ex.ohlcv(assets)
            funding = ex.funding_rates() if cfg["derivatives"]["enabled"] else {}
            return assets, prices, ex, funding
        except Exception as e:
            log.error("Data exchange crypto gagal (%s); memakai CoinGecko + Yahoo", e)
    assets = universe.coingecko_crypto(ccfg)
    return assets, universe.download_prices(assets), None, {}


def stock_market_open(cfg: dict) -> bool:
    """Saham hanya dipindai Senin-Jumat pada jam yang diatur (WIB). Crypto selalu dipindai."""
    from datetime import datetime, timedelta, timezone

    win = cfg["universe"].get("stock_hours_wib")
    if not win:
        return True
    now = datetime.now(timezone(timedelta(hours=7)))
    return now.weekday() < 5 and win[0] <= now.hour < win[1]


TVL_7D = [None]   # perubahan TVL DeFi 7 hari (untuk laporan 'tidak ada sinyal')


STRATEGY_STATS: dict = {}
BASELINE_Q: list = []   # (kandidat, setup) strategi pembanding untuk dilacak sebagai sinyal bayangan


def strategy_on(cfg: dict) -> bool:
    return bool((cfg.get("strategy") or {}).get("enabled", True))


def scan_strategy(cfg: dict, assets: list, prices: dict, snaps: dict, mentioned: dict) -> list[dict]:
    """Nilai setiap aset dengan aturan yang lolos backtest (agent/strategy.py). Kembalikan kandidat ber-setup."""
    from collections import Counter

    from agent import strategy

    bench = {}
    try:
        yfb = universe.download_prices([universe.Asset("^GSPC", "^GSPC", "us")])
        bench["us"] = yfb.get("^GSPC")
    except Exception as e:
        log.warning("Data S&P 500 untuk filter rezim gagal: %s", e)
    btc = next((a for a in assets if a.is_crypto and a.base == "BTC"), None)
    bench["crypto"] = prices.get(btc.yf_symbol) if btc else None
    top_n = int(strategy.mcfg(cfg, "crypto").get("top_n", 80))
    crypto_ok = {a.yf_symbol for a in sorted((a for a in assets if a.is_crypto and not getattr(a, "tokenized_stock", "")),
                                             key=lambda a: -(a.vol_24h or 0))[:top_n]}
    out, checked, skipped = [], Counter(), Counter()
    for a in assets:
        if a.is_crypto and a.yf_symbol not in crypto_ok:
            continue
        t = snaps.get(a.yf_symbol)
        df = prices.get(a.yf_symbol)
        if not t or df is None:
            continue
        checked[a.market] += 1
        if a.market != "idx":   # pembanding (dilacak diam-diam): strategi lama, TP 1/2/3R, BUY & SELL
            try:
                bl = strategy.evaluate(a, df, bench.get(a.market), cfg, t.get("price"), override=strategy.BASELINE)
                if bl and not bl.get("skip"):
                    BASELINE_Q.append(({"asset": a, "tech": t, "news": [], "score": 0}, bl))
            except Exception as e:
                log.debug("Pembanding %s gagal: %s", a.symbol, e)
        try:
            st = strategy.evaluate(a, df, bench.get(a.market), cfg, t.get("price"))
        except Exception as e:
            log.debug("Strategi %s gagal: %s", a.symbol, e)
            continue
        if not st:
            continue
        if st.get("skip"):
            skipped["harga sudah lari >1 ATR" if "lari" in st["skip"] else "harga sudah lewat SL"] += 1
            log.info("SETUP DILEWATI %s: %s", a.symbol, st["skip"])
            continue
        log.info("SETUP %s %s (%s) · SL %s · candle %s", a.symbol, "BUY" if st["direction"] == "bullish" else "SELL",
                 "+".join(st["families"]), f"{st['sl']:.6g}", st["signal_date"])
        out.append({"asset": a, "tech": t, "score": 99.0, "triggers": ["setup terbukti: " + "+".join(st["families"])],
                    "news": mentioned.get(a.yf_symbol, []), "setup": st})
    STRATEGY_STATS.update({"checked": dict(checked), "setups": len(out), "skipped": dict(skipped)})
    log.info("Strategi v3: %d aset dinilai (%s) -> %d setup%s", sum(checked.values()),
             ", ".join(f"{k} {v}" for k, v in checked.items()), len(out),
             (" | dilewati: " + ", ".join(f"{k} {v}" for k, v in skipped.items())) if skipped else "")
    return out


def find_candidates(cfg: dict) -> tuple[list[dict], dict]:
    scr, dcfg = cfg["screener"], cfg["derivatives"]
    idx_open = stock_market_open(cfg)
    if not idx_open:
        log.info("Di luar jam bursa IDX (WIB); saham IDX dilewati, saham AS & komoditas tetap dipindai")
    stocks = universe.stock_universe(cfg, idx_open=idx_open)
    prices = universe.download_prices(stocks) if stocks else {}
    # saham AS yang sudah dipindai: versi tokenisasinya di exchange crypto tidak dipindai dua kali
    cfg["universe"]["crypto"].setdefault("tokenized_stocks", {})["_us_symbols"] = \
        [a.symbol for a in stocks if a.market == "us"]
    crypto, cprices, ex, funding = load_crypto(cfg)
    prices.update(cprices)
    assets = stocks + crypto

    snaps: dict[str, dict] = {}
    for a in assets:
        df = prices.get(a.yf_symbol)
        if df is None:
            continue
        try:
            t = technicals.snapshot(df, scr["breakout_lookback"])
        except Exception as e:
            log.debug("snapshot %s gagal: %s", a.yf_symbol, e)
            continue
        if t and liquid_enough(a, t, cfg):
            if a.is_crypto and a.base in funding:
                t["funding"] = funding[a.base]
            snaps[a.yf_symbol] = t

    ncfg = cfg["news"]
    general = [it for url in ncfg["general_feeds"] for it in news.fetch_feed(url, ncfg["max_age_hours"])]
    mentioned = news.match_assets(general, [a for a in assets if a.yf_symbol in snaps])
    log.info("Berita umum: %d item, %d aset disebut", len(general), len(mentioned))

    scr_by = {"crypto": {**scr, "funding_extreme": dcfg["funding_extreme"]},
              "commodity": {**scr, "big_move_pct_stock": scr.get("big_move_pct_commodity", 2.0)}}
    pools = {"idx": [], "us": [], "commodity": [], "crypto": []}
    for a in assets:
        t = snaps.get(a.yf_symbol)
        if not t:
            continue
        score, why = technicals.trigger_score(t, a.is_crypto, scr_by.get(a.market, scr))
        hits = mentioned.get(a.yf_symbol, [])
        if hits:
            score += min(len(hits), 3) * 1.5
            why.append(f"disebut di {len(hits)} berita")
        # komoditas jumlahnya sedikit & penting: selalu dianalisis
        if score > 0 or a.market == "commodity":
            pools[a.market].append({"asset": a, "tech": t, "score": score, "triggers": why, "news": hits})

    cands = []
    limits = {"idx": scr["max_candidates_stock"], "us": scr.get("max_candidates_us", 15),
              "commodity": 99, "crypto": scr["max_candidates_crypto"]}
    if strategy_on(cfg):
        # Strategi v3 (terbukti backtest): HANYA aset dengan setup yang dianalisis lebih lanjut
        cands = scan_strategy(cfg, assets, prices, snaps, mentioned)
    else:
        for kind, pool in pools.items():
            cands += sorted(pool, key=lambda c: c["score"], reverse=True)[: limits[kind]]
    log.info("Kandidat: %d saham IDX, %d saham AS, %d komoditas, %d crypto",
             *(sum(c["asset"].market == m for c in cands) for m in ("idx", "us", "commodity", "crypto")))

    # Open Interest untuk kandidat crypto perpetual
    if ex and dcfg["enabled"]:
        from agent.crypto_market import OISnapshots

        oisnap = OISnapshots()
        for c in cands:
            if c["asset"].is_crypto and c["asset"].has_perp:
                oi = ex.open_interest(c["asset"].base, oisnap)
                if oi:
                    c["tech"].update(oi)
        oisnap.save()

    # Smart money / whale: arus volume dari grafik (semua), plus whale trades & top trader (crypto)
    smcfg = cfg["smart_money"]
    from agent import flows

    foreign = {}
    if smcfg.get("idx_foreign_flow", True) and any(c["asset"].market == "idx" for c in cands):
        foreign = flows.idx_foreign({c["asset"].symbol for c in cands if c["asset"].market == "idx"})
    for c in cands:
        a = c["asset"]
        # komoditas: volume futures Yahoo tidak andal, jadi smart money hanya dari laporan resmi CFTC
        sm = smart_money.volume_flow(prices[a.yf_symbol]) if (a.yf_symbol in prices and a.market != "commodity") else {}
        if smcfg["enabled"]:
            try:
                if a.is_crypto and ex:
                    sm.update(smart_money.exchange_flow(ex.venue(a), a, smcfg))
                elif a.market == "commodity" and a.base:
                    sm.update(flows.cot(a.base))
                elif a.market == "us":
                    sm.update(flows.us(a.yf_symbol))
                elif a.market == "idx" and a.symbol in foreign:
                    sm.update(foreign[a.symbol])
            except Exception as e:
                log.warning("Data aliran dana %s gagal: %s", a.symbol, str(e)[:100])
        c["smart"] = sm
        c["df"] = prices.get(a.yf_symbol)
    log.info("Data smart money: %d kandidat | whale crypto %d, CFTC COT %d, SEC/13F saham AS %d, asing BEI %d",
             sum(bool(c["smart"]) for c in cands), sum("whale_count" in c["smart"] for c in cands),
             sum("cot_mm_net" in c["smart"] for c in cands),
             sum(any(k in c["smart"] for k in ("insider_buy_count_90d", "inst_change_pct", "short_change_pct"))
                 for c in cands),
             sum("foreign_days" in c["smart"] for c in cands))

    # On-chain crypto: TVL DefiLlama (uang masuk/keluar di protokol / blockchain)
    occfg = cfg.get("onchain", {})
    crypto_c = [c for c in cands if c["asset"].is_crypto]
    if crypto_c and occfg.get("enabled", True):
        from agent import onchain
        oc = onchain.load({c["asset"].base for c in crypto_c}, occfg)
        for c in crypto_c:
            c["onchain"] = oc.get(c["asset"].base)
        TVL_7D[0] = next((v.get("market_7d") for v in oc.values() if v and v.get("market_7d") is not None), None)

    # Pilar: tren jangka panjang, rezim pasar (IHSG / S&P 500 / BTC / imbal hasil riil + DXY), laporan laba
    from agent import pillars

    btc = next((a for a in crypto if a.base == "BTC"), None)
    regime = pillars.load_regime({c["asset"].market for c in cands},
                                 prices.get(btc.yf_symbol) if btc else None)
    n_earn = 0
    for c in cands:
        a = c["asset"]
        c["regime"] = regime
        c["trend"] = pillars.trend_state(prices.get(a.yf_symbol))
        if a.market in ("us", "idx"):
            c["earnings"] = pillars.earnings(a.yf_symbol)
            n_earn += bool(c["earnings"])
    if n_earn:
        log.info("Data laporan laba: %d saham", n_earn)

    # Sentimen X untuk kandidat crypto
    x_sentiment.enrich([c for c in cands if c["asset"].is_crypto], cfg["x_sentiment"])

    for c in cands:
        age = ncfg.get("crypto_max_age_hours", ncfg["max_age_hours"]) if c["asset"].is_crypto else ncfg["max_age_hours"]
        extra = news.asset_news(c["asset"], ncfg["per_asset_headlines"], age)
        seen, merged = set(), []
        for n in c["news"] + extra:
            key = n["title"].lower()[:80]
            if key not in seen:
                seen.add(key)
                merged.append(n)
        c["news"] = merged[: ncfg["per_asset_headlines"] + 3]

    context = {}
    if crypto:
        from agent.crypto_market import fear_greed

        context["crypto_fear_greed"] = fear_greed()
        if ex:
            context["crypto_exchange"] = ex.name
    context["n_assets"] = len(assets)
    if strategy_on(cfg):
        context["strategy"] = dict(STRATEGY_STATS)
    context["defi_tvl_7d"] = TVL_7D[0]
    return cands, context


def notify_pause(book, market: str, st: dict, dry_run: bool) -> None:
    """Kabari SEKALI saat kill switch sebuah pasar aktif."""
    from agent import quant
    meta = book.data.setdefault("meta", {})
    done = meta.setdefault("paused_notified", {})
    key = f"{market}:{st['n']}"
    if done.get(market) == key:
        return
    text = (f"⛔ <b>KILL SWITCH {quant.MK.get(market, market).upper()}</b>\n"
            f"Hasil live strategi v3 di pasar ini: {min(st['n'], st['window'])} trade terakhir {st['recent_r']:+.1f}R, "
            f"lebih buruk dari periode terburuk di backtest 15 tahun (batas -{st['limit']:g}R).\n"
            f"Sinyal baru pasar ini <b>dihentikan</b> sampai ditinjau. Posisi berjalan tetap dilacak.\n"
            f"<i>Untuk melanjutkan: isi quant.reset_after di config.yaml dengan tanggal hari ini.</i>")
    if dry_run:
        print(text)
        return
    if notifier.send_telegram(text):
        done[market] = key


def strategy_signals(cands: list[dict], cfg: dict) -> list[dict]:
    """Sinyal strategi v3. Pilar 7 tetap dihitung & ditampilkan (informasi), tetapi TIDAK memblokir: backtest dan
    jurnal 254 trade menunjukkan pilar tidak membedakan trade menang/kalah. Yang memblokir hanya laporan laba
    <= 2 hari (risiko gap). Kelas: HIGH bila pilar juga sangat mendukung (skor >= 0,6 tanpa ❌), selain itu MODERATE."""
    from agent import strategy

    out = []
    for c in cands:
        st = c.get("setup")
        if not st:
            continue
        s = strategy.signal(st, c, "low")
        try:
            res = confluence.evaluate(s, c, cfg)
        except Exception as e:
            log.warning("Pilar %s gagal dihitung: %s", s["symbol"], e)
            res = {"checks": [], "ok": 0, "total": 0, "bad": 0, "veto": [], "score": None}
        hi = (res.get("score") or 0) >= float(cfg.get("strategy", {}).get("high_min_score", 0.6)) and not res.get("bad")
        conv = "high" if hi else "low"
        earn = [v for v in res.get("veto") or [] if v.startswith("laporan laba")]
        gate = st.get("short_gate")
        if gate:
            # SELL crypto: hanya dikirim bila setup ketat + pilar sangat mendukung + berita negatif kuat
            sc = strategy.mcfg(cfg, "crypto").get("short") or {}
            fail = []
            if gate.startswith("shadow:"):
                fail.append(gate.split(":", 1)[1])
            if (res.get("score") or 0) < float(sc.get("min_score", 0.6)):
                fail.append(f"skor pilar {res.get('score') or 0:+.2f} < {float(sc.get('min_score', 0.6)):g}")
            if (res.get("bad") or 0) > int(sc.get("max_bad", 1)):
                fail.append(f"{res['bad']} pilar berlawanan (maks {int(sc.get('max_bad', 1))})")
            if sc.get("require_news", True):
                ns = rules_analyst.news_sentiment(c.get("news", []))
                if -ns["score"] < float(sc.get("news_min_score", 2.0)):
                    fail.append(f"berita belum negatif kuat (skor {ns['score']:+.1f})")
            if fail:
                earn = ["SELL crypto ketat: " + "; ".join(fail)]
        res = {**res, "conviction": "skip" if earn else conv, "veto": earn, "missing_mandatory": [],
               "near_miss": (("veto: laporan laba dekat" if earn[0].startswith("laporan laba") else
                              "SELL crypto: tidak lolos syarat ketat") if earn else None),
               "risk_pct": float((cfg.get("quant") or {}).get("risk_pct", 0.25)), "min_rr": None}
        s["confluence"] = res
        s["conviction"] = res["conviction"]
        log.info("%-12s %-7s STRATEGI -> %-8s | pilar %s/%s, skor %s%s", s["symbol"], s["direction"],
                 conv_label(s["conviction"]), res.get("ok"), res.get("total"),
                 f"{res['score']:+.2f}" if res.get("score") is not None else "-",
                 f" | DITAHAN: {earn[0]}" if earn else "")
        out.append(s)
    return out


def make_chart(s: dict, cand: dict, cfg: dict) -> bytes | None:
    if not cfg.get("charts", {}).get("enabled", True) or cand.get("df") is None:
        return None
    try:
        from agent import chart

        t, a = cand["tech"], cand["asset"]
        label = action_label(s["conviction"], s["direction"])
        cf = s.get("confluence") or {}
        sub = (f"RSI {t.get('rsi14')} · tren {t.get('trend')} · volume {t.get('volume_ratio')}x · "
               f"konfluensi {cf.get('ok', 0)}/{cf.get('total', 0)} · utama {cf.get('key_ok', 0)}/{cf.get('key_total', 0)}")
        if a.is_crypto and t.get("funding") is not None:
            sub += f" · funding {t['funding'] * 100:+.3f}%"
        return chart.render(cand["df"], f"{a.symbol} · {label}", sub,
                            {"support": t.get("support"), "resistance": t.get("resistance"),
                             "plan": s.get("plan")},
                            bars=cfg.get("charts", {}).get("bars", 120))
    except Exception as e:
        log.warning("Gagal membuat chart %s: %s", s["symbol"], e)
        return None


def add_shadows(shadow, queue, by_sym: dict, cfg: dict, dry_run: bool) -> None:
    """Catat sinyal 'nyaris' (diblokir tepat satu filter/pilar) sebagai sinyal bayangan: tidak dikirim ke
    Telegram, tetapi TP/SL-nya dilacak seperti sinyal asli, untuk menilai apakah filter itu tepat."""
    scfg = cfg.get("shadow", {})
    max_new, max_open = int(scfg.get("max_new_per_run", 8)), int(scfg.get("max_open", 80))
    added = 0
    rules = cfg.get("signal_rules", {})
    for s, why in queue:
        r = rules.get(by_sym[s["symbol"]]["asset"].market)
        if r and s["direction"] not in r.get("directions", ["bullish", "bearish"]):
            continue   # arah yang memang tidak diperdagangkan di pasar ini (mis. SELL saham IDX)
        if added >= max_new or sum(1 for t in shadow.data["open"]
                                   if not (t.get("shadow_reason") or "").startswith("pembanding")) >= max_open:
            break
        if any(t["direction"] == s["direction"] for t in shadow.open_for(s["symbol"])):
            continue
        cand = by_sym[s["symbol"]]
        plan = s.get("plan")
        if plan is None and s.get("setup"):
            from agent import strategy
            plan = strategy.plan(s["setup"], cand["asset"].market, cfg.get("trade_plan", {}))
            plan["risk_pct"] = float((cfg.get("quant") or {}).get("risk_pct", 0.25))
        if plan is None:
            try:
                plan = trade_plan.build(cand.get("df"), cand["tech"], s["direction"],
                                        market=cand["asset"].market, pcfg=cfg.get("trade_plan", {}))
            except Exception as e:
                log.debug("Rencana bayangan %s gagal: %s", s["symbol"], e)
                plan = None
        if not plan:
            continue
        sig = dict(s, plan=plan, conviction=s.get("conviction") if s.get("conviction") in ("high", "low") else "low")
        shadow.add(sig, cand, None, (cand["asset"].exchange or LAST_EXCHANGE.name)
                   if (cand["asset"].is_crypto and LAST_EXCHANGE) else None)
        shadow.data["open"][-1]["shadow_reason"] = why
        added += 1
        log.info("BAYANGAN dicatat: %s %s (diblokir: %s)", s["symbol"],
                 "BUY" if s["direction"] == "bullish" else "SELL", why)
    if added and not dry_run:
        shadow.save()


def send_no_signal(signals, by_sym, cands, blocked, book, shadow, context, cfg, dry_run) -> None:
    """Tidak ada sinyal terkirim: kirim ringkasan alasannya (dibatasi tiap N jam agar tidak membanjiri)."""
    from agent import scan_report
    meta = book.data.setdefault("meta", {})
    if not dry_run and not scan_report.due(meta, cfg):
        return
    try:
        text = scan_report.build(signals, by_sym, context.get("n_assets", len(cands)), cands, blocked,
                                 len(shadow.data["open"]) if shadow is not None else 0, context)
    except Exception as e:
        log.warning("Laporan 'tidak ada sinyal' gagal dibuat: %s", e)
        return
    if len(text) > 4000:
        text = text[:3990] + "\n…"
    if dry_run:
        print("[TIDAK ADA SINYAL]\n" + text, "\n" + "-" * 40)
        return
    if notifier.send_telegram(text):
        import time as _t
        meta["last_nosignal_ms"] = int(_t.time() * 1000)
        log.info("Laporan 'tidak ada sinyal' terkirim")


def add_baseline(shadow, cfg: dict, dry_run: bool) -> None:
    """Uji langsung A/B: strategi LAMA (TP 1/2/3R, BUY & SELL) dilacak diam-diam berdampingan dengan v3 yang
    dikirim. Laporan mingguan membandingkan keduanya dengan hasil nyata."""
    from agent import strategy
    scfg = cfg.get("shadow", {})
    max_open = int(scfg.get("max_open_baseline", 200))
    added = 0
    n_open = sum(1 for t in shadow.data["open"] if t.get("shadow_reason") == strategy.BASELINE_REASON)
    for cand, st in BASELINE_Q:
        if n_open + added >= max_open:
            break
        a = cand["asset"]
        if any(t["direction"] == st["direction"] and t.get("shadow_reason") == strategy.BASELINE_REASON
               for t in shadow.open_for(a.symbol)):
            continue
        sig = strategy.signal(st, cand, "low")
        sig["engine"] = "pembanding"
        sig["plan"] = strategy.plan_fixed(st, a.market, cfg.get("trade_plan", {}))
        cap = sig["plan"]["max_sl_pct"]
        if abs(sig["plan"]["sl_pct"]) > cap + 1e-9:
            continue
        shadow.add(sig, cand, None, (a.exchange or LAST_EXCHANGE.name) if (a.is_crypto and LAST_EXCHANGE) else None)
        shadow.data["open"][-1]["shadow_reason"] = strategy.BASELINE_REASON
        added += 1
    if added:
        log.info("Pembanding (strategi lama) dicatat: %d posisi bayangan baru", added)
        if not dry_run:
            shadow.save()


def send_report(book, cfg: dict, dry_run: bool, shadow=None, force: bool = False):
    """Laporan kinerja mingguan ke Telegram (jurnal: win rate, R, per pasar/arah/tingkat/pilar)."""
    from agent import report
    if not force and not report.due(book.data, cfg):
        return
    try:
        text = report.build(book.data)
        try:
            from agent import quant
            text += "\n\n" + quant.section(book.data, cfg)
        except Exception as e:
            log.warning("Bagian pengaman quant gagal dibuat: %s", e)
        if shadow is not None:
            try:
                text += "\n\n" + report.shadow_section(shadow.data, book.data)
                text += "\n\n" + report.skip_section()
            except Exception as e:
                log.warning("Bagian sinyal bayangan gagal dibuat: %s", e)
            try:   # belajar sekali seminggu; uji coba / --report memakai salinan agar tidak mengubah setelan
                from pathlib import Path
                from agent import tuning
                tpath = tuning.PATH if (not dry_run and not force) else Path("/tmp/tuning_preview.json")
                if tpath != tuning.PATH:
                    tpath.write_text(json.dumps(tuning.load()))
                text += "\n\n" + tuning.section(tuning.learn(book.data, shadow.data, cfg, path=tpath))
            except Exception as e:
                log.warning("Penyesuaian otomatis gagal: %s", e)
    except Exception as e:
        log.warning("Laporan kinerja gagal dibuat: %s", e)
        return
    if len(text) > 4000:
        text = text[:3990] + "\n…"
    if dry_run:
        print("[LAPORAN]\n" + text, "\n" + "-" * 40)
        return
    if notifier.send_telegram(text):
        log.info("Laporan kinerja mingguan terkirim")
        report.mark_sent(book.data)
        book.save()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--report", action="store_true",
                    help="kirim laporan kinerja (jurnal) ke Telegram sekarang, lalu selesai")
    ap.add_argument("--test-telegram", action="store_true",
                    help="kirim contoh sinyal + simulasi update TP/SL ke Telegram, tanpa menyimpan apa pun")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    from agent import tuning
    tuning.apply(cfg)   # setelan hasil belajar (state/tuning.json) di atas config.yaml
    if args.test_telegram:
        from agent import telegram_test
        telegram_test.run(cfg, dry_run=args.dry_run)
        return
    if args.report:
        send_report(tracker.TradeBook(), cfg, args.dry_run, tracker.TradeBook("state/shadow.json"), force=True)
        return

    cands, context = find_candidates(cfg)

    # Pelacak: cek sinyal yang sudah dikirim (TP1/TP2/TP3/SL) sebelum mencari sinyal baru
    tcfg = cfg.get("tracking", {})
    book = tracker.TradeBook()
    scfg = cfg.get("shadow", {})
    shadow = tracker.TradeBook("state/shadow.json") if scfg.get("enabled", True) else None
    if tcfg.get("enabled", True) and not args.no_llm:
        def send_update(text, reply_to, png=None):
            if args.dry_run:
                print("[UPDATE]" + (" [+FOTO CHART]" if png else ""), text, "\n" + "-" * 40)
                return -1
            if png:   # foto chart + keterangan, sebagai balasan sinyal asli
                if len(text) <= 1000:
                    mid = notifier.send_telegram_photo(png, text, reply_to=reply_to)
                    if mid:
                        return mid
                else:
                    head = text.split("\n")[0]
                    mid = notifier.send_telegram_photo(png, head, reply_to=reply_to)
                    if mid:
                        return notifier.send_telegram(text, reply_to=mid)
            return notifier.send_telegram(text, reply_to=reply_to)
        mg = tracker.migrate(book, cfg.get("trade_plan", {}), send_update, LAST_EXCHANGE)
        if any(mg.values()):
            log.info("Pembaruan rencana sinyal lama: %d diperbarui, %d dibatalkan, %d tetap (sudah TP), %d gagal",
                     mg["diperbarui"], mg["dibatalkan"], mg["tetap"], mg["gagal"])
        st = tracker.run(book, tcfg, send_update, LAST_EXCHANGE)
        log.info("Pelacak sinyal: %d dicek, %d update terkirim, %d ditutup, %d gagal ambil data",
                 st["dicek"], st["update"], st["ditutup"], st["gagal"])
        if not args.dry_run:
            book.save()
        if shadow is not None:   # sinyal bayangan: dilacak tanpa kirim apa pun ke Telegram
            sst = tracker.run(shadow, tcfg, lambda *a, **k: None, LAST_EXCHANGE, charts=False)
            log.info("Sinyal bayangan: %d dilacak, %d ditutup, %d gagal ambil data",
                     sst["dicek"], sst["ditutup"], sst["gagal"])
            if not args.dry_run:
                shadow.save()
        send_report(book, cfg, args.dry_run, shadow)   # laporan mingguan (Senin pagi), sekali per minggu

    if args.no_llm:
        print("Konteks:", context)
        for c in cands:
            t = c["tech"]
            extra = ""
            if c["asset"].is_crypto:
                fr = t.get("funding")
                extra = (f" | funding {fr * 100:+.3f}%" if fr is not None else "") + \
                        (f" | OI {t['oi_change_24h_pct']:+.1f}%" if t.get("oi_change_24h_pct") is not None else "") + \
                        (f" | X {c['x'].get('mention_ratio')}x" if c.get("x") else "")
            print(f"{c['asset'].symbol:12} skor {c['score']:5.1f}  {', '.join(c['triggers'])}  | berita: {len(c['news'])}{extra}")
        return
    if not cands:
        log.info("Tidak ada kandidat. Selesai.")
        return

    acfg, alcfg = cfg["analyst"], cfg["alerts"]
    by_sym = {c["asset"].symbol: c for c in cands}
    if strategy_on(cfg):
        signals = strategy_signals(cands, cfg)
    else:
        signals = analyst.analyze(cands, acfg, cfg["derivatives"], context)
        confluence.apply(signals, by_sym, cfg)
    rules = {} if strategy_on(cfg) else cfg.get("signal_rules", {})
    for s in signals:
        c = by_sym.get(s.get("symbol"))
        r = rules.get(c["asset"].market) if c else None
        if r and s.get("conviction") in ("high", "low") and (
                s.get("direction") not in r.get("directions", ["bullish", "bearish"])
                or s.get("conviction") not in r.get("convictions", ["high", "low"])):
            log.info("DIBUANG aturan pasar %s: %s %s (hanya %s %s)", c["asset"].market, s["symbol"],
                     action_label(s["conviction"], s["direction"]),
                     "/".join(conv_label(x) for x in r.get("convictions", [])),
                     "/".join("BUY" if d == "bullish" else "SELL" for d in r.get("directions", [])))
            s["conviction"] = "skip"
        elif r and s.get("conviction") in ("high", "low") and r.get("require_ok"):
            res = s.get("confluence") or {}
            okmap = {name: ok for name, ok, *_ in res.get("checks", [])} | (res.get("sub") or {})
            miss = [n for n in r["require_ok"] if okmap.get(n) is not True]
            if miss:
                log.info("DIBUANG aturan pasar %s: %s %s (%s wajib ✅)", c["asset"].market, s["symbol"],
                         action_label(s["conviction"], s["direction"]), ", ".join(miss))
                s["conviction"] = "skip"

    allowed = {"high", "low"} if (acfg["send_low_conviction"] or strategy_on(cfg)) else {"high"}
    shadow_q = [(s, s["confluence"]["near_miss"]) for s in signals
                if s.get("conviction") == "skip" and (s.get("confluence") or {}).get("near_miss")
                and s.get("symbol") in by_sym]
    picks = [s for s in signals if s.get("conviction") in allowed and s.get("symbol") in by_sym
             and s.get("direction") in ("bullish", "bearish")]
    picks.sort(key=lambda s: (s["conviction"] != "high", -by_sym[s["symbol"]]["score"]))
    log.info("Sinyal: %d (high %d, moderate %d)", len(picks),
             sum(s["conviction"] == "high" for s in picks), sum(s["conviction"] == "low" for s in picks))
    # Laporan run: kandidat, HIGH, MODERATE, SKIP, 3 alasan SKIP terbanyak.
    from collections import Counter
    skip_reasons = Counter()
    for s in signals:
        if s.get("conviction") != "skip":
            continue
        cf = s.get("confluence") or {}
        if cf.get("veto"):
            skip_reasons.update("veto: " + v.split(" (")[0] for v in cf["veto"])
        elif cf.get("downgraded"):
            skip_reasons["turun kelas: " + cf["downgraded"]] += 1
        else:
            weak = [n for n, ok, *_ in cf.get("checks", []) if ok is not True]
            skip_reasons["pilar belum cukup: " + ", ".join(weak[:2]) if weak else "skor belum cukup"] += 1
    log.info("Laporan run: %d kandidat, HIGH %d, MODERATE %d, SKIP %d | alasan SKIP terbanyak: %s",
             len(cands), sum(s["conviction"] == "high" for s in picks),
             sum(s["conviction"] == "low" for s in picks),
             sum(s.get("conviction") == "skip" for s in signals),
             "; ".join(f"{k} ({n})" for k, n in skip_reasons.most_common(3)) or "-")
    if not args.dry_run:
        n_skip = skip_log.record(signals, by_sym)
        sk = skip_log.evaluate(by_sym)
        log.info("SKIP dicatat: %d baru (total %d) | evaluasi 7 hari: %d teramati, %s%% ternyata untung",
                 n_skip, sk["n_records"], sk["n_7d"],
                 "-" if sk["profitable_7d_pct"] is None else f"{sk['profitable_7d_pct']:.0f}")
        streak = skip_log.note_run(len(picks))
        if streak >= 7:
            log.warning("MASALAH FILTER: %d hari berturut-turut 0 sinyal. Ini bukan sekadar pasar buruk; "
                        "periksa threshold pilar/skor dan hasil evaluasi SKIP.", streak)

    state, sent = AlertState(), 0
    blocked = []   # (sinyal, alasan) yang lolos pilar tetapi tidak dikirim
    for s in picks:
        if sent >= alcfg["max_alerts_per_run"]:
            break
        label = action_label(s["conviction"], s["direction"])
        if tcfg.get("enabled", True):
            same = [t for t in book.open_for(s["symbol"]) if t["direction"] == s["direction"]]
            if same:
                hits = " ".join(f"TP{i + 1}✅" for i, h in enumerate(same[0]["hit"]) if h) or "belum ada TP"
                log.info("TERTAHAN posisi berjalan: %s %s (sinyal sebelumnya masih dilacak, %s)",
                         s["symbol"], label, hits)
                blocked.append((s, "posisi yang sama masih berjalan"))
                continue
            if s.get("setup"):
                # pengaman quant: kill switch per pasar & batas risiko total portofolio
                from agent import quant
                mkt0 = by_sym[s["symbol"]]["asset"].market
                if mkt0 == "crypto" and s["direction"] == "bearish":
                    mkt0 = "crypto_short"
                stop = quant.paused(book.data, cfg).get(mkt0)
                if stop:
                    log.info("TERTAHAN kill switch %s: %d trade terakhir %.1fR <= -%gR", mkt0, min(stop["n"], stop["window"]),
                             stop["recent_r"], stop["limit"])
                    blocked.append((s, f"kill switch {quant.MK.get(mkt0, mkt0)} (drawdown melebihi batas backtest)"))
                    notify_pause(book, mkt0, stop, args.dry_run)
                    continue
                h, nh = quant.heat(book.data)
                q = quant.qcfg(cfg)
                if h + q["risk_pct"] > q["max_portfolio_risk_pct"] + 1e-9:
                    log.info("TERTAHAN batas risiko portofolio: %s (%.2f%% terbuka di %d posisi, maks %g%%)",
                             s["symbol"], h, nh, q["max_portfolio_risk_pct"])
                    blocked.append((s, "batas risiko total portofolio"))
                    continue
            # batas posisi searah yang masih BERISIKO (belum TP1) per pasar: satu gerakan pasar tidak
            # boleh memukul terlalu banyak posisi sekaligus. Posisi yang sudah TP1 (SL di entry) tidak dihitung.
            caps = tcfg.get("max_open_same_direction", {})
            mkt = by_sym[s["symbol"]]["asset"].market
            cap_n = caps.get(mkt) if isinstance(caps, dict) else caps
            if cap_n:
                at_risk = [t for t in book.data["open"] if t["market"] == mkt and t["direction"] == s["direction"]
                           and not any(t["hit"])]
                if len(at_risk) >= int(cap_n):
                    names = ", ".join(t["symbol"] for t in at_risk)
                    side = "BUY" if s["direction"] == "bullish" else "SELL"
                    mkt_name = {"crypto": "crypto", "us": "saham AS", "idx": "saham IDX",
                                "commodity": "komoditas"}.get(mkt, mkt)
                    if tcfg.get("exposure_mode", "warn") == "hold":
                        log.info("TERTAHAN batas posisi searah: %s %s (%d posisi %s %s masih berisiko: %s; maks %d)",
                                 s["symbol"], label, len(at_risk), mkt, side, names, int(cap_n))
                        blocked.append((s, "batas posisi searah"))
                        continue
                    # mode "warn": tetap dikirim, dengan peringatan eksposur. Keputusan di tangan trader.
                    s["exposure_warn"] = (f"Eksposur tinggi: sudah ada {len(at_risk)} posisi {mkt_name} {side} "
                                          f"yang masih berisiko ({names}). Satu gerakan pasar bisa mengenai "
                                          f"semuanya sekaligus; pertimbangkan ukuran posisi lebih kecil atau lewati.")
                    log.info("PERINGATAN eksposur: %s %s (%d posisi %s %s masih berisiko: %s; batas %d)",
                             s["symbol"], label, len(at_risk), mkt, side, names, int(cap_n))
        if not state.should_send(s["symbol"], s["direction"], s["conviction"], alcfg["cooldown_hours"]):
            log.info("TERTAHAN cooldown: %s %s (%s)", s["symbol"], label, state.why_blocked(s["symbol"]))
            blocked.append((s, "cooldown (sinyal serupa baru dikirim)"))
            continue
        cand = by_sym[s["symbol"]]
        try:
            if s.get("setup"):
                from agent import strategy
                s["plan"] = strategy.plan(s["setup"], cand["asset"].market, cfg.get("trade_plan", {}))
            else:
                s["plan"] = trade_plan.build(cand.get("df"), cand["tech"], s["direction"],
                                             market=cand["asset"].market, pcfg=cfg.get("trade_plan", {}))
            if s["plan"]:
                cap = s["plan"]["max_sl_pct"]
                if abs(s["plan"]["sl_pct"]) > cap + 1e-9:
                    log.info("DILEWATI SL terlalu lebar: %s %s (SL %+.1f%% > batas %s%% pasar %s)",
                             s["symbol"], label, s["plan"]["sl_pct"], f"{cap:g}", cand["asset"].market)
                    shadow_q.append((s, "SL terlalu lebar"))
                    blocked.append((s, "SL terlalu lebar"))
                    continue
        except Exception as e:
            log.warning("Rencana trading %s gagal: %s", s["symbol"], e)
            s["plan"] = None
        if s.get("plan") and s.get("setup"):
            from agent import quant
            s["plan"]["risk_pct"] = quant.risk_pct(cfg)
            if s["plan"].get("size_pct_for_1pct_risk"):
                s["plan"]["size_pct_for_risk"] = s["plan"]["size_pct_for_1pct_risk"] * s["plan"]["risk_pct"]
        elif s.get("plan"):
            # Kelas keras: risiko modal per kelas + ruang gerak ke level lawan harus memenuhi RR minimum.
            cf = s.get("confluence") or {}
            s["plan"]["risk_pct"] = cf.get("risk_pct") or (1.0 if s["conviction"] == "high" else 0.5)
            if s["plan"].get("size_pct_for_1pct_risk"):
                s["plan"]["size_pct_for_risk"] = s["plan"]["size_pct_for_1pct_risk"] * s["plan"]["risk_pct"]
            entry, risk = s["plan"]["entry"], abs(s["plan"]["entry"] - s["plan"]["sl"])
            level = cand["tech"].get("resistance" if s["direction"] == "bullish" else "support")
            room = None
            if level and risk and ((level > entry) if s["direction"] == "bullish" else (level < entry)):
                room = abs(level - entry) / risk
            s["rr_room"] = round(room, 2) if room is not None else None
            min_rr = cf.get("min_rr") or (2.5 if s["conviction"] == "high" else 2.0)
            if room is not None and room < min_rr:
                if s["conviction"] == "high" and room >= 2.0:
                    log.info("TURUN KELAS RR: %s HIGH->MODERATE (ruang ke level lawan %.2fR < %.1fR)",
                             s["symbol"], room, min_rr)
                    s["conviction"] = "low"
                    s["plan"]["risk_pct"] = 0.5
                    if s["plan"].get("size_pct_for_1pct_risk"):
                        s["plan"]["size_pct_for_risk"] = s["plan"]["size_pct_for_1pct_risk"] * 0.5
                else:
                    log.info("DILEWATI RR kurang: %s %s (ruang ke level lawan %.2fR < %.1fR)",
                             s["symbol"], label, room, min_rr)
                    shadow_q.append((s, "RR kurang"))
                    blocked.append((s, "RR kurang"))
                    continue
            if s["conviction"] == "low":
                # MODERATE wajib konfirmasi candle: candle terakhir harus searah.
                df = cand.get("df")
                confirmed = None
                try:
                    last = df.dropna(subset=["Close"]).iloc[-1]
                    body = float(last["Close"]) - float(last["Open"])
                    confirmed = body > 0 if s["direction"] == "bullish" else body < 0
                except Exception:
                    confirmed = None
                s["candle_confirmed"] = confirmed
                if confirmed is False:
                    log.info("TERTAHAN konfirmasi candle: %s MODERATE (candle terakhir berlawanan)", s["symbol"])
                    shadow_q.append((s, "menunggu konfirmasi candle"))
                    blocked.append((s, "menunggu konfirmasi candle"))
                    continue
        try:
            msg = notifier.format_message(s, cand, context)
            png = make_chart(s, cand, cfg)
            if args.dry_run:
                print(msg, "\n" + "-" * 40)
                if png:
                    import os
                    os.makedirs("charts", exist_ok=True)
                    path = f"charts/{s['symbol'].replace('/', '_')}.png"
                    open(path, "wb").write(png)
                    log.info("Chart disimpan: %s", path)
                ok = True
            else:
                if tcfg.get("enabled", True):   # sinyal lama berlawanan arah ditutup dengan pemberitahuan
                    tracker.close_reversed(book, s["symbol"], s["direction"], cand["tech"]["price"],
                                           lambda text, rid: notifier.send_telegram(text, reply_to=rid))
                photo_id = notifier.send_telegram_photo(png, notifier.photo_caption(s, cand)) if png else None
                text_id = notifier.send_telegram(msg, reply_to=photo_id)   # tanpa chart pun analisis tetap terkirim
                ok = bool(text_id)
                if ok and tcfg.get("enabled", True) and s.get("plan"):
                    book.add(s, cand, photo_id or (text_id if text_id and text_id > 0 else None),
                             (cand["asset"].exchange or LAST_EXCHANGE.name)
                             if (cand["asset"].is_crypto and LAST_EXCHANGE) else None)
        except Exception as e:   # satu sinyal bermasalah tidak boleh menghentikan putaran
            log.error("Gagal memproses sinyal %s: %s", s["symbol"], str(e)[:200])
            ok = False
        log.info("%s: %s %s", "DIKIRIM" if ok else "GAGAL KIRIM", s["symbol"], label)
        if not ok:
            blocked.append((s, "gagal terkirim ke Telegram (gangguan jaringan)"))
        if ok:
            sent += 1
            if not args.dry_run:
                state.record(s["symbol"], s["direction"], s["conviction"])
    if shadow is not None and shadow_q:
        add_shadows(shadow, shadow_q, by_sym, cfg, args.dry_run)
    if shadow is not None and BASELINE_Q:
        add_baseline(shadow, cfg, args.dry_run)
    if sent == 0:
        send_no_signal(signals, by_sym, cands, blocked, book, shadow, context, cfg, args.dry_run)
    if not args.dry_run:
        state.save()
        book.save()
    log.info("Alert terkirim: %d dari %d sinyal", sent, len(picks))


if __name__ == "__main__":
    sys.exit(main())

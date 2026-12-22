"""Konfluensi 7 PILAR: sinyal hanya dikirim jika bukti dari jenis yang BERBEDA searah.

Pilar (✅ mendukung, ❌ berlawanan, ➖ netral / tidak ada data):
  1. Tren ⭐        harga vs MA200 & return ~12 bulan (time-series momentum)
  2. Aliran uang ⭐  Smart money (insider / institusi / asing / COT) + Open Interest atau Volume
     On-chain ⭐     (crypto) TVL DefiLlama bersih vs pasar DeFi + arus whale + Open Interest / Volume
  3. Rezim          saham: tren IHSG / S&P 500 | emas & perak: imbal hasil riil AS + DXY
                    crypto: tren BTC hanya BONUS (altcoin tidak wajib mengikuti BTC)
  4. Katalis        berita spesifik aset (+ kejutan laba untuk saham). Crypto: WAJIB ⭐
  5. Kekuatan relatif  dekat high/low 52 minggu, kinerja vs indeks / BTC
  6. Posisi         funding rate (crypto perpetual) & sentimen X
  7. Timing         RSI + MACD + MA digabung jadi SATU suara (semua dihitung dari harga yang sama)

MODERATE: pilar wajib ✅, Katalis atau Kekuatan relatif ✅, rezim tidak berlawanan, minimal 4 pilar ✅,
          maks. 1 pilar ❌ (bukan pilar wajib).
HIGH    : pilar wajib ✅, Katalis + Kekuatan relatif + Timing ✅, rezim ✅ (jika berlaku), tanpa ❌,
          pilar ✅ >= jumlah pilar yang berlaku - 1 (minimal 5).
VETO    : Smart money ❌, funding terlalu ramai searah, laporan laba saham dalam 2 hari,
          altcoin BUY saat BTC tren turun TANPA bukti koin lebih kuat dari BTC (filter BTC lunak, bisa
          dimatikan di config: filters.btc_filter), atau harga sudah "lari" > 2,5x ATR dari MA20 (jangan kejar harga; tunggu Recommended Entry).
"""
from __future__ import annotations

import logging

from . import onchain, pillars, rules_analyst, smart_money, technicals
from .fmt import conv_label

log = logging.getLogger(__name__)

# Bobot pilar: rezim & tren menentukan arah besar, timing hanya pemicu (bobot terkecil).
# "Aliran uang" (saham/komoditas) dan "On-chain" (crypto) menempati slot yang sama.
WEIGHTS = {"Rezim": 3, "Tren": 3, "Aliran uang": 2, "On-chain": 2, "Posisi": 2,
           "Kekuatan relatif": 1, "Katalis": 1, "Timing": 1}
RISK_PCT = {"high": 1.0, "low": 0.5}      # risiko modal per sinyal: HIGH 1%, MODERATE 0,5%
MIN_RR = {"high": 2.5, "low": 2.0}        # ruang gerak minimum ke level lawan (R)


def weighted_score(pl: list, pcfg: dict | None = None) -> float:
    """Skor -1..+1: pilar ✅ menambah bobotnya, ❌ mengurangi bobotnya, ➖ nol.
    Penyebut = total bobot pilar yang berlaku, jadi data kosong menurunkan skor (bukan netral gratis)."""
    w = {**WEIGHTS, **((pcfg or {}).get("weights") or {})}
    num = den = 0.0
    for name, ok, _t, _key, applies in pl:
        if not applies:
            continue
        wt = float(w.get(name, 1))
        den += wt
        num += wt if ok is True else -wt if ok is False else 0.0
    return round(num / den, 3) if den else 0.0


def _news(sig: dict, cand: dict, th: float = 2.0) -> tuple[bool | None, str, bool]:
    d = sig["direction"]
    ns = rules_analyst.news_sentiment(cand.get("news", []))
    sign = 1 if d == "bullish" else -1
    aligned = ns["score"] * sign
    material = any(k[0] == d for k in ns["categories"])
    by_claude = sig.get("engine") == "claude" and sig.get("conviction") == "high"
    top = ns["top"]["title"][:90] if ns["top"] else None
    if aligned <= -th:
        return False, f"berlawanan: \"{top}\"" if top else "berita berlawanan", False
    if aligned >= th or by_claude:
        tag = "material" if (material or by_claude) else "umum"
        return True, f"{tag}: \"{top}\"" if top else f"{tag} (penilaian Claude)", material or by_claude
    return None, "tidak ada berita kuat" if not top else f"netral: \"{top}\"", False


def _oi(t: dict, d: str, dcfg: dict) -> tuple[bool | None, str]:
    oi, up = t.get("oi_change_24h_pct"), (t.get("change_pct") or 0) > 0
    if oi is None:
        return None, "tidak ada data"
    r = dcfg["oi_rise_pct"]
    txt = f"OI {oi:+.1f}% / harga {t.get('change_pct', 0):+.1f}%"
    flat = abs(t.get("change_pct") or 0) <= 2
    fr = t.get("funding")
    if d == "bullish":
        if oi >= r and flat and fr is not None and fr <= 0:
            return True, f"{txt} → OI naik saat harga datar & funding ≤0: short menumpuk, potensi squeeze naik (dini)"
        if oi >= r and up:
            return True, f"{txt} → uang baru masuk ke posisi long"
        if oi >= r and not up:
            return False, f"{txt} → posisi short baru bertambah"
        if oi <= -r and up:
            return False, f"{txt} → naik karena short ditutup, bukan uang baru"
    else:
        if oi >= r and flat and fr is not None and fr >= dcfg["funding_hot"]:
            return True, f"{txt} → OI naik saat harga datar & funding tinggi: long menumpuk, rawan turun (dini)"
        if oi >= r and not up:
            return True, f"{txt} → uang baru masuk ke posisi short"
        if oi >= r and up:
            return False, f"{txt} → posisi long baru bertambah"
        if oi <= -r and not up:
            return None, f"{txt} → long ditutup (tekanan bisa mereda)"
    return None, f"{txt} → belum signifikan"


def _funding(t: dict, d: str, dcfg: dict) -> tuple[bool | None, str]:
    fr = t.get("funding")
    if fr is None:
        return None, "tidak ada data"
    hot = dcfg["funding_hot"]
    txt = f"{fr * 100:+.3f}%/8j"
    if d == "bullish":
        if fr >= hot:
            return False, f"{txt} → long terlalu ramai, rawan long squeeze"
        if fr <= -hot:
            return True, f"{txt} → short ramai, bahan bakar short squeeze"
        return True, f"{txt} → sehat, posisi belum berlebihan"
    if fr <= -hot:
        return False, f"{txt} → short terlalu ramai, rawan short squeeze"
    if fr >= hot:
        return True, f"{txt} → long ramai, rawan dilikuidasi"
    return True, f"{txt} → sehat, posisi belum berlebihan"


def _volume(t: dict, d: str) -> tuple[bool | None, str]:
    """Bukti uang baru untuk saham & crypto spot (padanan Open Interest di futures)."""
    vr, chg = t.get("volume_ratio"), t.get("change_pct") or 0
    if vr is None:
        return None, "tidak ada data"
    txt = f"volume {vr}x rata-rata, harga {chg:+.1f}%"
    up = chg > 0
    if d == "bullish":
        if t.get("breakout_up") and vr >= 1.5:
            return True, f"{txt} → breakout dengan volume (uang baru masuk)"
        if vr >= 2 and up:
            return True, f"{txt} → lonjakan volume beli"
        if vr >= 2 and not up:
            return False, f"{txt} → volume besar saat harga turun (distribusi)"
    else:
        if t.get("breakdown") and vr >= 1.5:
            return True, f"{txt} → breakdown dengan volume (uang keluar)"
        if vr >= 2 and not up:
            return True, f"{txt} → lonjakan volume jual"
        if vr >= 2 and up:
            return False, f"{txt} → volume besar saat harga naik (akumulasi)"
    return None, f"{txt} → belum ada lonjakan"


def _oi_cftc(t: dict, sm: dict, d: str) -> tuple[bool | None, str]:
    """Komoditas: perubahan open interest MINGGUAN dari laporan resmi CFTC vs harga 5 hari."""
    oi, pw = sm.get("cot_oi_chg_1w_pct"), t.get("change_5d_pct")
    if oi is None or pw is None:
        return None, "tidak ada data CFTC"
    txt = f"OI CFTC {oi:+.1f}% seminggu / harga {pw:+.1f}% 5 hari (laporan {sm.get('cot_date', '-')})"
    up = pw > 0
    if d == "bullish":
        if oi >= 2 and up:
            return True, f"{txt} → posisi baru masuk mengikuti kenaikan"
        if oi >= 2 and not up:
            return False, f"{txt} → posisi short bertambah"
        if oi <= -2 and up:
            return False, f"{txt} → naik karena short ditutup, bukan uang baru"
    else:
        if oi >= 2 and not up:
            return True, f"{txt} → posisi baru masuk mengikuti penurunan"
        if oi >= 2 and up:
            return False, f"{txt} → posisi long bertambah"
        if oi <= -2 and not up:
            return None, f"{txt} → long ditutup (tekanan bisa mereda)"
    return None, f"{txt} → belum signifikan"


def _x(cand: dict, d: str) -> tuple[bool | None, str] | None:
    xs = rules_analyst.x_sentiment(cand.get("x"))
    if not xs:
        return None
    label, bal = xs
    bal = bal if d == "bullish" else -bal
    ratio = cand["x"].get("mention_ratio")
    label += f", mention {ratio}x normal" if ratio else ""
    return (True if bal >= 2 else False if bal <= -2 else None), label


def _merge(*votes) -> bool | None:
    """Gabungkan beberapa bukti dalam satu pilar: ada ✅ dan tidak ada ❌ -> ✅; ada ❌ tanpa ✅ -> ❌."""
    vs = [v for v in votes if v is not None]
    if any(v is True for v in vs) and not any(v is False for v in vs):
        return True
    if any(v is False for v in vs) and not any(v is True for v in vs):
        return False
    return None


def evaluate(sig: dict, cand: dict, cfg: dict) -> dict:
    d, t, a = sig["direction"], cand["tech"], cand["asset"]
    dcfg, pcfg = cfg["derivatives"], cfg.get("pillars", {})
    bull = d == "bullish"
    kind = ("commodity" if a.market == "commodity" else "stock") if not a.is_crypto else \
        ("crypto_perp" if a.has_perp else "crypto_spot")
    reg = cand.get("regime") or {}
    ts = cand.get("trend") or pillars.trend_state(cand.get("df"))
    pl = []   # (nama, ok, teks, wajib, berlaku)

    # 1. Tren
    ok, txt = pillars.trend_vote(ts, d)
    pl.append(["Tren", ok, txt, True, True])

    # 2. Aliran uang: smart money + OI / volume
    sm_ok, sm_txt = smart_money.evaluate(cand.get("smart") or {}, d, cfg.get("smart_money", {}).get("veto_min_signals"))
    if a.is_crypto and a.has_perp and dcfg["enabled"]:
        fname, (f_ok, f_txt) = "Open Interest", _oi(t, d, dcfg)
    elif a.market == "commodity":
        fname, (f_ok, f_txt) = "OI CFTC", _oi_cftc(t, cand.get("smart") or {}, d)
    else:
        fname, (f_ok, f_txt) = "Volume", _volume(t, d)
    if a.is_crypto:
        # crypto: pilar ON-CHAIN = TVL DefiLlama (uang masuk/keluar di blockchain) + arus whale + OI/volume
        tvl_ok, tvl_txt = onchain.vote(cand.get("onchain"), d, cfg.get("onchain", {}))
        flow = False if sm_ok is False else _merge(tvl_ok, sm_ok, f_ok)
        parts = ([tvl_txt] if tvl_txt else ["TVL: tidak ada data DefiLlama"]) + \
            [f"whale: {sm_txt}", f"{fname}: {f_txt}"]
        pl.append(["On-chain", flow, " · ".join(parts), True, True])
    else:
        tvl_ok = None
        flow = False if sm_ok is False else _merge(sm_ok, f_ok)
        pl.append(["Aliran uang", flow, f"Smart money: {sm_txt} · {fname}: {f_txt}", True, True])

    # 3. Rezim
    ok, txt, applies = pillars.regime_vote(a.market, a.base, reg, d, a.symbol)
    pl.append(["Rezim", ok, txt, False, applies])

    # 4. Katalis: berita spesifik aset (+ kejutan laba saham)
    n_ok, n_txt, _material = _news(sig, cand, float(cfg.get("news", {}).get("min_score", 2.0)))
    parts, e_ok = [f"berita {n_txt}"], None
    earn = cand.get("earnings") or {}
    if earn.get("surprise_pct") is not None:
        sp = earn["surprise_pct"]
        e_ok = (True if sp >= 5 else False if sp <= -5 else None) if bull else \
            (True if sp <= -5 else False if sp >= 5 else None)
        parts.append(f"laba {earn.get('date', '')} {sp:+.1f}% vs perkiraan")
    pl.append(["Katalis", _merge(n_ok, e_ok), " · ".join(parts), a.is_crypto, True])

    # 5. Kekuatan relatif
    ok, txt = pillars.relative_vote(a.market, a.base, ts, reg, d)
    pl.append(["Kekuatan relatif", ok, txt, False, True])

    # 6. Posisi & sentimen
    fund_ok, x = None, _x(cand, d)
    if a.is_crypto and a.has_perp and dcfg["enabled"]:
        fund_ok, f_txt = _funding(t, d, dcfg)
        txt = f"funding {f_txt}" + (f" · X: {x[1]}" if x else "")
        ok = False if fund_ok is False else _merge(fund_ok, x[0] if x else None)
        pl.append(["Posisi", ok, txt, False, True])
    elif x:
        pl.append(["Posisi", x[0], f"X: {x[1]}", False, True])
    else:
        pl.append(["Posisi", None, "tidak ada data posisi (funding/X)", False, False])

    # 7. Timing: RSI + MACD + MA = satu suara
    tc = technicals.confirmation(t, d)
    votes = [tc["rsi"][0], tc["macd"][0], tc["ma"][0]]
    sc = sum(v is True for v in votes) - sum(v is False for v in votes)
    mk = {True: "✅", False: "❌", None: "➖"}
    pl.append(["Timing", True if sc >= 2 else False if sc <= -2 else None,
               f"{mk[tc['rsi'][0]]} {tc['rsi'][1]} · {mk[tc['macd'][0]]} {tc['macd'][1]} · "
               f"{mk[tc['ma'][0]]} {tc['ma'][1]}", False, True])

    by = {p[0]: p for p in pl}
    applicable = [p for p in pl if p[4]]
    n_app = sum(p[1] is True for p in applicable)
    bonus = sum(p[1] is True for p in pl if not p[4])   # pilar bonus (tren BTC untuk altcoin)
    n_bad = sum(p[1] is False for p in applicable)
    total = len(applicable)
    mand = [p for p in pl if p[3]]
    veto = []
    if sm_ok is False:
        veto.append("Smart money berlawanan")
    if fund_ok is False:
        veto.append("funding terlalu ramai")
    if a.market in ("idx", "us") and earn.get("next_days") is not None and earn["next_days"] <= pcfg.get("earnings_block_days", 2):
        veto.append(f"laporan laba dalam {earn['next_days']:.1f} hari")
    # filter BTC lunak: altcoin BUY melawan tren turun BTC hanya jika koin jelas lebih kuat dari BTC
    fcfg = cfg.get("filters", {})
    btc_down, rs_btc = None, None
    b = reg.get("btc")
    if a.is_crypto and a.base != "BTC" and b:
        btc_down = pillars.trend_vote(b, "bullish")[0] is False
        if ts and ts.get("ret_30d") is not None and b.get("ret_30d") is not None:
            rs_btc = ts["ret_30d"] - b["ret_30d"]
        if fcfg.get("btc_filter", True) and d in fcfg.get("btc_filter_directions", ["bullish"]):
            need = float(fcfg.get("btc_filter_min_rs", 5))
            strong = rs_btc is not None and (rs_btc >= need if bull else rs_btc <= -need)
            against = btc_down if bull else (pillars.trend_vote(b, "bearish")[0] is False)
            if against and not strong:
                veto.append(f"BTC tren {'turun' if bull else 'naik'} & koin tidak lebih "
                            f"{'kuat' if bull else 'lemah'} dari BTC (selisih 1 bln "
                            f"{'n/a' if rs_btc is None else f'{rs_btc:+.1f}%'}, perlu "
                            f"{'≥ +' if bull else '≤ -'}{need:g}%)")
    # jangan kejar harga: jarak harga ke MA20 dalam satuan ATR
    ext = None
    if t.get("price") and t.get("sma20") and t.get("atr_pct"):
        ext = (t["price"] - t["sma20"]) / (t["atr_pct"] / 100 * t["price"])
        lim = float(fcfg.get("max_extension_atr", 2.5))
        if (ext > lim) if bull else (ext < -lim):
            veto.append(f"harga sudah lari {abs(ext):.1f}x ATR {'di atas' if bull else 'di bawah'} MA20 "
                        f"(maks {lim:g}x), tunggu pullback")

    conviction = _tier(pl, veto, pcfg)
    score = weighted_score(pl, pcfg)
    data_complete = all(p[1] is not None for p in applicable)
    rez_ok = by["Rezim"][1]
    regime_state = d if rez_ok is True else ("sideways" if rez_ok is None else
                                             ("bearish" if bull else "bullish"))
    # Sinyal "nyaris" (near-miss): gagal karena tepat SATU hal. Dicatat diam-diam & dilacak (sinyal bayangan)
    # agar laporan mingguan bisa menunjukkan apakah filter itu membuang sinyal yang menang atau yang kalah.
    near = None
    if conviction == "skip":
        if len(veto) == 1 and _tier(pl, [], pcfg) != "skip":
            v = veto[0]
            near = "veto: " + ("smart money berlawanan" if v.startswith("Smart money") else
                               "funding terlalu ramai" if v.startswith("funding") else
                               "laporan laba dekat" if v.startswith("laporan laba") else
                               "filter BTC" if v.startswith("BTC") else
                               "harga sudah lari (anti-chase)" if "lari" in v else v[:40])
        elif not veto:
            for i, p in enumerate(pl):
                if p[1] is True or not (p[4] or p[3]):
                    continue
                trial = [list(x) for x in pl]
                trial[i][1] = True
                if _tier(trial, [], pcfg) != "skip":
                    near = f"pilar {p[0]} {'❌' if p[1] is False else '➖'}"
                    break
    # pilar yang tidak berlaku tidak ditampilkan (kecuali tren BTC sebagai info/bonus untuk altcoin)
    checks = [(p[0], p[1], p[2], p[3]) for p in pl if p[4] or (a.is_crypto and p[0] == "Rezim")]
    return {"checks": checks, "ok": n_app, "bonus": bonus, "bad": n_bad, "total": total, "conviction": conviction,
            "key_ok": sum(p[1] is True for p in mand), "key_total": len(mand), "veto": veto, "near_miss": near,
            "missing_mandatory": [p[0] for p in mand if p[1] is None] if conviction == "low" else [],
            "score": score, "data_complete": data_complete, "regime_state": regime_state,
            "risk_pct": (pcfg.get("risk_pct") or RISK_PCT).get(conviction),
            "min_rr": (pcfg.get("min_rr") or MIN_RR).get(conviction),
            "sub": {"Smart money": sm_ok, "Funding": fund_ok},
            "filters": {"tvl_net_7d": None if not cand.get("onchain") else round(cand["onchain"]["net_7d"], 2),
                        "ext_atr": None if ext is None else round(ext, 2),
                        "rs_btc": None if rs_btc is None else round(rs_btc, 2), "btc_down": btc_down}}


def _tier(pl: list, veto: list, pcfg: dict) -> str:
    """HIGH / MODERATE ('low') / skip dari daftar pilar [nama, ok, teks, wajib, berlaku]."""
    by = {p[0]: p for p in pl}
    applicable = [p for p in pl if p[4]]
    n_ok = sum(p[1] is True for p in applicable) + sum(p[1] is True for p in pl if not p[4])
    n_bad = sum(p[1] is False for p in applicable)
    total = len(applicable)
    mand = [p for p in pl if p[3]]
    mand_ok = all(p[1] is True for p in mand)
    rez = by["Rezim"]
    rez_bad = rez[4] and rez[1] is False
    cat_or_rs = by["Katalis"][1] is True or by["Kekuatan relatif"][1] is True
    high_min = max(pcfg.get("high_min_ok", 5), total - pcfg.get("high_max_missing", 1))
    score = weighted_score(pl, pcfg)
    data_complete = all(p[1] is not None for p in applicable)
    # HIGH keras: tanpa ❌, tanpa data kosong, skor berbobot tinggi. Data tidak lengkap tidak boleh HIGH.
    if (not veto and mand_ok and n_bad == 0 and n_ok >= high_min and data_complete
            and score >= float(pcfg.get("high_min_score", 0.6))
            and by["Katalis"][1] is True and by["Kekuatan relatif"][1] is True and by["Timing"][1] is True
            and (rez[1] is True or not rez[4])):
        return "high"
    # MODERATE: pilar wajib boleh "➖" (data kosong / netral) maksimal `mandatory_missing_ok`, asalkan tidak ada
    # yang ❌ dan Tren tetap ✅. Data kosong bukan bukti berlawanan; pilar lain harus menutupinya (min. ok).
    miss = sum(p[1] is None for p in mand)
    mand_mod = (not any(p[1] is False for p in mand) and by["Tren"][1] is True
                and miss <= int(pcfg.get("mandatory_missing_ok", 0)))
    weak = n_bad + miss   # pilar lemah = berlawanan + wajib kosong; MODERATE maksimal 1
    if (not veto and mand_mod and cat_or_rs and not rez_bad and n_ok >= pcfg.get("moderate_min_ok", 4)
            and n_bad <= pcfg.get("moderate_max_bad", 1)
            and weak <= int(pcfg.get("moderate_max_weak", 1))
            and score >= float(pcfg.get("moderate_min_score", 0.3))):
        return "low"   # ditampilkan sebagai MODERATE
    return "skip"


def apply(signals: list[dict], by_sym: dict, cfg: dict) -> None:
    for s in signals:
        c = by_sym.get(s.get("symbol"))
        if not c or s.get("direction") not in ("bullish", "bearish") or s.get("conviction") not in ("high", "low"):
            continue
        before = s["conviction"]
        res = evaluate(s, c, cfg)
        # Fallback aturan (Claude gagal): kualitas lebih rendah -> turun satu tingkat.
        if s.get("fallback") and res["conviction"] in ("high", "low"):
            res = {**res, "conviction": "low" if res["conviction"] == "high" else "skip",
                   "downgraded": "fallback aturan (Claude gagal)"}
            res["risk_pct"] = RISK_PCT.get(res["conviction"])
            res["min_rr"] = MIN_RR.get(res["conviction"])
        s["confluence"] = res
        s["conviction"] = res["conviction"]
        mark = {True: "✅", False: "❌", None: "➖"}
        detail = " ".join(f"{mark[ok]}{'⭐' if key else ''}{name}" for name, ok, _t, key in res["checks"])
        log.info("%-12s %-7s awal %-8s -> AKHIR %-8s | %d/%d pilar%s, wajib %d/%d, berlawanan %d%s | %s",
                 s["symbol"], s["direction"], conv_label(before), conv_label(res["conviction"]), res["ok"],
                 res["total"], " +BTC" if res.get("bonus") else "", res["key_ok"], res["key_total"], res["bad"],
                 f", VETO: {'; '.join(res['veto'])}" if res.get("veto") else "",
                 f"skor {res.get('score', 0):+.2f}" + (f", turun kelas: {res['downgraded']}" if res.get("downgraded") else "")
                 + " | " + detail)

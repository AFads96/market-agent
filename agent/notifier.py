"""Format pesan dan kirim ke Telegram."""
from __future__ import annotations

import html
import re
import time
import json
import logging
import os

import requests

from .fmt import action_label

log = logging.getLogger(__name__)


def _fmt_price(p, market: str) -> str:
    if p is None:
        return "-"
    if market == "idx":
        return f"Rp{p:,.0f}".replace(",", ".")
    from .fmt import price
    return "$" + price(p, thousands=",")


BACKTEST_TXT = {
    "us": "2010-2026: 3.250 trade, menang ±49%, rata-rata +0,27R/trade (t 7,9); 2022-2026 +0,31R",
    "crypto": "2019-2026 (BUY saja): 118 trade, menang ±55%, rata-rata +0,48R/trade (t 3,2)",
    "commodity": "2010-2026: 194 trade, menang ±49%, rata-rata +0,32R/trade (sampel kecil, t 1,9)",
    "crypto_short": "SELL ketat (breakdown 55 hari + BTC turun 30 hari), 2019-2026: 41 trade, menang ±73%, "
                    "+0,35R/trade (t 2,1; SAMPEL KECIL, eksperimen) + syarat live: pilar tidak melawan (maks 1 ❌) & berita negatif kuat",
}


def format_message(sig: dict, cand: dict, context: dict | None = None) -> str:
    a, t = cand["asset"], cand["tech"]
    e = lambda s: html.escape(str(s or "-"))
    high = sig["conviction"] == "high"
    bull = sig.get("direction") == "bullish"
    action = action_label(sig["conviction"], sig.get("direction"))
    icon = ("🟢🟢" if high else "🟢") if bull else ("🔴🔴" if high else "🔴")
    mkt = {"idx": "Saham IDX", "us": "Saham AS", "crypto": "Crypto", "commodity": "Komoditas"}[a.market]
    vr = f" | Vol {t['volume_ratio']}x" if t.get("volume_ratio") else ""
    cf = sig.get("confluence") or {}
    icon_of = {True: "✅", False: "❌", None: "➖"}
    checks = "\n".join(f"   {icon_of[ok]} {'⭐' if key else ''}<b>{e(name)}:</b> {e(txt)}" for name, ok, txt, key in cf.get("checks", []))
    lines = [
        f"{icon} <b>{action}</b>",
        f"<b>{e(a.symbol)}</b> ({mkt}) · {_fmt_price(t.get('price'), a.market)} ({(t.get('change_pct') or 0):+.2f}%)",
    ]
    if sig.get("exposure_warn"):
        lines.append(f"⚠️ <b>{e(sig['exposure_warn'])}</b>")
    lines += [
        "",
        f"💡 <b>{e(sig.get('headline'))}</b>",
        f"📰 <b>Alasan:</b> {e(sig.get('reason'))}",
        f"🚀 <b>Potensi:</b> {e(sig.get('news_potential'))}",
        f"📊 <b>Teknikal:</b> {e(sig.get('technical'))}",
    ]
    if checks:
        lines.append(f"🧭 <b>Pilar: {cf['ok']}/{cf['total']} ✅{' (+bonus BTC)' if cf.get('bonus') else ''} · ⭐ wajib {cf.get('key_ok', 0)}/{cf.get('key_total', 0)}"
                     f"{' · ' + str(cf['bad']) + ' berlawanan' if cf.get('bad') else ''}</b>\n{checks}")
        if cf.get("score") is not None:
            lines.append(f"<i>Skor berbobot {cf['score']:+.2f} · risiko kelas ini "
                         f"{(cf.get('risk_pct') or 1):g}% modal"
                         + (f" · ruang ke level lawan {sig['rr_room']:.2f}R" if sig.get("rr_room") else "")
                         + (" · candle terakhir searah ✅" if sig.get("candle_confirmed") else "") + "</i>")
        if cf.get("missing_mandatory"):
            lines.append(f"<i>ℹ️ Pilar wajib {html.escape(', '.join(cf['missing_mandatory']))} netral/tanpa data "
                         f"(bukan berlawanan), ditutup pilar lain → maksimal MODERATE. Pertimbangkan ukuran posisi lebih kecil.</i>")
    lines += [
        f"<i>{t.get('trend')}{vr}</i>",
        f"🎯 <b>Level:</b> {e(sig.get('key_levels'))}",
        f"⚠️ <b>Risiko:</b> {e(sig.get('risk'))}",
    ]
    from .trade_plan import format_html
    lines += format_html(sig.get("plan"), lambda x: html.escape(str(x)))
    fg = (context or {}).get("crypto_fear_greed")
    if a.is_crypto and fg:
        lines.append(f"🌡️ Fear &amp; Greed: {fg['value']} ({e(fg['label'])})")
    link = sig.get("source_link")
    if link and str(link).startswith("http"):
        lines.append(f'🔗 <a href="{html.escape(link, quote=True)}">Sumber berita</a>')
    if sig.get("engine") == "strategy":
        bt = BACKTEST_TXT.get("crypto_short" if (a.market == "crypto" and sig["direction"] == "bearish") else a.market)
        if bt:
            lines.append(f"🧪 <b>Bukti backtest</b> (data 2022-2026, uji di data yang tidak dipakai memilih): {e(bt)}")
    engine = ("🤖 Analisis: Claude AI" if sig.get("engine") == "claude" else
              "📐 Strategi v3: aturan yang lolos backtest" if sig.get("engine") == "strategy"
              else "📐 Analisis: aturan otomatis (tanpa AI)")
    lines += ["", f"<i>{engine}</i>", "<i>Bukan nasihat keuangan. Lakukan riset sendiri.</i>"]
    return "\n".join(lines)


def _creds():
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        log.error("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID belum di-set")
    return token, chat


def _post(url: str, **kw):
    """POST ke Telegram yang tahan gangguan jaringan: koneksi terputus diulang (maks. 3x). Jika tetap gagal
    mengembalikan None (dicatat di log) dan putaran TIDAK berhenti, sehingga data pelacak tetap tersimpan."""
    for attempt in range(3):
        try:
            return requests.post(url, **kw)
        except requests.exceptions.ConnectionError as e:   # termasuk "Connection reset by peer"
            err = e
            time.sleep(3 * (attempt + 1))
        except requests.exceptions.RequestException as e:  # timeout dll: jangan ulang (bisa terkirim dobel)
            log.error("Telegram tidak bisa dihubungi: %s", str(e)[:150])
            return None
    log.error("Telegram tidak bisa dihubungi setelah 3 percobaan: %s", str(err)[:150])
    return None


def send_telegram(text: str, reply_to: int | None = None) -> int | None:
    """Kirim pesan. Mengembalikan message_id (atau None jika gagal)."""
    token, chat = _creds()
    if not token or not chat:
        return None
    payload = {"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if reply_to:
        payload["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
    r = _post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=20)
    if r is None:
        return None
    if not r.ok and r.status_code == 400 and "parse entities" in r.text:
        # format HTML ditolak (mis. karakter "<" di teks): kirim ulang sebagai teks biasa agar tidak hilang
        log.warning("Telegram menolak format HTML (%s); dikirim ulang sebagai teks biasa", r.text[:120])
        payload.pop("parse_mode", None)
        payload["text"] = html.unescape(re.sub(r"</?(b|i|u|s|code|pre|a)( [^>]*)?>", "", text))
        r = _post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=20)
        if r is None:
            return None
    if not r.ok:
        log.error("Telegram error %s: %s", r.status_code, r.text[:200])
        return None
    try:
        return r.json().get("result", {}).get("message_id") or -1
    except Exception:
        return -1


def send_telegram_photo(png: bytes, caption: str, reply_to: int | None = None) -> int | None:
    """Kirim gambar chart. Mengembalikan message_id (untuk dibalas dengan analisis lengkap)."""
    token, chat = _creds()
    if not token or not chat:
        return None
    data = {"chat_id": chat, "caption": caption[:1024], "parse_mode": "HTML"}
    if reply_to:
        data["reply_parameters"] = json.dumps({"message_id": reply_to, "allow_sending_without_reply": True})
    r = _post(f"https://api.telegram.org/bot{token}/sendPhoto", data=data,
              files={"photo": ("chart.png", png, "image/png")}, timeout=60)
    if r is None:
        return None
    if not r.ok:
        log.error("Telegram foto error %s: %s", r.status_code, r.text[:200])
        return None
    return r.json().get("result", {}).get("message_id")


def photo_caption(sig: dict, cand: dict) -> str:
    a, t = cand["asset"], cand["tech"]
    high = sig["conviction"] == "high"
    bull = sig.get("direction") == "bullish"
    icon = ("🟢🟢" if high else "🟢") if bull else ("🔴🔴" if high else "🔴")
    action = action_label(sig["conviction"], sig.get("direction"))
    cf = sig.get("confluence") or {}
    warn = "\n⚠️ <b>Eksposur tinggi</b>: banyak posisi searah masih terbuka" if sig.get("exposure_warn") else ""
    return (f"{icon} <b>{action}</b> · <b>{html.escape(a.symbol)}</b> · {_fmt_price(t.get('price'), a.market)} "
            f"({(t.get('change_pct') or 0):+.2f}%)\n🧭 Pilar {cf.get('ok', 0)}/{cf.get('total', 0)} ✅ · "
            f"⭐ wajib {cf.get('key_ok', 0)}/{cf.get('key_total', 0)}{_plan_line(sig.get('plan'))}{warn}"
            f"\n⬇️ Analisis lengkap di bawah")


def _plan_line(plan: dict | None) -> str:
    if not plan:
        return ""
    from .fmt import price
    _f = lambda v: price(v, "." if plan.get("market") == "idx" else ",")
    if plan.get("exit") == "trail":
        return (f"\n▶️ Entry {_f(plan['entry'])} · 🛑 SL {_f(plan['sl'])} · 🎯 TP1 {_f(plan['tps'][0]['price'])} "
                f"(ambil 1/3) · sisa trailing {plan.get('trail_atr', 4):g}x ATR")
    tps = " · ".join(f"TP{i} {_f(tp['price'])}" for i, tp in enumerate(plan["tps"], 1))
    return f"\n▶️ Entry {_f(plan['entry'])} · 🛑 SL {_f(plan['sl'])} · {tps}"

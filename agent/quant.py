"""Pengaman ala quant untuk strategi v3 (sinyal trailing):

1. Risiko per trade tetap kecil (`quant.risk_pct`, default 0,25% modal) sampai hasil live cukup banyak.
2. Batas risiko portofolio (`quant.max_portfolio_risk_pct`): jumlah risiko semua posisi v3 yang SL-nya
   belum di entry. Sinyal baru ditahan bila batas terlampaui (mencegah banyak posisi searah kena bersamaan).
3. Kill switch per pasar (`quant.kill_switch_r`): bila total 50 trade live terakhir (dalam R) lebih buruk dari
   periode 50-trade terburuk dalam 15 tahun backtest, pasar itu berhenti mengirim sinyal sampai ditinjau. Untuk melanjutkan: isi
   `quant.reset_after: "YYYY-MM-DD"` (trade sebelum tanggal itu tidak dihitung lagi).
"""
from __future__ import annotations

from datetime import datetime, timezone

from .report import trade_r

MK = {"crypto": "crypto BUY", "crypto_short": "crypto SELL", "us": "saham AS", "idx": "IDX", "commodity": "komoditas"}


def _mkey(t: dict) -> str:
    """Kelompok kill switch: SELL crypto dinilai terpisah (eksperimen, sampel kecil)."""
    m = t.get("market")
    return "crypto_short" if (m == "crypto" and t.get("direction") == "bearish") else m


def qcfg(cfg: dict) -> dict:
    return {"risk_pct": 0.25, "max_portfolio_risk_pct": 2.5,
            "kill_switch_r": {"crypto": 10, "crypto_short": 6, "us": 38, "commodity": 15, "idx": 15},
            "kill_switch_window": 50,
            "reset_after": None,
            **(cfg.get("quant") or {})}


def risk_pct(cfg: dict) -> float:
    return float(qcfg(cfg)["risk_pct"])


def _v3(t: dict) -> bool:
    return t.get("exit") == "trail"


def heat(book_data: dict) -> tuple[float, int]:
    """(% modal yang masih berisiko, jumlah posisi berisiko) dari posisi v3 yang SL-nya belum di/lewat entry."""
    tot, n = 0.0, 0
    for t in book_data.get("open", []):
        if not _v3(t):
            continue
        sg = 1 if t["direction"] == "bullish" else -1
        if sg * (t["sl"] - t["entry"]) >= 0:
            continue    # sudah bebas risiko
        tot += float(t.get("risk_pct") or 0.25)
        n += 1
    return tot, n


def drawdown(book_data: dict, cfg: dict) -> dict:
    """Per pasar: {'n', 'sum_r', 'dd_r', 'limit', 'paused'} dari trade v3 yang sudah selesai."""
    q = qcfg(cfg)
    since = q.get("reset_after")
    since_ms = (datetime.fromisoformat(str(since)).replace(tzinfo=timezone.utc).timestamp() * 1000) if since else 0
    out = {}
    rows = sorted((t for t in book_data.get("closed", []) if _v3(t) and (t.get("sent_ms") or 0) >= since_ms),
                  key=lambda t: t.get("closed_ms") or 0)
    for t in rows:
        r = trade_r(t)
        if r is None:
            continue
        m = _mkey(t)
        st = out.setdefault(m, {"n": 0, "sum_r": 0.0, "peak": 0.0, "dd_r": 0.0})
        st["n"] += 1
        st["sum_r"] += r
        st["peak"] = max(st["peak"], st["sum_r"])
        st["dd_r"] = max(st["dd_r"], st["peak"] - st["sum_r"])
    lim, w = q["kill_switch_r"], int(q.get("kill_switch_window", 50))
    recent: dict = {}
    for t in rows:
        r = trade_r(t)
        if r is not None:
            recent.setdefault(_mkey(t), []).append(r)
    for m, st in out.items():
        st["limit"] = float(lim.get(m, 20)) if isinstance(lim, dict) else float(lim)
        st["recent_r"] = sum(recent.get(m, [])[-w:])
        st["window"] = w
        # jeda bila total N trade terakhir lebih buruk dari periode N-trade terburuk selama 15 tahun backtest
        st["paused"] = st["recent_r"] <= -st["limit"]
    return out


def paused(book_data: dict, cfg: dict) -> dict:
    return {m: st for m, st in drawdown(book_data, cfg).items() if st["paused"]}


def section(book_data: dict, cfg: dict) -> str:
    import html
    q = qcfg(cfg)
    h, n = heat(book_data)
    L = ["🛡 <b>Pengaman quant</b>",
         f"• Risiko per trade {q['risk_pct']:g}% · risiko terbuka sekarang {h:.2f}% dari maks "
         f"{q['max_portfolio_risk_pct']:g}% ({n} posisi belum bebas risiko)"]
    dd = drawdown(book_data, cfg)
    if not dd:
        L.append("• Belum ada trade strategi v3 yang selesai.")
    for m, st in sorted(dd.items()):
        L.append(f"• {html.escape(MK.get(m, m))}: {st['n']} trade, total {st['sum_r']:+.1f}R, {min(st['n'], st['window'])} "
                 f"trade terakhir {st['recent_r']:+.1f}R / batas -{st['limit']:g}R"
                 + (" → ⛔ <b>DIJEDA</b>" if st["paused"] else " ✅"))
    return "\n".join(L)

"""Penyesuaian otomatis (bot belajar dari hasilnya sendiri).

Setiap minggu (bersama laporan kinerja) bot membandingkan:
  * sinyal yang DIKIRIM  (state/trades.json)  -> apakah suatu kelonggaran justru menghasilkan kerugian?
  * sinyal BAYANGAN      (state/shadow.json)  -> apakah suatu filter membuang setup yang ternyata menang?
lalu menggeser setelan SATU langkah ke arah yang lebih baik. Semua setelan punya batas aman (tidak bisa
lari tanpa batas), tiap setelan paling cepat diubah lagi setelah `cooldown_days`, dan perubahan hanya
dilakukan bila sampelnya cukup (`min_trades`). Hasil disimpan di state/tuning.json dan dilaporkan ke Telegram.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .report import trade_r

log = logging.getLogger(__name__)
WIB = timezone(timedelta(hours=7))
PATH = Path("state/tuning.json")

# setelan -> (batas bawah, batas atas, langkah, label)
KNOBS = {
    "filters.max_extension_atr": (2.5, 5.0, 0.5, "batas anti-chase (x ATR dari MA20)"),
    "news.min_score": (1.0, 3.0, 0.5, "skor berita minimum (Katalis)"),
    "smart_money.veto_min_signals": (1, 3, 1, "tanda smart money berlawanan untuk veto"),
    "pillars.mandatory_missing_ok": (0, 1, 1, "pilar wajib boleh netral (MODERATE)"),
    "pillars.moderate_min_ok": (4, 5, 1, "minimal pilar ✅ untuk MODERATE"),
    "trade_plan.max_sl_pct.crypto": (12, 20, 2, "batas SL crypto (%)"),
    "trade_plan.max_sl_pct.us": (6, 12, 1, "batas SL saham AS (%)"),
    "trade_plan.max_sl_pct.idx": (6, 12, 1, "batas SL saham IDX (%)"),
    "trade_plan.max_sl_pct.commodity": (5, 10, 1, "batas SL komoditas (%)"),
}
DEFAULTS = {"filters.max_extension_atr": 2.5, "news.min_score": 2.0, "smart_money.veto_min_signals": 2,
            "pillars.mandatory_missing_ok": 0, "pillars.moderate_min_ok": 4}


def _get(cfg: dict, path: str):
    cur = cfg
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return DEFAULTS.get(path)
        cur = cur[k]
    return cur


def _set(cfg: dict, path: str, val) -> None:
    keys = path.split(".")
    cur = cfg
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = val


def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {"values": {}, "history": []}


def apply(cfg: dict, path: Path = PATH) -> dict:
    """Terapkan setelan hasil belajar di atas config.yaml (dalam batas aman)."""
    if not cfg.get("tuning", {}).get("enabled", True):
        return {}
    st = load(path)
    used = {}
    for k, v in (st.get("values") or {}).items():
        if k not in KNOBS:
            continue
        lo, hi, *_ = KNOBS[k]
        v = min(hi, max(lo, v))
        if _get(cfg, k) != v:
            used[k] = (_get(cfg, k), v)
        _set(cfg, k, v)
    if used:
        log.info("Setelan hasil belajar aktif: %s",
                 ", ".join(f"{k} {a}→{b}" for k, (a, b) in used.items()))
    return used


def _stats(rs: list[float]) -> tuple[int, float, float]:
    if not rs:
        return 0, 0.0, 0.0
    return len(rs), sum(rs) / len(rs), sum(r > 0 for r in rs) / len(rs)


def _closed(data: dict, since_ms: float) -> list[tuple[dict, float]]:
    out = []
    for t in (data or {}).get("closed", []):
        if (t.get("closed_ms") or 0) < since_ms:
            continue
        r = trade_r(t)
        if r is not None:
            out.append((t, r))
    return out


def learn(real: dict, shadow: dict, cfg: dict, now: datetime | None = None, path: Path = PATH) -> list[str]:
    """Satu putaran belajar. Mengembalikan daftar kalimat perubahan / temuan (untuk laporan)."""
    tc = cfg.get("tuning", {})
    if not tc.get("enabled", True):
        return ["Penyesuaian otomatis dimatikan (tuning.enabled: false)."]
    now = now or datetime.now(WIB)
    since = (now - timedelta(days=int(tc.get("lookback_days", 45)))).timestamp() * 1000
    n_min = int(tc.get("min_trades", 8))
    relax_r, tight_r = float(tc.get("relax_avg_r", 0.3)), float(tc.get("tighten_avg_r", -0.3))
    cool = timedelta(days=int(tc.get("cooldown_days", 14)))
    st = load(path)
    st.setdefault("values", {})
    st.setdefault("history", [])
    last = {h["knob"]: h["date"] for h in st["history"]}
    R, S = _closed(real, since), _closed(shadow, since)
    notes, changes = [], []

    # Pagar anti-overfit: maksimal 1 perubahan parameter per minggu (bukan per putaran belajar).
    max_per_week = int(tc.get("max_changes_per_week", 1))
    recent_changes = [h for h in st["history"]
                      if now - datetime.fromisoformat(h["date"]) < timedelta(days=7)]

    def move(knob: str, direction: int, why: str, n: int, avg: float, wr: float) -> None:
        lo, hi, step, label = KNOBS[knob]
        if len(changes) + len(recent_changes) >= max_per_week:
            notes.append(f"{label}: ada bukti ({why}) tapi kuota {max_per_week} perubahan/minggu sudah terpakai; "
                         "tunggu minggu depan agar hasil perubahan sebelumnya teramati (walk-forward)")
            return
        if knob in last and now - datetime.fromisoformat(last[knob]) < cool:
            notes.append(f"{label}: ada bukti ({why}) tapi baru diubah, tunggu jeda {cool.days} hari")
            return
        cur = _get(cfg, knob)
        if cur is None:
            return
        new = min(hi, max(lo, round(cur + direction * step, 2)))
        if new == cur:
            return
        st["values"][knob] = new
        _set(cfg, knob, new)
        msg = f"{label}: {cur:g} → {new:g} ({why}; {n} trade, rata {avg:+.2f}R, menang {wr * 100:.0f}%)"
        st["history"].append({"date": now.isoformat(), "knob": knob, "from": cur, "to": new, "why": why,
                              "n": n, "avg_r": round(avg, 3), "win": round(wr, 3)})
        changes.append(msg)
        last[knob] = now.isoformat()

    def shadow_by(prefix: str, market: str | None = None) -> list[float]:
        return [r for t, r in S if (t.get("shadow_reason") or "").startswith(prefix)
                and (market is None or t.get("market") == market)]

    # 1) anti-chase
    n, avg, wr = _stats(shadow_by("veto: harga sudah lari"))
    if n >= n_min and avg >= relax_r and wr >= 0.5:
        move("filters.max_extension_atr", +1, "setup yang diblokir anti-chase ternyata menang", n, avg, wr)
    lim = _get(cfg, "filters.max_extension_atr") or 3.5
    rs = [r for t, r in R if abs(((t.get("journal") or {}).get("filters") or {}).get("ext_atr") or 0) >= lim - 1.0]
    n, avg, wr = _stats(rs)
    if n >= n_min and avg <= tight_r:
        move("filters.max_extension_atr", -1, "sinyal yang masuk saat harga sudah jauh dari MA20 merugi", n, avg, wr)

    # 2) berita / Katalis
    n, avg, wr = _stats(shadow_by("pilar Katalis"))
    if n >= n_min and avg >= relax_r and wr >= 0.5:
        move("news.min_score", -1, "setup tanpa berita kuat ternyata menang", n, avg, wr)
    n, avg, wr = _stats([r for t, r in R if ((t.get("journal") or {}).get("pillars") or {}).get("Katalis") is True])
    if n >= n_min and avg <= tight_r:
        move("news.min_score", +1, "sinyal dengan Katalis ✅ justru merugi (berita terlalu lemah)", n, avg, wr)

    # 3) smart money
    n, avg, wr = _stats(shadow_by("veto: smart money"))
    if n >= n_min and avg >= relax_r and wr >= 0.5:
        move("smart_money.veto_min_signals", +1, "setup yang diveto smart money ternyata menang", n, avg, wr)
    n, avg, wr = _stats([r for t, r in R if ((t.get("journal") or {}).get("sub") or {}).get("Smart money") is None
                         and (t.get("journal") or {}).get("sub")])
    if n >= n_min and avg <= tight_r:
        move("smart_money.veto_min_signals", -1, "sinyal dengan smart money netral merugi", n, avg, wr)

    # 4) pilar wajib boleh netral
    mand = ("pilar Tren", "pilar Aliran uang", "pilar On-chain", "pilar Katalis")
    n, avg, wr = _stats([r for t, r in R if (t.get("journal") or {}).get("missing_mandatory")])
    if n >= n_min and avg <= tight_r + 0.1:
        move("pillars.mandatory_missing_ok", -1, "sinyal dengan pilar wajib netral merugi", n, avg, wr)
    n, avg, wr = _stats([r for t, r in S if (t.get("shadow_reason") or "").startswith(mand)
                         and (t.get("shadow_reason") or "").endswith("➖")])
    if n >= n_min and avg >= relax_r and wr >= 0.5:
        move("pillars.mandatory_missing_ok", +1, "setup dengan satu pilar wajib netral ternyata menang", n, avg, wr)

    # 5) ambang jumlah pilar MODERATE
    n, avg, wr = _stats([r for t, r in R if t.get("conviction") == "low"])
    if n >= max(15, n_min) and avg <= tight_r:
        move("pillars.moderate_min_ok", +1, "sinyal MODERATE secara keseluruhan merugi", n, avg, wr)
    elif _get(cfg, "pillars.moderate_min_ok") == 5:
        n, avg, wr = _stats(shadow_by("pilar "))
        if n >= max(10, n_min) and avg >= relax_r and wr >= 0.5:
            move("pillars.moderate_min_ok", -1, "setup yang kurang satu pilar ternyata menang", n, avg, wr)

    # 6) batas SL per pasar
    for m in ("crypto", "us", "idx", "commodity"):
        knob = f"trade_plan.max_sl_pct.{m}"
        n, avg, wr = _stats(shadow_by("SL terlalu lebar", m))
        if n >= n_min and avg >= relax_r and wr >= 0.5:
            move(knob, +1, "setup dengan SL lebar ternyata menang", n, avg, wr)
        cap = _get(cfg, knob)
        if cap:
            rs = [r for t, r in R if t.get("market") == m
                  and abs((t.get("journal") or {}).get("sl_pct") or 0) >= 0.8 * cap]
            n, avg, wr = _stats(rs)
            if n >= n_min and avg <= tight_r:
                move(knob, -1, "sinyal dengan SL mendekati batas merugi", n, avg, wr)

    # 7) evaluasi SKIP: >40% SKIP ternyata untung (7 hari) = filter terlalu ketat -> longgarkan satu tingkat.
    try:
        from .skip_log import summary as _skip_summary
        sk = _skip_summary()
        relax_pct = float(tc.get("skip_profitable_relax_pct", 40))
        if sk["n_7d"] >= max(20, n_min) and (sk["profitable_7d_pct"] or 0) > relax_pct:
            move("pillars.moderate_min_ok", -1,
                 f"{sk['profitable_7d_pct']:.0f}% SKIP ternyata untung setelah 7 hari (filter terlalu ketat)",
                 sk["n_7d"], (sk["avg_7d_pct"] or 0) / 100, sk["profitable_7d_pct"] / 100)
    except Exception as e:
        log.warning("Evaluasi SKIP untuk tuning gagal: %s", e)

    st["last_run"] = now.isoformat()
    st["history"] = st["history"][-200:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(st, indent=1, ensure_ascii=False))
    if not changes:
        notes.insert(0, f"Belum ada setelan yang diubah: perlu minimal {n_min} trade selesai per kelompok "
                        f"({len(R)} sinyal & {len(S)} sinyal bayangan selesai dalam "
                        f"{int(tc.get('lookback_days', 45))} hari).")
    for c in changes:
        log.info("BELAJAR: %s", c)
    return changes + notes


def section(lines: list[str]) -> str:
    import html
    out = ["🧠 <b>Penyesuaian otomatis</b> (bot belajar dari hasil sinyal asli & bayangan)"]
    out += [f"• {html.escape(x)}" for x in lines] or ["• -"]
    return "\n".join(out)

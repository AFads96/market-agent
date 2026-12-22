"""Catatan semua kandidat SKIP + evaluasi 24 jam / 7 hari, dan riwayat sinyal per hari.

Sinyal bayangan (shadow.json) hanya melacak setup nyaris-lolos dengan TP/SL penuh.
Modul ini mencatat SEMUA SKIP (harga + alasan + skor) agar terlihat apakah filter
terlalu ketat: bila >40% SKIP ternyata bergerak searah (untung) setelah 7 hari,
threshold layak dilonggarkan satu tingkat (dijalankan tuning, maks. 1 perubahan/minggu).

Evaluasi memakai harga kandidat pada putaran berikutnya yang memuat simbol itu;
catatan yang tidak pernah teramati lagi kedaluwarsa setelah 14 hari (tidak dihitung).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

PATH = Path("state/skips.json")
RUN_PATH = Path("state/run_history.json")
MAX_RECORDS = 3000


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {"records": []}


def record(signals: list[dict], by_sym: dict, path: Path = PATH, now_ms: int | None = None) -> int:
    """Simpan kandidat SKIP putaran ini (dedupe: simbol+arah yang sama maksimal 1x per hari)."""
    now_ms = now_ms or int(time.time() * 1000)
    day = now_ms // 86_400_000
    data = _load(path)
    seen = {(r["symbol"], r["direction"], r["ts_ms"] // 86_400_000) for r in data["records"]}
    added = 0
    for s in signals:
        if s.get("conviction") != "skip" or s.get("direction") not in ("bullish", "bearish"):
            continue
        cand = by_sym.get(s.get("symbol"))
        if not cand:
            continue
        key = (s["symbol"], s["direction"], day)
        if key in seen:
            continue
        seen.add(key)
        cf = s.get("confluence") or {}
        reasons = list(cf.get("veto") or [])
        if not reasons:
            weak = [n for n, ok, _t, _k in cf.get("checks", []) if ok is not True]
            reasons = ["pilar belum cukup: " + ", ".join(weak[:3])] if weak else ["skor/kelas belum cukup"]
        data["records"].append({
            "ts_ms": now_ms, "symbol": s["symbol"], "direction": s["direction"],
            "market": cand["asset"].market, "price": cand["tech"].get("price"),
            "score": cf.get("score"), "reasons": reasons,
            "eval_24h_pct": None, "eval_7d_pct": None,
        })
        added += 1
    data["records"] = data["records"][-MAX_RECORDS:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1))
    return added


def evaluate(by_sym: dict, path: Path = PATH, now_ms: int | None = None) -> dict:
    """Isi eval_24h_pct / eval_7d_pct dari harga kandidat putaran ini. Kembalikan ringkasan 7 hari."""
    now_ms = now_ms or int(time.time() * 1000)
    data = _load(path)
    keep = []
    for r in data["records"]:
        age_h = (now_ms - r["ts_ms"]) / 3_600_000
        cand = by_sym.get(r["symbol"])
        price = cand["tech"].get("price") if cand else None
        if price and r.get("price"):
            move = (price / r["price"] - 1) * 100
            if r["direction"] == "bearish":
                move = -move
            if age_h >= 24 and r["eval_24h_pct"] is None:
                r["eval_24h_pct"] = round(move, 2)
            if age_h >= 24 * 7 and r["eval_7d_pct"] is None:
                r["eval_7d_pct"] = round(move, 2)
        if age_h <= 24 * 14 or r["eval_7d_pct"] is not None:
            keep.append(r)
    data["records"] = keep[-MAX_RECORDS:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1))
    return summary(data)


def summary(data: dict | None = None, path: Path = PATH) -> dict:
    data = data if data is not None else _load(path)
    ev7 = [r["eval_7d_pct"] for r in data["records"] if r.get("eval_7d_pct") is not None]
    ev24 = [r["eval_24h_pct"] for r in data["records"] if r.get("eval_24h_pct") is not None]
    return {
        "n_records": len(data["records"]),
        "n_24h": len(ev24), "profitable_24h_pct": round(100 * sum(v > 0 for v in ev24) / len(ev24), 1) if ev24 else None,
        "n_7d": len(ev7), "profitable_7d_pct": round(100 * sum(v > 0 for v in ev7) / len(ev7), 1) if ev7 else None,
        "avg_7d_pct": round(sum(ev7) / len(ev7), 2) if ev7 else None,
    }


def note_run(n_signals: int, path: Path = RUN_PATH, now_ms: int | None = None) -> int:
    """Catat jumlah sinyal hari ini; kembalikan rentetan hari berturut-turut tanpa sinyal (termasuk hari ini)."""
    now_ms = now_ms or int(time.time() * 1000)
    day = now_ms // 86_400_000
    data = _load(path)
    days = {int(k): v for k, v in (data.get("days") or {}).items()}
    days[day] = max(days.get(day, 0), int(n_signals))
    days = {k: v for k, v in days.items() if k >= day - 30}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"days": {str(k): v for k, v in sorted(days.items())}}, indent=1))
    streak = 0
    d = day
    while days.get(d, 0) == 0 and d in days:
        streak += 1
        d -= 1
    return streak

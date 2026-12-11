"""Gabungkan state dari putaran ini dengan state terbaru di GitHub (tanpa konflik git).

Dipakai oleh langkah "Save alert state" di workflow:
    python -m agent.state_merge <folder_state_putaran_ini> <folder_state_repo>

Aturan penggabungan (per posisi, bukan per baris teks):
  * trades.json: posisi dicocokkan dengan id.
      - sudah ditutup di salah satu sisi  -> versi tertutup (penutupan paling awal = yang pertama terjadi)
      - masih terbuka di kedua sisi       -> versi yang lebih "maju": TP lebih banyak tercapai,
                                             lalu pengecekan terakhir (checked_ms) paling baru
      - meta (mis. tanggal laporan terakhir) digabung, nilai terbaru menang
  * alerts.json (cooldown): per simbol, catatan dengan waktu (ts) paling baru menang.
Hasil ditulis ke folder state repo.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        return {}


def _progress(t: dict) -> tuple:
    return (sum(bool(h) for h in t.get("hit", [])), bool(t.get("filled", True)),
            int(t.get("plan_v", 1)), int(t.get("checked_ms") or 0))


def merge_trades(ours: dict, theirs: dict) -> dict:
    o_open = {t["id"]: t for t in ours.get("open", [])}
    t_open = {t["id"]: t for t in theirs.get("open", [])}
    o_closed = {t["id"]: t for t in ours.get("closed", [])}
    t_closed = {t["id"]: t for t in theirs.get("closed", [])}

    closed: dict[str, dict] = {}
    for tid in set(o_closed) | set(t_closed):
        a, b = o_closed.get(tid), t_closed.get(tid)
        if a and b:
            closed[tid] = a if (a.get("closed_ms") or 0) <= (b.get("closed_ms") or 0) else b
        else:
            closed[tid] = a or b

    opened: dict[str, dict] = {}
    for tid in set(o_open) | set(t_open):
        if tid in closed:
            continue
        a, b = o_open.get(tid), t_open.get(tid)
        if a and b:
            opened[tid] = a if _progress(a) >= _progress(b) else b
        else:
            opened[tid] = a or b

    order = [t["id"] for t in theirs.get("open", [])] + [t["id"] for t in ours.get("open", [])]
    seen, open_list = set(), []
    for tid in order:
        if tid in opened and tid not in seen:
            open_list.append(opened[tid])
            seen.add(tid)
    # posisi ganda (simbol & arah sama, dikirim < 3 jam satu sama lain) -> pertahankan yang pertama
    first: dict = {}
    for tr in sorted(open_list, key=lambda x: x.get("sent_ms") or 0):
        k = (tr.get("symbol"), tr.get("direction"))
        f = first.get(k)
        if f is None or abs((tr.get("sent_ms") or 0) - (f.get("sent_ms") or 0)) >= 3 * 3600 * 1000:
            first.setdefault(k, tr)
            tr["_keep"] = True
    open_list = [tr for tr in open_list if tr.pop("_keep", False)]

    # urutan stabil: ikuti urutan di repo, lalu tambahan dari putaran ini (tanpa perubahan acak tiap putaran)
    c_order = [t["id"] for t in theirs.get("closed", [])] + [t["id"] for t in ours.get("closed", [])]
    c_seen, c_list = set(), []
    for tid in c_order:
        if tid in closed and tid not in c_seen:
            c_list.append(closed[tid])
            c_seen.add(tid)
    closed_list = sorted(c_list, key=lambda t: t.get("closed_ms") or 0)[-1000:]   # sort Python stabil

    meta = dict(theirs.get("meta") or {})
    for k, v in (ours.get("meta") or {}).items():
        if k not in meta or str(v) > str(meta[k]):
            meta[k] = v
    out = {"open": open_list, "closed": closed_list}
    if meta:
        out["meta"] = meta
    for k in set(ours) | set(theirs):          # kunci lain (jika ada) dipertahankan
        if k not in out:
            out[k] = ours.get(k, theirs.get(k))
    return out


def merge_alerts(ours: dict, theirs: dict) -> dict:
    out = dict(theirs)
    for sym, rec in ours.items():
        if sym not in out or (rec.get("ts") or 0) >= (out[sym].get("ts") or 0):
            out[sym] = rec
    return out


def main(ours_dir: str, repo_dir: str) -> None:
    o, r = Path(ours_dir), Path(repo_dir)
    r.mkdir(parents=True, exist_ok=True)
    for name, fn, kw in (("trades.json", merge_trades, {"indent": 1}),
                         ("shadow.json", merge_trades, {"indent": 1}),
                         ("alerts.json", merge_alerts, {"indent": 1, "sort_keys": True})):
        a, b = _load(o / name), _load(r / name)
        if not a and not b:
            continue
        merged = fn(a, b) if (a and b) else (a or b)
        (r / name).write_text(json.dumps(merged, **kw))
        print(f"state_merge: {name} digabung"
              + (f" (terbuka {len(merged.get('open', []))}, tertutup {len(merged.get('closed', []))})"
                 if name != "alerts.json" else f" ({len(merged)} simbol)"))
    # file state lain: versi putaran ini
    for p in o.glob("*"):
        if p.is_file() and p.name not in ("trades.json", "shadow.json", "alerts.json"):
            (r / p.name).write_bytes(p.read_bytes())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

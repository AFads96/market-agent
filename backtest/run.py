"""Jalankan seluruh backtest:  python -m backtest.run   (di GitHub Actions: workflow "backtest").

Walk-forward: varian dipilih HANYA dari data IN-SAMPLE (sampai IS_END), lalu dinilai di OUT-OF-SAMPLE
(sesudah IS_END) yang tidak pernah dipakai untuk memilih. Varian dianggap "terbukti" hanya jika
OOS juga positif dengan sampel cukup. Hasil: backtest/REPORT.md, backtest/results.json, backtest/trades_top.csv
"""
from __future__ import annotations

import argparse
import itertools
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import data as D
from . import engine as E

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("backtest")

IS_END = pd.Timestamp("2025-06-30")
OUT = Path("backtest")
FAMILIES = ["core", "breakout", "pullback"]
EXITS = ["live", "trail", "hybrid"]
SLS = {"core": ["struct", 2.0, 3.0], "breakout": [1.5, 2.0, 3.0], "pullback": [1.5, 2.0, 3.0]}
SIDES = ["both", "long"]
REGIMES = ["off", "on"]
MIN_N_IS, MIN_N_OOS = 80, 30


def prepare(data: dict) -> list[tuple[str, str, pd.DataFrame]]:
    assets = []
    for market in ("crypto", "us", "idx", "commodity"):
        bench = data["bench"].get(market) if market != "commodity" else None
        for sym, df in (data.get(market) or {}).items():
            if df is None or len(df) < 260:
                continue
            assets.append((sym, market, E.indicators(df, bench)))
    log.info("Aset siap: %d (%s)", len(assets), ", ".join(
        f"{m} {sum(a[1] == m for a in assets)}" for m in ("crypto", "us", "idx", "commodity")))
    return assets


def run_variant(assets, fam, ex, sl, side, reg) -> list[E.Trade]:
    trades = []
    for sym, market, x in assets:
        lg, sh = E.signals(x, fam, market)
        if reg == "on":
            ok_l, ok_s = E.regime_ok(x, market)
            lg, sh = lg & ok_l, sh & ok_s
        if side == "long":
            sh = sh & False
        trades += E.simulate(sym, market, x, lg, sh, ex, sl)
    return trades


LIVE_V3 = {"us": ["core|trail|sl=struct|long|rezim=on"],
           "commodity": ["core|trail|sl=struct|long|rezim=off"],
           "crypto": ["core|trail|sl=3.0|both|rezim=off", "breakout|trail|sl=3.0|both|rezim=off"]}
BASELINE = "core|live|sl=struct|both|rezim=off"


def walk_forward(results, keep, first_year=2013, min_is=40) -> dict:
    """Walk-forward berjangkar per pasar: tiap tahun Y, pilih varian terbaik HANYA dari trade sebelum 1 Jan Y,
    lalu catat hasilnya di tahun Y. Gabungan tahun-tahun itu = kinerja out-of-sample yang jujur."""
    out = {}
    years = sorted({t.t_in.year for tr in keep.values() for t in tr})
    for m in ("crypto", "us", "idx", "commodity"):
        series, picks = [], []
        for y in years:
            if y < first_year:
                continue
            cut = pd.Timestamp(f"{y}-01-01")
            best, best_key = None, None
            for name, tr in keep.items():
                past = [t for t in tr if t.market == m and t.t_in < cut]
                if len(past) < min_is:
                    continue
                s = E.stats(past)
                key = (s["avg_r"], s["sum_r"])
                if best_key is None or key > best_key:
                    best, best_key = name, key
            if best is None:
                continue
            nxt = [t for t in keep[best] if t.market == m and t.t_in.year == y]
            series += nxt
            picks.append({"year": y, "variant": best, **E.stats(nxt)})
        out[m] = {"total": E.stats(series), "years": picks}
    return out


def live_yearly(keep) -> dict:
    """Kinerja per tahun aturan yang dipakai bot live (v3) dan strategi lama (pembanding)."""
    res = {}
    for m, names in LIVE_V3.items():
        tr = [t for n in names for t in keep.get(n, []) if t.market == m]
        res[f"v3 {m}"] = {"total": E.stats(tr), "years": E.by(tr, lambda t: t.t_in.year)}
        b = [t for t in keep.get(BASELINE, []) if t.market == m]
        res[f"lama {m}"] = {"total": E.stats(b), "years": E.by(b, lambda t: t.t_in.year)}
    return res


def _f2(s: dict) -> str:
    if not s or not s.get("n"):
        return "0 trade"
    return (f"{s['n']} trade, menang {s['win']:.0f}%, rata {s['avg_r']:+.2f}R, t {s.get('t')}, "
            f"PF {s.get('pf')}, DD {s['max_dd_r']:.0f}R")


def report_wf(wf, live) -> str:
    L = ["# Walk-forward (uji paling jujur)", "",
         "Tiap tahun, varian dipilih hanya dari data sebelum tahun itu, lalu dinilai di tahun itu. "
         "t ≥ 2 = kemungkinan nyata; t ≥ 3 = kuat walau sudah menguji banyak varian.", "",
         "| Pasar | Gabungan out-of-sample |", "|---|---|"]
    for m, v in wf.items():
        L.append(f"| {m} | {_f2(v['total'])} |")
    for m, v in wf.items():
        if v["years"]:
            L += ["", f"**{m}** per tahun: " + "; ".join(
                f"{p['year']}: {p.get('sum_r', 0):+.0f}R/{p.get('n', 0)} (`{p['variant']}`)" for p in v["years"])]
    L += ["", "## Aturan bot live (v3) vs strategi lama, per tahun", "", "| Aturan | Semua tahun | Per tahun (R) |",
          "|---|---|---|"]
    for k, v in live.items():
        yrs = "; ".join(f"{y}: {s['sum_r']:+.0f}" for y, s in v["years"].items())
        L.append(f"| {k} | {_f2(v['total'])} | {yrs} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--crypto", type=int, default=70)
    ap.add_argument("--export-only", action="store_true", help="hanya ekspor jalur sinyal (tanpa 108 varian)")
    args = ap.parse_args()
    t0 = time.time()
    data = D.load_all(args.crypto, use_cache=not args.no_cache)
    assets = prepare(data)
    from .export import export
    export(assets, str(OUT / "paths.npz"))
    if args.export_only:
        return
    first = min(x.index[200] for _, _, x in assets if len(x) > 200)
    last = max(x.index[-1] for _, _, x in assets)

    results, keep = [], {}
    grid = [(f, e, s, sd, r) for f in FAMILIES for e in EXITS for s in SLS[f] for sd in SIDES for r in REGIMES]
    for k, (fam, ex, sl, side, reg) in enumerate(grid):
        name = f"{fam}|{ex}|sl={sl}|{side}|rezim={reg}"
        tr = run_variant(assets, fam, ex, sl, side, reg)
        is_t = [t for t in tr if t.t_in <= IS_END]
        oos_t = [t for t in tr if t.t_in > IS_END]
        row = {"name": name, "family": fam, "exit": ex, "sl": sl, "side": side, "regime": reg,
               "all": E.stats(tr), "is": E.stats(is_t), "oos": E.stats(oos_t),
               "oos_market": E.by(oos_t, lambda t: t.market),
               "oos_side": E.by(oos_t, lambda t: "BUY" if t.side > 0 else "SELL"),
               "year": E.by(tr, lambda t: t.t_in.year),
               "market": E.by(tr, lambda t: t.market)}
        results.append(row)
        keep[name] = tr
        if (k + 1) % 10 == 0:
            log.info("Varian %d/%d (%.0f dtk)", k + 1, len(grid), time.time() - t0)

    wf = walk_forward(results, keep)
    live = live_yearly(keep)

    # pilih berdasarkan IN-SAMPLE saja
    cand = [r for r in results if r["is"].get("n", 0) >= MIN_N_IS]
    cand.sort(key=lambda r: (r["is"]["avg_r"], r["is"]["sum_r"]), reverse=True)
    top = cand[:12]
    proven = [r for r in top if r["oos"].get("n", 0) >= MIN_N_OOS and r["oos"]["avg_r"] > 0.05
              and (r["oos"].get("pf") or 0) > 1.15]
    baseline = next(r for r in results if r["name"] == "core|live|sl=struct|both|rezim=off")

    # trade detail untuk analisis lanjut: baseline + 12 teratas IS
    rows = []
    for r in [baseline] + top:
        for t in keep[r["name"]]:
            rows.append({"variant": r["name"], "sym": t.sym, "market": t.market, "side": t.side,
                         "t_in": t.t_in.date(), "t_out": t.t_out.date(), "entry": t.entry, "sl": t.sl,
                         "r": round(t.r, 3), "bars": t.bars, "why": t.why})
    pd.DataFrame(rows).to_csv(OUT / "trades_top.csv.gz", index=False, compression="gzip")
    meta = {"generated": datetime.now(timezone.utc).isoformat(), "first_bar": str(first.date()),
            "last_bar": str(last.date()), "is_end": str(IS_END.date()), "assets": {m: sum(a[1] == m for a in assets)
                                                                                     for m in ("crypto", "us", "idx", "commodity")},
            "seconds": round(time.time() - t0)}
    json.dump({"meta": meta, "results": results, "top_is": [r["name"] for r in top],
               "proven": [r["name"] for r in proven], "walk_forward": wf, "live_yearly": live},
              open(OUT / "results.json", "w"), indent=1, default=str)
    (OUT / "REPORT.md").write_text(report_wf(wf, live) + "\n" + report(meta, results, baseline, top, proven))
    log.info("Selesai dalam %.0f detik. Terbukti: %d varian", time.time() - t0, len(proven))


def _fmt(s: dict) -> str:
    if not s or not s.get("n"):
        return "0 trade"
    return (f"{s['n']} trade, menang {s['win']:.0f}%, rata {s['avg_r']:+.2f}R, total {s['sum_r']:+.0f}R, "
            f"PF {s['pf'] if s['pf'] is not None else '-'}, DD maks {s['max_dd_r']:.0f}R")


def report(meta, results, baseline, top, proven) -> str:
    L = ["# Laporan backtest market-agent", "",
         f"Data {meta['first_bar']} s.d. {meta['last_bar']} · aset: " + ", ".join(f"{k} {v}" for k, v in meta["assets"].items()),
         f"In-sample (memilih varian): s.d. {meta['is_end']} · Out-of-sample (menguji): sesudahnya",
         "Satuan R, sudah dipotong biaya. Masuk di harga tutup candle sinyal. Satu posisi per aset.", "",
         "## Strategi bot sekarang (bagian teknikal)", "",
         f"- Semua: {_fmt(baseline['all'])}", f"- In-sample: {_fmt(baseline['is'])}",
         f"- Out-of-sample: {_fmt(baseline['oos'])}", "",
         "## 12 varian terbaik menurut IN-SAMPLE, lalu diuji OUT-OF-SAMPLE", "",
         "| Varian | IS | OOS |", "|---|---|---|"]
    for r in top:
        L.append(f"| `{r['name']}` | {_fmt(r['is'])} | {_fmt(r['oos'])} |")
    L += ["", "## Lolos uji (OOS positif, PF > 1,15, ≥ 30 trade)", ""]
    if proven:
        for r in proven:
            L.append(f"### `{r['name']}`")
            L.append(f"- OOS per pasar: " + "; ".join(f"{k}: {_fmt(v)}" for k, v in r["oos_market"].items()))
            L.append(f"- OOS per arah: " + "; ".join(f"{k}: {_fmt(v)}" for k, v in r["oos_side"].items()))
            L.append(f"- Per tahun: " + "; ".join(f"{k}: {v['sum_r']:+.0f}R ({v['n']})" for k, v in r["year"].items()))
            L.append("")
    else:
        L.append("Tidak ada varian yang lolos. Jangan aktifkan strategi baru; perlu ide masuk/keluar lain.")
    L += ["", "## Semua varian (urut OOS)", "", "| Varian | Semua | OOS |", "|---|---|---|"]
    for r in sorted(results, key=lambda r: r["oos"].get("avg_r", -9), reverse=True):
        L.append(f"| `{r['name']}` | {_fmt(r['all'])} | {_fmt(r['oos'])} |")
    L += ["", "_Catatan: daftar crypto memakai volume hari ini (survivorship bias) sehingga hasil crypto cenderung "
              "terlalu bagus. Berita, on-chain, smart money & funding tidak punya data historis sehingga tidak diuji._"]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()

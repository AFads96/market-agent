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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--crypto", type=int, default=70)
    args = ap.parse_args()
    t0 = time.time()
    data = D.load_all(args.crypto, use_cache=not args.no_cache)
    assets = prepare(data)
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
               "proven": [r["name"] for r in proven]}, open(OUT / "results.json", "w"), indent=1, default=str)
    (OUT / "REPORT.md").write_text(report(meta, results, baseline, top, proven))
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

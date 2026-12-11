"""Data crypto langsung dari exchange (via ccxt): semua pair yang bisa ditradingkan,
harga OHLCV, funding rate, dan Open Interest."""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path

import pandas as pd

from .universe import STABLES, Asset

log = logging.getLogger(__name__)
LEVERAGED = re.compile(r"(UP|DOWN|BULL|BEAR|[235][LS])$")


def _bitget_daily(ex, symbol: str, limit: int):
    """Candle harian Bitget lewat REST publik v2 (spot), tanpa lapisan ccxt."""
    import requests
    try:
        mid = ex.market(symbol)["id"]
    except Exception:
        mid = symbol.replace("/", "").split(":")[0]
    try:
        r = requests.get("https://api.bitget.com/api/v2/spot/market/candles",
                         params={"symbol": mid, "granularity": "1day", "limit": str(limit)}, timeout=20)
        js = r.json()
        rows = [[int(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5])]
                for x in (js.get("data") or [])]
        if rows:
            return sorted(rows), None
        return None, Exception(f"bitget REST: {str(js)[:100]}")
    except Exception as e:
        return None, e


class Venue:
    """Exchange tambahan (spot saja) untuk memperluas daftar koin yang bisa ditradingkan."""

    def __init__(self, ex, name: str, spot: dict):
        self.ex, self.name, self.spot, self.perp = ex, name, spot, {}


def _spot_markets(markets: dict, quotes: set) -> dict:
    out = {}
    for m in markets.values():
        if not m.get("active", True) or m.get("quote") not in quotes or not m.get("spot"):
            continue
        base = (m.get("base") or "").upper()
        if base and base.lower() not in STABLES and not LEVERAGED.search(base):
            out.setdefault(base, m["symbol"])
    return out


def _usd_volume(t: dict) -> float:
    # quoteVolume di sebagian exchange (mis. OKX perpetual) berisi jumlah kontrak,
    # jadi ambil nilai terbesar dari quoteVolume dan baseVolume x harga.
    last = t.get("last") or t.get("close") or 0
    return max(t.get("quoteVolume") or 0, (t.get("baseVolume") or 0) * last)


class CryptoExchange:
    """Membungkus satu exchange ccxt. Coba beberapa exchange berurutan sampai ada yang bisa diakses.
    Exchange utama memberi perpetual (Open Interest, funding, whale). Exchange tambahan (spot) menambah
    koin yang TIDAK ada di exchange utama, supaya lebih banyak koin yang bisa ditradingkan."""

    def __init__(self, cfg: dict):
        import ccxt

        self.cfg = cfg
        self.ex = None
        self.perp = {}      # base -> simbol perpetual (mis. BTC -> BTC/USDT:USDT)
        self.spot = {}      # base -> simbol spot (mis. BTC -> BTC/USDT)
        quotes = set(cfg.get("quotes", ["USDT", "USDC"]))
        for name in cfg["exchanges"]:
            try:
                ex = getattr(ccxt, name)({"enableRateLimit": True, "timeout": 20000})
                markets = ex.load_markets()
            except Exception as e:
                log.warning("Exchange %s tidak bisa diakses (%s), coba berikutnya", name, str(e)[:120])
                continue
            for m in markets.values():
                if not m.get("active", True) or m.get("quote") not in quotes:
                    continue
                base = (m.get("base") or "").upper()
                if not base or base.lower() in STABLES or LEVERAGED.search(base):
                    continue
                if m.get("swap") and m.get("linear"):
                    self.perp.setdefault(base, m["symbol"])
                elif m.get("spot") and cfg.get("include_spot_only", True):
                    self.spot.setdefault(base, m["symbol"])
            if self.perp or self.spot:
                self.ex, self.name = ex, name
                log.info("Exchange crypto: %s (%d perpetual, %d spot)", name, len(self.perp), len(self.spot))
                break
        if not self.ex:
            raise RuntimeError("Tidak ada exchange crypto yang bisa diakses")
        self.extras: list[Venue] = []
        for name in cfg.get("extra_spot_exchanges", []):
            if name == self.name:
                continue
            try:
                ex = getattr(ccxt, name)({"enableRateLimit": True, "timeout": 20000})
                spot = _spot_markets(ex.load_markets(), quotes)
            except Exception as e:
                log.warning("Exchange tambahan %s tidak bisa diakses (%s)", name, str(e)[:100])
                continue
            if spot:
                self.extras.append(Venue(ex, name, spot))
        if self.extras:
            log.info("Exchange tambahan (spot): %s", ", ".join(f"{v.name} {len(v.spot)} pair" for v in self.extras))

    def venue(self, asset: Asset):
        """Exchange tempat data aset ini diambil."""
        for v in self.extras:
            if asset.exchange == v.name:
                return v
        return self

    # ---------- universe ----------
    def assets(self, names: dict[str, str] | None = None) -> list[Asset]:
        """Semua aset yang bisa ditradingkan, disaring berdasarkan volume 24 jam."""
        names = names or {}
        sym_by_base = {b: self.perp.get(b) or self.spot.get(b) for b in set(self.perp) | set(self.spot)}
        vols = {}
        try:
            tickers = {}
            # Ambil ticker spot dan perpetual (beberapa exchange memisahkannya per tipe).
            for kind in ("spot", "swap"):
                try:
                    tickers.update(self.ex.fetch_tickers(params={"type": kind}))
                except Exception:
                    pass
            if not tickers:
                tickers = self.ex.fetch_tickers()

            for base in sym_by_base:
                vols[base] = max(_usd_volume(tickers.get(s) or {})
                                 for s in (self.perp.get(base, ""), self.spot.get(base, "")))
        except Exception as e:
            log.warning("fetch_tickers gagal (%s); filter volume dilewati", e)
        min_vol = self.cfg["min_volume_usd"]
        out = []
        for base, s in sorted(sym_by_base.items()):
            if vols and vols.get(base, 0) < min_vol:
                continue
            nm = names.get(base, "")
            quote = s.split("/")[1].split(":")[0]
            a = Asset(f"{base}/{quote}", s, "crypto", nm, [nm] if nm else [])
            a.base, a.has_perp, a.vol_24h = base, base in self.perp, float(vols.get(base, 0) or 0)
            a.exchange = self.name
            out.append(a)
        n_main, have = len(out), set(sym_by_base)
        # koin tambahan dari exchange lain (yang belum ada di exchange utama)
        for v in self.extras:
            try:
                tk = v.ex.fetch_tickers()
            except Exception as e:
                log.warning("Ticker %s gagal (%s)", v.name, str(e)[:100])
                continue
            picks = []
            for base, s in v.spot.items():
                if base in have:
                    continue
                vol = _usd_volume(tk.get(s) or {})
                if vol >= min_vol:
                    picks.append((vol, base, s))
            cap = int(self.cfg.get("max_extra_per_exchange", 150))
            added = 0
            for vol, base, s in sorted(picks, reverse=True)[:cap]:   # paling likuid dulu
                if base in have:
                    continue
                nm = names.get(base, "")
                quote = s.split("/")[1].split(":")[0]
                a = Asset(f"{base}/{quote}", s, "crypto", nm, [nm] if nm else [])
                a.base, a.has_perp, a.vol_24h, a.exchange = base, False, float(vol), v.name
                out.append(a)
                have.add(base)
                added += 1
            log.info("Crypto tambahan dari %s: %d koin", v.name, added)
        log.info("Crypto likuid (vol 24j >= $%s): %d aset (%s %d + tambahan %d)", f"{min_vol:,.0f}", len(out),
                 self.name, n_main, len(out) - n_main)
        from .tokenized import filter_assets
        return filter_assets(out, names, self.cfg.get("tokenized_stocks", {}))

    # ---------- harga ----------
    def _fetch_daily(self, v, a: Asset, days: int):
        """Candle harian; coba beberapa batas jumlah candle karena tiap exchange berbeda."""
        syms = [v.spot.get(a.base) or a.yf_symbol]       # spot dulu (riwayat lebih panjang), lalu perp
        if a.yf_symbol not in syms:
            syms.append(a.yf_symbol)
        err = None
        if v.name == "bitget":   # endpoint candle Bitget kadang menolak parameter dari ccxt -> REST langsung dulu
            rows, err = _bitget_daily(v.ex, syms[0], min(days, 200))
            if rows:
                return rows, None
        for s in syms:
            for lim in (days, 200, 100, None):
                try:
                    rows = v.ex.fetch_ohlcv(s, "1d", limit=lim) if lim else v.ex.fetch_ohlcv(s, "1d")
                    if rows:
                        return rows, None
                except Exception as e:
                    err = e
        return None, err

    def ohlcv(self, assets: list[Asset], days: int = 300) -> dict[str, pd.DataFrame]:
        data = {}
        fails: dict[str, list] = {}
        for i, a in enumerate(assets):
            v = self.venue(a)
            f = fails.setdefault(v.name, [0, 0, None])     # [gagal, dicoba, contoh error]
            if f[1] >= 10 and f[0] == f[1]:
                f[0] += 1; f[1] += 1                      # exchange ini selalu gagal -> lewati sisanya
                continue
            f[1] += 1
            rows, err = self._fetch_daily(v, a, days)
            if rows:
                df = pd.DataFrame(rows, columns=["ts", "Open", "High", "Low", "Close", "Volume"])
                df.index = pd.to_datetime(df["ts"], unit="ms")
                data[a.yf_symbol] = df.drop(columns="ts")
            else:
                f[0] += 1
                f[2] = f[2] or (str(err)[:120] if err else "data kosong")
            if i and i % 100 == 0:
                log.info("OHLCV crypto: %d/%d", i, len(assets))
        log.info("Data harga crypto: %d/%d aset", len(data), len(assets))
        for name, (n_bad, n_try, ex_err) in fails.items():
            if n_bad:
                log.warning("OHLCV gagal di %s: %d/%d koin (contoh: %s)", name, n_bad, n_try, ex_err)
        return data

    # ---------- derivatif ----------
    def funding_rates(self) -> dict[str, float]:
        """Funding rate terkini untuk SEMUA perpetual (satu request). Kunci = base (BTC)."""
        if not self.perp:
            return {}
        try:
            fr = self.ex.fetch_funding_rates(list(self.perp.values()))
        except Exception:
            try:
                fr = self.ex.fetch_funding_rates()
            except Exception as e:
                log.warning("Funding rate gagal: %s", e)
                return {}
        rev = {v: k for k, v in self.perp.items()}
        out = {}
        for s, d in fr.items():
            if s in rev and d.get("fundingRate") is not None:
                rate = float(d["fundingRate"])
                # normalisasi ke per-8 jam bila exchange memakai interval lain (mis. 1 jam di Hyperliquid)
                interval = (d.get("interval") or "8h").rstrip("h")
                try:
                    rate = rate * 8 / float(interval)
                except ValueError:
                    pass
                out[rev[s]] = rate
        log.info("Funding rate: %d perpetual", len(out))
        return out

    def open_interest(self, base: str, snapshots: "OISnapshots") -> dict | None:
        """OI sekarang + perubahan 24 jam. Pakai riwayat exchange; kalau tidak ada, pakai snapshot run sebelumnya."""
        s = self.perp.get(base)
        if not s:
            return None
        if self.ex.has.get("fetchOpenInterestHistory"):
            try:
                hist = self.ex.fetch_open_interest_history(s, "1h", limit=25)
                vals = [h.get("openInterestValue") or h.get("openInterestAmount") for h in hist]
                vals = [float(v) for v in vals if v]
                if len(vals) >= 2:
                    return {"oi_now": vals[-1], "oi_change_24h_pct": round((vals[-1] / vals[0] - 1) * 100, 2),
                            "oi_basis": f"{len(vals) - 1}j"}
            except Exception as e:
                log.debug("OI history %s gagal: %s", base, e)
        try:
            d = self.ex.fetch_open_interest(s)
            now = float(d.get("openInterestValue") or d.get("openInterestAmount") or 0)
        except Exception as e:
            log.debug("OI %s gagal: %s", base, e)
            return None
        if not now:
            return None
        prev = snapshots.get(f"{self.name}:{base}")
        snapshots.put(f"{self.name}:{base}", now)
        if prev:
            hours = max((time.time() - prev[0]) / 3600, 0.1)
            return {"oi_now": now, "oi_change_24h_pct": round((now / prev[1] - 1) * 100, 2),
                    "oi_basis": f"{hours:.0f}j"}
        return {"oi_now": now, "oi_change_24h_pct": None, "oi_basis": None}


class OISnapshots:
    """Simpan OI dari run sebelumnya (untuk exchange tanpa riwayat OI). Ambil snapshot ~24 jam lalu."""

    def __init__(self, path="state/oi_snapshots.json"):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def get(self, key):
        snaps = self.data.get(key, [])
        if not snaps:
            return None
        target = time.time() - 24 * 3600
        return min(snaps, key=lambda s: abs(s[0] - target))

    def put(self, key, value):
        snaps = [s for s in self.data.get(key, []) if s[0] > time.time() - 30 * 3600]
        snaps.append([time.time(), value])
        self.data[key] = snaps

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data))


def coin_names(limit_pages: int = 4) -> dict[str, str]:
    """Nama koin dari CoinGecko (untuk mencocokkan berita). Opsional; gagal tidak masalah."""
    import requests

    names = {}
    for page in range(1, limit_pages + 1):
        try:
            for attempt in range(3):   # API gratis CoinGecko: 429 jika terlalu cepat -> tunggu lalu ulangi
                r = requests.get("https://api.coingecko.com/api/v3/coins/markets",
                                 params={"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250,
                                         "page": page}, timeout=20)
                if r.status_code != 429:
                    break
                time.sleep(15 * (attempt + 1))
            r.raise_for_status()
            for c in r.json():
                names.setdefault(c["symbol"].upper(), c["name"])
        except Exception as e:
            log.debug("CoinGecko names gagal: %s", e)
            break
        time.sleep(2.5)   # batas permintaan API gratis CoinGecko
    log.info("Nama koin CoinGecko: %d", len(names))
    return names


def fear_greed() -> dict | None:
    """Crypto Fear & Greed Index (alternative.me), gratis."""
    import requests

    try:
        d = requests.get("https://api.alternative.me/fng/?limit=2", timeout=15).json()["data"]
        return {"value": int(d[0]["value"]), "label": d[0]["value_classification"],
                "yesterday": int(d[1]["value"]) if len(d) > 1 else None}
    except Exception as e:
        log.debug("Fear & Greed gagal: %s", e)
        return None

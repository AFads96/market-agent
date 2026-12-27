# Laporan backtest market-agent

Data 2022-07-20 s.d. 2026-12-27 · aset: crypto 55, us 50, idx 20, commodity 3
In-sample (memilih varian): s.d. 2025-06-30 · Out-of-sample (menguji): sesudahnya
Satuan R, sudah dipotong biaya. Masuk di harga tutup candle sinyal. Satu posisi per aset.

## Strategi bot sekarang (bagian teknikal)

- Semua: 3434 trade, menang 52%, rata +0.03R, total +99R, PF 1.06, DD maks 90R
- In-sample: 2131 trade, menang 50%, rata +0.01R, total +20R, PF 1.02, DD maks 90R
- Out-of-sample: 1303 trade, menang 54%, rata +0.06R, total +79R, PF 1.15, DD maks 52R

## 12 varian terbaik menurut IN-SAMPLE, lalu diuji OUT-OF-SAMPLE

| Varian | IS | OOS |
|---|---|---|
| `breakout|trail|sl=1.5|long|rezim=on` | 625 trade, menang 30%, rata +0.37R, total +229R, PF 1.64, DD maks 42R | 289 trade, menang 27%, rata +0.23R, total +65R, PF 1.37, DD maks 39R |
| `breakout|trail|sl=1.5|long|rezim=off` | 670 trade, menang 30%, rata +0.35R, total +234R, PF 1.59, DD maks 45R | 307 trade, menang 26%, rata +0.17R, total +53R, PF 1.27, DD maks 39R |
| `breakout|trail|sl=2.0|long|rezim=on` | 507 trade, menang 37%, rata +0.31R, total +158R, PF 1.61, DD maks 36R | 224 trade, menang 34%, rata +0.22R, total +48R, PF 1.38, DD maks 28R |
| `breakout|trail|sl=2.0|long|rezim=off` | 543 trade, menang 37%, rata +0.30R, total +165R, PF 1.59, DD maks 32R | 235 trade, menang 33%, rata +0.20R, total +46R, PF 1.34, DD maks 30R |
| `core|trail|sl=3.0|long|rezim=off` | 577 trade, menang 42%, rata +0.30R, total +174R, PF 1.82, DD maks 20R | 216 trade, menang 42%, rata +0.14R, total +30R, PF 1.37, DD maks 9R |
| `core|trail|sl=3.0|long|rezim=on` | 541 trade, menang 42%, rata +0.30R, total +161R, PF 1.79, DD maks 20R | 205 trade, menang 41%, rata +0.14R, total +28R, PF 1.36, DD maks 8R |
| `breakout|hybrid|sl=1.5|long|rezim=on` | 625 trade, menang 36%, rata +0.28R, total +177R, PF 1.5, DD maks 40R | 289 trade, menang 32%, rata +0.16R, total +46R, PF 1.26, DD maks 33R |
| `pullback|trail|sl=1.5|long|rezim=on` | 1068 trade, menang 28%, rata +0.28R, total +297R, PF 1.46, DD maks 72R | 473 trade, menang 25%, rata +0.09R, total +41R, PF 1.14, DD maks 44R |
| `breakout|hybrid|sl=2.0|long|rezim=on` | 507 trade, menang 39%, rata +0.27R, total +137R, PF 1.53, DD maks 37R | 224 trade, menang 35%, rata +0.16R, total +37R, PF 1.29, DD maks 24R |
| `pullback|trail|sl=2.0|long|rezim=on` | 852 trade, menang 34%, rata +0.27R, total +227R, PF 1.5, DD maks 54R | 350 trade, menang 31%, rata +0.12R, total +43R, PF 1.22, DD maks 29R |
| `core|trail|sl=struct|long|rezim=on` | 985 trade, menang 29%, rata +0.26R, total +259R, PF 1.45, DD maks 54R | 436 trade, menang 28%, rata +0.25R, total +110R, PF 1.45, DD maks 37R |
| `core|hybrid|sl=3.0|long|rezim=off` | 577 trade, menang 42%, rata +0.26R, total +150R, PF 1.7, DD maks 21R | 216 trade, menang 42%, rata +0.14R, total +30R, PF 1.38, DD maks 9R |

## Lolos uji (OOS positif, PF > 1,15, ≥ 30 trade)

### `breakout|trail|sl=1.5|long|rezim=on`
- OOS per pasar: commodity: 9 trade, menang 44%, rata +3.61R, total +32R, PF 8.85, DD maks 2R; crypto: 61 trade, menang 25%, rata +0.01R, total +0R, PF 1.01, DD maks 21R; idx: 35 trade, menang 23%, rata -0.23R, total -8R, PF 0.67, DD maks 12R; us: 184 trade, menang 28%, rata +0.22R, total +40R, PF 1.36, DD maks 25R
- OOS per arah: BUY: 289 trade, menang 27%, rata +0.23R, total +65R, PF 1.37, DD maks 39R
- Per tahun: 2022: -9R (15); 2023: +137R (218); 2024: +99R (329); 2025: +37R (202); 2026: +30R (150)

### `breakout|trail|sl=1.5|long|rezim=off`
- OOS per pasar: commodity: 9 trade, menang 44%, rata +3.61R, total +32R, PF 8.85, DD maks 2R; crypto: 69 trade, menang 23%, rata -0.04R, total -2R, PF 0.94, DD maks 23R; idx: 44 trade, menang 18%, rata -0.43R, total -19R, PF 0.47, DD maks 19R; us: 185 trade, menang 29%, rata +0.23R, total +42R, PF 1.37, DD maks 25R
- OOS per arah: BUY: 307 trade, menang 26%, rata +0.17R, total +53R, PF 1.27, DD maks 39R
- Per tahun: 2022: +0R (32); 2023: +141R (231); 2024: +92R (334); 2025: +34R (213); 2026: +19R (167)

### `breakout|trail|sl=2.0|long|rezim=on`
- OOS per pasar: commodity: 7 trade, menang 57%, rata +3.53R, total +25R, PF 9.82, DD maks 2R; crypto: 45 trade, menang 31%, rata -0.01R, total -0R, PF 0.98, DD maks 14R; idx: 24 trade, menang 29%, rata -0.21R, total -5R, PF 0.72, DD maks 8R; us: 148 trade, menang 34%, rata +0.20R, total +29R, PF 1.36, DD maks 18R
- OOS per arah: BUY: 224 trade, menang 34%, rata +0.22R, total +48R, PF 1.38, DD maks 28R
- Per tahun: 2022: -9R (14); 2023: +100R (188); 2024: +63R (253); 2025: +27R (162); 2026: +25R (114)

### `breakout|trail|sl=2.0|long|rezim=off`
- OOS per pasar: commodity: 7 trade, menang 57%, rata +3.53R, total +25R, PF 9.82, DD maks 2R; crypto: 49 trade, menang 31%, rata +0.05R, total +2R, PF 1.08, DD maks 11R; idx: 30 trade, menang 23%, rata -0.39R, total -12R, PF 0.53, DD maks 12R; us: 149 trade, menang 34%, rata +0.21R, total +31R, PF 1.38, DD maks 18R
- OOS per arah: BUY: 235 trade, menang 33%, rata +0.20R, total +46R, PF 1.34, DD maks 30R
- Per tahun: 2022: -1R (28); 2023: +104R (202); 2024: +61R (255); 2025: +24R (169); 2026: +24R (124)

### `core|trail|sl=3.0|long|rezim=off`
- OOS per pasar: commodity: 6 trade, menang 83%, rata +2.19R, total +13R, PF 29.98, DD maks 0R; crypto: 25 trade, menang 36%, rata -0.12R, total -3R, PF 0.72, DD maks 7R; idx: 16 trade, menang 38%, rata +0.18R, total +3R, PF 1.51, DD maks 2R; us: 169 trade, menang 41%, rata +0.10R, total +17R, PF 1.27, DD maks 11R
- OOS per arah: BUY: 216 trade, menang 42%, rata +0.14R, total +30R, PF 1.37, DD maks 9R
- Per tahun: 2022: +1R (27); 2023: +83R (211); 2024: +89R (254); 2025: +18R (195); 2026: +13R (106)

### `core|trail|sl=3.0|long|rezim=on`
- OOS per pasar: commodity: 6 trade, menang 83%, rata +2.19R, total +13R, PF 29.98, DD maks 0R; crypto: 23 trade, menang 35%, rata -0.18R, total -4R, PF 0.58, DD maks 8R; idx: 15 trade, menang 40%, rata +0.26R, total +4R, PF 1.86, DD maks 2R; us: 161 trade, menang 40%, rata +0.09R, total +15R, PF 1.24, DD maks 10R
- OOS per arah: BUY: 205 trade, menang 41%, rata +0.14R, total +28R, PF 1.36, DD maks 8R
- Per tahun: 2022: -7R (14); 2023: +74R (203); 2024: +88R (249); 2025: +24R (185); 2026: +10R (95)

### `breakout|hybrid|sl=1.5|long|rezim=on`
- OOS per pasar: commodity: 9 trade, menang 44%, rata +2.54R, total +23R, PF 6.53, DD maks 2R; crypto: 61 trade, menang 31%, rata +0.01R, total +0R, PF 1.01, DD maks 17R; idx: 35 trade, menang 29%, rata -0.20R, total -7R, PF 0.71, DD maks 12R; us: 184 trade, menang 32%, rata +0.16R, total +29R, PF 1.26, DD maks 22R
- OOS per arah: BUY: 289 trade, menang 32%, rata +0.16R, total +46R, PF 1.26, DD maks 33R
- Per tahun: 2022: -8R (15); 2023: +105R (218); 2024: +75R (329); 2025: +28R (202); 2026: +22R (150)

### `breakout|hybrid|sl=2.0|long|rezim=on`
- OOS per pasar: commodity: 7 trade, menang 57%, rata +2.59R, total +18R, PF 7.48, DD maks 2R; crypto: 45 trade, menang 36%, rata +0.02R, total +1R, PF 1.03, DD maks 10R; idx: 24 trade, menang 29%, rata -0.20R, total -5R, PF 0.73, DD maks 8R; us: 148 trade, menang 35%, rata +0.15R, total +23R, PF 1.28, DD maks 18R
- OOS per arah: BUY: 224 trade, menang 35%, rata +0.16R, total +37R, PF 1.29, DD maks 24R
- Per tahun: 2022: -9R (14); 2023: +82R (188); 2024: +56R (253); 2025: +24R (162); 2026: +20R (114)

### `pullback|trail|sl=2.0|long|rezim=on`
- OOS per pasar: commodity: 10 trade, menang 70%, rata +3.42R, total +34R, PF 13.61, DD maks 2R; crypto: 51 trade, menang 16%, rata -0.34R, total -17R, PF 0.52, DD maks 21R; idx: 27 trade, menang 41%, rata +0.59R, total +16R, PF 2.45, DD maks 5R; us: 262 trade, menang 31%, rata +0.04R, total +10R, PF 1.07, DD maks 28R
- OOS per arah: BUY: 350 trade, menang 31%, rata +0.12R, total +43R, PF 1.22, DD maks 29R
- Per tahun: 2022: -10R (23); 2023: +67R (329); 2024: +177R (391); 2025: +38R (285); 2026: -1R (174)

### `core|trail|sl=struct|long|rezim=on`
- OOS per pasar: commodity: 14 trade, menang 50%, rata +3.10R, total +44R, PF 8.6, DD maks 3R; crypto: 83 trade, menang 19%, rata -0.21R, total -18R, PF 0.66, DD maks 21R; idx: 50 trade, menang 30%, rata +0.08R, total +4R, PF 1.14, DD maks 11R; us: 289 trade, menang 29%, rata +0.28R, total +80R, PF 1.5, DD maks 30R
- OOS per arah: BUY: 436 trade, menang 28%, rata +0.25R, total +110R, PF 1.45, DD maks 37R
- Per tahun: 2022: -17R (24); 2023: +155R (360); 2024: +119R (468); 2025: +60R (357); 2026: +51R (212)

### `core|hybrid|sl=3.0|long|rezim=off`
- OOS per pasar: commodity: 6 trade, menang 83%, rata +1.85R, total +11R, PF 25.49, DD maks 0R; crypto: 25 trade, menang 36%, rata -0.04R, total -1R, PF 0.91, DD maks 7R; idx: 16 trade, menang 38%, rata +0.19R, total +3R, PF 1.54, DD maks 2R; us: 169 trade, menang 42%, rata +0.10R, total +17R, PF 1.27, DD maks 11R
- OOS per arah: BUY: 216 trade, menang 42%, rata +0.14R, total +30R, PF 1.38, DD maks 9R
- Per tahun: 2022: -1R (27); 2023: +67R (211); 2024: +82R (254); 2025: +20R (195); 2026: +13R (106)


## Semua varian (urut OOS)

| Varian | Semua | OOS |
|---|---|---|
| `breakout|trail|sl=2.0|both|rezim=on` | 979 trade, menang 36%, rata +0.23R, total +228R, PF 1.46, DD maks 58R | 362 trade, menang 39%, rata +0.31R, total +113R, PF 1.63, DD maks 31R |
| `breakout|hybrid|sl=2.0|both|rezim=on` | 979 trade, menang 37%, rata +0.20R, total +198R, PF 1.4, DD maks 58R | 362 trade, menang 40%, rata +0.28R, total +101R, PF 1.57, DD maks 27R |
| `breakout|trail|sl=3.0|both|rezim=on` | 591 trade, menang 42%, rata +0.20R, total +118R, PF 1.52, DD maks 31R | 180 trade, menang 46%, rata +0.27R, total +48R, PF 1.72, DD maks 10R |
| `breakout|hybrid|sl=3.0|both|rezim=on` | 591 trade, menang 42%, rata +0.19R, total +111R, PF 1.49, DD maks 31R | 180 trade, menang 46%, rata +0.27R, total +48R, PF 1.71, DD maks 10R |
| `breakout|trail|sl=1.5|both|rezim=on` | 1301 trade, menang 28%, rata +0.21R, total +276R, PF 1.37, DD maks 66R | 499 trade, menang 32%, rata +0.27R, total +132R, PF 1.49, DD maks 39R |
| `core|trail|sl=struct|long|rezim=on` | 1421 trade, menang 29%, rata +0.26R, total +369R, PF 1.45, DD maks 54R | 436 trade, menang 28%, rata +0.25R, total +110R, PF 1.45, DD maks 37R |
| `core|trail|sl=struct|long|rezim=off` | 1536 trade, menang 29%, rata +0.25R, total +391R, PF 1.44, DD maks 56R | 478 trade, menang 28%, rata +0.24R, total +116R, PF 1.44, DD maks 37R |
| `core|trail|sl=struct|both|rezim=off` | 2469 trade, menang 28%, rata +0.13R, total +314R, PF 1.22, DD maks 150R | 903 trade, menang 30%, rata +0.24R, total +219R, PF 1.45, DD maks 63R |
| `core|trail|sl=2.0|both|rezim=off` | 1781 trade, menang 33%, rata +0.13R, total +225R, PF 1.24, DD maks 100R | 602 trade, menang 35%, rata +0.23R, total +140R, PF 1.48, DD maks 33R |
| `breakout|trail|sl=1.5|long|rezim=on` | 914 trade, menang 29%, rata +0.32R, total +294R, PF 1.55, DD maks 43R | 289 trade, menang 27%, rata +0.23R, total +65R, PF 1.37, DD maks 39R |
| `breakout|hybrid|sl=1.5|both|rezim=on` | 1301 trade, menang 34%, rata +0.17R, total +215R, PF 1.29, DD maks 60R | 499 trade, menang 36%, rata +0.22R, total +111R, PF 1.41, DD maks 33R |
| `breakout|trail|sl=2.0|long|rezim=on` | 731 trade, menang 36%, rata +0.28R, total +206R, PF 1.53, DD maks 37R | 224 trade, menang 34%, rata +0.22R, total +48R, PF 1.38, DD maks 28R |
| `breakout|live|sl=3.0|both|rezim=on` | 734 trade, menang 54%, rata +0.14R, total +101R, PF 1.44, DD maks 16R | 212 trade, menang 56%, rata +0.21R, total +44R, PF 1.66, DD maks 8R |
| `core|trail|sl=2.0|both|rezim=on` | 1534 trade, menang 33%, rata +0.13R, total +200R, PF 1.24, DD maks 88R | 524 trade, menang 35%, rata +0.20R, total +108R, PF 1.42, DD maks 30R |
| `breakout|trail|sl=2.0|both|rezim=off` | 1211 trade, menang 34%, rata +0.15R, total +184R, PF 1.28, DD maks 66R | 459 trade, menang 36%, rata +0.20R, total +92R, PF 1.37, DD maks 50R |
| `core|hybrid|sl=2.0|both|rezim=off` | 1781 trade, menang 34%, rata +0.10R, total +179R, PF 1.19, DD maks 96R | 602 trade, menang 36%, rata +0.20R, total +120R, PF 1.41, DD maks 34R |
| `core|trail|sl=struct|both|rezim=on` | 2102 trade, menang 28%, rata +0.12R, total +249R, PF 1.2, DD maks 115R | 776 trade, menang 30%, rata +0.20R, total +154R, PF 1.37, DD maks 37R |
| `core|trail|sl=3.0|both|rezim=off` | 986 trade, menang 41%, rata +0.21R, total +204R, PF 1.54, DD maks 30R | 291 trade, menang 40%, rata +0.20R, total +58R, PF 1.52, DD maks 14R |
| `breakout|trail|sl=2.0|long|rezim=off` | 778 trade, menang 36%, rata +0.27R, total +211R, PF 1.51, DD maks 32R | 235 trade, menang 33%, rata +0.20R, total +46R, PF 1.34, DD maks 30R |
| `core|hybrid|sl=struct|long|rezim=on` | 1421 trade, menang 34%, rata +0.20R, total +288R, PF 1.36, DD maks 49R | 436 trade, menang 33%, rata +0.19R, total +85R, PF 1.35, DD maks 32R |
| `core|trail|sl=2.0|long|rezim=on` | 1114 trade, menang 34%, rata +0.23R, total +253R, PF 1.43, DD maks 42R | 328 trade, menang 33%, rata +0.19R, total +62R, PF 1.37, DD maks 18R |
| `core|hybrid|sl=struct|both|rezim=off` | 2469 trade, menang 33%, rata +0.10R, total +235R, PF 1.17, DD maks 140R | 903 trade, menang 34%, rata +0.19R, total +171R, PF 1.35, DD maks 56R |
| `core|trail|sl=2.0|long|rezim=off` | 1192 trade, menang 34%, rata +0.23R, total +271R, PF 1.44, DD maks 43R | 352 trade, menang 34%, rata +0.19R, total +66R, PF 1.37, DD maks 19R |
| `core|trail|sl=3.0|both|rezim=on` | 889 trade, menang 40%, rata +0.20R, total +182R, PF 1.52, DD maks 39R | 274 trade, menang 39%, rata +0.19R, total +51R, PF 1.49, DD maks 16R |
| `core|hybrid|sl=3.0|both|rezim=off` | 986 trade, menang 41%, rata +0.18R, total +181R, PF 1.48, DD maks 30R | 291 trade, menang 40%, rata +0.19R, total +54R, PF 1.49, DD maks 15R |
| `core|hybrid|sl=struct|long|rezim=off` | 1536 trade, menang 34%, rata +0.20R, total +302R, PF 1.34, DD maks 50R | 478 trade, menang 33%, rata +0.18R, total +87R, PF 1.33, DD maks 32R |
| `core|hybrid|sl=2.0|both|rezim=on` | 1534 trade, menang 34%, rata +0.10R, total +153R, PF 1.19, DD maks 92R | 524 trade, menang 36%, rata +0.18R, total +94R, PF 1.37, DD maks 31R |
| `breakout|hybrid|sl=2.0|both|rezim=off` | 1211 trade, menang 36%, rata +0.13R, total +159R, PF 1.25, DD maks 59R | 459 trade, menang 37%, rata +0.18R, total +82R, PF 1.34, DD maks 47R |
| `core|hybrid|sl=3.0|both|rezim=on` | 889 trade, menang 40%, rata +0.18R, total +159R, PF 1.45, DD maks 41R | 274 trade, menang 40%, rata +0.18R, total +49R, PF 1.47, DD maks 16R |
| `pullback|trail|sl=2.0|both|rezim=on` | 1752 trade, menang 34%, rata +0.15R, total +255R, PF 1.28, DD maks 117R | 628 trade, menang 36%, rata +0.18R, total +112R, PF 1.35, DD maks 33R |
| `pullback|trail|sl=1.5|both|rezim=on` | 2333 trade, menang 29%, rata +0.15R, total +352R, PF 1.26, DD maks 145R | 881 trade, menang 30%, rata +0.18R, total +156R, PF 1.32, DD maks 47R |
| `breakout|trail|sl=1.5|long|rezim=off` | 977 trade, menang 29%, rata +0.29R, total +287R, PF 1.49, DD maks 43R | 307 trade, menang 26%, rata +0.17R, total +53R, PF 1.27, DD maks 39R |
| `pullback|trail|sl=1.5|both|rezim=off` | 3163 trade, menang 28%, rata +0.10R, total +302R, PF 1.16, DD maks 179R | 1238 trade, menang 29%, rata +0.17R, total +204R, PF 1.29, DD maks 100R |
| `breakout|hybrid|sl=2.0|long|rezim=on` | 731 trade, menang 38%, rata +0.24R, total +173R, PF 1.45, DD maks 38R | 224 trade, menang 35%, rata +0.16R, total +37R, PF 1.29, DD maks 24R |
| `core|hybrid|sl=struct|both|rezim=on` | 2102 trade, menang 32%, rata +0.09R, total +185R, PF 1.15, DD maks 111R | 776 trade, menang 34%, rata +0.16R, total +126R, PF 1.3, DD maks 32R |
| `core|hybrid|sl=2.0|long|rezim=on` | 1114 trade, menang 35%, rata +0.19R, total +207R, PF 1.35, DD maks 41R | 328 trade, menang 34%, rata +0.16R, total +53R, PF 1.32, DD maks 14R |
| `core|hybrid|sl=2.0|long|rezim=off` | 1192 trade, menang 36%, rata +0.18R, total +220R, PF 1.36, DD maks 42R | 352 trade, menang 35%, rata +0.16R, total +56R, PF 1.32, DD maks 15R |
| `breakout|hybrid|sl=1.5|long|rezim=on` | 914 trade, menang 34%, rata +0.24R, total +222R, PF 1.42, DD maks 42R | 289 trade, menang 32%, rata +0.16R, total +46R, PF 1.26, DD maks 33R |
| `breakout|live|sl=3.0|long|rezim=on` | 642 trade, menang 53%, rata +0.14R, total +87R, PF 1.42, DD maks 13R | 166 trade, menang 52%, rata +0.16R, total +26R, PF 1.46, DD maks 8R |
| `breakout|trail|sl=1.5|both|rezim=off` | 1617 trade, menang 28%, rata +0.13R, total +214R, PF 1.22, DD maks 123R | 639 trade, menang 30%, rata +0.15R, total +99R, PF 1.26, DD maks 72R |
| `breakout|live|sl=2.0|both|rezim=on` | 1256 trade, menang 52%, rata +0.07R, total +89R, PF 1.17, DD maks 40R | 458 trade, menang 55%, rata +0.15R, total +70R, PF 1.39, DD maks 15R |
| `pullback|hybrid|sl=2.0|both|rezim=on` | 1752 trade, menang 35%, rata +0.12R, total +202R, PF 1.22, DD maks 118R | 628 trade, menang 37%, rata +0.15R, total +95R, PF 1.3, DD maks 37R |
| `breakout|hybrid|sl=3.0|long|rezim=on` | 509 trade, menang 42%, rata +0.19R, total +97R, PF 1.5, DD maks 26R | 137 trade, menang 43%, rata +0.15R, total +20R, PF 1.38, DD maks 9R |
| `breakout|hybrid|sl=3.0|both|rezim=off` | 718 trade, menang 40%, rata +0.12R, total +88R, PF 1.3, DD maks 25R | 227 trade, menang 41%, rata +0.15R, total +34R, PF 1.37, DD maks 13R |
| `breakout|trail|sl=3.0|both|rezim=off` | 718 trade, menang 39%, rata +0.13R, total +94R, PF 1.33, DD maks 23R | 227 trade, menang 41%, rata +0.15R, total +33R, PF 1.36, DD maks 15R |
| `breakout|hybrid|sl=2.0|long|rezim=off` | 778 trade, menang 37%, rata +0.22R, total +174R, PF 1.42, DD maks 34R | 235 trade, menang 35%, rata +0.14R, total +34R, PF 1.25, DD maks 26R |
| `pullback|trail|sl=1.5|long|rezim=off` | 1743 trade, menang 27%, rata +0.22R, total +376R, PF 1.35, DD maks 94R | 538 trade, menang 26%, rata +0.14R, total +78R, PF 1.23, DD maks 44R |
| `core|hybrid|sl=3.0|long|rezim=on` | 746 trade, menang 42%, rata +0.23R, total +170R, PF 1.6, DD maks 22R | 205 trade, menang 42%, rata +0.14R, total +29R, PF 1.38, DD maks 8R |
| `pullback|trail|sl=2.0|both|rezim=off` | 2329 trade, menang 32%, rata +0.09R, total +204R, PF 1.16, DD maks 137R | 860 trade, menang 34%, rata +0.14R, total +123R, PF 1.27, DD maks 64R |
| `core|hybrid|sl=3.0|long|rezim=off` | 793 trade, menang 42%, rata +0.23R, total +181R, PF 1.61, DD maks 22R | 216 trade, menang 42%, rata +0.14R, total +30R, PF 1.38, DD maks 9R |
| `core|trail|sl=3.0|long|rezim=off` | 793 trade, menang 42%, rata +0.26R, total +204R, PF 1.69, DD maks 21R | 216 trade, menang 42%, rata +0.14R, total +30R, PF 1.37, DD maks 9R |
| `pullback|hybrid|sl=1.5|both|rezim=on` | 2333 trade, menang 32%, rata +0.11R, total +258R, PF 1.19, DD maks 133R | 881 trade, menang 33%, rata +0.14R, total +121R, PF 1.25, DD maks 44R |
| `core|trail|sl=3.0|long|rezim=on` | 746 trade, menang 42%, rata +0.25R, total +189R, PF 1.67, DD maks 20R | 205 trade, menang 41%, rata +0.14R, total +28R, PF 1.36, DD maks 8R |
| `pullback|trail|sl=3.0|both|rezim=off` | 1276 trade, menang 37%, rata +0.12R, total +148R, PF 1.29, DD maks 49R | 409 trade, menang 39%, rata +0.13R, total +54R, PF 1.34, DD maks 27R |
| `breakout|trail|sl=3.0|long|rezim=on` | 509 trade, menang 42%, rata +0.20R, total +102R, PF 1.52, DD maks 26R | 137 trade, menang 43%, rata +0.13R, total +18R, PF 1.33, DD maks 10R |
| `breakout|live|sl=3.0|long|rezim=off` | 691 trade, menang 53%, rata +0.13R, total +87R, PF 1.39, DD maks 14R | 179 trade, menang 52%, rata +0.13R, total +24R, PF 1.39, DD maks 8R |
| `breakout|hybrid|sl=3.0|long|rezim=off` | 539 trade, menang 42%, rata +0.19R, total +102R, PF 1.49, DD maks 19R | 144 trade, menang 42%, rata +0.13R, total +19R, PF 1.32, DD maks 8R |
| `pullback|trail|sl=2.0|long|rezim=off` | 1343 trade, menang 33%, rata +0.21R, total +277R, PF 1.38, DD maks 61R | 391 trade, menang 31%, rata +0.13R, total +50R, PF 1.22, DD maks 28R |
| `breakout|hybrid|sl=1.5|both|rezim=off` | 1617 trade, menang 33%, rata +0.10R, total +159R, PF 1.17, DD maks 108R | 639 trade, menang 34%, rata +0.12R, total +80R, PF 1.21, DD maks 68R |
| `pullback|hybrid|sl=3.0|both|rezim=off` | 1276 trade, menang 37%, rata +0.10R, total +128R, PF 1.25, DD maks 50R | 409 trade, menang 39%, rata +0.12R, total +51R, PF 1.32, DD maks 25R |
| `pullback|trail|sl=2.0|long|rezim=on` | 1202 trade, menang 33%, rata +0.22R, total +270R, PF 1.41, DD maks 54R | 350 trade, menang 31%, rata +0.12R, total +43R, PF 1.22, DD maks 29R |
| `pullback|trail|sl=3.0|both|rezim=on` | 992 trade, menang 37%, rata +0.15R, total +148R, PF 1.38, DD maks 58R | 307 trade, menang 38%, rata +0.12R, total +37R, PF 1.31, DD maks 17R |
| `pullback|hybrid|sl=3.0|both|rezim=on` | 992 trade, menang 37%, rata +0.13R, total +130R, PF 1.33, DD maks 59R | 307 trade, menang 38%, rata +0.12R, total +37R, PF 1.3, DD maks 16R |
| `core|live|sl=3.0|long|rezim=on` | 936 trade, menang 54%, rata +0.15R, total +136R, PF 1.46, DD maks 13R | 252 trade, menang 46%, rata +0.12R, total +30R, PF 1.36, DD maks 8R |
| `pullback|hybrid|sl=2.0|both|rezim=off` | 2329 trade, menang 34%, rata +0.06R, total +147R, PF 1.12, DD maks 135R | 860 trade, menang 36%, rata +0.11R, total +98R, PF 1.22, DD maks 60R |
| `breakout|trail|sl=3.0|long|rezim=off` | 539 trade, menang 42%, rata +0.20R, total +108R, PF 1.53, DD maks 18R | 144 trade, menang 42%, rata +0.11R, total +16R, PF 1.28, DD maks 8R |
| `breakout|hybrid|sl=1.5|long|rezim=off` | 977 trade, menang 33%, rata +0.21R, total +208R, PF 1.36, DD maks 38R | 307 trade, menang 31%, rata +0.11R, total +34R, PF 1.18, DD maks 32R |
| `pullback|hybrid|sl=1.5|both|rezim=off` | 3163 trade, menang 31%, rata +0.06R, total +178R, PF 1.1, DD maks 162R | 1238 trade, menang 31%, rata +0.11R, total +137R, PF 1.2, DD maks 96R |
| `core|live|sl=3.0|both|rezim=on` | 1109 trade, menang 53%, rata +0.12R, total +129R, PF 1.37, DD maks 21R | 340 trade, menang 48%, rata +0.11R, total +37R, PF 1.34, DD maks 17R |
| `breakout|live|sl=3.0|both|rezim=off` | 895 trade, menang 52%, rata +0.09R, total +78R, PF 1.26, DD maks 17R | 274 trade, menang 53%, rata +0.11R, total +30R, PF 1.32, DD maks 11R |
| `core|live|sl=3.0|long|rezim=off` | 1005 trade, menang 54%, rata +0.13R, total +132R, PF 1.42, DD maks 20R | 267 trade, menang 47%, rata +0.10R, total +28R, PF 1.31, DD maks 8R |
| `core|live|sl=3.0|both|rezim=off` | 1250 trade, menang 54%, rata +0.10R, total +132R, PF 1.34, DD maks 20R | 365 trade, menang 50%, rata +0.10R, total +36R, PF 1.32, DD maks 17R |
| `breakout|live|sl=1.5|both|rezim=on` | 1716 trade, menang 52%, rata +0.04R, total +71R, PF 1.09, DD maks 46R | 661 trade, menang 54%, rata +0.10R, total +66R, PF 1.23, DD maks 24R |
| `core|live|sl=2.0|both|rezim=off` | 2371 trade, menang 52%, rata +0.04R, total +106R, PF 1.11, DD maks 62R | 831 trade, menang 55%, rata +0.09R, total +73R, PF 1.24, DD maks 36R |
| `pullback|hybrid|sl=2.0|long|rezim=on` | 1202 trade, menang 35%, rata +0.18R, total +211R, PF 1.33, DD maks 57R | 350 trade, menang 33%, rata +0.09R, total +30R, PF 1.15, DD maks 28R |
| `core|live|sl=2.0|long|rezim=on` | 1451 trade, menang 53%, rata +0.08R, total +121R, PF 1.19, DD maks 32R | 431 trade, menang 53%, rata +0.09R, total +37R, PF 1.21, DD maks 19R |
| `pullback|trail|sl=1.5|long|rezim=on` | 1541 trade, menang 27%, rata +0.22R, total +338R, PF 1.36, DD maks 72R | 473 trade, menang 25%, rata +0.09R, total +41R, PF 1.14, DD maks 44R |
| `core|live|sl=2.0|both|rezim=on` | 2005 trade, menang 52%, rata +0.05R, total +92R, PF 1.11, DD maks 62R | 716 trade, menang 54%, rata +0.09R, total +61R, PF 1.23, DD maks 29R |
| `pullback|hybrid|sl=2.0|long|rezim=off` | 1343 trade, menang 35%, rata +0.15R, total +208R, PF 1.29, DD maks 59R | 391 trade, menang 33%, rata +0.08R, total +32R, PF 1.14, DD maks 27R |
| `pullback|live|sl=3.0|both|rezim=off` | 1558 trade, menang 52%, rata +0.06R, total +85R, PF 1.18, DD maks 45R | 514 trade, menang 54%, rata +0.07R, total +38R, PF 1.26, DD maks 14R |
| `breakout|live|sl=2.0|both|rezim=off` | 1541 trade, menang 51%, rata +0.04R, total +57R, PF 1.09, DD maks 57R | 579 trade, menang 52%, rata +0.07R, total +42R, PF 1.17, DD maks 37R |
| `pullback|hybrid|sl=1.5|long|rezim=off` | 1743 trade, menang 32%, rata +0.14R, total +245R, PF 1.23, DD maks 88R | 538 trade, menang 29%, rata +0.07R, total +40R, PF 1.12, DD maks 41R |
| `pullback|trail|sl=3.0|long|rezim=off` | 893 trade, menang 38%, rata +0.18R, total +157R, PF 1.44, DD maks 30R | 234 trade, menang 37%, rata +0.07R, total +17R, PF 1.17, DD maks 17R |
| `core|live|sl=2.0|long|rezim=off` | 1576 trade, menang 53%, rata +0.08R, total +123R, PF 1.18, DD maks 37R | 468 trade, menang 52%, rata +0.07R, total +31R, PF 1.16, DD maks 23R |
| `core|live|sl=struct|long|rezim=on` | 1934 trade, menang 53%, rata +0.07R, total +144R, PF 1.16, DD maks 36R | 600 trade, menang 53%, rata +0.06R, total +38R, PF 1.13, DD maks 32R |
| `core|live|sl=struct|both|rezim=off` | 3434 trade, menang 52%, rata +0.03R, total +99R, PF 1.06, DD maks 90R | 1303 trade, menang 54%, rata +0.06R, total +79R, PF 1.15, DD maks 52R |
| `core|live|sl=struct|both|rezim=on` | 2853 trade, menang 52%, rata +0.03R, total +96R, PF 1.07, DD maks 72R | 1091 trade, menang 53%, rata +0.06R, total +66R, PF 1.14, DD maks 52R |
| `breakout|live|sl=2.0|long|rezim=on` | 953 trade, menang 51%, rata +0.06R, total +57R, PF 1.13, DD maks 26R | 281 trade, menang 49%, rata +0.06R, total +16R, PF 1.12, DD maks 14R |
| `pullback|hybrid|sl=3.0|long|rezim=off` | 893 trade, menang 38%, rata +0.15R, total +133R, PF 1.38, DD maks 32R | 234 trade, menang 37%, rata +0.06R, total +13R, PF 1.14, DD maks 16R |
| `pullback|hybrid|sl=1.5|long|rezim=on` | 1541 trade, menang 32%, rata +0.15R, total +232R, PF 1.25, DD maks 71R | 473 trade, menang 29%, rata +0.04R, total +21R, PF 1.07, DD maks 41R |
| `core|live|sl=struct|long|rezim=off` | 2113 trade, menang 52%, rata +0.06R, total +118R, PF 1.12, DD maks 47R | 663 trade, menang 52%, rata +0.04R, total +24R, PF 1.08, DD maks 37R |
| `breakout|live|sl=1.5|both|rezim=off` | 2099 trade, menang 51%, rata +0.01R, total +30R, PF 1.03, DD maks 84R | 830 trade, menang 51%, rata +0.04R, total +30R, PF 1.08, DD maks 52R |
| `breakout|live|sl=2.0|long|rezim=off` | 1018 trade, menang 51%, rata +0.05R, total +52R, PF 1.11, DD maks 26R | 298 trade, menang 48%, rata +0.03R, total +10R, PF 1.07, DD maks 14R |
| `pullback|live|sl=3.0|both|rezim=on` | 1193 trade, menang 53%, rata +0.07R, total +85R, PF 1.24, DD maks 38R | 387 trade, menang 53%, rata +0.03R, total +13R, PF 1.11, DD maks 14R |
| `pullback|hybrid|sl=3.0|long|rezim=on` | 814 trade, menang 38%, rata +0.15R, total +121R, PF 1.37, DD maks 37R | 214 trade, menang 36%, rata +0.03R, total +6R, PF 1.07, DD maks 16R |
| `pullback|live|sl=1.5|both|rezim=on` | 2994 trade, menang 51%, rata +0.01R, total +41R, PF 1.03, DD maks 86R | 1178 trade, menang 52%, rata +0.03R, total +34R, PF 1.07, DD maks 71R |
| `pullback|trail|sl=3.0|long|rezim=on` | 814 trade, menang 38%, rata +0.17R, total +139R, PF 1.43, DD maks 36R | 214 trade, menang 36%, rata +0.03R, total +6R, PF 1.07, DD maks 17R |
| `pullback|live|sl=2.0|both|rezim=on` | 2242 trade, menang 50%, rata +0.02R, total +53R, PF 1.06, DD maks 84R | 830 trade, menang 50%, rata +0.02R, total +20R, PF 1.06, DD maks 62R |
| `pullback|live|sl=1.5|both|rezim=off` | 4102 trade, menang 50%, rata -0.02R, total -70R, PF 0.96, DD maks 136R | 1642 trade, menang 52%, rata +0.01R, total +22R, PF 1.03, DD maks 74R |
| `pullback|live|sl=2.0|both|rezim=off` | 3014 trade, menang 49%, rata -0.01R, total -21R, PF 0.98, DD maks 103R | 1132 trade, menang 50%, rata +0.01R, total +12R, PF 1.03, DD maks 52R |
| `pullback|live|sl=3.0|long|rezim=off` | 1075 trade, menang 53%, rata +0.07R, total +78R, PF 1.23, DD maks 32R | 290 trade, menang 51%, rata +0.01R, total +2R, PF 1.02, DD maks 12R |
| `pullback|live|sl=3.0|long|rezim=on` | 952 trade, menang 54%, rata +0.09R, total +82R, PF 1.27, DD maks 24R | 261 trade, menang 51%, rata +0.00R, total +1R, PF 1.01, DD maks 15R |
| `pullback|live|sl=2.0|long|rezim=on` | 1482 trade, menang 50%, rata +0.04R, total +63R, PF 1.1, DD maks 46R | 418 trade, menang 48%, rata -0.01R, total -6R, PF 0.97, DD maks 28R |
| `breakout|live|sl=1.5|long|rezim=on` | 1256 trade, menang 51%, rata +0.02R, total +28R, PF 1.04, DD maks 30R | 400 trade, menang 49%, rata -0.01R, total -6R, PF 0.97, DD maks 27R |
| `pullback|live|sl=1.5|long|rezim=on` | 1901 trade, menang 50%, rata +0.01R, total +21R, PF 1.02, DD maks 55R | 574 trade, menang 50%, rata -0.02R, total -14R, PF 0.95, DD maks 29R |
| `breakout|live|sl=1.5|long|rezim=off` | 1341 trade, menang 51%, rata +0.01R, total +11R, PF 1.02, DD maks 37R | 422 trade, menang 49%, rata -0.03R, total -12R, PF 0.95, DD maks 30R |
| `pullback|live|sl=2.0|long|rezim=off` | 1680 trade, menang 50%, rata +0.02R, total +29R, PF 1.04, DD maks 55R | 478 trade, menang 47%, rata -0.04R, total -21R, PF 0.91, DD maks 43R |
| `pullback|live|sl=1.5|long|rezim=off` | 2179 trade, menang 50%, rata -0.01R, total -21R, PF 0.98, DD maks 88R | 663 trade, menang 49%, rata -0.06R, total -38R, PF 0.89, DD maks 60R |

_Catatan: daftar crypto memakai volume hari ini (survivorship bias) sehingga hasil crypto cenderung terlalu bagus. Berita, on-chain, smart money & funding tidak punya data historis sehingga tidak diuji._

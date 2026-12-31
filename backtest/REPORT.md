# Walk-forward (uji paling jujur)

Tiap tahun, varian dipilih hanya dari data sebelum tahun itu, lalu dinilai di tahun itu. t ≥ 2 = kemungkinan nyata; t ≥ 3 = kuat walau sudah menguji banyak varian.

| Pasar | Gabungan out-of-sample |
|---|---|
| crypto | 354 trade, menang 30%, rata +0.55R, t 2.91, PF 1.96, DD 41R |
| us | 2848 trade, menang 32%, rata +0.29R, t 6.87, PF 1.51, DD 124R |
| idx | 367 trade, menang 41%, rata -0.02R, t -0.34, PF 0.96, DD 33R |
| commodity | 153 trade, menang 35%, rata +0.54R, t 2.73, PF 2.05, DD 14R |

**crypto** per tahun: 2021: +80R/77 (`pullback|trail|sl=1.5|long|rezim=on`); 2022: +6R/8 (`pullback|trail|sl=1.5|long|rezim=off`); 2023: -2R/104 (`pullback|trail|sl=1.5|long|rezim=off`); 2024: +117R/127 (`pullback|trail|sl=1.5|long|rezim=off`); 2025: -3R/27 (`core|trail|sl=3.0|long|rezim=off`); 2026: -4R/11 (`breakout|trail|sl=3.0|long|rezim=off`)

**us** per tahun: 2013: +63R/156 (`breakout|trail|sl=2.0|long|rezim=on`); 2014: +35R/256 (`core|trail|sl=struct|long|rezim=on`); 2015: -70R/200 (`core|trail|sl=struct|long|rezim=on`); 2016: +14R/176 (`core|trail|sl=2.0|long|rezim=off`); 2017: +337R/264 (`pullback|trail|sl=1.5|long|rezim=off`); 2018: -6R/262 (`pullback|trail|sl=1.5|long|rezim=off`); 2019: +78R/223 (`core|trail|sl=struct|long|rezim=on`); 2020: +56R/243 (`core|trail|sl=struct|long|rezim=on`); 2021: +145R/316 (`pullback|trail|sl=1.5|long|rezim=off`); 2022: -34R/129 (`pullback|trail|sl=1.5|long|rezim=off`); 2023: +95R/147 (`breakout|trail|sl=1.5|long|rezim=on`); 2024: +58R/186 (`breakout|trail|sl=1.5|long|rezim=on`); 2025: +14R/129 (`breakout|trail|sl=1.5|long|rezim=on`); 2026: +47R/161 (`core|trail|sl=struct|long|rezim=on`)

**idx** per tahun: 2013: +6R/27 (`core|hybrid|sl=3.0|long|rezim=off`); 2014: -4R/42 (`breakout|live|sl=3.0|long|rezim=on`); 2015: -8R/18 (`pullback|hybrid|sl=3.0|long|rezim=on`); 2016: -6R/32 (`breakout|live|sl=3.0|both|rezim=off`); 2017: +11R/49 (`pullback|hybrid|sl=3.0|long|rezim=on`); 2018: -5R/19 (`pullback|hybrid|sl=3.0|long|rezim=on`); 2019: -10R/37 (`core|trail|sl=3.0|long|rezim=on`); 2020: -1R/6 (`core|trail|sl=3.0|long|rezim=on`); 2021: +8R/17 (`core|trail|sl=3.0|long|rezim=on`); 2022: +1R/40 (`core|trail|sl=3.0|long|rezim=on`); 2023: +1R/23 (`core|trail|sl=3.0|long|rezim=on`); 2024: -2R/37 (`core|trail|sl=3.0|long|rezim=on`); 2025: +1R/16 (`core|hybrid|sl=3.0|long|rezim=on`); 2026: +1R/4 (`core|hybrid|sl=3.0|long|rezim=on`)

**commodity** per tahun: 2013: +11R/16 (`pullback|trail|sl=1.5|both|rezim=off`); 2014: +9R/14 (`pullback|trail|sl=2.0|both|rezim=off`); 2015: +10R/23 (`pullback|trail|sl=1.5|both|rezim=off`); 2016: -6R/22 (`pullback|trail|sl=1.5|both|rezim=off`); 2017: +6R/17 (`pullback|trail|sl=1.5|both|rezim=off`); 2018: -2R/7 (`pullback|trail|sl=2.0|long|rezim=off`); 2019: +8R/7 (`breakout|trail|sl=1.5|both|rezim=off`); 2020: +14R/10 (`breakout|trail|sl=1.5|long|rezim=off`); 2021: -1R/4 (`breakout|trail|sl=1.5|long|rezim=off`); 2022: +10R/3 (`breakout|trail|sl=1.5|long|rezim=off`); 2023: -4R/6 (`breakout|trail|sl=1.5|long|rezim=off`); 2024: +7R/7 (`breakout|trail|sl=1.5|long|rezim=off`); 2025: +19R/14 (`breakout|trail|sl=1.5|long|rezim=off`); 2026: +2R/3 (`breakout|trail|sl=1.5|long|rezim=off`)

## Aturan bot live (v3) vs strategi lama, per tahun

| Aturan | Semua tahun | Per tahun (R) |
|---|---|---|
| v3 us | 3419 trade, menang 31%, rata +0.34R, t 8.53, PF 1.6, DD 135R | 2010: +46; 2011: -21; 2012: +65; 2013: +163; 2014: +35; 2015: -70; 2016: +24; 2017: +364; 2018: +14; 2019: +78; 2020: +56; 2021: +111; 2022: -30; 2023: +138; 2024: +106; 2025: +45; 2026: +47 |
| lama us | 5671 trade, menang 53%, rata +0.06R, t 3.72, PF 1.12, DD 128R | 2010: +18; 2011: -28; 2012: -6; 2013: +97; 2014: +22; 2015: -60; 2016: -43; 2017: +178; 2018: -37; 2019: +30; 2020: +20; 2021: +67; 2022: -50; 2023: +36; 2024: +70; 2025: +22; 2026: -4 |
| v3 commodity | 208 trade, menang 27%, rata +0.35R, t 2.12, PF 1.63, DD 25R | 2010: +2; 2011: +24; 2012: -7; 2013: -1; 2014: -2; 2015: -1; 2016: -4; 2017: +3; 2018: -0; 2019: +13; 2020: +6; 2021: +8; 2022: -4; 2023: -5; 2024: +6; 2025: +33; 2026: +2 |
| lama commodity | 555 trade, menang 53%, rata +0.08R, t 1.5, PF 1.16, DD 32R | 2010: +2; 2011: +18; 2012: -9; 2013: +8; 2014: +2; 2015: -1; 2016: -4; 2017: -10; 2018: -3; 2019: -2; 2020: +2; 2021: -1; 2022: -1; 2023: -6; 2024: +7; 2025: +33; 2026: +8 |
| v3 crypto | 381 trade, menang 42%, rata +0.26R, t 3.23, PF 1.63, DD 26R | 2019: -1; 2020: +28; 2021: -4; 2022: -7; 2023: +11; 2024: +46; 2025: -2; 2026: +25 |
| lama crypto | 1737 trade, menang 53%, rata +0.07R, t 2.73, PF 1.17, DD 47R | 2019: +4; 2020: -1; 2021: +37; 2022: +13; 2023: -5; 2024: +31; 2025: +6; 2026: +29 |

# Laporan backtest market-agent

Data 2010-10-19 s.d. 2026-12-31 · aset: crypto 53, us 50, idx 20, commodity 3
In-sample (memilih varian): s.d. 2025-06-30 · Out-of-sample (menguji): sesudahnya
Satuan R, sudah dipotong biaya. Masuk di harga tutup candle sinyal. Satu posisi per aset.

## Strategi bot sekarang (bagian teknikal)

- Semua: 10075 trade, menang 51%, rata +0.02R, total +209R, PF 1.04, DD maks 183R
- In-sample: 8785 trade, menang 51%, rata +0.02R, total +137R, PF 1.03, DD maks 182R
- Out-of-sample: 1290 trade, menang 53%, rata +0.06R, total +72R, PF 1.13, DD maks 49R

## 12 varian terbaik menurut IN-SAMPLE, lalu diuji OUT-OF-SAMPLE

| Varian | IS | OOS |
|---|---|---|
| `pullback|trail|sl=1.5|long|rezim=on` | 4995 trade, menang 29%, rata +0.26R, total +1321R, PF 1.44, DD maks 111R | 481 trade, menang 24%, rata +0.04R, total +19R, PF 1.06, DD maks 38R |
| `core|trail|sl=2.0|long|rezim=on` | 3768 trade, menang 36%, rata +0.26R, total +996R, PF 1.49, DD maks 86R | 319 trade, menang 34%, rata +0.18R, total +59R, PF 1.36, DD maks 18R |
| `pullback|trail|sl=1.5|long|rezim=off` | 5440 trade, menang 29%, rata +0.26R, total +1416R, PF 1.43, DD maks 85R | 546 trade, menang 23%, rata +0.03R, total +16R, PF 1.04, DD maks 38R |
| `core|trail|sl=struct|long|rezim=on` | 4683 trade, menang 30%, rata +0.26R, total +1203R, PF 1.43, DD maks 142R | 442 trade, menang 28%, rata +0.23R, total +102R, PF 1.42, DD maks 26R |
| `core|trail|sl=2.0|long|rezim=off` | 3971 trade, menang 36%, rata +0.25R, total +1010R, PF 1.47, DD maks 68R | 345 trade, menang 34%, rata +0.17R, total +60R, PF 1.34, DD maks 18R |
| `pullback|trail|sl=2.0|long|rezim=on` | 3954 trade, menang 36%, rata +0.25R, total +1004R, PF 1.48, DD maks 74R | 337 trade, menang 31%, rata +0.08R, total +26R, PF 1.13, DD maks 23R |
| `core|trail|sl=3.0|long|rezim=on` | 2669 trade, menang 45%, rata +0.25R, total +670R, PF 1.64, DD maks 60R | 193 trade, menang 43%, rata +0.14R, total +26R, PF 1.35, DD maks 9R |
| `core|trail|sl=3.0|long|rezim=off` | 2777 trade, menang 44%, rata +0.25R, total +688R, PF 1.64, DD maks 46R | 205 trade, menang 43%, rata +0.14R, total +28R, PF 1.36, DD maks 7R |
| `pullback|trail|sl=2.0|long|rezim=off` | 4268 trade, menang 36%, rata +0.25R, total +1049R, PF 1.46, DD maks 61R | 377 trade, menang 30%, rata +0.03R, total +12R, PF 1.05, DD maks 29R |
| `core|trail|sl=struct|long|rezim=off` | 4968 trade, menang 29%, rata +0.24R, total +1215R, PF 1.41, DD maks 125R | 484 trade, menang 28%, rata +0.21R, total +103R, PF 1.38, DD maks 26R |
| `pullback|trail|sl=3.0|long|rezim=off` | 2930 trade, menang 44%, rata +0.24R, total +708R, PF 1.62, DD maks 48R | 217 trade, menang 37%, rata +0.03R, total +6R, PF 1.06, DD maks 15R |
| `pullback|trail|sl=3.0|long|rezim=on` | 2763 trade, menang 44%, rata +0.24R, total +665R, PF 1.61, DD maks 45R | 201 trade, menang 38%, rata +0.05R, total +10R, PF 1.11, DD maks 15R |

## Lolos uji (OOS positif, PF > 1,15, ≥ 30 trade)

### `core|trail|sl=2.0|long|rezim=on`
- OOS per pasar: commodity: 8 trade, menang 50%, rata +2.19R, total +18R, PF 6.71, DD maks 2R; crypto: 55 trade, menang 27%, rata -0.04R, total -2R, PF 0.93, DD maks 15R; idx: 29 trade, menang 38%, rata +0.29R, total +8R, PF 1.56, DD maks 4R; us: 227 trade, menang 35%, rata +0.16R, total +36R, PF 1.31, DD maks 10R
- OOS per arah: BUY: 319 trade, menang 34%, rata +0.18R, total +59R, PF 1.36, DD maks 18R
- Per tahun: 2010: +40R (73); 2011: -10R (210); 2012: +61R (247); 2013: +125R (265); 2014: +44R (295); 2015: -48R (186); 2016: +21R (253); 2017: +312R (318); 2018: +5R (220); 2019: +69R (250); 2020: +84R (255); 2021: +116R (312); 2022: -20R (119); 2023: +94R (292); 2024: +96R (366); 2025: +51R (266); 2026: +16R (160)

### `core|trail|sl=struct|long|rezim=on`
- OOS per pasar: commodity: 13 trade, menang 38%, rata +1.76R, total +23R, PF 4.68, DD maks 4R; crypto: 85 trade, menang 21%, rata -0.06R, total -5R, PF 0.9, DD maks 16R; idx: 51 trade, menang 29%, rata +0.10R, total +5R, PF 1.19, DD maks 11R; us: 293 trade, menang 29%, rata +0.27R, total +78R, PF 1.49, DD maks 19R
- OOS per arah: BUY: 442 trade, menang 28%, rata +0.23R, total +102R, PF 1.42, DD maks 26R
- Per tahun: 2010: +45R (87); 2011: -18R (247); 2012: +43R (295); 2013: +160R (326); 2014: +20R (353); 2015: -86R (230); 2016: +15R (321); 2017: +369R (373); 2018: +13R (259); 2019: +66R (310); 2020: +110R (335); 2021: +193R (439); 2022: -13R (146); 2023: +156R (356); 2024: +133R (468); 2025: +44R (360); 2026: +55R (220)

### `core|trail|sl=2.0|long|rezim=off`
- OOS per pasar: commodity: 8 trade, menang 50%, rata +2.19R, total +18R, PF 6.71, DD maks 2R; crypto: 61 trade, menang 28%, rata +0.03R, total +2R, PF 1.06, DD maks 15R; idx: 35 trade, menang 31%, rata +0.07R, total +2R, PF 1.12, DD maks 6R; us: 241 trade, menang 35%, rata +0.16R, total +38R, PF 1.31, DD maks 10R
- OOS per arah: BUY: 345 trade, menang 34%, rata +0.17R, total +60R, PF 1.34, DD maks 18R
- Per tahun: 2010: +40R (73); 2011: +0R (264); 2012: +55R (233); 2013: +114R (276); 2014: +45R (299); 2015: -35R (197); 2016: +22R (253); 2017: +312R (318); 2018: -23R (282); 2019: +86R (265); 2020: +90R (249); 2021: +123R (312); 2022: -20R (153); 2023: +116R (305); 2024: +84R (368); 2025: +42R (285); 2026: +19R (184)

### `core|trail|sl=3.0|long|rezim=on`
- OOS per pasar: commodity: 3 trade, menang 100%, rata +2.87R, total +9R, PF -, DD maks 0R; crypto: 23 trade, menang 30%, rata -0.15R, total -3R, PF 0.7, DD maks 9R; idx: 15 trade, menang 60%, rata +0.38R, total +6R, PF 2.38, DD maks 2R; us: 152 trade, menang 42%, rata +0.10R, total +16R, PF 1.26, DD maks 9R
- OOS per arah: BUY: 193 trade, menang 43%, rata +0.14R, total +26R, PF 1.35, DD maks 9R
- Per tahun: 2010: +24R (46); 2011: +2R (141); 2012: +51R (199); 2013: +60R (204); 2014: +28R (233); 2015: -33R (144); 2016: +19R (196); 2017: +205R (263); 2018: +18R (153); 2019: +64R (190); 2020: +22R (133); 2021: +67R (186); 2022: -18R (71); 2023: +69R (193); 2024: +79R (241); 2025: +27R (171); 2026: +12R (98)

### `core|trail|sl=3.0|long|rezim=off`
- OOS per pasar: commodity: 3 trade, menang 100%, rata +2.87R, total +9R, PF -, DD maks 0R; crypto: 25 trade, menang 32%, rata -0.10R, total -3R, PF 0.79, DD maks 8R; idx: 16 trade, menang 56%, rata +0.29R, total +5R, PF 1.91, DD maks 2R; us: 161 trade, menang 42%, rata +0.11R, total +18R, PF 1.29, DD maks 9R
- OOS per arah: BUY: 205 trade, menang 43%, rata +0.14R, total +28R, PF 1.36, DD maks 7R
- Per tahun: 2010: +24R (46); 2011: +15R (176); 2012: +45R (182); 2013: +59R (205); 2014: +28R (233); 2015: -21R (147); 2016: +19R (196); 2017: +205R (263); 2018: +5R (188); 2019: +70R (196); 2020: +23R (131); 2021: +67R (186); 2022: -15R (95); 2023: +76R (202); 2024: +80R (245); 2025: +21R (181); 2026: +14R (110)

### `core|trail|sl=struct|long|rezim=off`
- OOS per pasar: commodity: 13 trade, menang 38%, rata +1.76R, total +23R, PF 4.68, DD maks 4R; crypto: 100 trade, menang 23%, rata -0.03R, total -3R, PF 0.95, DD maks 20R; idx: 58 trade, menang 26%, rata -0.02R, total -1R, PF 0.97, DD maks 12R; us: 313 trade, menang 29%, rata +0.27R, total +84R, PF 1.49, DD maks 19R
- OOS per arah: BUY: 484 trade, menang 28%, rata +0.21R, total +103R, PF 1.38, DD maks 26R
- Per tahun: 2010: +45R (87); 2011: -15R (315); 2012: +38R (281); 2013: +143R (343); 2014: +22R (359); 2015: -76R (249); 2016: +14R (322); 2017: +369R (373); 2018: -23R (334); 2019: +86R (332); 2020: +109R (335); 2021: +203R (444); 2022: -10R (188); 2023: +172R (377); 2024: +132R (475); 2025: +48R (373); 2026: +59R (265)


## Semua varian (urut OOS)

| Varian | Semua | OOS |
|---|---|---|
| `breakout|trail|sl=3.0|both|rezim=on` | 2193 trade, menang 43%, rata +0.15R, total +331R, PF 1.35, DD maks 108R | 180 trade, menang 46%, rata +0.29R, total +52R, PF 1.73, DD maks 12R |
| `breakout|hybrid|sl=3.0|both|rezim=on` | 2193 trade, menang 43%, rata +0.14R, total +316R, PF 1.33, DD maks 105R | 180 trade, menang 46%, rata +0.27R, total +49R, PF 1.69, DD maks 12R |
| `core|trail|sl=struct|long|rezim=on` | 5125 trade, menang 30%, rata +0.26R, total +1305R, PF 1.43, DD maks 142R | 442 trade, menang 28%, rata +0.23R, total +102R, PF 1.42, DD maks 26R |
| `core|trail|sl=struct|both|rezim=off` | 7153 trade, menang 28%, rata +0.15R, total +1104R, PF 1.26, DD maks 158R | 866 trade, menang 29%, rata +0.21R, total +186R, PF 1.39, DD maks 51R |
| `core|trail|sl=struct|long|rezim=off` | 5452 trade, menang 29%, rata +0.24R, total +1318R, PF 1.4, DD maks 125R | 484 trade, menang 28%, rata +0.21R, total +103R, PF 1.38, DD maks 26R |
| `breakout|trail|sl=1.5|both|rezim=on` | 4110 trade, menang 29%, rata +0.14R, total +566R, PF 1.22, DD maks 252R | 508 trade, menang 31%, rata +0.21R, total +107R, PF 1.39, DD maks 31R |
| `breakout|trail|sl=2.0|both|rezim=on` | 3276 trade, menang 36%, rata +0.14R, total +461R, PF 1.24, DD maks 171R | 368 trade, menang 39%, rata +0.20R, total +75R, PF 1.4, DD maks 18R |
| `breakout|hybrid|sl=2.0|both|rezim=on` | 3276 trade, menang 37%, rata +0.12R, total +385R, PF 1.2, DD maks 170R | 368 trade, menang 39%, rata +0.20R, total +75R, PF 1.4, DD maks 16R |
| `breakout|live|sl=3.0|both|rezim=on` | 2976 trade, menang 54%, rata +0.09R, total +275R, PF 1.29, DD maks 50R | 222 trade, menang 55%, rata +0.19R, total +43R, PF 1.62, DD maks 9R |
| `core|trail|sl=2.0|both|rezim=off` | 5480 trade, menang 34%, rata +0.17R, total +903R, PF 1.3, DD maks 115R | 581 trade, menang 34%, rata +0.19R, total +109R, PF 1.37, DD maks 42R |
| `breakout|hybrid|sl=1.5|both|rezim=on` | 4110 trade, menang 33%, rata +0.10R, total +424R, PF 1.16, DD maks 248R | 508 trade, menang 35%, rata +0.19R, total +96R, PF 1.35, DD maks 32R |
| `core|hybrid|sl=struct|long|rezim=on` | 5125 trade, menang 34%, rata +0.20R, total +1001R, PF 1.33, DD maks 138R | 442 trade, menang 33%, rata +0.19R, total +82R, PF 1.34, DD maks 22R |
| `core|trail|sl=2.0|long|rezim=on` | 4087 trade, menang 36%, rata +0.26R, total +1055R, PF 1.48, DD maks 85R | 319 trade, menang 34%, rata +0.18R, total +59R, PF 1.36, DD maks 18R |
| `breakout|hybrid|sl=3.0|long|rezim=on` | 1967 trade, menang 43%, rata +0.16R, total +314R, PF 1.37, DD maks 102R | 134 trade, menang 43%, rata +0.18R, total +25R, PF 1.45, DD maks 7R |
| `breakout|trail|sl=3.0|long|rezim=on` | 1967 trade, menang 43%, rata +0.17R, total +328R, PF 1.38, DD maks 108R | 134 trade, menang 43%, rata +0.18R, total +24R, PF 1.44, DD maks 7R |
| `core|trail|sl=struct|both|rezim=on` | 6526 trade, menang 28%, rata +0.17R, total +1115R, PF 1.29, DD maks 148R | 765 trade, menang 29%, rata +0.18R, total +138R, PF 1.33, DD maks 38R |
| `core|trail|sl=3.0|both|rezim=off` | 3460 trade, menang 42%, rata +0.18R, total +637R, PF 1.46, DD maks 61R | 282 trade, menang 41%, rata +0.18R, total +50R, PF 1.45, DD maks 20R |
| `core|trail|sl=2.0|long|rezim=off` | 4316 trade, menang 36%, rata +0.25R, total +1070R, PF 1.46, DD maks 67R | 345 trade, menang 34%, rata +0.17R, total +60R, PF 1.34, DD maks 18R |
| `core|hybrid|sl=3.0|both|rezim=off` | 3460 trade, menang 42%, rata +0.17R, total +602R, PF 1.43, DD maks 56R | 282 trade, menang 41%, rata +0.17R, total +48R, PF 1.43, DD maks 20R |
| `core|hybrid|sl=2.0|long|rezim=on` | 4087 trade, menang 37%, rata +0.22R, total +890R, PF 1.41, DD maks 79R | 319 trade, menang 35%, rata +0.17R, total +53R, PF 1.33, DD maks 16R |
| `core|hybrid|sl=struct|both|rezim=off` | 7153 trade, menang 32%, rata +0.11R, total +810R, PF 1.19, DD maks 147R | 866 trade, menang 33%, rata +0.17R, total +144R, PF 1.3, DD maks 49R |
| `core|hybrid|sl=2.0|both|rezim=off` | 5480 trade, menang 35%, rata +0.14R, total +751R, PF 1.25, DD maks 105R | 581 trade, menang 35%, rata +0.17R, total +96R, PF 1.33, DD maks 40R |
| `core|trail|sl=2.0|both|rezim=on` | 5015 trade, menang 35%, rata +0.19R, total +933R, PF 1.34, DD maks 111R | 512 trade, menang 34%, rata +0.16R, total +83R, PF 1.33, DD maks 37R |
| `breakout|trail|sl=3.0|both|rezim=off` | 2506 trade, menang 42%, rata +0.12R, total +288R, PF 1.26, DD maks 106R | 228 trade, menang 42%, rata +0.16R, total +36R, PF 1.38, DD maks 14R |
| `core|hybrid|sl=struct|long|rezim=off` | 5452 trade, menang 33%, rata +0.18R, total +991R, PF 1.31, DD maks 128R | 484 trade, menang 32%, rata +0.16R, total +77R, PF 1.28, DD maks 24R |
| `breakout|trail|sl=1.5|long|rezim=on` | 3289 trade, menang 30%, rata +0.20R, total +652R, PF 1.31, DD maks 231R | 308 trade, menang 28%, rata +0.16R, total +48R, PF 1.26, DD maks 31R |
| `core|trail|sl=3.0|both|rezim=on` | 3236 trade, menang 43%, rata +0.20R, total +639R, PF 1.49, DD maks 61R | 262 trade, menang 40%, rata +0.15R, total +41R, PF 1.38, DD maks 19R |
| `core|hybrid|sl=struct|both|rezim=on` | 6526 trade, menang 32%, rata +0.13R, total +835R, PF 1.22, DD maks 136R | 765 trade, menang 33%, rata +0.15R, total +119R, PF 1.29, DD maks 35R |
| `core|hybrid|sl=2.0|both|rezim=on` | 5015 trade, menang 35%, rata +0.15R, total +780R, PF 1.29, DD maks 102R | 512 trade, menang 35%, rata +0.15R, total +79R, PF 1.31, DD maks 35R |
| `breakout|hybrid|sl=3.0|long|rezim=off` | 2043 trade, menang 43%, rata +0.16R, total +319R, PF 1.36, DD maks 103R | 143 trade, menang 42%, rata +0.15R, total +22R, PF 1.37, DD maks 8R |
| `breakout|trail|sl=3.0|long|rezim=off` | 2043 trade, menang 43%, rata +0.16R, total +333R, PF 1.37, DD maks 103R | 143 trade, menang 42%, rata +0.15R, total +22R, PF 1.36, DD maks 9R |
| `breakout|hybrid|sl=3.0|both|rezim=off` | 2506 trade, menang 42%, rata +0.11R, total +275R, PF 1.25, DD maks 106R | 228 trade, menang 42%, rata +0.15R, total +34R, PF 1.36, DD maks 14R |
| `core|hybrid|sl=2.0|long|rezim=off` | 4316 trade, menang 36%, rata +0.21R, total +894R, PF 1.39, DD maks 62R | 345 trade, menang 35%, rata +0.15R, total +52R, PF 1.29, DD maks 16R |
| `core|hybrid|sl=3.0|both|rezim=on` | 3236 trade, menang 43%, rata +0.18R, total +599R, PF 1.46, DD maks 59R | 262 trade, menang 40%, rata +0.15R, total +39R, PF 1.37, DD maks 19R |
| `pullback|trail|sl=1.5|both|rezim=on` | 7016 trade, menang 28%, rata +0.17R, total +1225R, PF 1.29, DD maks 172R | 846 trade, menang 28%, rata +0.15R, total +125R, PF 1.27, DD maks 50R |
| `breakout|live|sl=2.0|both|rezim=on` | 4327 trade, menang 52%, rata +0.05R, total +228R, PF 1.12, DD maks 68R | 464 trade, menang 54%, rata +0.14R, total +67R, PF 1.36, DD maks 15R |
| `breakout|live|sl=3.0|long|rezim=on` | 2730 trade, menang 54%, rata +0.09R, total +257R, PF 1.29, DD maks 54R | 170 trade, menang 51%, rata +0.14R, total +24R, PF 1.42, DD maks 8R |
| `core|hybrid|sl=3.0|long|rezim=on` | 2862 trade, menang 44%, rata +0.23R, total +654R, PF 1.59, DD maks 58R | 193 trade, menang 43%, rata +0.14R, total +28R, PF 1.37, DD maks 9R |
| `core|trail|sl=3.0|long|rezim=off` | 2982 trade, menang 44%, rata +0.24R, total +717R, PF 1.62, DD maks 46R | 205 trade, menang 43%, rata +0.14R, total +28R, PF 1.36, DD maks 7R |
| `core|hybrid|sl=3.0|long|rezim=off` | 2982 trade, menang 44%, rata +0.23R, total +673R, PF 1.58, DD maks 43R | 205 trade, menang 43%, rata +0.14R, total +28R, PF 1.36, DD maks 7R |
| `core|trail|sl=3.0|long|rezim=on` | 2862 trade, menang 44%, rata +0.24R, total +696R, PF 1.63, DD maks 61R | 193 trade, menang 43%, rata +0.14R, total +26R, PF 1.35, DD maks 9R |
| `breakout|hybrid|sl=2.0|both|rezim=off` | 3802 trade, menang 36%, rata +0.08R, total +309R, PF 1.14, DD maks 186R | 459 trade, menang 38%, rata +0.14R, total +62R, PF 1.25, DD maks 34R |
| `breakout|trail|sl=2.0|both|rezim=off` | 3802 trade, menang 35%, rata +0.10R, total +380R, PF 1.17, DD maks 186R | 459 trade, menang 37%, rata +0.14R, total +62R, PF 1.25, DD maks 33R |
| `pullback|trail|sl=2.0|both|rezim=on` | 5361 trade, menang 34%, rata +0.18R, total +942R, PF 1.32, DD maks 129R | 604 trade, menang 34%, rata +0.14R, total +81R, PF 1.26, DD maks 36R |
| `pullback|hybrid|sl=2.0|both|rezim=on` | 5361 trade, menang 35%, rata +0.15R, total +782R, PF 1.27, DD maks 114R | 604 trade, menang 35%, rata +0.12R, total +73R, PF 1.23, DD maks 35R |
| `breakout|live|sl=3.0|long|rezim=off` | 2849 trade, menang 54%, rata +0.09R, total +254R, PF 1.27, DD maks 50R | 184 trade, menang 51%, rata +0.12R, total +22R, PF 1.34, DD maks 7R |
| `pullback|hybrid|sl=1.5|both|rezim=on` | 7016 trade, menang 32%, rata +0.13R, total +884R, PF 1.21, DD maks 157R | 846 trade, menang 32%, rata +0.12R, total +98R, PF 1.21, DD maks 49R |
| `pullback|hybrid|sl=3.0|both|rezim=on` | 3387 trade, menang 42%, rata +0.18R, total +595R, PF 1.43, DD maks 66R | 290 trade, menang 40%, rata +0.12R, total +34R, PF 1.27, DD maks 22R |
| `pullback|trail|sl=3.0|both|rezim=on` | 3387 trade, menang 42%, rata +0.19R, total +634R, PF 1.46, DD maks 67R | 290 trade, menang 40%, rata +0.11R, total +33R, PF 1.27, DD maks 22R |
| `breakout|hybrid|sl=1.5|long|rezim=on` | 3289 trade, menang 34%, rata +0.15R, total +492R, PF 1.24, DD maks 232R | 308 trade, menang 32%, rata +0.11R, total +34R, PF 1.19, DD maks 28R |
| `breakout|trail|sl=1.5|long|rezim=off` | 3470 trade, menang 30%, rata +0.18R, total +616R, PF 1.27, DD maks 244R | 327 trade, menang 27%, rata +0.11R, total +35R, PF 1.17, DD maks 31R |
| `core|live|sl=3.0|long|rezim=on` | 3982 trade, menang 55%, rata +0.11R, total +444R, PF 1.36, DD maks 62R | 257 trade, menang 46%, rata +0.11R, total +28R, PF 1.32, DD maks 8R |
| `breakout|trail|sl=1.5|both|rezim=off` | 4784 trade, menang 28%, rata +0.09R, total +426R, PF 1.14, DD maks 272R | 634 trade, menang 29%, rata +0.11R, total +67R, PF 1.18, DD maks 61R |
| `breakout|live|sl=1.5|both|rezim=on` | 5450 trade, menang 52%, rata +0.03R, total +154R, PF 1.06, DD maks 95R | 652 trade, menang 53%, rata +0.10R, total +68R, PF 1.24, DD maks 23R |
| `pullback|trail|sl=3.0|both|rezim=off` | 4051 trade, menang 41%, rata +0.15R, total +601R, PF 1.35, DD maks 62R | 383 trade, menang 40%, rata +0.10R, total +40R, PF 1.25, DD maks 24R |
| `pullback|hybrid|sl=3.0|both|rezim=off` | 4051 trade, menang 41%, rata +0.14R, total +561R, PF 1.33, DD maks 60R | 383 trade, menang 40%, rata +0.10R, total +38R, PF 1.24, DD maks 24R |
| `breakout|live|sl=3.0|both|rezim=off` | 3377 trade, menang 53%, rata +0.07R, total +225R, PF 1.2, DD maks 56R | 285 trade, menang 52%, rata +0.10R, total +28R, PF 1.29, DD maks 10R |
| `breakout|trail|sl=2.0|long|rezim=on` | 2707 trade, menang 37%, rata +0.19R, total +505R, PF 1.32, DD maks 162R | 231 trade, menang 34%, rata +0.10R, total +23R, PF 1.17, DD maks 22R |
| `core|live|sl=3.0|both|rezim=on` | 4443 trade, menang 55%, rata +0.09R, total +419R, PF 1.3, DD maks 55R | 354 trade, menang 48%, rata +0.09R, total +33R, PF 1.3, DD maks 18R |
| `breakout|hybrid|sl=1.5|both|rezim=off` | 4784 trade, menang 32%, rata +0.06R, total +291R, PF 1.1, DD maks 264R | 634 trade, menang 33%, rata +0.09R, total +59R, PF 1.16, DD maks 62R |
| `core|live|sl=3.0|long|rezim=off` | 4175 trade, menang 55%, rata +0.10R, total +432R, PF 1.33, DD maks 51R | 274 trade, menang 45%, rata +0.09R, total +24R, PF 1.27, DD maks 10R |
| `core|live|sl=2.0|both|rezim=on` | 6949 trade, menang 53%, rata +0.06R, total +410R, PF 1.14, DD maks 100R | 735 trade, menang 54%, rata +0.09R, total +63R, PF 1.23, DD maks 29R |
| `core|live|sl=3.0|both|rezim=off` | 4763 trade, menang 54%, rata +0.08R, total +389R, PF 1.25, DD maks 55R | 384 trade, menang 49%, rata +0.09R, total +33R, PF 1.28, DD maks 18R |
| `breakout|hybrid|sl=2.0|long|rezim=on` | 2707 trade, menang 38%, rata +0.16R, total +424R, PF 1.27, DD maks 162R | 231 trade, menang 35%, rata +0.09R, total +20R, PF 1.15, DD maks 20R |
| `core|live|sl=2.0|long|rezim=on` | 5737 trade, menang 53%, rata +0.08R, total +473R, PF 1.19, DD maks 96R | 435 trade, menang 52%, rata +0.08R, total +36R, PF 1.2, DD maks 17R |
| `core|live|sl=2.0|both|rezim=off` | 7644 trade, menang 52%, rata +0.05R, total +365R, PF 1.11, DD maks 109R | 845 trade, menang 54%, rata +0.08R, total +69R, PF 1.22, DD maks 36R |
| `breakout|trail|sl=2.0|long|rezim=off` | 2835 trade, menang 37%, rata +0.18R, total +504R, PF 1.3, DD maks 173R | 243 trade, menang 33%, rata +0.08R, total +20R, PF 1.14, DD maks 25R |
| `pullback|trail|sl=1.5|both|rezim=off` | 8678 trade, menang 26%, rata +0.12R, total +1072R, PF 1.2, DD maks 179R | 1178 trade, menang 26%, rata +0.08R, total +94R, PF 1.14, DD maks 85R |
| `pullback|trail|sl=2.0|long|rezim=on` | 4291 trade, menang 36%, rata +0.24R, total +1029R, PF 1.45, DD maks 74R | 337 trade, menang 31%, rata +0.08R, total +26R, PF 1.13, DD maks 23R |
| `breakout|live|sl=2.0|both|rezim=off` | 4987 trade, menang 51%, rata +0.03R, total +149R, PF 1.07, DD maks 80R | 578 trade, menang 51%, rata +0.07R, total +42R, PF 1.17, DD maks 36R |
| `pullback|trail|sl=2.0|both|rezim=off` | 6548 trade, menang 33%, rata +0.12R, total +795R, PF 1.22, DD maks 120R | 812 trade, menang 32%, rata +0.07R, total +59R, PF 1.13, DD maks 46R |
| `core|live|sl=struct|long|rezim=on` | 7175 trade, menang 52%, rata +0.05R, total +378R, PF 1.11, DD maks 151R | 605 trade, menang 53%, rata +0.07R, total +43R, PF 1.15, DD maks 26R |
| `pullback|live|sl=3.0|both|rezim=off` | 5319 trade, menang 53%, rata +0.06R, total +323R, PF 1.19, DD maks 49R | 519 trade, menang 54%, rata +0.07R, total +36R, PF 1.24, DD maks 14R |
| `breakout|hybrid|sl=1.5|long|rezim=off` | 3470 trade, menang 34%, rata +0.13R, total +454R, PF 1.21, DD maks 243R | 327 trade, menang 30%, rata +0.07R, total +22R, PF 1.11, DD maks 27R |
| `breakout|hybrid|sl=2.0|long|rezim=off` | 2835 trade, menang 38%, rata +0.15R, total +425R, PF 1.26, DD maks 173R | 243 trade, menang 35%, rata +0.07R, total +16R, PF 1.11, DD maks 24R |
| `core|live|sl=struct|both|rezim=on` | 9076 trade, menang 52%, rata +0.03R, total +268R, PF 1.06, DD maks 149R | 1113 trade, menang 53%, rata +0.07R, total +73R, PF 1.16, DD maks 41R |
| `core|live|sl=struct|both|rezim=off` | 10075 trade, menang 51%, rata +0.02R, total +209R, PF 1.04, DD maks 183R | 1290 trade, menang 53%, rata +0.06R, total +72R, PF 1.13, DD maks 49R |
| `core|live|sl=2.0|long|rezim=off` | 6098 trade, menang 53%, rata +0.07R, total +455R, PF 1.17, DD maks 82R | 473 trade, menang 51%, rata +0.06R, total +26R, PF 1.13, DD maks 20R |
| `pullback|hybrid|sl=2.0|both|rezim=off` | 6548 trade, menang 34%, rata +0.10R, total +620R, PF 1.17, DD maks 108R | 812 trade, menang 33%, rata +0.06R, total +44R, PF 1.1, DD maks 44R |
| `pullback|hybrid|sl=2.0|long|rezim=on` | 4291 trade, menang 36%, rata +0.20R, total +862R, PF 1.38, DD maks 67R | 337 trade, menang 32%, rata +0.05R, total +18R, PF 1.09, DD maks 24R |
| `pullback|hybrid|sl=3.0|long|rezim=on` | 2964 trade, menang 44%, rata +0.21R, total +634R, PF 1.54, DD maks 45R | 201 trade, menang 38%, rata +0.05R, total +10R, PF 1.12, DD maks 15R |
| `pullback|trail|sl=3.0|long|rezim=on` | 2964 trade, menang 43%, rata +0.23R, total +675R, PF 1.58, DD maks 45R | 201 trade, menang 38%, rata +0.05R, total +10R, PF 1.11, DD maks 15R |
| `core|live|sl=struct|long|rezim=off` | 7687 trade, menang 52%, rata +0.04R, total +330R, PF 1.09, DD maks 148R | 665 trade, menang 52%, rata +0.04R, total +28R, PF 1.09, DD maks 32R |
| `breakout|live|sl=2.0|long|rezim=on` | 3665 trade, menang 52%, rata +0.06R, total +235R, PF 1.15, DD maks 74R | 288 trade, menang 49%, rata +0.04R, total +12R, PF 1.09, DD maks 15R |
| `pullback|trail|sl=1.5|long|rezim=on` | 5476 trade, menang 29%, rata +0.24R, total +1340R, PF 1.41, DD maks 112R | 481 trade, menang 24%, rata +0.04R, total +19R, PF 1.06, DD maks 38R |
| `pullback|hybrid|sl=1.5|both|rezim=off` | 8678 trade, menang 30%, rata +0.08R, total +698R, PF 1.13, DD maks 164R | 1178 trade, menang 29%, rata +0.04R, total +47R, PF 1.07, DD maks 84R |
| `breakout|live|sl=1.5|both|rezim=off` | 6300 trade, menang 51%, rata +0.01R, total +37R, PF 1.01, DD maks 128R | 805 trade, menang 50%, rata +0.04R, total +30R, PF 1.08, DD maks 48R |
| `pullback|live|sl=3.0|both|rezim=on` | 4442 trade, menang 54%, rata +0.09R, total +393R, PF 1.28, DD maks 70R | 397 trade, menang 53%, rata +0.04R, total +14R, PF 1.12, DD maks 14R |
| `pullback|live|sl=1.5|both|rezim=on` | 9331 trade, menang 51%, rata +0.01R, total +113R, PF 1.02, DD maks 179R | 1222 trade, menang 54%, rata +0.03R, total +40R, PF 1.08, DD maks 73R |
| `pullback|trail|sl=2.0|long|rezim=off` | 4645 trade, menang 35%, rata +0.23R, total +1061R, PF 1.42, DD maks 63R | 377 trade, menang 30%, rata +0.03R, total +12R, PF 1.05, DD maks 29R |
| `pullback|live|sl=2.0|both|rezim=on` | 7223 trade, menang 51%, rata +0.04R, total +277R, PF 1.09, DD maks 123R | 876 trade, menang 51%, rata +0.03R, total +27R, PF 1.08, DD maks 56R |
| `pullback|trail|sl=1.5|long|rezim=off` | 5986 trade, menang 28%, rata +0.24R, total +1432R, PF 1.4, DD maks 85R | 546 trade, menang 23%, rata +0.03R, total +16R, PF 1.04, DD maks 38R |
| `pullback|trail|sl=3.0|long|rezim=off` | 3147 trade, menang 43%, rata +0.23R, total +714R, PF 1.57, DD maks 48R | 217 trade, menang 37%, rata +0.03R, total +6R, PF 1.06, DD maks 15R |
| `pullback|hybrid|sl=3.0|long|rezim=off` | 3147 trade, menang 43%, rata +0.21R, total +666R, PF 1.54, DD maks 47R | 217 trade, menang 38%, rata +0.03R, total +5R, PF 1.06, DD maks 15R |
| `breakout|live|sl=2.0|long|rezim=off` | 3849 trade, menang 52%, rata +0.06R, total +230R, PF 1.14, DD maks 71R | 305 trade, menang 48%, rata +0.02R, total +6R, PF 1.04, DD maks 16R |
| `pullback|hybrid|sl=1.5|long|rezim=on` | 5476 trade, menang 33%, rata +0.18R, total +986R, PF 1.3, DD maks 110R | 481 trade, menang 28%, rata +0.01R, total +4R, PF 1.01, DD maks 37R |
| `pullback|hybrid|sl=2.0|long|rezim=off` | 4645 trade, menang 36%, rata +0.19R, total +871R, PF 1.35, DD maks 58R | 377 trade, menang 31%, rata +0.01R, total +2R, PF 1.01, DD maks 28R |
| `pullback|live|sl=1.5|both|rezim=off` | 11682 trade, menang 50%, rata -0.01R, total -132R, PF 0.98, DD maks 203R | 1657 trade, menang 53%, rata +0.00R, total +4R, PF 1.01, DD maks 81R |
| `pullback|live|sl=2.0|both|rezim=off` | 8911 trade, menang 50%, rata +0.01R, total +66R, PF 1.02, DD maks 116R | 1167 trade, menang 50%, rata +0.00R, total +2R, PF 1.0, DD maks 49R |
| `pullback|live|sl=3.0|long|rezim=on` | 3923 trade, menang 55%, rata +0.10R, total +405R, PF 1.33, DD maks 66R | 267 trade, menang 50%, rata -0.01R, total -2R, PF 0.98, DD maks 15R |
| `breakout|live|sl=1.5|long|rezim=on` | 4500 trade, menang 52%, rata +0.03R, total +135R, PF 1.06, DD maks 106R | 406 trade, menang 50%, rata -0.01R, total -4R, PF 0.98, DD maks 28R |
| `pullback|live|sl=3.0|long|rezim=off` | 4215 trade, menang 55%, rata +0.10R, total +406R, PF 1.31, DD maks 48R | 292 trade, menang 49%, rata -0.01R, total -4R, PF 0.96, DD maks 15R |
| `pullback|live|sl=2.0|long|rezim=on` | 5751 trade, menang 52%, rata +0.06R, total +346R, PF 1.14, DD maks 96R | 422 trade, menang 47%, rata -0.02R, total -8R, PF 0.96, DD maks 28R |
| `pullback|hybrid|sl=1.5|long|rezim=off` | 5986 trade, menang 32%, rata +0.17R, total +1031R, PF 1.29, DD maks 84R | 546 trade, menang 27%, rata -0.02R, total -11R, PF 0.97, DD maks 39R |
| `breakout|live|sl=1.5|long|rezim=off` | 4744 trade, menang 52%, rata +0.02R, total +90R, PF 1.04, DD maks 121R | 428 trade, menang 49%, rata -0.03R, total -11R, PF 0.95, DD maks 30R |
| `pullback|live|sl=1.5|long|rezim=on` | 7201 trade, menang 51%, rata +0.03R, total +187R, PF 1.05, DD maks 144R | 584 trade, menang 51%, rata -0.03R, total -16R, PF 0.95, DD maks 34R |
| `pullback|live|sl=2.0|long|rezim=off` | 6311 trade, menang 51%, rata +0.05R, total +293R, PF 1.11, DD maks 83R | 476 trade, menang 46%, rata -0.06R, total -27R, PF 0.88, DD maks 46R |
| `pullback|live|sl=1.5|long|rezim=off` | 8022 trade, menang 51%, rata +0.02R, total +133R, PF 1.03, DD maks 128R | 666 trade, menang 49%, rata -0.06R, total -42R, PF 0.88, DD maks 59R |

_Catatan: daftar crypto memakai volume hari ini (survivorship bias) sehingga hasil crypto cenderung terlalu bagus. Berita, on-chain, smart money & funding tidak punya data historis sehingga tidak diuji._

# Market Agent: Alert Saham IDX & Crypto ke Telegram

Bot ini berjalan otomatis (bawaan: setiap 3 jam):

1. **Memindai semua aset**: seluruh saham IDX (+ saham AS, opsional) dan **semua crypto yang bisa
   ditradingkan** di exchange (spot + perpetual, volume 24 jam ≥ $1 juta).
2. **Menyaring secara kuantitatif** (gratis, tanpa AI): volume spike, pergerakan besar, breakout/breakdown,
   RSI, MACD cross, golden/death cross, dan aset yang sedang disebut di berita.
3. **Mengumpulkan data pendukung** untuk kandidat teratas (20 saham + 20 crypto):
   berita (RSS + Google News), dan untuk crypto: **Open Interest**, **funding rate**,
   **sentimen X** (lonjakan mention + isi postingan), serta **Fear & Greed Index**.
4. **Analisis**: Claude (Haiku, murah) menggabungkan berita dan teknikal, lalu memberi arah awal; keputusan akhir **HIGH**, **MODERATE**, atau *skip* oleh 7 pilar.
   **Jika Claude tidak tersedia** (tanpa API key, kredit habis, atau error), bot **otomatis** memakai analisis
   berbasis aturan yang gratis, jadi sinyal tetap terkirim.
5. **Mengirim ke Telegram** hanya yang layak, tanpa spam (ada cooldown per aset).

Contoh pesan:

```
🟢🟢 HIGH BUY
SOL/USDT (Crypto) · $182.40 (+4.30%)

💡 ...
📰 Alasan: ...
🚀 Potensi: ...
📊 Teknikal: ...
🧭 Pilar: 6/6 ✅ · ⭐ wajib 3/3
   ✅ Berita: material: "..."
   ✅ RSI: RSI 68 (momentum naik)
   ✅ MACD: MACD histogram positif
   ✅ MA/Chart: Harga > MA20 > MA50
   ✅ Open Interest: OI +15.4% / harga +4.3% → uang baru masuk ke posisi long
   ✅ Funding: +0.010%/8j → sehat, posisi belum berlebihan
   ✅ Smart money: akumulasi: whale beli $2.40jt vs jual $600rb dlm 20 mnt, top trader L/S 1.68 (+12% 24j), taker buy 80%, CMF +0.31
🎯 Level: ...
⚠️ Risiko: ...
```

### Chart otomatis
Setiap sinyal dikirim dengan **gambar chart harian** (120 candle terakhir), berisi:
- Candlestick, **MA20 / MA50 / MA200**, garis **support & resisten**, dan harga terakhir
- Panel **Volume** (dengan rata-rata 20 hari), **RSI** (garis 30/50/70), dan **MACD**

Di Telegram, chart dikirim lebih dulu sebagai foto dengan ringkasan singkat. Analisis lengkap dikirim
sebagai **balasan** di bawah foto tersebut. Jika chart gagal dibuat, analisis teks tetap terkirim.
Matikan dengan `charts: enabled: false` di `config.yaml`. Saat `--dry-run`, chart disimpan ke folder `charts/`.

### Rencana trading: Entry, SL, TP1/TP2/TP3
Setiap sinyal disertai rencana trading yang dihitung otomatis (juga digambar di chart):

| Bagian | Cara menghitung |
|---|---|
| **Entry (dieksekusi)** | Harga **saat sinyal dikirim**. Posisi dianggap langsung terbuka, dan pelacak menghitung TP/SL dari harga ini |
| **Recommended Entry** | Saran harga yang lebih baik: pullback (BUY) / pantulan (SELL) ke level terdekat dalam 1,5x ATR, lengkap dengan R:R jika entry di sana. Hanya saran, tidak memengaruhi pelacakan |
| **SL** | Di balik support (BUY) / resisten (SELL) terdekat yang berjarak **1x–2x ATR** harian + buffer 0,2x ATR. Tanpa struktur: 1,5x ATR |
| **TP1 / TP2 / TP3** | **1R / 2R / 3R** (R = jarak entry ke SL). Jika ada level Fibonacci/MA/swing dekat target, TP diletakkan sedikit sebelum level itu |
| **Ukuran posisi** | Saran ukuran posisi jika risiko maksimal 1% modal per trade |

**Batas SL per pasar:** crypto 12%, saham AS & IDX 8%, komoditas 7%. Lebih lebar dari batas, sinyal **tidak dikirim**
(log: `DILEWATI SL terlalu lebar`). Harga saham IDX dibulatkan ke fraksi BEI, saham AS ke $0,01.
Pengelolaan: keluar 1/3 di TP1 lalu SL ke entry, 1/3 di TP2 lalu SL ke TP1, sisa di TP3. Diatur di `config.yaml` → `trade_plan`.

### Pelacak sinyal: update TP1 / TP2 / TP3 / SL
Setiap sinyal yang terkirim dilacak otomatis di setiap putaran bot, memakai candle 15 menit sejak sinyal dikirim.
Update dikirim sebagai **balasan langsung ke pesan sinyal aslinya** di Telegram.

| Kejadian | Pesan | Lanjut dilacak? |
|---|---|---|
| TP1 tersentuh | 📷 Foto chart + 🎯 TP1 TERCAPAI, profit %, total profit terkunci, SL digeser ke **entry (break-even)** | Ya |
| TP2 tersentuh | 📷 Foto chart + 🎯 TP2 TERCAPAI, total profit terkunci, SL digeser ke **TP1** | Ya |
| TP3 tersentuh | 📷 Foto chart + 🏁 Semua target tercapai, total hasil posisi | **Tidak, sinyal selesai** |
| SL awal tersentuh | 📷 Foto chart + 🛑 STOP LOSS, rugi %, total hasil posisi | **Tidak, sinyal ditutup** |
| SL di entry / TP1 tersentuh | 📷 Foto chart + 🔒 Keluar di break-even / trailing stop, total hasil posisi | **Tidak, sinyal ditutup** |
| Muncul sinyal arah sebaliknya | 🔄 Sinyal berbalik arah | **Tidak, diganti sinyal baru** |
| 30 hari tanpa TP3/SL | ⌛ Kedaluwarsa | **Tidak** |

Aturan penting:
- Jika TP dan SL tersentuh dalam **candle 15 menit yang sama**, dianggap **SL lebih dulu** (konservatif).
- Selama sinyal masih dilacak, sinyal baru untuk aset dan arah yang sama **tidak dikirim ulang**.
- Pergeseran SL otomatis bisa dimatikan di `config.yaml` → `tracking`.
- Data pelacakan disimpan di `state/trades.json` (jangan ditimpa saat mengunggah versi baru).

### Pasar yang dipantau
| Pasar | Daftar aset | Sinyal yang dikirim |
|---|---|---|
| Saham IDX | Semua saham likuid (Senin–Jumat 08:00–17:00 WIB) | **HIGH BUY & MODERATE BUY** (short selling BEI sedang ditiadakan) |
| Saham AS | Big cap ≥ $200 miliar, 50 terbesar (Yahoo screener) | HIGH/MODERATE BUY & SELL |
| Komoditas | Emas (GC=F), Perak (SI=F), Minyak WTI (CL=F) | HIGH/MODERATE BUY & SELL |
| Crypto | Semua koin likuid (≥ $300 ribu/24 jam) di OKX + exchange tambahan (Gate, KuCoin, MEXC, Bitget) | HIGH/MODERATE BUY & SELL |

Aturan per pasar bisa diubah di `config.yaml` → `signal_rules`.

### Smart money: sumber data per pasar
| Pasar | Data uang masuk/keluar | Sumber | Keterlambatan |
|---|---|---|---|
| Komoditas | Posisi bersih **Managed Money** (hedge fund/CTA), perubahan 1 & 4 minggu | **CFTC Commitments of Traders** (resmi pemerintah AS) | Data Selasa, terbit Jumat |
| Komoditas | **Open Interest** mingguan (menggantikan sumber "Volume", karena volume futures di Yahoo tidak andal) | CFTC | Data Selasa, terbit Jumat |
| Saham AS | **Pembelian insider** di pasar terbuka (90 hari) | SEC Form 4 (via Yahoo Finance) | 2 hari kerja |
| Saham AS | Perubahan kepemilikan **institusi besar** | SEC 13F (via Yahoo Finance) | Per kuartal, s.d. 45 hari |
| Saham AS | Perubahan **short interest** | FINRA (via Yahoo Finance) | 2x sebulan |
| Saham IDX | **Net beli/jual asing** 5 hari | Situs BEI | Harian, *hanya jika situs BEI bisa diakses* |
| Crypto | Whale trades, top trader L/S, taker flow | Exchange (OKX/Binance) | Real-time |
| Semua | CMF, OBV, hari akumulasi/distribusi | Harga & volume harian | Harian |

Catatan jujur:
- **Data asing BEI biasanya diblokir dari server GitHub (luar negeri).** Di GitHub, smart money saham IDX
  memakai proxy volume (CMF/OBV). Jalankan bot di komputer/VPS di Indonesia agar data asing BEI terbaca.
- Penjualan insider saham AS sengaja diabaikan: di saham big cap kebanyakan terjadwal (10b5-1), bukan sinyal.
- Data CFTC dan 13F memang terlambat; dipakai sebagai konfirmasi arah posisi besar, bukan pemicu harian.

### Mode tes Telegram
Untuk melihat contoh sinyal dan update TP/SL tanpa menunggu pasar: **Actions → market-agent → Run workflow**,
pilih **mode: tes-telegram**, lalu **Run workflow**. Bot mengirim (semua diberi label 🧪 TES):
1. Contoh sinyal dari data BTC saat ini (chart + analisis + rencana trading)
2. Skenario A: TP1 → TP2 → TP3 (dengan foto chart), sebagai balasan pesan contoh
3. Skenario B: SL tersentuh (dengan foto chart)

Mode tes tidak menyimpan apa pun, jadi cooldown dan pelacakan sinyal sungguhan tidak terpengaruh.
Di komputer sendiri: `python run.py --test-telegram` (tambahkan `--dry-run` untuk mencetak tanpa mengirim).

### Label sinyal: sistem 7 pilar (MODERATE & HIGH)
Setiap sinyal dinilai dari **7 pilar bukti yang berbeda jenis** (bukan banyaknya indikator: RSI, MACD dan MA
dihitung dari harga yang sama, jadi digabung menjadi satu suara). Tiap pilar ✅ (mendukung), ❌ (berlawanan),
atau ➖ (netral / tidak ada data). ⭐ = pilar wajib.

| # | Pilar | Isi |
|---|---|---|
| 1 | ⭐ **Tren** | Harga vs MA200 & return ~12 bulan (time-series momentum) |
| 2 | ⭐ **Aliran uang** (saham, komoditas) / ⭐ **On-chain** (crypto) | Saham & komoditas: smart money (insider / institusi / asing / COT) + Volume / OI. **Crypto: TVL DefiLlama bersih** (uang masuk/keluar di protokol atau blockchain, dikurangi pergerakan seluruh DeFi) + arus whale + Open Interest / Volume |
| 3 | **Rezim** | Saham: tren IHSG / S&P 500 · Emas & perak: imbal hasil riil AS + DXY · Crypto: tren BTC hanya **bonus** (altcoin tidak wajib mengikuti BTC) |
| 4 | **Katalis** | Berita spesifik aset (+ kejutan laba untuk saham). **Crypto: wajib ⭐** (harus ada berita baik/buruk tentang koin itu) |
| 5 | **Kekuatan relatif** | Dekat high/low 52 minggu, kinerja vs indeks / BTC |
| 6 | **Posisi** | Funding rate (crypto perpetual) & sentimen X |
| 7 | **Timing** | RSI + MACD + MA digabung |

| Label | Syarat |
|---|---|
| 🟢🟢 **HIGH BUY** / 🔴🔴 **HIGH SELL** | Pilar wajib ✅, Katalis + Kekuatan relatif + Timing ✅, Rezim ✅ (jika berlaku), **tanpa ❌**, pilar ✅ ≥ jumlah pilar yang berlaku − 1 (minimal 5) |
| 🟢 **MODERATE BUY** / 🔴 **MODERATE SELL** | Pilar wajib ✅, Katalis **atau** Kekuatan relatif ✅, Rezim tidak berlawanan, **minimal 4 pilar ✅**, maks. 1 pilar ❌ (bukan pilar wajib) |
| *(tidak dikirim)* | Selain itu, atau kena **veto**: Smart money ❌, funding terlalu ramai, laporan laba saham dalam 2 hari |

Saham IDX: **HIGH BUY dan MODERATE BUY** saja (tanpa SELL), dan Smart money wajib ✅.
Ambang diatur di `config.yaml` → `pillars`. Untuk menerima **HIGH saja**, set `send_low_conviction: false`.

### Filter kualitas tambahan (dari evaluasi hasil trade)
| Filter | Aturan | Alasan |
|---|---|---|
| **Filter BTC** | **Dimatikan.** Kunci crypto kini pilar wajib **On-chain + Berita**. Bisa dinyalakan lagi: `filters.btc_filter: true` | |
| **Jangan kejar harga** | Lewati jika harga sudah > **2,5x ATR** dari MA20 (BUY di atas / SELL di bawah). Tunggu pullback ke Recommended Entry | Entry setelah lonjakan besar rawan langsung koreksi ke SL |
| **Peringatan eksposur** | Jika sudah ada **4** posisi searah per pasar (komoditas 2) yang **masih berisiko** (belum TP1), sinyal berikutnya **tetap dikirim** dengan label **⚠️ Eksposur tinggi** (log: `PERINGATAN eksposur`). Anda yang memutuskan. Set `exposure_mode: hold` untuk menahannya | Satu gerakan pasar tidak boleh memukul banyak posisi sekaligus. Posisi yang sudah TP1 (SL di entry) tidak dihitung |
| **Time stop** | TP1 belum tercapai dalam **7 hari** (crypto) / **14 hari kalender = 10 hari bursa** (saham, komoditas) → posisi ditutup di harga saat itu, dengan update + foto chart | Modal tidak terikat di posisi yang tidak bergerak |

Semua diatur di `config.yaml` → `filters` dan `tracking`.

### Jurnal & laporan mingguan
Setiap sinyal yang dikirim menyimpan **jurnal**: status ke-7 pilar, filter (jarak ke MA20 dalam ATR, kinerja vs BTC),
SL %, ATR, RSI. Setiap **Senin pagi (putaran pertama setelah 08:00 WIB)** Telegram menerima **Laporan Kinerja Mingguan**:
- hasil minggu ini & sepanjang waktu: jumlah trade, menang/kalah, win rate, total & rata-rata **R**
  (1R = jarak entry ke SL; keluar bertahap 1/3 per TP), plus posisi terbuka yang profitnya sudah terkunci
- hasil per pasar & arah (mis. Crypto BUY vs Crypto SELL), per tingkat (HIGH / MODERATE)
- **pilar mana yang paling sering benar** (win rate saat pilar ✅ vs tidak), sebagai dasar penyesuaian
- posisi terbuka: bebas risiko vs masih berisiko

Kirim laporan manual: `python run.py --report`. Jadwal diatur di `config.yaml` → `report`.

Deteksi dini yang dihitung:
- **Akumulasi diam-diam**: OBV & CMF naik padahal harga 10 hari belum bergerak (±3%).
- **OI naik saat harga datar & funding ≤ 0**: short menumpuk, potensi short squeeze naik.
- **RSI 40–50 yang sedang naik**: momentum mulai pulih.
- **Breakout bervolume / lonjakan volume ≥ 2x**: uang baru masuk (saham & spot).

Aturan indikator (dicek oleh kode, bukan tebakan AI):
- **RSI**: Buy jika 50–75, baru keluar dari oversold (<30), atau 40–50 dan sedang naik (dini). Sell kebalikannya.
- **MACD**: Buy jika histogram positif atau bullish cross. Sell jika sebaliknya.
- **MA**: Buy jika Harga > MA20 > MA50 atau golden cross. Sell jika Harga < MA20 < MA50 atau death cross.
- **Open Interest**: Buy jika OI naik ≥3% bersama harga naik (uang baru masuk). ❌ jika harga naik karena short ditutup.
- **Funding**: ❌ untuk Buy jika ≥ +0,05%/8 jam (long terlalu ramai). ❌ untuk Sell jika ≤ −0,05%.

> Konfluensi meningkatkan kualitas sinyal, tetapi **tidak ada sinyal yang pasti benar**. Pasar bisa bergerak
> berlawanan walaupun semua sumber searah. Selalu gunakan manajemen risiko (stop loss di level invalidasi).

## Smart money / whale tracker
**Crypto** (data gratis dari exchange, bisa diakses dari GitHub lewat OKX):
- **Whale trades**: transaksi besar terbaru (≥ $50 ribu, atau ≥ 0,01% volume 24 jam koin itu). Total beli vs jual.
- **Top trader long/short ratio**: posisi trader terbesar di OKX/Binance dan perubahannya dalam 24 jam.
- **Taker flow**: persentase volume beli agresif vs jual agresif selama 24 jam.

**Saham & crypto** (dari grafik harga + volume):
- **CMF (Chaikin Money Flow)**: positif = uang cenderung masuk.
- **OBV**: tren volume kumulatif.
- **Hari akumulasi/distribusi**: hari bervolume besar yang ditutup dekat harga tertinggi/terendah.

Smart money dianggap ✅ jika tanda beli lebih banyak dari tanda jual minimal 2 poin (untuk Buy), dan ❌ jika
tandanya berlawanan. **Untuk saham IDX, ini adalah perkiraan dari harga & volume**, bukan data broker
summary atau net buy asing, karena data itu tidak tersedia gratis dari server GitHub.

## Setup (±15 menit, gratis kecuali biaya API Claude)

### 1. Buat bot Telegram
1. Di Telegram, chat **@BotFather** → kirim `/newbot` → ikuti instruksi → simpan **token**-nya.
2. Kirim pesan apa saja ke bot baru Anda (misalnya "halo").
3. Cari chat ID Anda:
   ```bash
   pip install requests
   TELEGRAM_BOT_TOKEN=token_anda python get_chat_id.py
   ```

### 2. Ambil API key Claude *(opsional)*
Buat di https://console.anthropic.com → API Keys. Akun baru mendapat kredit gratis untuk mencoba.
Bot memakai **Claude Haiku 5.5** (±$0,01 per putaran). Jika Anda tidak ingin memakai Claude sama sekali,
lewati langkah ini: bot otomatis berjalan dengan analisis berbasis aturan yang gratis.

### 3. Jalankan otomatis di GitHub Actions (disarankan)
1. Buat repository **private** baru di GitHub, lalu upload semua isi folder ini.
2. Buka **Settings → Secrets and variables → Actions → New repository secret**, lalu tambahkan:
   - `ANTHROPIC_API_KEY` *(opsional; tanpa ini bot memakai mode aturan gratis)*
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `X_BEARER_TOKEN` *(opsional, untuk sentimen X)*
3. Buka tab **Actions** → pilih *market-agent* → **Run workflow** untuk tes pertama.
4. Setelah itu bot berjalan sendiri setiap 3 jam (atur di `.github/workflows/scan.yml`).

### Alternatif: jalankan di komputer atau VPS sendiri
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...  TELEGRAM_BOT_TOKEN=...  TELEGRAM_CHAT_ID=...
python run.py --no-llm     # tes screener saja (gratis)
python run.py --dry-run    # analisis lengkap, pesan dicetak di layar
python run.py              # kirim ke Telegram
# opsional: export X_BEARER_TOKEN=...   untuk sentimen X
```
Untuk penjadwalan, tambahkan ke crontab: `7 * * * * cd /path/market-agent && python run.py`

---

## Mode gratis & cadangan otomatis

| Kondisi | Yang terjadi | Label di pesan |
|---|---|---|
| `ANTHROPIC_API_KEY` ada dan kredit cukup | Claude menganalisis | 🤖 Analisis: Claude AI |
| Kredit habis / API error di tengah putaran | Sisa putaran otomatis pakai aturan | 📐 Analisis: aturan otomatis |
| `ANTHROPIC_API_KEY` tidak di-set | Selalu pakai aturan (gratis total) | 📐 Analisis: aturan otomatis |
| `provider: rules` di `config.yaml` | Selalu pakai aturan, walau ada API key | 📐 Analisis: aturan otomatis |

**Cara kerja analisis berbasis aturan:**
- **Sentimen berita** dihitung dari kata kunci bahasa Indonesia dan Inggris. Kata kunci *material* (bobot 3)
  misalnya "laba naik", "akuisisi", "kontrak baru", "listing", "ETF", atau "gugatan", "PKPU", "delisting", "hack",
  "unlock". Kata kunci umum (bobot 1) misalnya "menguat", "anjlok", "rally", "crash".
- **Sentimen X** dihitung dari kata bullish/bearish di postingan (jika X diaktifkan).
- Setelah itu sinyal tetap harus lolos **aturan konfluensi** di atas, sama seperti analisis Claude.
- **MODERATE** (kandidat) jika ada berita searah dengan sebagian konfirmasi, atau teknikal kuat tanpa berita yang bertentangan.
- Sisanya dilewati (tidak dikirim).

Keterbatasannya: aturan tidak memahami konteks seperti AI. Misalnya, aturan tidak bisa menilai apakah berita
sudah "priced in" atau masih rumor. Selalu cek sumber beritanya.

## Crypto: semua koin, Open Interest, funding rate, dan sentimen X

### Semua koin yang bisa ditradingkan
Bot mengambil daftar pasar langsung dari exchange (lewat library `ccxt`): semua pair USDT/USDC,
baik perpetual futures maupun spot. Token leverage (BTC3L, dll.), stablecoin, dan koin dengan volume
24 jam di bawah $1 juta dibuang.

**Exchange mana yang dipakai?** Bot mencoba berurutan: `binance → bybit → okx → kucoinfutures → gate → hyperliquid`,
dan memakai yang pertama bisa diakses. **Binance dan Bybit memblokir server di Amerika Serikat**,
termasuk GitHub Actions. Di GitHub, bot biasanya otomatis jatuh ke exchange lain yang daftar koinnya
berbeda. Jika Anda ingin daftar koin **Binance**, jalankan bot di komputer sendiri di Indonesia atau di
VPS Singapura (lihat "Alternatif" di atas). Di Binance, data top trader & taker flow juga tersedia. Urutan exchange bisa diubah di `config.yaml`.

### Open Interest & funding rate
| Kondisi | Arti | Untuk BUY | Untuk SELL |
|---|---|---|---|
| Harga naik + OI naik ≥ 3% | Posisi long baru masuk | ✅ | |
| Harga naik + OI turun | Short ditutup, bukan uang baru | ❌ | |
| Funding ≤ −0,05% + harga naik | Short terlalu ramai, potensi short squeeze | ✅ | |
| Funding ≥ +0,05% | Long terlalu ramai, rawan long squeeze | ❌ | |
| Harga turun + OI naik ≥ 3% | Posisi short baru masuk | | ✅ |
| Funding ≥ +0,10% + harga turun | Long terlalu ramai, rawan long squeeze | | ✅ |

OI dan funding adalah 2 dari 7 sumber konfluensi untuk crypto perpetual. Funding dinormalisasi ke per 8 jam
untuk semua exchange.

### Sentimen X (opsional, berbayar)
X API memakai sistem bayar per pemakaian. Bot memakainya secara hemat, hanya untuk kandidat crypto teratas:
- **Lonjakan mention** (`$PEPE` dibicarakan berapa kali dibanding biasanya) untuk 15 kandidat.
  Satu request per koin.
- **Isi postingan** (10 postingan dengan engagement tertinggi) untuk 5 kandidat teratas, lalu Claude menilai
  sentimennya positif atau negatif dan mewaspadai shilling/pump terkoordinasi.

Cara mengaktifkan: daftar di https://console.x.com, beli kredit, buat App, salin **Bearer Token**,
lalu tambahkan sebagai secret `X_BEARER_TOKEN`. Tanpa token, bot tetap jalan tanpa sentimen X.

**Perkiraan biaya X** (cek harga terbaru di console.x.com): sekitar $0,005 per request counts dan
$0,005 per postingan dibaca. Dengan pengaturan bawaan, ±$0,33 per putaran.
Setiap 3 jam = 8 putaran per hari ≈ **$80/bulan**. Untuk menghemat, set `read_candidates: 0`
(hanya lonjakan mention, ≈ $18/bulan), atau kurangi `count_candidates`.

## Daftar SEMUA saham IDX (otomatis)
Bot mengambil daftar emiten dari situs IDX. Situs IDX memblokir server GitHub, jadi bot otomatis memakai
**screener Yahoo Finance** (semua saham di bursa Jakarta, sekitar 900+ emiten). Isi `tickers_idx.txt` selalu ikut
digabungkan; tambahkan kode di sana jika ada saham yang belum terpantau.

Saham hanya dipindai **Senin–Jumat pukul 08:00–17:00 WIB** (`stock_hours_wib`) agar hemat kuota GitHub.
Crypto dipindai 24 jam.

Saham dengan rata-rata transaksi di bawah Rp 5 miliar per hari otomatis diabaikan
(`min_avg_value_idr` di `config.yaml`) agar Anda tidak menerima sinyal dari saham gorengan yang tidak likuid.

## Pengaturan penting (`config.yaml`)
| Setting | Fungsi |
|---|---|
| `provider` | `claude` (pakai Claude, cadangan aturan) atau `rules` (selalu tanpa AI) |
| `tracking.*` | pelacak TP/SL: geser SL otomatis, batas hari pelacakan |
| `charts.enabled` / `charts.bars` | kirim gambar chart & jumlah candle yang ditampilkan |
| `model` | `claude-haiku-5-5` (murah) atau `claude-sonnet-5-5` (lebih tajam) |
| `send_low_conviction` | `false` = hanya kirim HIGH (tanpa MODERATE) |
| `min_confirmations_for_high` | jumlah indikator (dari RSI, MACD, MA) yang wajib searah untuk label HIGH |
| `max_candidates_stock` / `_crypto` | jumlah aset yang dianalisis Claude per putaran (memengaruhi biaya) |
| `universe.crypto.exchanges` | urutan exchange untuk daftar koin, OI, dan funding |
| `universe.crypto.min_volume_usd` | volume 24 jam minimum koin |
| `derivatives.*` | ambang funding dan OI |
| `x_sentiment.*` | berapa kandidat yang dicek di X (memengaruhi biaya X API) |
| `pillars.*` | jumlah pilar minimum untuk MODERATE / HIGH, veto laporan laba |
| `smart_money.*` | ambang transaksi whale |
| `cooldown_hours` | jeda sebelum aset yang sama boleh di-alert lagi |
| `volume_spike_ratio`, `big_move_pct_*` | sensitivitas screener |
| `general_feeds` | tambahkan RSS berita favorit Anda |
| `universe.us.*` | saham AS big cap: batas market cap, jumlah |
| `universe.commodity.items` | daftar komoditas (simbol Yahoo + kode kontrak CFTC) |
| `signal_rules` | sinyal yang boleh dikirim per pasar (IDX: HIGH & MODERATE BUY) |
| `tracking.*` | pelacak TP/SL: geser SL otomatis, batas hari pelacakan |
| `charts.enabled` / `charts.bars` | kirim gambar chart & jumlah candle yang ditampilkan |
| `model` | model Claude yang dipakai |

## Biaya
Pemindaian ribuan aset tidak memakai AI sama sekali. Claude hanya membaca ±40 kandidat per putaran.
Untuk menekan biaya, turunkan `max_candidates_stock` / `max_candidates_crypto` atau jarangkan jadwal.

## Catatan
- Data harga dari Yahoo Finance tertunda ±10–15 menit dan kadang membatasi request dari server.
  Jika banyak data gagal di GitHub Actions, jalankan di komputer/VPS sendiri.
- Bot mengingat alert yang sudah dikirim di `state/alerts.json`. Aset yang sama baru dikirim lagi setelah
  cooldown, kecuali conviction naik dari MODERATE ke HIGH atau arahnya berbalik.
- Ingin mengubah perilaku bot? Buka folder ini dengan Claude Code dan minta perubahannya langsung,
  misalnya "tambahkan indikator Stochastic" atau "kirim ringkasan harian jam 8 pagi".

## Sinyal bayangan (belajar dari sinyal yang diblokir)

Setup yang gagal karena **tepat satu hal** (satu veto: smart money / funding / anti-chase / laporan laba;
atau satu pilar yang kurang; atau SL terlalu lebar) dicatat di `state/shadow.json` dan dilacak TP/SL-nya
secara diam-diam (tanpa pesan Telegram). Laporan mingguan menambah bagian **🧪 Sinyal bayangan**: win rate
dan R per alasan blokir dalam 30 hari, dibandingkan dengan sinyal yang benar-benar dikirim.

- Rata-rata R yang diblokir **positif** (dan lebih baik dari sinyal terkirim) → filter itu membuang pemenang; pertimbangkan dilonggarkan.
- Rata-rata R yang diblokir **negatif** → filter bekerja; pertahankan.
- Kurang dari 5 trade → sampel kecil, belum disimpulkan.

Atur di `config.yaml` bagian `shadow` (`enabled`, `max_new_per_run`, `max_open`).

## Saham tokenisasi di daftar crypto

Exchange crypto kini menjual saham tokenisasi (Bitget `rIBM`, xStocks `TSLAX`, Ondo `AAPLON`, stock perps
OKX `NKE`). Agar slot kandidat crypto tidak habis untuk saham kecil, hanya yang saham dasarnya bernilai
pasar ≥ $100 miliar atau ada di `always_keep` (MSTR, COIN, HOOD, CRCL, SPY, QQQ) yang dipertahankan.
Deteksi memakai `data/us_stocks.json` (market cap saham AS) + nama koin CoinGecko, sehingga koin crypto
asli dengan tiker mirip (TON, STX, COMP, CAKE) tidak ikut terbuang. Berita untuk saham tokenisasi diambil
dari berita saham dasarnya. Atur di `config.yaml` → `universe.crypto.tokenized_stocks`.

## Laporan "tidak ada sinyal"

Jika sebuah putaran tidak mengirim sinyal, bot mengirim ringkasan ke Telegram: jumlah aset & kandidat,
alasan terbanyak sinyal tidak dikirim (pilar wajib kosong, veto anti-chase / smart money / funding, cooldown,
SL terlalu lebar), 5 setup yang paling dekat lolos beserta kekurangannya, serta suasana pasar (TVL DeFi,
Fear & Greed). Agar channel tidak banjir, paling sering tiap `no_signal_report.every_hours` jam (default 4;
isi 1 untuk setiap putaran).

## Pilar wajib netral (MODERATE)

Pilar wajib yang **➖ (data kosong / netral)** tidak sama dengan **❌ (berlawanan)**. Untuk MODERATE, maksimal
`pillars.mandatory_missing_ok` (default 1) pilar wajib boleh ➖, asalkan Tren ✅, tidak ada pilar wajib ❌, dan
syarat jumlah pilar tetap terpenuhi. Pesan sinyal menandainya ("ℹ️ Pilar wajib … netral"). HIGH tetap butuh
semua pilar wajib ✅.

## Penyesuaian otomatis (bot belajar sendiri)

Setiap Senin, bersama laporan kinerja, `agent/tuning.py` menilai trade yang sudah selesai (45 hari):
sinyal asli (`state/trades.json`) dan sinyal bayangan (`state/shadow.json`). Jika suatu filter terbukti
membuang setup yang menang, filter dilonggarkan satu langkah; jika suatu kelonggaran terbukti merugi, setelan
diketatkan satu langkah. Setelan yang bisa diatur bot dan batas amannya:

| Setelan | Batas | Langkah |
|---|---|---|
| anti-chase `filters.max_extension_atr` | 2,5–5,0 × ATR | 0,5 |
| skor berita `news.min_score` | 1,0–3,0 | 0,5 |
| veto smart money `smart_money.veto_min_signals` | 1–3 tanda | 1 |
| pilar wajib netral `pillars.mandatory_missing_ok` | 0–1 | 1 |
| minimal pilar MODERATE `pillars.moderate_min_ok` | 4–5 | 1 |
| batas SL per pasar `trade_plan.max_sl_pct` | crypto 12–20%, saham 6–12%, komoditas 5–10% | 2 / 1 |

Syarat: minimal 8 trade selesai per kelompok, rata-rata ≥ +0,3R (longgarkan) atau ≤ −0,3R (ketatkan), dan
setelan yang sama paling cepat diubah lagi 14 hari kemudian. Hasilnya disimpan di `state/tuning.json`
(mengalahkan `config.yaml`) dan dilaporkan di bagian **🧠 Penyesuaian otomatis**. `tuning.enabled: false`
membekukan setelan; hapus `state/tuning.json` untuk kembali ke `config.yaml`.

## Backtest (menguji strategi dengan data historis)

`backtest/` berisi mesin backtest harian (data 2022–sekarang: ±70 crypto OKX, 50 saham AS, 20 saham IDX,
emas/perak/minyak). Ia menguji 108 varian: keluarga sinyal masuk (`core` = bagian teknikal bot sekarang,
`breakout` = Donchian 55 hari searah MA200, `pullback` = koreksi ke MA20 dalam tren) × cara keluar
(`live` = TP 1/2/3R seperti sekarang, `trail` = trailing 3×ATR, `hybrid`) × lebar SL × arah × filter rezim.
Varian dipilih dari data **in-sample** (s.d. 30 Jun 2025) lalu diuji di **out-of-sample** (sesudahnya).

Jalankan: tab **Actions → backtest → Run workflow** (±10–30 menit). Hasil tersimpan di
`backtest/REPORT.md`, `backtest/results.json`, `backtest/trades_top.csv.gz`.

## Strategi v3 (aktif sejak 27 Des 2026): berbasis hasil backtest

Hasil backtest (`backtest/REPORT.md`, data 2022–2026, 128 aset) menunjukkan dua hal:
1. **Cara keluar adalah sumber keunggulan.** TP tetap 1R/2R/3R + time stop hanya ±0R. Trailing stop
   (biarkan profit berjalan) mengubah entry yang sama menjadi +0,2..+0,3R per trade di data uji.
2. **7 pilar tidak memprediksi hasil** (jurnal 254 trade): pilar ✅ dan ❌ hasilnya sama.

Karena itu keputusan sinyal sekarang memakai `agent/strategy.py`, yang memanggil logika yang SAMA dengan
backtest (`backtest/engine.py`) pada candle harian terakhir yang sudah tutup:

| Pasar | Masuk | SL | Arah | Uji out-of-sample |
|---|---|---|---|---|
| Saham AS | momentum searah tren (core) | struktur | BUY | +0,28R/trade, PF 1,5, 289 trade |
| Komoditas | core | struktur | BUY | positif, sampel kecil |
| Crypto (80 teratas) | core atau breakout 55 hari | 3×ATR | BUY & SELL | +0,25..+0,34R, PF 1,6–2,2 |
| IDX | — | — | nonaktif | tidak ada varian yang konsisten untung |

Keluar: SL awal → ke entry setelah harga **tutup** ≥ +1R → trailing 3×ATR dari harga tutup terbaik.
Tidak ada TP tetap; +1R/+2R/+3R hanya penanda. Win rate ±30–40%: banyak rugi kecil, sedikit untung besar.
Pilar tetap ditampilkan dan menentukan HIGH (skor ≥ 0,6 tanpa ❌, risiko 1%) atau MODERATE (0,5%).
Satu-satunya yang menahan sinyal: laporan laba ≤ 2 hari. Atur di `config.yaml` bagian `strategy`
(`enabled: false` = kembali ke sistem lama). Posisi lama tetap dikelola dengan aturan lamanya.

## Mode quant (aktif bersama strategi v3)

- **Risiko kecil**: 0,25% modal per trade (`quant.risk_pct`) sampai hasil live ≥ 50 trade.
- **Batas risiko portofolio**: total risiko posisi v3 yang SL-nya belum di entry maks 2,5%; sinyal baru ditahan.
- **Kill switch per pasar**: drawdown live (R) ≥ drawdown terburuk backtest → sinyal pasar itu berhenti, Anda
  dikabari sekali. Lanjutkan dengan mengisi `quant.reset_after: "YYYY-MM-DD"`.
- **Uji A/B langsung**: strategi lama (TP 1/2/3R, BUY & SELL) dilacak diam-diam sebagai pembanding; laporan
  Senin menampilkan hasil keduanya berdampingan.
- **Backtest diperluas**: saham & komoditas sejak 2010, crypto sejak 2019, dengan walk-forward per tahun
  (varian dipilih hanya dari data sebelum tahun yang diuji) dan t-stat. Ekspor `backtest/paths.npz` untuk
  studi win rate (ambil profit sebagian, filter masuk, lebar SL).

## Studi win rate (1 Jan 2027, data 15 tahun, 27.259 sinyal)

- **Keluar v3 final**: ambil 1/3 di TP1 (+1R) → SL ke entry setelah harga tutup ≥ +1R → sisa 2/3 trailing
  4×ATR. Win rate ±31% → ±49%, rata-rata R hampir sama (saham AS +0,27R/trade, t 7,9; 2022–2026 +0,31R).
- **Crypto hanya BUY**: SELL crypto rugi selama 2019–2026 (−0,15R/trade; saat BTC < MA200 −0,28R).
- **Meta-labeling (machine learning) diuji dan TIDAK dipakai**: walk-forward per tahun, AUC 0,50 (sama
  dengan tebakan acak); menyaring sinyal tidak menaikkan win rate maupun R. Filter RSI/ADX/volume/jarak MA
  juga tidak konsisten antara periode.
- **Kill switch**: jeda pasar bila total 50 trade terakhir lebih buruk dari periode 50-trade terburuk backtest
  (saham AS −38R, komoditas −15R, crypto −10R).

## SELL crypto (jalur ketat, eksperimen)

SELL crypto umum rugi di 2019–2026, jadi SELL hanya dikirim bila SEMUA syarat terpenuhi:
1. Breakdown ke low 55 hari (harga di bawah MA200, MA50 < MA200), SL 3×ATR. Backtest: dengan syarat 2,
   41 trade, menang 73%, +0,35R (t 2,1, sampel kecil).
2. BTC turun dalam 30 hari terakhir.
3. Pilar longgar: skor pilar tidak negatif dan maksimal 1 pilar ❌.
4. Berita negatif kuat (skor sentimen ≤ −2).
Setup SELL yang tidak lolos dilacak diam-diam (sinyal bayangan) dan muncul di laporan Senin. Kill switch
SELL crypto terpisah (−6R per 50 trade). Matikan dengan `strategy.crypto.short.enabled: false`.

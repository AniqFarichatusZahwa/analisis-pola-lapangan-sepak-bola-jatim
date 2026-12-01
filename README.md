# Analisis Pola Pemanfaatan Lapangan Sepak Bola di Jawa Timur

Project akhir Data Warehousing untuk menganalisis pola pemanfaatan stadion dan lapangan sepak bola di Jawa Timur berdasarkan aktivitas pertandingan, karakteristik fasilitas, serta kondisi kebencanaan wilayah. Data dari beberapa kelompok sumber diolah menggunakan DuckDB, diintegrasikan ke DuckLake dengan penyimpanan berbasis Parquet, kemudian disajikan melalui dashboard interaktif Streamlit.

## Tujuan Project

Project ini bertujuan mengeksplorasi persebaran venue sepak bola dan aktivitas pertandingan yang tercatat, serta melihat kondisi kebencanaan di Jawa Timur dalam periode pengamatan yang tersedia. Analisis mencakup:

- Persebaran stadion dan lapangan sepak bola berdasarkan lokasi geografis.
- Venue dengan jumlah pertandingan tercatat terbanyak dan paling sedikit.
- Perbandingan aktivitas pertandingan Piala Soeratin, Liga 1, dan Piala AFF U-19.
- Distribusi pertandingan Piala Soeratin berdasarkan kelompok usia U-13, U-15, dan U-17.
- Eksplorasi karakteristik fasilitas, termasuk luas lapangan dan kapasitas penonton.
- Perbandingan pola bulanan kejadian bencana, aktivitas pertandingan, dan venue aktif di Jawa Timur menggunakan indeks relatif.

> **Batasan analisis:** jumlah pertandingan menggambarkan data yang berhasil dikumpulkan untuk project, bukan seluruh aktivitas sepak bola di Jawa Timur. Data bencana yang digunakan pada halaman analisis merupakan data tingkat provinsi dan bulan, bukan data koordinat atau tingkat kabupaten/kota. Karena itu, analisis tidak menyimpulkan bahwa venue tertentu terdampak bencana secara langsung. Perbandingan indeks menunjukkan pola relatif, bukan hubungan sebab-akibat.

## Dataset

Project menggunakan lima kelompok database sumber yang digunakan dalam proses analisis. Empat kelompok data berkaitan dengan fasilitas dan pertandingan sepak bola, sedangkan satu kelompok data tambahan berasal dari database kebencanaan.

| Kelompok data | Sumber | File sumber | Database DuckDB | Cakupan |
|---|---|---|---|---|
| Bebek Fasilitas | [Open Data Surabaya](https://opendata.surabaya.go.id/kumpulan_dataset/z001-10646-3), PSSI Jawa Timur, dan sumber fasilitas lainnya | `data_lapangan.csv` | `bebek_fasilitas.duckdb` | 78 stadion/lapangan |
| Bebek Soeratin | [PSSI Jawa Timur](https://pssijatim.com/) | `data_event_soeratin.csv` | `bebek_soeratin.duckdb` | 824 pertandingan U-13, U-15, dan U-17 |
| Bebek Liga 1 | [Liga Indonesia Baru](https://www.ligaindonesiabaru.com/) | `data_event_liga1.csv` | `bebek_liga1.duckdb` | 34 pertandingan Persebaya pada musim 2023/2024 dan 2024/2025 |
| Bebek AFF U-19 | [Bola.net](https://www.bola.net/tim_nasional/hasil-lengkap-klasemen-dan-top-skor-piala-aff-u-19-2024-indonesia-767c10.html) | `data_event_aff.csv` | `bebek_aff.duckdb` | 17 pertandingan Piala AFF U-19 2024 |
| Bebek Bencana | [Repository data warehouse Kelompok 3&5](https://github.com/mutiarasamosir/datawarehouse) | Data tersedia dalam database DuckDB | `bencana.duckdb` | 396 record dari 34 provinsi dan 4 jenis bencana pada tahun 2025 |

### Rincian data pertandingan

| Kompetisi | Jumlah pertandingan |
|---|---:|
| Piala Soeratin | 824 |
| Liga 1 | 34 |
| AFF U-19 | 17 |
| **Total** | **875** |

Rincian data Soeratin:

| Kelompok usia | Jumlah pertandingan |
|---|---:|
| U-13 | 135 |
| U-15 | 144 |
| U-17 | 545 |
| **Total** | **824** |

Cakupan Liga 1 terbatas pada pertandingan Persebaya yang dikumpulkan untuk project, bukan seluruh pertandingan Liga 1.

### Rincian data kebencanaan

Database `bencana.duckdb` terdiri atas empat tabel sumber:

- `dim_bulan` — informasi periode bulan dan tahun.
- `dim_jenis_bencana` — kategori jenis bencana.
- `dim_provinsi` — identitas provinsi.
- `fact_bencana` — jumlah kejadian dan dampak bencana.

Data sumber mencakup 396 record dari 34 provinsi dan empat jenis bencana, yaitu banjir, cuaca ekstrem, kebakaran hutan dan lahan, serta tanah longsor. Untuk analisis project, data difokuskan pada Provinsi Jawa Timur, yang menghasilkan 10 record kombinasi bulan dan jenis bencana dengan total 14 kejadian pada tahun 2025.

### Database tambahan yang ditinjau

Repository juga menyimpan `bebek_pihps.duckdb` sebagai database tambahan yang telah ditinjau. Database tersebut tidak digunakan dalam proses integrasi, pembentukan data mart, maupun analisis dashboard utama karena tidak menjadi bagian dari kebutuhan analisis project ini.

## Teknologi

- **Python** — pembersihan, transformasi, dan integrasi data.
- **DuckDB** — penyimpanan database sumber secara lokal.
- **DuckLake** — pengelolaan katalog, metadata, dan tabel analitik.
- **Parquet** — format penyimpanan data pada lakehouse.
- **Pandas** — pengolahan dan manipulasi data.
- **Streamlit** — aplikasi dashboard interaktif.
- **Plotly** — visualisasi grafik interaktif.
- **PyDeck** — visualisasi persebaran venue pada peta.

## Arsitektur Project

```text
Sumber data publik dan database kelompok lain
                 |
                 v
       Data mentah (CSV / DuckDB)
                 |
                 v
       5 database DuckDB utama
 Fasilitas | Soeratin | Liga 1 | AFF | Bencana
                 |
                 v
          ETL dan integrasi
   - Pembersihan dan standardisasi data
   - Penyeragaman format tanggal
   - Normalisasi nama venue
   - Pencocokan event dengan dimensi venue
   - Penggabungan dimensi provinsi dan jenis bencana
                 |
                 v
              DuckLake
       - shared_catalog.ducklake
       - lakehouse_storage/
       - Penyimpanan tabel dalam Parquet
                 |
                 v
        Tabel fakta dan dimensi
       - fasilitas.dim_venue
       - analytics.fact_event
       - analytics.fact_bencana
                 |
                 v
             Data Mart
       - mart_aktivitas_venue
       - mart_kompetisi_venue
       - mart_karakteristik_venue
       - mart_venue_bencana
                 |
                 v
        Dashboard Streamlit
```

### Komponen penyimpanan DuckLake

DuckLake menggunakan dua komponen utama dalam project:

| Komponen | Fungsi |
|---|---|
| `shared_catalog.ducklake` | Menyimpan katalog dan metadata tabel DuckLake. |
| `lakehouse_storage/` | Menyimpan data tabel dalam format file Parquet berdasarkan schema dan tabel. |

Data sumber dari database DuckDB dimuat ke schema DuckLake. Selanjutnya, data dibersihkan, disesuaikan, dan dibentuk menjadi tabel fakta, dimensi, serta data mart untuk kebutuhan analisis.

### Struktur Schema dan Tabel DuckLake

| Schema | Tabel | Kegunaan |
|---|---|---|
| `fasilitas` | `raw_lapangan` | Data mentah fasilitas yang dimuat dari database sumber. |
| `fasilitas` | `dim_venue` | Identitas, lokasi, dan karakteristik venue sepak bola. |
| `soeratin` | `event_soeratin` | Data pertandingan Piala Soeratin. |
| `liga1` | `event_liga1` | Data pertandingan Liga 1. |
| `aff` | `event_aff` | Data pertandingan AFF U-19. |
| `bencana` | `dim_bulan` | Dimensi periode bulan. |
| `bencana` | `dim_jenis_bencana` | Dimensi kategori bencana. |
| `bencana` | `dim_provinsi` | Dimensi provinsi. |
| `bencana` | `fact_bencana` | Data kejadian dan dampak bencana dari database sumber. |
| `analytics` | `fact_event` | Data pertandingan dari tiga kompetisi yang telah digabung dan dilengkapi hasil pencocokan venue. |
| `analytics` | `fact_bencana` | Data bencana yang telah dilengkapi atribut tahun, bulan, provinsi, dan jenis bencana. |
| `analytics` | `mart_aktivitas_venue` | Agregasi jumlah pertandingan per venue. |
| `analytics` | `mart_kompetisi_venue` | Agregasi aktivitas venue berdasarkan kompetisi. |
| `analytics` | `mart_karakteristik_venue` | Karakteristik fasilitas yang dilengkapi informasi aktivitas pertandingan. |
| `analytics` | `mart_venue_bencana` | Data kejadian bencana Jawa Timur berdasarkan bulan dan jenis bencana, disertai informasi jumlah venue sebagai konteks wilayah. |

### Pemutakhiran Data

Proses pemutakhiran dilakukan melalui script ETL dan pembentukan data mart:

1. `src/load_duckdb.py` — memuat dan membersihkan empat dataset CSV pertandingan dan fasilitas ke database DuckDB.
2. `src/integrasi_data.py` — memuat empat database DuckDB utama serta database bencana ke DuckLake, membentuk tabel fakta dan dimensi, serta melakukan pencocokan event dengan venue.
3. `src/buat_mart.py` — membentuk atau memperbarui empat tabel data mart berdasarkan tabel fakta dan dimensi.
4. `app.py` — membaca tabel DuckLake dan menyajikan hasilnya pada dashboard Streamlit.

Tabel diperbarui menggunakan proses `CREATE OR REPLACE TABLE`. Dengan menjalankan ulang proses integrasi dan pembentukan mart, isi tabel DuckLake dapat diperbarui berdasarkan data sumber yang tersedia.

> **Catatan pemutakhiran:** dashboard membaca data dari DuckLake. Pembaruan tidak berjalan otomatis secara real-time. Untuk memperbarui hasil analisis, data sumber perlu diperbarui dan proses ETL serta pembentukan data mart dijalankan kembali.

## Dashboard

Dashboard Streamlit memiliki lima halaman utama:

1. **Ringkasan Aktivitas** — menampilkan ringkasan jumlah pertandingan, venue, kompetisi, serta venue dengan aktivitas pertandingan tertinggi.
2. **Peta Persebaran Venue** — menampilkan persebaran geografis venue berdasarkan koordinat yang tersedia.
3. **Analisis Kompetisi** — membandingkan aktivitas pertandingan Piala Soeratin, Liga 1, dan AFF U-19, termasuk distribusi kelompok usia Soeratin.
4. **Analisis Fasilitas** — mengeksplorasi karakteristik venue, seperti luas fasilitas, kapasitas penonton, dan jumlah pertandingan yang tercatat.
5. **Kondisi Wilayah dan Venue** — membandingkan pola bulanan kejadian bencana, aktivitas pertandingan, dan venue aktif di Jawa Timur. Ketiga variabel ditampilkan menggunakan indeks relatif dengan nilai maksimum 100 agar pola antarvariabel dengan satuan berbeda dapat dibandingkan.

Pada halaman Kondisi Wilayah dan Venue, kejadian bencana ditampilkan menggunakan diagram batang, sedangkan indeks pertandingan dan venue aktif ditampilkan menggunakan grafik garis.

## Struktur Folder

```text
analisis-pola-lapangan-sepak-bola-jatim/
├── app.py
├── requirements.txt
├── README.md
├── shared_catalog.ducklake
├── lakehouse_storage/
│   ├── fasilitas/
│   ├── soeratin/
│   ├── liga1/
│   ├── aff/
│   ├── bencana/
│   └── analytics/
├── data/
│   ├── raw/
│   │   ├── data_lapangan.csv
│   │   ├── data_event_soeratin.csv
│   │   ├── data_event_liga1.csv
│   │   └── data_event_aff.csv
│   └── duckdb/
│       ├── bebek_fasilitas.duckdb
│       ├── bebek_soeratin.duckdb
│       ├── bebek_liga1.duckdb
│       ├── bebek_aff.duckdb
│       ├── bencana.duckdb
│       └── bebek_pihps.duckdb
├── notebooks/
│   ├── audit_data_final.ipynb
│   ├── scraping_event.ipynb
│   └── scraping_lapangan.ipynb
└── src/
    ├── load_duckdb.py
    ├── integrasi_data.py
    ├── buat_mart.py
    ├── cek_ducklake.py
    ├── cek_mart.py
    ├── cek_sumber.py
    └── cek_venue.py
```

Struktur di atas menggambarkan susunan utama project. File diagnostik dan file pendukung lain dapat berada di folder project.

## Menjalankan Project Secara Lokal

### 1. Clone repository

```bash
git clone https://github.com/AniqFarichatusZahwa/analisis-pola-lapangan-sepak-bola-jatim.git
cd analisis-pola-lapangan-sepak-bola-jatim
```

### 2. Buat virtual environment (opsional, disarankan)

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Jika PowerShell menolak aktivasi karena kebijakan eksekusi, gunakan terminal lain atau sesuaikan kebijakan sesuai pengaturan perangkat.

### 3. Instal dependensi

```bash
pip install -r requirements.txt
```

### 4. Pastikan file data tersedia

Pastikan file CSV di `data/raw/`, database DuckDB yang diperlukan di `data/duckdb/`, katalog `shared_catalog.ducklake`, serta file Parquet pada `lakehouse_storage/` tersedia.

Database utama yang dibutuhkan untuk menjalankan ulang integrasi adalah:

- `bebek_fasilitas.duckdb`
- `bebek_soeratin.duckdb`
- `bebek_liga1.duckdb`
- `bebek_aff.duckdb`
- `bencana.duckdb`

`bebek_pihps.duckdb` merupakan database tambahan yang disimpan sebagai hasil peninjauan dan tidak diperlukan untuk menjalankan pipeline utama.

### 5. Jalankan proses ETL dan integrasi (jika ingin membangun ulang data)

```bash
python src/load_duckdb.py
python src/integrasi_data.py
python src/buat_mart.py
```

`load_duckdb.py` memuat ulang empat database yang bersumber dari CSV. Database bencana dibaca langsung oleh `integrasi_data.py`, sehingga tidak dimuat melalui `load_duckdb.py`.

### 6. Jalankan dashboard

```bash
streamlit run app.py
```

Dashboard akan terbuka pada alamat lokal yang ditampilkan di terminal oleh Streamlit.

## Deployment ke Streamlit Community Cloud

Dashboard dapat dipublikasikan melalui [Streamlit Community Cloud](https://share.streamlit.io/) dengan repository GitHub.

1. Pastikan `app.py`, `requirements.txt`, katalog DuckLake, dan file Parquet yang dibutuhkan tersedia pada repository.
2. Buka Streamlit Community Cloud dan hubungkan akun GitHub.
3. Pilih repository project, branch `main`, dan file utama `app.py`.
4. Deploy aplikasi dan periksa log apabila terjadi error.
5. Setelah perubahan kode atau data didorong ke GitHub, tunggu Streamlit menyelesaikan deployment ulang.

### Catatan penting untuk DuckLake di cloud

Streamlit Community Cloud menjalankan aplikasi pada server jarak jauh, sehingga tidak dapat membaca folder lokal Windows dari laptop pengembang.

- Gunakan path yang mengacu pada direktori project, bukan path absolut milik laptop.
- Pastikan file Parquet yang dirujuk oleh metadata DuckLake tersedia pada server.
- Katalog dan penyimpanan Parquet harus berada pada lokasi yang sesuai dengan konfigurasi koneksi DuckLake.
- Mengubah path pada Python saja tidak akan memulihkan file Parquet yang belum tersedia di server.
- Jangan menghapus `shared_catalog.ducklake` atau `lakehouse_storage/` tanpa memastikan cadangan dan memahami dampaknya terhadap tabel.

## Keterbatasan Data

- Data pertandingan hanya mencakup kompetisi dan periode yang dikumpulkan untuk project.
- Data Liga 1 berfokus pada pertandingan Persebaya Surabaya pada dua musim yang disebutkan.
- Sebagian pertandingan belum memiliki informasi venue atau belum berhasil dicocokkan. Dari 875 pertandingan, 840 berhasil dicocokkan dengan venue, sedangkan 35 belum cocok.
- Luas lapangan, kapasitas penonton, alamat, dan koordinat tidak tersedia untuk seluruh venue.
- Jumlah pertandingan tercatat tidak selalu mewakili seluruh aktivitas aktual suatu venue.
- Data bencana pada sumber mencakup tingkat provinsi dan bulan. Analisis Jawa Timur tidak menyediakan rincian dampak pada tingkat venue atau kabupaten/kota.
- Indeks relatif digunakan untuk membandingkan pola variabel dengan skala berbeda. Nilai indeks bukan jumlah kejadian atau jumlah pertandingan sebenarnya.
- Database PIHPS disimpan sebagai database tambahan yang telah ditinjau, tetapi tidak digunakan dalam analisis utama.


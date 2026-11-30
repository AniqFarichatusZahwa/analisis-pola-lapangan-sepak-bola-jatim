from pathlib import Path
import re
import unicodedata

import duckdb
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
DUCKDB_DIR = ROOT_DIR / "data" / "duckdb"
CATALOG_PATH = ROOT_DIR / "shared_catalog.ducklake"
LAKEHOUSE_DIR = ROOT_DIR / "lakehouse_storage"

LAKEHOUSE_DIR.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "fasilitas": ("bebek_fasilitas.duckdb", "bebek_fasilitas"),
    "soeratin": ("bebek_soeratin.duckdb", "bebek_soeratin"),
    "liga1": ("bebek_liga1.duckdb", "bebek_liga1"),
    "aff": ("bebek_aff.duckdb", "bebek_aff"),
}

TARGETS = {
    "fasilitas": ("fasilitas", "raw_lapangan"),
    "soeratin": ("soeratin", "event_soeratin"),
    "liga1": ("liga1", "event_liga1"),
    "aff": ("aff", "event_aff"),
}

BENCANA_DB = DUCKDB_DIR / "bencana.duckdb"

BENCANA_TABLES = [
    "dim_bulan",
    "dim_jenis_bencana",
    "dim_provinsi",
    "fact_bencana",
]


def normalize_name(value):
    """Menormalkan nama venue, termasuk singkatan Lap. menjadi Lapangan."""
    if pd.isna(value):
        return ""

    text = str(value).strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = " ".join(text.split())

    # Samakan singkatan "lap" dengan "lapangan".
    text = re.sub(r"\blap\b", "lapangan", text)

    return " ".join(text.split())


def parse_date(value):
    """Mengubah tanggal sumber menjadi tanggal ISO."""
    if pd.isna(value) or not str(value).strip():
        return pd.NaT

    return pd.to_datetime(
        str(value).strip(),
        dayfirst=True,
        errors="coerce",
    )


def parse_score(value):
    """Mengambil dua angka dari skor seperti 00:04."""
    if pd.isna(value):
        return None, None, None

    text = str(value).strip()
    match = re.fullmatch(r"\s*(\d+)\s*[:\-]\s*(\d+)\s*", text)

    if not match:
        return None, None, text if text else None

    score_1 = int(match.group(1))
    score_2 = int(match.group(2))

    normalized = f"{score_1}:{score_2}"
    return score_1, score_2, normalized


def read_lake_table(con, schema, table):
    return con.execute(
        f'SELECT * FROM lake."{schema}"."{table}"'
    ).fetchdf()


def build_dim_venue(raw_df):
    """Membentuk dimensi venue dari tabel fasilitas terbaru."""
    df = raw_df.copy()
    df.columns = df.columns.str.strip()

    required = [
        "nama_venue",
        "kecamatan",
        "kelurahan",
        "nama_fasilitas_olahraga",
        "alamatlokasi",
        "luas_m2",
        "kapasitas_penonton",
        "latitude",
        "longitude",
    ]

    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(
            f"Kolom fasilitas tidak tersedia: {missing}"
        )

    # Kolom foto_venue bersifat opsional agar CSV lama tetap kompatibel.
    if "foto_venue" not in df.columns:
        df["foto_venue"] = pd.NA

    # Rapikan URL foto; nilai kosong disimpan sebagai NULL.
    df["foto_venue"] = df["foto_venue"].astype("string").str.strip()
    df.loc[
        df["foto_venue"].str.lower().isin(["", "nan", "none", "null", "-"]),
        "foto_venue",
    ] = pd.NA

    # Bersihkan nama venue.
    df["nama_venue"] = df["nama_venue"].astype("string").str.strip()
    df = df[
        df["nama_venue"].notna()
        & (df["nama_venue"] != "")
    ].copy()

    df["_nama_key"] = df["nama_venue"].apply(normalize_name)

    # Nama sama belum tentu venue sama: bedakan berdasarkan informasi lokasi.
    location_cols = ["kecamatan", "kelurahan", "alamatlokasi"]
    for col in location_cols:
        if col not in df.columns:
            df[col] = pd.NA

    def normalize_location(row):
        return "|".join(
            normalize_name(row.get(col))
            for col in location_cols
        )

    df["_lokasi_key"] = df.apply(normalize_location, axis=1)

    # Deduplikasi hanya jika nama dan lokasi sama; prioritaskan foto yang tersedia.
    df["_has_foto"] = df["foto_venue"].notna()
    df = df.sort_values(
        by=["_nama_key", "_lokasi_key", "_has_foto"],
        ascending=[True, True, False],
        kind="stable",
    )
    df = df.drop_duplicates(
        subset=["_nama_key", "_lokasi_key"],
        keep="first",
    )
    df = df.drop(columns=["_has_foto", "_lokasi_key"])
    df = df.sort_values("_nama_key").reset_index(drop=True)

    # ID stabil berdasarkan nama venue yang sudah dinormalisasi.
    df.insert(
        0,
        "venue_id",
        [f"VEN{i:03d}" for i in range(1, len(df) + 1)],
    )

    columns = [
        "venue_id",
        "nama_venue",
        "kecamatan",
        "kelurahan",
        "nama_fasilitas_olahraga",
        "alamatlokasi",
        "luas_m2",
        "kapasitas_penonton",
        "latitude",
        "longitude",
        "foto_venue",
    ]

    return df[columns].copy()



def build_fact_event(event_sources, dim_venue):
    """Menggabungkan event dan mencocokkan venue secara bertahap."""

    def compact_name(value):
        """Normalisasi tambahan untuk nama venue."""
        return re.sub(r"[^a-z0-9]", "", normalize_name(value))

    # Lookup hanya untuk nama yang menunjuk ke satu venue secara unik.
    # Jika satu nama dipakai beberapa lokasi, hindari pencocokan secara acak.
    venue_ids_by_name = {}
    venue_ids_by_compact_name = {}

    for _, row in dim_venue.iterrows():
        name = row["nama_venue"]
        venue_id = row["venue_id"]

        key = normalize_name(name)
        compact_key = compact_name(name)

        if key:
            venue_ids_by_name.setdefault(key, set()).add(venue_id)
        if compact_key:
            venue_ids_by_compact_name.setdefault(
                compact_key, set()
            ).add(venue_id)

    venue_lookup = {
        key: next(iter(ids))
        for key, ids in venue_ids_by_name.items()
        if len(ids) == 1
    }
    compact_lookup = {
        key: next(iter(ids))
        for key, ids in venue_ids_by_compact_name.items()
        if len(ids) == 1
    }

    frames = []

    source_labels = {
        "soeratin": "Soeratin",
        "liga1": "Liga 1",
        "aff": "AFF U-19",
    }

    for source_key in ["soeratin", "liga1", "aff"]:
        df = event_sources[source_key].copy()
        df.columns = df.columns.str.strip()

        required = [
            "id_event",
            "nama_event",
            "tanggal_mulai",
            "tanggal_selesai",
            "nama_venue",
            "level_event",
            "peserta_tim",
            "hasil_skor",
            "sumber",
        ]

        for col in required:
            if col not in df.columns:
                df[col] = None

        # Pertahankan tanggal asli dan buat kolom tanggal ISO.
        df["tanggal_mulai_iso"] = df["tanggal_mulai"].apply(parse_date)
        df["tanggal_selesai_iso"] = df["tanggal_selesai"].apply(parse_date)

        def match_venue(name):
            key = normalize_name(name)
            if not key:
                return None

            # Tahap 1: nama normalisasi harus sama persis.
            if key in venue_lookup:
                return venue_lookup[key]

            # Tahap 2: nama sama setelah spasi dan tanda baca dihilangkan.
            return compact_lookup.get(compact_name(name))

        df["venue_id"] = df["nama_venue"].apply(match_venue)

        df["status_pencocokan_venue"] = df.apply(
            lambda row: (
                "cocok"
                if pd.notna(row["venue_id"])
                else (
                    "nama venue kosong"
                    if pd.isna(row["nama_venue"])
                    or not str(row["nama_venue"]).strip()
                    else "venue tidak ditemukan"
                )
            ),
            axis=1,
        )

        df["kompetisi_sumber"] = source_labels[source_key]

        # Ekstraksi skor.
        scores = df["hasil_skor"].apply(parse_score)
        df["skor_tim_1"] = scores.apply(lambda result: result[0])
        df["skor_tim_2"] = scores.apply(lambda result: result[1])
        df["hasil_skor_normalisasi"] = scores.apply(
            lambda result: result[2]
        )

        frames.append(df)

    fact = pd.concat(frames, ignore_index=True)

    for col in ["tanggal_mulai_iso", "tanggal_selesai_iso"]:
        fact[col] = pd.to_datetime(
            fact[col], errors="coerce"
        ).dt.date

    columns = [
        "id_event",
        "nama_event",
        "tanggal_mulai",
        "tanggal_selesai",
        "nama_venue",
        "level_event",
        "peserta_tim",
        "hasil_skor",
        "sumber",
        "skor_tim_1",
        "skor_tim_2",
        "hasil_skor_normalisasi",
        "tanggal_mulai_iso",
        "tanggal_selesai_iso",
        "kompetisi_sumber",
        "venue_id",
        "status_pencocokan_venue",
    ]

    return fact[columns].copy()


def main():
    con = duckdb.connect()

    try:
        print("=== MENYIAPKAN DUCKLAKE ===")
        con.execute("INSTALL ducklake")
        con.execute("LOAD ducklake")

        catalog = CATALOG_PATH.as_posix().replace("'", "''")
        storage = LAKEHOUSE_DIR.as_posix().replace("'", "''")

        con.execute(
            f"ATTACH 'ducklake:{catalog}' AS lake "
            f"(DATA_PATH '{storage}/')"
        )

        for schema in [
            "fasilitas", "soeratin", "liga1", "aff", "bencana", "analytics"
        ]:
            con.execute(
                f'CREATE SCHEMA IF NOT EXISTS lake."{schema}"'
            )

        # 1. Muat ulang tabel sumber dari empat database DuckDB.
        for key, (filename, source_table) in SOURCES.items():
            db_path = DUCKDB_DIR / filename

            if not db_path.exists():
                raise FileNotFoundError(
                    f"Database sumber tidak ditemukan: {db_path}"
                )

            with duckdb.connect(str(db_path), read_only=True) as source:
                df = source.execute(
                    f'SELECT * FROM "{source_table}"'
                ).fetchdf()

            con.register("temp_source", df)
            schema, target_table = TARGETS[key]

            con.execute(
                f'CREATE OR REPLACE TABLE '
                f'lake."{schema}"."{target_table}" '
                f'AS SELECT * FROM temp_source'
            )
            con.unregister("temp_source")

            count = con.execute(
                f'SELECT COUNT(*) FROM '
                f'lake."{schema}"."{target_table}"'
            ).fetchone()[0]

            print(f"{schema}.{target_table}: {count} baris")


        # 1B. Integrasi database bencana dari Kelompok 3.
        print("\n=== INTEGRASI DATABASE BENCANA ===")

        if not BENCANA_DB.exists():
            raise FileNotFoundError(
                f"Database bencana tidak ditemukan: {BENCANA_DB}"
            )

        with duckdb.connect(str(BENCANA_DB), read_only=True) as source:
            for table in BENCANA_TABLES:
                df = source.execute(
                    f'SELECT * FROM "{table}"'
                ).fetchdf()

                con.register("temp_bencana", df)

                con.execute(
                    f'CREATE OR REPLACE TABLE lake.bencana."{table}" '
                    f'AS SELECT * FROM temp_bencana'
                )

                con.unregister("temp_bencana")

                count = con.execute(
                    f'SELECT COUNT(*) FROM lake.bencana."{table}"'
                ).fetchone()[0]

                print(f"bencana.{table}: {count} baris")

        # 1C. Membentuk tabel fakta bencana dengan atribut dimensi.
        con.execute("""
            CREATE OR REPLACE TABLE lake.analytics.fact_bencana AS
            SELECT
                f.bulan,
                EXTRACT(YEAR FROM f.bulan)::INTEGER AS tahun,
                EXTRACT(MONTH FROM f.bulan)::INTEGER AS nomor_bulan,
                p.provinsi_id,
                p.provinsi,
                j.jenis_bencana_id,
                j.jenis_bencana,
                f.jumlah_kejadian,
                f.korban_meninggal,
                f.korban_hilang,
                f.korban_luka,
                f.korban_terdampak,
                f.korban_mengungsi,
                f.rumah_rusak
            FROM lake.bencana.fact_bencana f
            INNER JOIN lake.bencana.dim_provinsi p
                ON f.provinsi_id = p.provinsi_id
            INNER JOIN lake.bencana.dim_jenis_bencana j
                ON f.jenis_bencana_id = j.jenis_bencana_id
        """)

        count_bencana = con.execute("""
            SELECT COUNT(*)
            FROM lake.analytics.fact_bencana
        """).fetchone()[0]

        print(f"analytics.fact_bencana: {count_bencana} baris")
        
        # 2. Bentuk dim_venue langsung dari raw_lapangan.
        raw_facility = read_lake_table(
            con, "fasilitas", "raw_lapangan"
        )
        dim_venue = build_dim_venue(raw_facility)

        con.register("temp_dim_venue", dim_venue)
        con.execute("""
            CREATE OR REPLACE TABLE lake.fasilitas.dim_venue AS
            SELECT * FROM temp_dim_venue
        """)
        con.unregister("temp_dim_venue")

        print(
            "fasilitas.dim_venue:",
            con.execute(
                "SELECT COUNT(*) FROM lake.fasilitas.dim_venue"
            ).fetchone()[0],
            "baris",
        )

        # 3. Ambil tabel event sumber dari DuckLake.
        event_sources = {
            "soeratin": read_lake_table(
                con, "soeratin", "event_soeratin"
            ),
            "liga1": read_lake_table(
                con, "liga1", "event_liga1"
            ),
            "aff": read_lake_table(
                con, "aff", "event_aff"
            ),
        }

        # 4. Bentuk fact_event langsung dari tiga tabel event.
        fact_event = build_fact_event(event_sources, dim_venue)

        con.register("temp_fact_event", fact_event)
        con.execute("""
            CREATE OR REPLACE TABLE lake.analytics.fact_event AS
            SELECT * FROM temp_fact_event
        """)
        con.unregister("temp_fact_event")

        print(
            "analytics.fact_event:",
            con.execute(
                "SELECT COUNT(*) FROM lake.analytics.fact_event"
            ).fetchone()[0],
            "baris",
        )

        # 5. Ringkasan validasi integrasi.
        print("\n=== VALIDASI FACT EVENT ===")
        print(
            con.execute("""
                SELECT kompetisi_sumber, COUNT(*) AS jumlah_event
                FROM lake.analytics.fact_event
                GROUP BY kompetisi_sumber
                ORDER BY kompetisi_sumber
            """).fetchdf().to_string(index=False)
        )

        print("\nStatus pencocokan venue:")
        print(
            con.execute("""
                SELECT status_pencocokan_venue, COUNT(*) AS jumlah
                FROM lake.analytics.fact_event
                GROUP BY status_pencocokan_venue
                ORDER BY status_pencocokan_venue
            """).fetchdf().to_string(index=False)
        )

        print("\nEvent tanpa venue yang cocok:")
        print(
            con.execute("""
                SELECT id_event, nama_event, nama_venue, sumber
                FROM lake.analytics.fact_event
                WHERE venue_id IS NULL
                LIMIT 25
            """).fetchdf().to_string(index=False)
        )

        print("\n=== INTEGRASI DUCKLAKE SELESAI ===")
        print(f"Katalog: {CATALOG_PATH}")
        print(f"Penyimpanan: {LAKEHOUSE_DIR}")

    finally:
        con.close()


if __name__ == "__main__":
    main()

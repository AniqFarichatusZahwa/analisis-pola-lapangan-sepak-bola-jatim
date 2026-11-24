from pathlib import Path
import re

import duckdb
import pandas as pd


# Lokasi project
ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
DB_DIR = ROOT_DIR / "data" / "duckdb"

DB_DIR.mkdir(parents=True, exist_ok=True)


# Pemetaan empat kelompok data
DATASETS = {
    "bebek_fasilitas": "data_lapangan.csv",
    "bebek_soeratin": "data_event_soeratin.csv",
    "bebek_liga1": "data_event_liga1.csv",
    "bebek_aff": "data_event_aff.csv",
}


def parse_indonesian_number(value):
    """Mengubah angka berformat Indonesia menjadi angka numerik."""
    if pd.isna(value):
        return None

    text = str(value).strip()

    if not text or text.lower() in {"nan", "none", "null", "-"}:
        return None

    # Format Indonesia: 53.144,00 -> 53144.00
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", "")

    try:
        return float(text)
    except ValueError:
        return None


def fix_coordinate(value, coordinate_type):
    """
    Memperbaiki koordinat yang kehilangan tanda desimal.
    Contoh:
    latitude  -77626776   -> -7.7626776
    longitude 1121848437  -> 112.1848437
    """
    if pd.isna(value):
        return None

    text = str(value).strip()

    if not text or text.lower() in {"nan", "none", "null", "-"}:
        return None

    text = text.replace(",", ".")

    try:
        number = float(text)
    except ValueError:
        return None

    limit = 90 if coordinate_type == "latitude" else 180

    if -limit <= number <= limit:
        return number

    if not re.fullmatch(r"[+-]?\d+", text):
        return None

    sign = "-" if text.startswith("-") else ""
    digits = text.lstrip("+-")
    decimal_position = 1 if coordinate_type == "latitude" else 3

    if len(digits) <= decimal_position:
        return None

    corrected = (
        sign + digits[:decimal_position] + "." + digits[decimal_position:]
    )

    try:
        number = float(corrected)
    except ValueError:
        return None

    if not -limit <= number <= limit:
        return None

    return number


def clean_facility_data(df):
    """Membersihkan data fasilitas dan mempertahankan kolom foto_venue."""
    df.columns = df.columns.str.strip()

    required_columns = [
        "nama_venue",
        "luas_m2",
        "kapasitas_penonton",
        "latitude",
        "longitude",
        "foto_venue",
    ]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(
            f"Kolom fasilitas tidak ditemukan: {missing}. "
            f"Kolom tersedia: {list(df.columns)}"
        )

    # Rapikan kolom teks dan URL foto, tanpa mengubah URL aslinya.
    text_columns = [
        "nama_venue",
        "kecamatan",
        "kelurahan",
        "nama_fasilitas_olahraga",
        "alamatlokasi",
        "foto_venue",
    ]

    for column in text_columns:
        if column in df.columns:
            df[column] = df[column].astype("string").str.strip()
            df[column] = df[column].replace(
                {"": pd.NA, "nan": pd.NA, "None": pd.NA, "null": pd.NA}
            )

    df["luas_m2"] = df["luas_m2"].apply(parse_indonesian_number)
    df["kapasitas_penonton"] = df["kapasitas_penonton"].apply(
        parse_indonesian_number
    )

    df["latitude"] = df["latitude"].apply(
        lambda value: fix_coordinate(value, "latitude")
    )
    df["longitude"] = df["longitude"].apply(
        lambda value: fix_coordinate(value, "longitude")
    )

    invalid_pair = df["latitude"].isna() | df["longitude"].isna()
    missing_photo = df["foto_venue"].isna()
    duplicate_venue = df["nama_venue"].duplicated(keep=False)

    print("\nPemeriksaan data fasilitas:")
    print(f"Jumlah fasilitas: {len(df):,}")
    print(f"Luas kosong/tidak valid: {df['luas_m2'].isna().sum():,}")
    print(
        "Kapasitas kosong/tidak valid: "
        f"{df['kapasitas_penonton'].isna().sum():,}"
    )
    print(f"Latitude kosong/tidak valid: {df['latitude'].isna().sum():,}")
    print(f"Longitude kosong/tidak valid: {df['longitude'].isna().sum():,}")
    print(f"Pasangan koordinat belum lengkap: {invalid_pair.sum():,}")
    print(f"Foto venue kosong: {missing_photo.sum():,}")
    print(f"Baris dengan nama venue duplikat: {duplicate_venue.sum():,}")

    if duplicate_venue.any():
        print("\nPeringatan: nama venue duplikat (tidak dihapus otomatis):")
        preview = [
            col for col in ["nama_venue", "alamatlokasi"] if col in df.columns
        ]
        print(df.loc[duplicate_venue, preview].to_string(index=False))

    preview_columns = [
        col for col in [
            "nama_venue",
            "luas_m2",
            "kapasitas_penonton",
            "latitude",
            "longitude",
            "foto_venue",
        ]
        if col in df.columns
    ]

    print("\nContoh hasil pembersihan:")
    print(df[preview_columns].head(10).to_string(index=False))

    return df


def read_csv_flexible(csv_path):
    """
    Membaca CSV dengan deteksi delimiter otomatis.
    Mendukung file ber-delimiter koma maupun titik koma.
    """
    return pd.read_csv(
        csv_path,
        sep=None,
        engine="python",
        encoding="utf-8-sig",
        dtype={
            "latitude": "string",
            "longitude": "string",
            "foto_venue": "string",
        },
    )


def load_csv_to_duckdb(database_name: str, csv_name: str) -> None:
    csv_path = RAW_DIR / csv_name
    db_path = DB_DIR / f"{database_name}.duckdb"

    if not csv_path.exists():
        raise FileNotFoundError(f"File CSV tidak ditemukan: {csv_path}")

    df = read_csv_flexible(csv_path)
    df.columns = df.columns.str.strip()

    print(f"\n{'=' * 55}")
    print(f"Memproses: {csv_name}")
    print(f"Jumlah baris: {len(df):,}")
    print(f"Kolom: {list(df.columns)}")

    if database_name == "bebek_fasilitas":
        df = clean_facility_data(df)

    # CREATE OR REPLACE mempertahankan pola loader sebelumnya.
    with duckdb.connect(str(db_path)) as con:
        con.register("source_df", df)

        con.execute(
            f'CREATE OR REPLACE TABLE "{database_name}" AS '
            "SELECT * FROM source_df"
        )

        con.unregister("source_df")

        total_rows = con.execute(
            f'SELECT COUNT(*) FROM "{database_name}"'
        ).fetchone()[0]

        print("\nTipe data di DuckDB:")
        schema = con.execute(
            f'DESCRIBE SELECT * FROM "{database_name}"'
        ).fetchdf()
        print(schema.to_string(index=False))

        if database_name == "bebek_fasilitas":
            print("\nValidasi nilai yang tersimpan:")
            print(
                con.execute(
                    """
                    SELECT
                        nama_venue,
                        luas_m2,
                        kapasitas_penonton,
                        latitude,
                        longitude,
                        foto_venue
                    FROM bebek_fasilitas
                    LIMIT 10
                    """
                ).fetchdf().to_string(index=False)
            )

    print(f"\nDatabase: {db_path.name}")
    print(f"Tabel: {database_name}")
    print(f"Baris tersimpan: {total_rows:,}")


def main() -> None:
    print("=== LOAD DATA KE DUCKDB ===")

    for database_name, csv_name in DATASETS.items():
        load_csv_to_duckdb(database_name, csv_name)

    print("\nSemua dataset selesai dimuat.")


if __name__ == "__main__":
    main()

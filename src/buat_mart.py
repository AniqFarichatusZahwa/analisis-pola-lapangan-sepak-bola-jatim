import duckdb

con = duckdb.connect()

try:
    con.execute("""
        ATTACH 'ducklake:shared_catalog.ducklake' AS lake
    """)

    print("=== MEMBUAT TABEL MART ===")

    # 1. Aktivitas setiap venue, termasuk venue tanpa event
    # foto_venue disertakan agar dapat digunakan langsung dari tabel mart.
    con.execute("""
        CREATE OR REPLACE TABLE lake.analytics.mart_aktivitas_venue AS
        WITH aktivitas AS (
            SELECT
                venue_id,
                COUNT(id_event) AS total_event,
                COUNT(*) FILTER (
                    WHERE kompetisi_sumber = 'Soeratin'
                ) AS total_soeratin,
                COUNT(*) FILTER (
                    WHERE kompetisi_sumber = 'Liga 1'
                ) AS total_liga1,
                COUNT(*) FILTER (
                    WHERE kompetisi_sumber = 'AFF U-19'
                ) AS total_aff_u19,
                MIN(TRY_CAST(tanggal_mulai_iso AS DATE)) AS event_pertama,
                MAX(TRY_CAST(tanggal_mulai_iso AS DATE)) AS event_terakhir
            FROM lake.analytics.fact_event
            WHERE venue_id IS NOT NULL
              AND LOWER(status_pencocokan_venue) = 'cocok'
            GROUP BY venue_id
        )
        SELECT
            d.venue_id,
            d.nama_venue,
            d.foto_venue,
            COALESCE(a.total_event, 0) AS total_event,
            COALESCE(a.total_soeratin, 0) AS total_soeratin,
            COALESCE(a.total_liga1, 0) AS total_liga1,
            COALESCE(a.total_aff_u19, 0) AS total_aff_u19,
            a.event_pertama,
            a.event_terakhir
        FROM lake.fasilitas.dim_venue d
        LEFT JOIN aktivitas a ON d.venue_id = a.venue_id
    """)

    print("mart_aktivitas_venue selesai")

    # 2. Aktivitas venue berdasarkan kompetisi
    con.execute("""
        CREATE OR REPLACE TABLE lake.analytics.mart_kompetisi_venue AS
        SELECT
            f.venue_id,
            d.nama_venue,
            d.foto_venue,
            f.kompetisi_sumber,
            COUNT(f.id_event) AS total_event
        FROM lake.analytics.fact_event f
        INNER JOIN lake.fasilitas.dim_venue d
            ON f.venue_id = d.venue_id
        WHERE LOWER(f.status_pencocokan_venue) = 'cocok'
        GROUP BY
            f.venue_id,
            d.nama_venue,
            d.foto_venue,
            f.kompetisi_sumber
    """)

    print("mart_kompetisi_venue selesai")

    # 3. Karakteristik venue digabung dengan aktivitasnya.
    # d.* mempertahankan seluruh kolom dim_venue, termasuk foto_venue.
    con.execute("""
        CREATE OR REPLACE TABLE lake.analytics.mart_karakteristik_venue AS
        SELECT
            d.*,
            a.total_event,
            a.total_soeratin,
            a.total_liga1,
            a.total_aff_u19,
            a.event_pertama,
            a.event_terakhir
        FROM lake.fasilitas.dim_venue d
        LEFT JOIN lake.analytics.mart_aktivitas_venue a
            ON d.venue_id = a.venue_id
    """)

    print("mart_karakteristik_venue selesai")

    # 4. Data mart hubungan persebaran venue dan kejadian bencana.
    # Analisis dilakukan pada tingkat provinsi dan bulan.
    con.execute("""
        CREATE OR REPLACE TABLE lake.analytics.mart_venue_bencana AS
        WITH jumlah_venue AS (
            SELECT
                COUNT(*) AS total_venue
            FROM lake.fasilitas.dim_venue
        )
        SELECT
            f.bulan,
            f.tahun,
            f.nomor_bulan,
            f.provinsi_id,
            f.provinsi,
            f.jenis_bencana_id,
            f.jenis_bencana,
            v.total_venue,
            f.jumlah_kejadian,
            f.korban_meninggal,
            f.korban_hilang,
            f.korban_luka,
            f.korban_terdampak,
            f.korban_mengungsi,
            f.rumah_rusak
        FROM lake.analytics.fact_bencana f
        CROSS JOIN jumlah_venue v
        WHERE LOWER(TRIM(f.provinsi)) = 'jawa timur'
    """)

    print("mart_venue_bencana selesai")

    print("\n=== HASIL PEMBUATAN MART ===")

    for table in [
        "mart_aktivitas_venue",
        "mart_kompetisi_venue",
        "mart_karakteristik_venue",
        "mart_venue_bencana",
    ]:
        count = con.execute(
            f"SELECT COUNT(*) FROM lake.analytics.{table}"
        ).fetchone()[0]
        print(f"{table}: {count} baris")

    # Validasi mart bencana (cukup dijalankan satu kali)
    print("\n=== VALIDASI MART BENCANA ===")

    print(con.execute("""
        SELECT
            provinsi,
            COUNT(*) AS jumlah_record,
            SUM(jumlah_kejadian) AS total_kejadian,
            MAX(total_venue) AS jumlah_venue
        FROM lake.analytics.mart_venue_bencana
        GROUP BY provinsi
    """).fetchdf().to_string(index=False))

    # Validasi kolom dan jumlah foto pada tabel karakteristik venue.
    columns = [
        row[0]
        for row in con.execute("""
            DESCRIBE lake.analytics.mart_karakteristik_venue
        """).fetchall()
    ]

    if "foto_venue" in columns:
        foto_terisi = con.execute("""
            SELECT COUNT(*)
            FROM lake.analytics.mart_karakteristik_venue
            WHERE foto_venue IS NOT NULL
              AND TRIM(CAST(foto_venue AS VARCHAR)) <> ''
        """).fetchone()[0]

        total_venue = con.execute("""
            SELECT COUNT(*)
            FROM lake.analytics.mart_karakteristik_venue
        """).fetchone()[0]

        print(f"Foto venue terisi: {foto_terisi} dari {total_venue} venue")
    else:
        print("PERINGATAN: kolom foto_venue tidak ditemukan di mart_karakteristik_venue.")

    unmatched = con.execute("""
        SELECT COUNT(*)
        FROM lake.analytics.fact_event
        WHERE venue_id IS NULL
    """).fetchone()[0]

    print(f"\nEvent tanpa venue cocok: {unmatched}")
    print("Pembuatan tabel mart selesai.")

finally:
    con.close()

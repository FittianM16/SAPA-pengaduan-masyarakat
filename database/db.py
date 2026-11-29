
import sqlite3
import json

from pathlib import Path


# Lokasi database SAPA.
DATABASE_PATH = Path(__file__).resolve().parent / "sapa.db"

# Lokasi data wilayah.
REGION_DATA_PATH = (
    Path(__file__).resolve().parent
    / "wilayah_aceh_tamiang.json"
)


# =====================================
# MEMBUAT KONEKSI DATABASE
# =====================================

def get_db_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# =====================================
# MENAMBAHKAN KOLOM DATABASE LAMA
# =====================================

def ensure_column(connection, table, column, definition):

    columns = {
        row["name"]
        for row in connection.execute(
            f"PRAGMA table_info({table})"
        )
    }

    if column not in columns:

        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


# =====================================
# MEMASUKKAN DATA KECAMATAN DAN DESA
# =====================================

def seed_region_data(connection):

    if not REGION_DATA_PATH.exists():

        raise FileNotFoundError(
            "File wilayah_aceh_tamiang.json "
            "tidak ditemukan di folder database."
        )

    with open(REGION_DATA_PATH, "r", encoding="utf-8") as file:

        region_data = json.load(file)

    districts = region_data["districts"]

    total_villages = sum(
        len(district["villages"])
        for district in districts
    )

    if len(districts) != 12 or total_villages != 216:

        raise ValueError(
            "Data wilayah harus berisi 12 kecamatan "
            "dan 216 desa/kampung."
        )

    for district in districts:

        # Menyimpan kecamatan.
        connection.execute(
            """
            INSERT OR IGNORE INTO districts (code, name)
            VALUES (?, ?)
            """,
            (
                district["code"],
                district["name"]
            )
        )

        # Mengambil ID kecamatan.
        district_row = connection.execute(
            """
            SELECT id
            FROM districts
            WHERE code = ?
            """,
            (district["code"],)
        ).fetchone()

        district_id = district_row["id"]

        # Menyimpan semua desa dalam kecamatan tersebut.
        for village_name in district["villages"]:

            connection.execute(
                """
                INSERT OR IGNORE INTO villages
                (district_id, name)
                VALUES (?, ?)
                """,
                (
                    district_id,
                    village_name
                )
            )


# =====================================
# MEMBUAT DAN MEMPERBARUI DATABASE
# =====================================

def init_db():

    connection = get_db_connection()

    try:

        connection.executescript("""

            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                full_name TEXT NOT NULL,

                email TEXT NOT NULL UNIQUE COLLATE NOCASE,

                password_hash TEXT NOT NULL,

                role TEXT NOT NULL
                    CHECK (role IN ('masyarakat', 'admin')),

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

            );


            CREATE TABLE IF NOT EXISTS districts (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                code TEXT NOT NULL UNIQUE,

                name TEXT NOT NULL UNIQUE

            );


            CREATE TABLE IF NOT EXISTS villages (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                district_id INTEGER NOT NULL,

                name TEXT NOT NULL,

                FOREIGN KEY (district_id)
                    REFERENCES districts(id),

                UNIQUE (district_id, name)

            );


            CREATE TABLE IF NOT EXISTS hamlets (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                village_id INTEGER NOT NULL,

                name TEXT NOT NULL,

                source_year INTEGER,

                source_note TEXT,

                FOREIGN KEY (village_id)
                    REFERENCES villages(id),

                UNIQUE (village_id, name)

            );


            CREATE TABLE IF NOT EXISTS complaints (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                complaint_code TEXT NOT NULL UNIQUE,

                user_id INTEGER NOT NULL,

                title TEXT NOT NULL,

                description TEXT NOT NULL,

                location TEXT NOT NULL,

                district_id INTEGER,

                village_id INTEGER,

                hamlet_id INTEGER,

                hamlet_name TEXT,

                address_detail TEXT,

                status TEXT NOT NULL DEFAULT 'menunggu_pemeriksaan',

                rejection_reason TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id),

                FOREIGN KEY (district_id)
                    REFERENCES districts(id),

                FOREIGN KEY (village_id)
                    REFERENCES villages(id),

                FOREIGN KEY (hamlet_id)
                    REFERENCES hamlets(id)

            );


            CREATE TABLE IF NOT EXISTS handling_updates (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                complaint_id INTEGER NOT NULL,

                admin_id INTEGER NOT NULL,

                content TEXT NOT NULL,

                published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (complaint_id)
                    REFERENCES complaints(id),

                FOREIGN KEY (admin_id)
                    REFERENCES users(id)

            );

        """)


        # Memperbarui tabel pengaduan lama.
        # Data pengaduan yang sudah ada tetap dipertahankan.

        ensure_column(
            connection,
            "complaints",
            "district_id",
            "INTEGER REFERENCES districts(id)"
        )

        ensure_column(
            connection,
            "complaints",
            "village_id",
            "INTEGER REFERENCES villages(id)"
        )

        ensure_column(
            connection,
            "complaints",
            "hamlet_id",
            "INTEGER REFERENCES hamlets(id)"
        )

        ensure_column(
            connection,
            "complaints",
            "hamlet_name",
            "TEXT"
        )

        ensure_column(
            connection,
            "complaints",
            "address_detail",
            "TEXT"
        )


        # Memasukkan data wilayah.
        seed_region_data(connection)

        connection.commit()

        # Menghitung jumlah data wilayah.
        district_count = connection.execute(
            "SELECT COUNT(*) FROM districts"
        ).fetchone()[0]

        village_count = connection.execute(
            "SELECT COUNT(*) FROM villages"
        ).fetchone()[0]

        return district_count, village_count

    finally:

        connection.close()

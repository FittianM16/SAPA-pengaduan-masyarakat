
# Mengambil fungsi untuk menyembunyikan input kata sandi.
from getpass import getpass

# Mengambil fungsi untuk mengamankan kata sandi.
from werkzeug.security import generate_password_hash

# Mengambil fungsi database SAPA.
from database.db import init_db, get_db_connection


# ==========================================
# MEMBUAT AKUN ADMIN
# ==========================================

def create_admin():

    # Memastikan database sudah tersedia.
    init_db()

    print("\n===== PEMBUATAN AKUN ADMIN SAPA =====\n")

    # Meminta informasi admin.
    full_name = input("Nama lengkap admin: ").strip()

    email = input("Email admin: ").strip().lower()

    # Memeriksa kelengkapan informasi.
    if not full_name or not email or "@" not in email:
        print("\nNama dan email harus diisi dengan benar.")
        return

    # Meminta kata sandi.
    # getpass menyembunyikan karakter yang diketik.
    password = getpass("Kata sandi admin: ")

    confirm_password = getpass("Konfirmasi kata sandi: ")

    # Memeriksa panjang kata sandi.
    if len(password) < 8:
        print("\nKata sandi minimal 8 karakter.")
        return

    # Memeriksa kesesuaian kata sandi.
    if password != confirm_password:
        print("\nKonfirmasi kata sandi tidak sesuai.")
        return

    # Mengubah kata sandi menjadi hash.
    password_hash = generate_password_hash(password)

    # Membuka koneksi database.
    connection = get_db_connection()

    try:

        # Memeriksa apakah email sudah digunakan.
        existing_user = connection.execute(
            """
            SELECT id, role
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        if existing_user:

            print("\nEmail tersebut sudah terdaftar.")

            if existing_user["role"] == "masyarakat":
                print(
                    "Email tersebut sudah digunakan "
                    "oleh akun masyarakat. Gunakan email lain."
                )

            return

        # Memasukkan akun baru dengan peran admin.
        connection.execute(
            """
            INSERT INTO users
            (full_name, email, password_hash, role)
            VALUES (?, ?, ?, 'admin')
            """,
            (full_name, email, password_hash)
        )

        # Menyimpan perubahan database.
        connection.commit()

        print("\nAkun admin berhasil dibuat!")
        print("Email admin:", email)

    finally:

        # Menutup koneksi database.
        connection.close()


# ==========================================
# MENJALANKAN PROGRAM
# ==========================================

if __name__ == "__main__":
    create_admin()

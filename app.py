import secrets
from datetime import datetime
import os
import sqlite3

from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
    abort
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from database.db import init_db, get_db_connection


# Membuat aplikasi Flask.
app = Flask(__name__)

# Kunci untuk mengamankan session.
# Nilai bawaan ini hanya untuk pengembangan lokal.
app.config["SECRET_KEY"] = (
    os.environ.get("SAPA_SECRET_KEY")
    or secrets.token_hex(32)
)

# ==========================================
# HALAMAN UTAMA

@app.route("/")
def beranda():
    return render_template("index.html")


# ==========================================
# REGISTRASI MASYARAKAT

@app.route("/register", methods=["GET", "POST"])
def register():

    success_message = None
    error_message = None

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password or not confirm_password:
            error_message = "Semua kolom wajib diisi."

        elif len(password) < 8:
            error_message = "Kata sandi minimal 8 karakter."

        elif password != confirm_password:
            error_message = "Konfirmasi kata sandi tidak sesuai."

        else:

            password_hash = generate_password_hash(password)

            connection = get_db_connection()

            try:
                connection.execute(
                    """
                    INSERT INTO users
                    (full_name, email, password_hash, role)
                    VALUES (?, ?, ?, 'masyarakat')
                    """,
                    (full_name, email, password_hash)
                )

                connection.commit()

            except sqlite3.IntegrityError:
                error_message = "Email tersebut sudah terdaftar."

            finally:
                connection.close()

            if error_message is None:
                success_message = "Registrasi berhasil! Silakan login."

    return render_template(
        "register.html",
        success_message=success_message,
        error_message=error_message
    )


# ==========================================
# LOGIN

@app.route("/login", methods=["GET", "POST"])
def login():

    error_message = None

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_db_connection()

        try:
            user = connection.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

        finally:
            connection.close()

        # Memeriksa akun dan kata sandi.
        if user and check_password_hash(
            user["password_hash"], password
        ):

            # Menghapus session lama.
            session.clear()

            # Menyimpan identitas pengguna dalam session.
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]

            # Mengarahkan pengguna sesuai perannya.
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("masyarakat_dashboard"))

        else:
            error_message = "Email atau kata sandi tidak sesuai."

    return render_template(
        "login.html",
        error_message=error_message
    )


# ==========================================
# PEMBATASAN AKSES

def login_required(role=None):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            # Memastikan pengguna sudah login.
            if "user_id" not in session:
                return redirect(url_for("login"))

            # Memeriksa peran pengguna.
            if role and session.get("role") != role:
                return "Akses ditolak.", 403

            return function(*args, **kwargs)

        return wrapper

    return decorator

# ==========================================
# API DAFTAR DESA/KAMPUNG

@app.route(
    "/api/districts/<int:district_id>/villages",
    methods=["GET"]
)
@login_required(role="masyarakat")
def api_villages(district_id):

    connection = get_db_connection()

    try:

        # Mengambil desa berdasarkan kecamatan.
        villages = connection.execute(
            """
            SELECT id, name
            FROM villages
            WHERE district_id = ?
            ORDER BY name COLLATE NOCASE
            """,
            (district_id,)
        ).fetchall()

        # Mengubah hasil database menjadi JSON.
        result = [
            {
                "id": village["id"],
                "name": village["name"]
            }
            for village in villages
        ]

        return jsonify(result)

    finally:
        connection.close()


# ==========================================
# API DAFTAR DUSUN

@app.route(
    "/api/villages/<int:village_id>/hamlets",
    methods=["GET"]
)
@login_required(role="masyarakat")
def api_hamlets(village_id):

    connection = get_db_connection()

    try:

        # Mengambil dusun berdasarkan desa.
        hamlets = connection.execute(
            """
            SELECT id, name
            FROM hamlets
            WHERE village_id = ?
            ORDER BY name COLLATE NOCASE
            """,
            (village_id,)
        ).fetchall()

        result = [
            {
                "id": hamlet["id"],
                "name": hamlet["name"]
            }
            for hamlet in hamlets
        ]

        return jsonify(result)

    finally:
        connection.close()



# ==========================================
# MEMBUAT PENGADUAN DENGAN ALAMAT TERSTRUKTUR

@app.route(
    "/masyarakat/pengaduan/buat",
    methods=["GET", "POST"]
)
@login_required(role="masyarakat")
def buat_pengaduan():

    error_message = None
    complaint_code = None

    connection = get_db_connection()

    try:

        if request.method == "POST":

            # Mengambil data laporan.
            title = request.form.get("title", "").strip()

            description = request.form.get(
                "description", ""
            ).strip()

            # Mengambil pilihan alamat.
            district_raw = request.form.get(
                "district_id", ""
            )

            village_raw = request.form.get(
                "village_id", ""
            )

            hamlet_choice = request.form.get(
                "hamlet_id", ""
            )

            manual_hamlet = request.form.get(
                "hamlet_name", ""
            ).strip()

            address_detail = request.form.get(
                "address_detail", ""
            ).strip()


            # Memeriksa kelengkapan laporan.
            if not title or not description:
                error_message = "Judul dan isi pengaduan wajib diisi."

            elif len(title) > 120:
                error_message = "Judul maksimal 120 karakter."

            elif len(description) > 5000:
                error_message = "Isi pengaduan maksimal 5000 karakter."

            elif len(address_detail) > 300:
                error_message = "Patokan lokasi maksimal 300 karakter."

            elif not address_detail:
                error_message = "Alamat lebih spesifik wajib diisi."


            # Memeriksa ID kecamatan dan desa.
            try:

                district_id = int(district_raw)
                village_id = int(village_raw)

            except (TypeError, ValueError):

                district_id = None
                village_id = None

                if error_message is None:
                    error_message = (
                        "Silakan pilih kecamatan dan desa."
                    )


            # Memastikan desa benar-benar berada
            # dalam kecamatan yang dipilih.
            if error_message is None:

                district = connection.execute(
                    """
                    SELECT id, name
                    FROM districts
                    WHERE id = ?
                    """,
                    (district_id,)
                ).fetchone()

                village = connection.execute(
                    """
                    SELECT id, name
                    FROM villages
                    WHERE id = ?
                    AND district_id = ?
                    """,
                    (village_id, district_id)
                ).fetchone()

                if not district or not village:

                    error_message = (
                        "Kombinasi kecamatan dan desa tidak valid."
                    )


            # Memeriksa pilihan dusun.
            hamlet_id = None
            hamlet_name = ""

            if error_message is None:

                if hamlet_choice == "not_listed":

                    # Dusun tidak tersedia dalam daftar.
                    hamlet_name = manual_hamlet

                    if not hamlet_name:
                        error_message = (
                            "Silakan masukkan nama dusun."
                        )

                else:

                    # Mengambil ID dusun yang dipilih.
                    try:
                        hamlet_id = int(hamlet_choice)

                    except (TypeError, ValueError):
                        error_message = (
                            "Silakan pilih dusun atau "
                            "dusun tidak tercantum."
                        )

                    if error_message is None:

                        hamlet = connection.execute(
                            """
                            SELECT id, name
                            FROM hamlets
                            WHERE id = ?
                            AND village_id = ?
                            """,
                            (hamlet_id, village_id)
                        ).fetchone()

                        if not hamlet:

                            error_message = (
                                "Dusun tidak sesuai dengan desa."
                            )

                        else:
                            hamlet_name = hamlet["name"]


            # Memeriksa panjang nama dusun.
            if (
                error_message is None
                and len(hamlet_name) > 120
            ):
                error_message = (
                    "Nama dusun maksimal 120 karakter."
                )


            # Menyimpan pengaduan jika semua validasi berhasil.
            if error_message is None:

                # Membentuk alamat lengkap.
                location = (
                    f"{hamlet_name}, "
                    f"Desa/Kampung {village['name']}, "
                    f"Kecamatan {district['name']}, "
                    "Kabupaten Aceh Tamiang, Aceh. "
                    f"Patokan: {address_detail}"
                )


                # Membuat kode pengaduan unik.
                for attempt in range(5):

                    complaint_code = (
                        f"SAPA-{datetime.now().strftime('%Y%m%d')}-"
                        f"{secrets.token_hex(4).upper()}"
                    )

                    try:

                        connection.execute(
                            """
                            INSERT INTO complaints
                            (
                                complaint_code,
                                user_id,
                                title,
                                description,
                                location,
                                district_id,
                                village_id,
                                hamlet_id,
                                hamlet_name,
                                address_detail
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                complaint_code,
                                session["user_id"],
                                title,
                                description,
                                location,
                                district_id,
                                village_id,
                                hamlet_id,
                                hamlet_name,
                                address_detail
                            )
                        )

                        connection.commit()

                        break

                    except sqlite3.IntegrityError:

                        connection.rollback()

                else:

                    complaint_code = None

                    error_message = (
                        "Kode pengaduan gagal dibuat. "
                        "Silakan coba kembali."
                    )


        # Mengambil daftar kecamatan untuk formulir.
        districts = connection.execute(
            """
            SELECT id, name
            FROM districts
            ORDER BY name COLLATE NOCASE
            """
        ).fetchall()

    finally:

        connection.close()


    # Mengarahkan pengguna setelah pengaduan berhasil disimpan.
    if request.method == "POST" and complaint_code:

        flash(
            f"Pengaduan berhasil dikirim! "
            f"Kode pengaduan: {complaint_code}",
            "success"
        )

        return redirect(
            url_for("masyarakat_dashboard")
        )


    return render_template(
        "masyarakat/buat_pengaduan.html",
        districts=districts,
        error_message=error_message
    )


# ==========================================
# RIWAYAT PENGADUAN MASYARAKAT

@app.route("/masyarakat/riwayat")
@login_required(role="masyarakat")
def riwayat_pengaduan():

    connection = get_db_connection()

    try:

        # Mengambil seluruh laporan milik pengguna.
        complaints = connection.execute(
            """
            SELECT
                id,
                complaint_code,
                title,
                location,
                status,
                created_at

            FROM complaints

            WHERE user_id = ?

            ORDER BY created_at DESC, id DESC
            """,
            (session["user_id"],)
        ).fetchall()

    finally:
        connection.close()


    return render_template(
        "masyarakat/riwayat.html",
        full_name=session.get("full_name"),
        complaints=complaints
    )


# ==========================================
# DASHBOARD MASYARAKAT

@app.route("/masyarakat/dashboard")
@login_required(role="masyarakat")
def masyarakat_dashboard():

    # Membuka koneksi database.
    connection = get_db_connection()

    try:

        # Menghitung statistik pengaduan pengguna.
        stats = connection.execute(
            """
            SELECT
                COUNT(*) AS total,

                COALESCE(SUM(
                    CASE WHEN status = 'menunggu_pemeriksaan'
                    THEN 1 ELSE 0 END
                ), 0) AS waiting,

                COALESCE(SUM(
                    CASE WHEN status = 'diproses'
                    THEN 1 ELSE 0 END
                ), 0) AS processing,

                COALESCE(SUM(
                    CASE WHEN status = 'selesai'
                    THEN 1 ELSE 0 END
                ), 0) AS completed,

                COALESCE(SUM(
                    CASE WHEN status = 'ditolak'
                    THEN 1 ELSE 0 END
                ), 0) AS rejected

            FROM complaints
            WHERE user_id = ?
            """,
            (session["user_id"],)
        ).fetchone()

        # Mengambil lima pengaduan terbaru.
        recent_complaints = connection.execute(
            """
            SELECT *
            FROM complaints
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 5
            """,
            (session["user_id"],)
        ).fetchall()

    finally:

        # Menutup koneksi database.
        connection.close()

    # Mengirim data ke halaman HTML.
    return render_template(
        "masyarakat/dashboard.html",
        full_name=session.get("full_name"),
        stats=stats,
        recent_complaints=recent_complaints
    )


# ==========================================
# PROFIL MASYARAKAT

@app.route(
    "/masyarakat/profil",
    methods=["GET", "POST"]
)
@login_required(role="masyarakat")
def profil_masyarakat():

    error_message = None

    # Membuka koneksi database.
    connection = get_db_connection()

    try:

        # Jika pengguna mengirim perubahan profil.
        if request.method == "POST":

            # Mengambil nama baru dari formulir.
            full_name = request.form.get(
                "full_name", ""
            ).strip()

            # Memeriksa nama.
            if not full_name:

                error_message = "Nama lengkap wajib diisi."

            elif len(full_name) > 100:

                error_message = (
                    "Nama lengkap maksimal 100 karakter."
                )

            else:

                # Memperbarui nama di database.
                cursor = connection.execute(
                    """
                    UPDATE users

                    SET full_name = ?

                    WHERE id = ?
                    AND role = 'masyarakat'
                    """,
                    (
                        full_name,
                        session["user_id"]
                    )
                )

                connection.commit()

                # Memastikan akun berhasil diperbarui.
                if cursor.rowcount == 0:
                    abort(404)

                # Memperbarui nama dalam session.
                session["full_name"] = full_name

                flash(
                    "Nama lengkap berhasil diperbarui.",
                    "success"
                )

                return redirect(
                    url_for("profil_masyarakat")
                )


        # Mengambil informasi akun dari database.
        user = connection.execute(
            """
            SELECT
                full_name,
                email,
                role,
                created_at

            FROM users

            WHERE id = ?
            AND role = 'masyarakat'
            """,
            (session["user_id"],)
        ).fetchone()

        # Memeriksa keberadaan akun.
        if user is None:
            abort(404)

    finally:

        # Menutup koneksi database.
        connection.close()


    # Menampilkan halaman profil.
    return render_template(
        "masyarakat/profil.html",
        user=user,
        error_message=error_message
    )


# ==========================================
# PROFIL ADMIN

@app.route(
    "/admin/profil",
    methods=["GET", "POST"]
)
@login_required(role="admin")
def profil_admin():

    error_message = None

    # Membuka koneksi database.
    connection = get_db_connection()

    try:

        # Memeriksa apakah admin mengirim perubahan.
        if request.method == "POST":

            full_name = request.form.get(
                "full_name", ""
            ).strip()

            # Validasi nama.
            if not full_name:

                error_message = "Nama lengkap wajib diisi."

            elif len(full_name) > 100:

                error_message = (
                    "Nama lengkap maksimal 100 karakter."
                )

            else:

                # Memperbarui nama admin.
                cursor = connection.execute(
                    """
                    UPDATE users

                    SET full_name = ?

                    WHERE id = ?
                    AND role = 'admin'
                    """,
                    (
                        full_name,
                        session["user_id"]
                    )
                )

                connection.commit()

                if cursor.rowcount == 0:
                    abort(404)

                # Memperbarui session admin.
                session["full_name"] = full_name

                flash(
                    "Profil admin berhasil diperbarui.",
                    "success"
                )

                return redirect(
                    url_for("profil_admin")
                )


        # Mengambil informasi akun admin.
        user = connection.execute(
            """
            SELECT
                full_name,
                email,
                role,
                created_at

            FROM users

            WHERE id = ?
            AND role = 'admin'
            """,
            (session["user_id"],)
        ).fetchone()

        if user is None:
            abort(404)

    finally:

        connection.close()


    return render_template(
        "admin/profil.html",
        user=user,
        error_message=error_message
    )


# ==========================================
# LOGOUT

@app.route("/logout", methods=["POST"])
@login_required()
def logout():

    session.clear()

    return redirect(url_for("beranda"))


# ==========================================
# DETAIL PENGADUAN MASYARAKAT

@app.route(
    "/masyarakat/pengaduan/detail/<string:complaint_code>"
)
@login_required(role="masyarakat")
def detail_pengaduan(complaint_code):

    connection = get_db_connection()

    try:

        # Mengambil detail pengaduan milik pengguna.
        complaint = connection.execute(
            """
            SELECT

                c.*,

                d.name AS district_name,

                v.name AS village_name,

                COALESCE(
                    NULLIF(c.hamlet_name, ''),
                    h.name
                ) AS hamlet_display

            FROM complaints c

            LEFT JOIN districts d
                ON c.district_id = d.id

            LEFT JOIN villages v
                ON c.village_id = v.id

            LEFT JOIN hamlets h
                ON c.hamlet_id = h.id

            WHERE
                c.complaint_code = ?
                AND c.user_id = ?

            """,
            (
                complaint_code,
                session["user_id"]
            )
        ).fetchone()


        # Jika laporan tidak ditemukan atau bukan miliknya.
        if complaint is None:
            abort(404)


        # Mengambil informasi penanganan yang dipublikasikan admin.
        handling_updates = connection.execute(
            """
            SELECT

                hu.content,

                hu.published_at,

                u.full_name AS admin_name

            FROM handling_updates hu

            JOIN users u
                ON hu.admin_id = u.id

            WHERE hu.complaint_id = ?

            ORDER BY hu.published_at ASC, hu.id ASC

            """,
            (complaint["id"],)
        ).fetchall()


    finally:

        connection.close()


    return render_template(
        "masyarakat/detail_pengaduan.html",

        complaint=complaint,

        handling_updates=handling_updates
    )


# ==========================================
# DASHBOARD ADMIN

@app.route("/admin/dashboard")
@login_required(role="admin")
def admin_dashboard():

    # Mengambil tahun saat ini.
    current_year = datetime.now().year

    # Nama bulan dalam bahasa Indonesia.
    month_names = [
        "Jan", "Feb", "Mar", "Apr",
        "Mei", "Jun", "Jul", "Agu",
        "Sep", "Okt", "Nov", "Des"
    ]

    # Membuka koneksi database.
    connection = get_db_connection()

    try:

        # Menghitung jumlah akun masyarakat.
        total_users = connection.execute(
            """
            SELECT COUNT(*)
            FROM users
            WHERE role = 'masyarakat'
            """
        ).fetchone()[0]


        # Menghitung jumlah pengaduan dan statusnya.
        complaint_stats = connection.execute(
            """
            SELECT

                COUNT(*) AS total,

                COALESCE(SUM(
                    CASE WHEN status = 'menunggu_pemeriksaan'
                    THEN 1 ELSE 0 END
                ), 0) AS waiting,

                COALESCE(SUM(
                    CASE WHEN status = 'diproses'
                    THEN 1 ELSE 0 END
                ), 0) AS processing,

                COALESCE(SUM(
                    CASE WHEN status = 'selesai'
                    THEN 1 ELSE 0 END
                ), 0) AS completed,

                COALESCE(SUM(
                    CASE WHEN status = 'ditolak'
                    THEN 1 ELSE 0 END
                ), 0) AS rejected

            FROM complaints
            """
        ).fetchone()


        # Mengambil jumlah pengaduan setiap bulan.
        monthly_rows = connection.execute(
            """
            SELECT

                CAST(
                    strftime('%m', created_at)
                    AS INTEGER
                ) AS month_number,

                COUNT(*) AS total

            FROM complaints

            WHERE strftime('%Y', created_at) = ?

            GROUP BY strftime('%m', created_at)

            ORDER BY month_number
            """,
            (str(current_year),)
        ).fetchall()


    finally:

        # Menutup koneksi database.
        connection.close()


    # Mengubah hasil query menjadi dictionary.
    monthly_counts = {
        row["month_number"]: row["total"]
        for row in monthly_rows
    }


    # Menentukan jumlah pengaduan bulanan tertinggi.
    max_count = max(
        monthly_counts.values(),
        default=0
    )


    # Menyiapkan data untuk grafik 12 bulan.
    monthly_reports = []

    for index, month_name in enumerate(month_names, start=1):

        total = monthly_counts.get(index, 0)

        # Menghitung tinggi batang grafik.
        if max_count > 0:
            height = round((total / max_count) * 100)
        else:
            height = 0

        monthly_reports.append({
            "name": month_name,
            "total": total,
            "height": height
        })


    # Mengirim statistik ke halaman dashboard.
    return render_template(
        "admin/dashboard.html",

        full_name=session.get("full_name"),

        current_year=current_year,

        total_users=total_users,

        stats=complaint_stats,

        monthly_reports=monthly_reports
    )


# ==========================================
# MANAJEMEN DAN PENCARIAN PENGADUAN ADMIN

@app.route("/admin/pengaduan")
@login_required(role="admin")
def admin_pengaduan():

    # Mengambil kata pencarian dari URL.
    keyword = request.args.get("q", "").strip()

    # Membatasi panjang kata pencarian.
    keyword = keyword[:100]

    # Mengambil filter status.
    selected_status = request.args.get("status", "")

    # Daftar status yang diizinkan.
    allowed_statuses = [
        "menunggu_pemeriksaan",
        "diproses",
        "selesai",
        "ditolak"
    ]

    # Mengabaikan filter status yang tidak valid.
    if selected_status not in allowed_statuses:
        selected_status = ""

    # Menyiapkan kondisi pencarian SQL.
    conditions = []
    parameters = []

    # Jika terdapat kata pencarian.
    if keyword:

        search_pattern = f"%{keyword}%"

        conditions.append(
            """
            (
                c.complaint_code LIKE ? COLLATE NOCASE
                OR c.title LIKE ? COLLATE NOCASE
                OR c.description LIKE ? COLLATE NOCASE
                OR c.location LIKE ? COLLATE NOCASE
                OR u.full_name LIKE ? COLLATE NOCASE
            )
            """
        )

        parameters.extend([
            search_pattern,
            search_pattern,
            search_pattern,
            search_pattern,
            search_pattern
        ])

    # Jika admin memilih status tertentu.
    if selected_status:

        conditions.append("c.status = ?")

        parameters.append(selected_status)

    # Menyusun bagian WHERE.
    where_clause = ""

    if conditions:

        where_clause = "WHERE " + " AND ".join(conditions)

    # Membuka koneksi database.
    connection = get_db_connection()

    try:

        # Mengambil data pengaduan.
        complaints = connection.execute(
            f"""
            SELECT

                c.id,

                c.complaint_code,

                c.title,

                c.location,

                c.status,

                c.created_at,

                u.full_name AS reporter_name

            FROM complaints c

            JOIN users u
                ON c.user_id = u.id

            {where_clause}

            ORDER BY c.created_at DESC, c.id DESC
            """,
            parameters
        ).fetchall()

        # Menghitung jumlah seluruh laporan.
        total_complaints = connection.execute(
            "SELECT COUNT(*) FROM complaints"
        ).fetchone()[0]

    finally:

        # Menutup koneksi database.
        connection.close()

    # Mengirim data ke halaman HTML.
    return render_template(
        "admin/pengaduan.html",

        full_name=session.get("full_name"),

        complaints=complaints,

        keyword=keyword,

        selected_status=selected_status,

        total_complaints=total_complaints,

        result_count=len(complaints)
    )


# ==========================================
# DETAIL PENGADUAN ADMIN

@app.route("/admin/pengaduan/<int:complaint_id>")
@login_required(role="admin")
def admin_detail_pengaduan(complaint_id):

    connection = get_db_connection()

    try:

        # Mengambil detail pengaduan dan identitas pelapor.
        complaint = connection.execute(
            """
            SELECT
                c.*,

                u.full_name AS reporter_name,
                u.email AS reporter_email,

                d.name AS district_name,
                v.name AS village_name,

                COALESCE(
                    NULLIF(c.hamlet_name, ''),
                    h.name
                ) AS hamlet_display

            FROM complaints c

            JOIN users u
                ON c.user_id = u.id

            LEFT JOIN districts d
                ON c.district_id = d.id

            LEFT JOIN villages v
                ON c.village_id = v.id

            LEFT JOIN hamlets h
                ON c.hamlet_id = h.id

            WHERE c.id = ?
            """,
            (complaint_id,)
        ).fetchone()

        # Jika laporan tidak ditemukan.
        if complaint is None:
            abort(404)

        # Mengambil riwayat informasi penanganan.
        handling_updates = connection.execute(
            """
            SELECT
                hu.content,
                hu.published_at,
                u.full_name AS admin_name

            FROM handling_updates hu

            JOIN users u
                ON hu.admin_id = u.id

            WHERE hu.complaint_id = ?

            ORDER BY hu.published_at ASC, hu.id ASC
            """,
            (complaint_id,)
        ).fetchall()

    finally:

        connection.close()

    return render_template(
        "admin/detail_pengaduan.html",
        complaint=complaint,
        handling_updates=handling_updates
    )



# ==========================================
# MEMPERBARUI STATUS PENGADUAN

@app.route(
    "/admin/pengaduan/<int:complaint_id>/status",
    methods=["POST"]
)
@login_required(role="admin")
def admin_update_status(complaint_id):

    new_status = request.form.get("status", "").strip()
    rejection_reason = request.form.get("rejection_reason", "").strip()

    allowed_statuses = {
        "menunggu_pemeriksaan",
        "diproses",
        "selesai",
        "ditolak"
    }

    if new_status not in allowed_statuses:
        flash("Status pengaduan tidak valid.", "error")
        return redirect(url_for(
            "admin_detail_pengaduan",
            complaint_id=complaint_id
        ))

    if new_status == "ditolak" and not rejection_reason:
        flash("Alasan penolakan wajib diisi.", "error")
        return redirect(url_for(
            "admin_detail_pengaduan",
            complaint_id=complaint_id
        ))

    if len(rejection_reason) > 1000:
        flash("Alasan penolakan maksimal 1000 karakter.", "error")
        return redirect(url_for(
            "admin_detail_pengaduan",
            complaint_id=complaint_id
        ))

    connection = get_db_connection()

    try:
        existing = connection.execute(
            "SELECT id FROM complaints WHERE id = ?",
            (complaint_id,)
        ).fetchone()

        if existing is None:
            abort(404)

        reason_to_save = rejection_reason if new_status == "ditolak" else None

        connection.execute(
            """
            UPDATE complaints
            SET status = ?,
                rejection_reason = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, reason_to_save, complaint_id)
        )
        connection.commit()

    finally:
        connection.close()

    flash("Status pengaduan berhasil diperbarui.", "success")
    return redirect(url_for(
        "admin_detail_pengaduan",
        complaint_id=complaint_id
    ))


# ==========================================
# PUBLIKASI INFORMASI PENANGANAN

@app.route(
    "/admin/pengaduan/<int:complaint_id>/penanganan",
    methods=["POST"]
)
@login_required(role="admin")
def admin_publish_handling(complaint_id):

    content = request.form.get("content", "").strip()

    if not content:
        flash("Informasi penanganan wajib diisi.", "error")
        return redirect(url_for(
            "admin_detail_pengaduan",
            complaint_id=complaint_id
        ))

    if len(content) > 3000:
        flash("Informasi penanganan maksimal 3000 karakter.", "error")
        return redirect(url_for(
            "admin_detail_pengaduan",
            complaint_id=complaint_id
        ))

    connection = get_db_connection()

    try:
        existing = connection.execute(
            "SELECT id FROM complaints WHERE id = ?",
            (complaint_id,)
        ).fetchone()

        if existing is None:
            abort(404)

        connection.execute(
            """
            INSERT INTO handling_updates
                (complaint_id, admin_id, content)
            VALUES (?, ?, ?)
            """,
            (complaint_id, session["user_id"], content)
        )
        connection.commit()

    finally:
        connection.close()

    flash("Informasi penanganan berhasil dipublikasikan.", "success")
    return redirect(url_for(
        "admin_detail_pengaduan",
        complaint_id=complaint_id
    ))

# ==========================================
# MENJALANKAN APLIKASI

if __name__ == "__main__":

    init_db()

    print("Database SAPA berhasil disiapkan!")

    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")


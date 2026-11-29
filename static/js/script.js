// File ini disiapkan untuk interaksi halaman yang akan kita tambahkan nanti.

// Mengambil semua tombol ikon mata.
document.addEventListener("click", function(event) {

    // Memeriksa apakah yang diklik adalah tombol ikon mata.
    const button = event.target.closest("[data-password-toggle]");

    if (!button) {
        return;
    }

    // Mengambil ID kolom kata sandi.
    const inputId = button.getAttribute("aria-controls");

    // Menemukan kolom berdasarkan ID.
    const input = document.getElementById(inputId);

    if (!input) {
        return;
    }

    // Memeriksa apakah kata sandi sedang disembunyikan.
    const showPassword = input.type === "password";

    // Mengubah tipe input.
    input.type = showPassword ? "text" : "password";

    // Memperbarui kondisi tombol.
    button.setAttribute("aria-pressed", String(showPassword));

    // Memperbarui keterangan tombol.
    button.setAttribute(
        "aria-label",
        showPassword ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"
    );

});


// ==========================================
// DROPDOWN ALAMAT BERTINGKAT SAPA
// ==========================================

document.addEventListener("DOMContentLoaded", function () {

    // Mengambil elemen dropdown.
    const districtSelect = document.getElementById("district_id");
    const villageSelect = document.getElementById("village_id");
    const hamletSelect = document.getElementById("hamlet_id");

    const manualField = document.getElementById("hamlet-manual-field");
    const manualInput = document.getElementById("hamlet_name");

    const errorBox = document.getElementById("address-load-error");


    // Memastikan kode hanya berjalan pada halaman formulir pengaduan.
    if (!districtSelect || !villageSelect || !hamletSelect) {
        return;
    }


    // Mengatur ulang pilihan dropdown.
    function resetSelect(select, placeholder) {

        select.innerHTML = "";

        const option = new Option(placeholder, "");

        select.add(option);

    }


    // Menampilkan atau menyembunyikan kolom dusun manual.
    function toggleManualHamlet(show) {

        manualField.hidden = !show;

        manualInput.required = show;

        if (!show) {
            manualInput.value = "";
        }

    }


    // Menampilkan pesan kesalahan pemuatan data.
    function showLoadError(message) {

        errorBox.textContent = message;

        errorBox.hidden = false;

    }


    // Menghapus pesan kesalahan.
    function clearLoadError() {

        errorBox.textContent = "";

        errorBox.hidden = true;

    }


    // Mengambil daftar desa berdasarkan kecamatan.
    async function loadVillages(districtId) {

        resetSelect(
            villageSelect,
            "Memuat Desa/Kampung..."
        );

        villageSelect.disabled = true;

        resetSelect(
            hamletSelect,
            "Pilih Desa Terlebih Dahulu"
        );

        hamletSelect.disabled = true;

        toggleManualHamlet(false);


        const response = await fetch(
            `/api/districts/${districtId}/villages`
        );

        if (!response.ok) {
            throw new Error("Gagal mengambil daftar desa.");
        }

        const villages = await response.json();


        resetSelect(
            villageSelect,
            "Pilih Desa/Kampung"
        );


        villages.forEach(function (village) {

            const option = new Option(
                village.name,
                village.id
            );

            villageSelect.add(option);

        });


        villageSelect.disabled = villages.length === 0;

        if (villages.length === 0) {

            resetSelect(
                villageSelect,
                "Desa belum tersedia"
            );

        }

    }


    // Mengambil daftar dusun berdasarkan desa.
    async function loadHamlets(villageId) {

        resetSelect(
            hamletSelect,
            "Memuat Dusun..."
        );

        hamletSelect.disabled = true;

        toggleManualHamlet(false);


        const response = await fetch(
            `/api/villages/${villageId}/hamlets`
        );

        if (!response.ok) {
            throw new Error("Gagal mengambil daftar dusun.");
        }

        const hamlets = await response.json();


        resetSelect(
            hamletSelect,
            "Pilih Dusun"
        );


        // Memasukkan dusun yang tersedia.
        hamlets.forEach(function (hamlet) {

            const option = new Option(
                hamlet.name,
                hamlet.id
            );

            hamletSelect.add(option);

        });


        // Menambahkan pilihan alternatif.
        hamletSelect.add(
            new Option(
                "Dusun tidak tercantum",
                "not_listed"
            )
        );


        hamletSelect.disabled = false;


        // Jika belum ada data dusun,
        // langsung gunakan pilihan manual.
        if (hamlets.length === 0) {

            hamletSelect.value = "not_listed";

            toggleManualHamlet(true);

        }

    }


    // Ketika kecamatan dipilih.
    districtSelect.addEventListener("change", async function () {

        clearLoadError();

        resetSelect(
            villageSelect,
            "Pilih Kecamatan Terlebih Dahulu"
        );

        villageSelect.disabled = true;

        resetSelect(
            hamletSelect,
            "Pilih Desa Terlebih Dahulu"
        );

        hamletSelect.disabled = true;

        toggleManualHamlet(false);


        if (!this.value) {
            return;
        }


        try {

            await loadVillages(this.value);

        } catch (error) {

            showLoadError(
                "Daftar desa gagal dimuat. Silakan coba kembali."
            );

            console.error(error);

        }

    });


    // Ketika desa dipilih.
    villageSelect.addEventListener("change", async function () {

        clearLoadError();

        resetSelect(
            hamletSelect,
            "Pilih Desa Terlebih Dahulu"
        );

        hamletSelect.disabled = true;

        toggleManualHamlet(false);


        if (!this.value) {
            return;
        }


        try {

            await loadHamlets(this.value);

        } catch (error) {

            showLoadError(
                "Daftar dusun gagal dimuat. Silakan coba kembali."
            );

            console.error(error);

        }

    });


    // Ketika pilihan dusun berubah.
    hamletSelect.addEventListener("change", function () {

        clearLoadError();

        toggleManualHamlet(
            this.value === "not_listed"
        );

    });

});

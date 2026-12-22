# Arsitektur

FastAPI + SQLAlchemy + SQLite, halaman HTML dari Jinja2, dan JavaScript polos. Tidak ada aset dari internet,
jadi tampilan tetap utuh saat offline.

## Peta folder

```
app/
  main.py              merakit semua modul
  core/                dipakai bersama: pengaturan, database, keamanan, error, render halaman
  modules/
    auth/              login, sesi, CSRF, penjaga peran
    users/             CRUD pengguna, impor Excel
    academics/         kelas, mapel, pengajaran, cakupan belajar
    ai/                kontrak AI, Ollama, dan AI tiruan
    materials/         baca file, potong teks, indeks, pencarian
    tutor/             instruksi AI dan alur tanya jawab
    inbox/             pertanyaan yang diteruskan ke guru
    quizzes/           pembuat soal dan ekspor Word
    home/              beranda setiap peran
  templates/           HTML, satu folder per modul
  static/              CSS, JavaScript, font
scripts/               perintah: buat admin, data demo, uji modul
tests/                 satu file tes per kelompok fitur
data/                  database dan unggahan (dibuat otomatis, tidak masuk GitHub)
```

## Isi setiap modul

| File | Tugas | Tidak boleh |
|---|---|---|
| `models.py` | Struktur tabel | Berisi aturan bisnis |
| `service.py` | Aturan bisnis | Mengenal HTTP atau HTML |
| `router.py` | Menerima permintaan, memanggil service, memilih template | Mengakses tabel langsung |

## Alur tutor

1. `tutor/router.py` memeriksa login, peran, CSRF, dan mapel siswa.
2. `tutor/service.py` meminta `materials/retrieval.py` mencari potongan modul terdekat.
3. Skor di bawah ambang: tutor menyatakan tidak tahu **tanpa memanggil AI**.
4. Skor cukup: `tutor/prompts.py` menyusun instruksi, lalu AI menjawab. AI juga boleh menyatakan tidak ada.
5. Siswa menekan **Teruskan ke guru**. Jawaban guru bisa dijadikan pengetahuan baru, tanpa nama siswa.

## Hak akses

Tabel `teachings` (guru + kelas + mapel) menentukan modul, pertanyaan, dan soal yang boleh dibuka guru.
Siswa hanya melihat mapel yang diajarkan di kelas aktifnya. Pemeriksaannya ada di service, bukan di tampilan.

## Mencari sumber masalah

| Gejala | Mulai dari |
|---|---|
| Tidak bisa login | `auth/service.py` |
| Modul berstatus Gagal | Pesan di halaman Modul, lalu `materials/extractor.py` |
| Tutor bilang tidak ada, padahal ada | `scripts/uji_modul.py`, lalu `AIBOX_MIN_SIMILARITY` |
| Gaya jawaban kurang pas | `tutor/prompts.py` |
| Soal kurang bagus | Instruksi di `quizzes/generator.py` |
| AI mati atau lambat | Halaman Ringkasan admin, lalu `ai/ollama.py` |

Kesalahan yang tidak terduga dicatat lengkap di jendela PowerShell tempat `run.py` berjalan.

## Menambah modul baru

1. Buat `app/modules/nama_modul/` berisi `models.py`, `service.py`, dan `router.py`.
2. Daftarkan model di `app/modules/registry.py` dan router di `app/main.py`.
3. Tambah menu di `templates/base.html`, templatenya di `templates/nama_modul/`, dan tesnya di `tests/`.

Mengganti penyedia AI cukup membuat kelas turunan `AIClient` lalu memilihnya di `ai/factory.py`.

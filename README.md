# AI Box Sekolah (prototipe v0.1.0)

Asisten belajar yang menjawab dari modul sekolah sendiri dan berjalan di komputer sekolah.

| Peran | Yang bisa dilakukan |
|---|---|
| Admin | Kelola pengguna, impor Excel, reset password, atur kelas, mapel, dan pengajaran |
| Guru | Unggah modul PDF/Word, buat soal dan unduh Word, jawab pertanyaan siswa, coba tutor |
| Siswa | Bertanya ke tutor dalam mode bimbing, meneruskan pertanyaan ke guru |

## 1. Pasang (sekali saja)

Butuh Python 3.12 atau lebih baru dari <https://www.python.org/downloads/>. Saat memasang, centang **Add python.exe to PATH**.
Buka PowerShell di folder proyek ini:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

## 2. Coba dengan data contoh

```powershell
.venv\Scripts\python -m scripts.isi_demo
.venv\Scripts\python run.py
```

Buka <http://localhost:8000>. Username dan password demo tampil di PowerShell.
Tahap ini memakai **AI tiruan**: alurnya lengkap, tetapi jawabannya hanya kutipan modul.

## 3. Pakai AI sungguhan (Ollama)

1. Pasang Ollama dari <https://ollama.com/download>.
2. Unduh dua model (beberapa GB, perlu internet sekali):

   ```powershell
   ollama pull gemma4:e2b
   ollama pull bge-m3
   ```

3. Di file `.env`, ubah `AIBOX_AI_PROVIDER=fake` menjadi `AIBOX_AI_PROVIDER=ollama`.
4. Hentikan aplikasi dengan Ctrl+C, lalu jalankan lagi `run.py`. Halaman Ringkasan admin harus menampilkan "Ollama siap".
5. Masuk sebagai guru, buka **Modul**, lalu klik **Indeks ulang** pada setiap materi.

`gemma4:e2b` adalah pilihan awal untuk laptop tanpa GPU khusus. Jika RAM Anda 32 GB, coba juga `gemma4:e4b`:
jawabannya bisa lebih baik, tetapi lebih lambat. Ganti lewat `AIBOX_CHAT_MODEL`.

## 4. Ukur kualitas dan kecepatan

```powershell
.venv\Scripts\python -m scripts.uji_modul scripts\contoh\modul-ipa-fotosintesis.docx scripts\contoh\pertanyaan-fotosintesis.csv hasil-uji.csv
```

Ringkasannya menampilkan rentang skor untuk pertanyaan yang ada dan tidak ada di modul.
Isi `AIBOX_MIN_SIMILARITY` dengan angka di antara keduanya. Ulangi dengan modul dan pertanyaan asli dari guru.

## 5. Mulai dengan data sekolah sendiri

Hentikan aplikasi, hapus folder `data`, lalu buat admin pertama:

```powershell
.venv\Scripts\python -m scripts.buat_admin
.venv\Scripts\python run.py
```

Agar HP di WiFi yang sama bisa mengakses, jalankan `run.py --lan` dan izinkan Python di Windows Firewall
untuk jaringan **Private**. Alamatnya `http://IP-LAPTOP:8000`; IP bisa dilihat dengan `ipconfig`.

## 6. Tes dan gaya kode

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

## Batas prototipe ini

Jangan dipakai untuk data siswa sungguhan sebelum hal berikut selesai:

- **HTTPS**: lewat `--lan`, password masih terkirim tanpa enkripsi di jaringan.
- **Filter konten dan penanganan pesan sensitif**, misalnya siswa yang menulis sedang dalam bahaya.
- **Backup otomatis** folder `data`, serta aturan lama penyimpanan data siswa.
- **Migrasi database**: perubahan struktur tabel belum otomatis menyesuaikan data lama.

Belum dibuat: pembagian tugas ke siswa, mode kelas, kartu jawaban, kios, dan armada.

Dokumen lain: [arsitektur](docs/ARSITEKTUR.md) dan [panduan GitHub](docs/PANDUAN_GITHUB.md).

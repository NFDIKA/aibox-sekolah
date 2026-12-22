# Panduan push ke GitHub

Semua perintah dijalankan di PowerShell. Ganti `USERNAME` dengan akun GitHub Anda.

## A. Persiapan (sekali saja)

1. Pasang Git dari <https://git-scm.com/downloads>, lalu buka PowerShell baru.
2. Kenalkan diri Anda ke Git:

   ```powershell
   git config --global user.name "Nama Anda"
   git config --global user.email "email-akun-github@contoh.com"
   ```

3. Di <https://github.com/new>, buat repo bernama `aibox-sekolah`. Pilih **Private** dan **jangan** centang README,
   .gitignore, atau license, supaya repo benar-benar kosong.

## B. Push pertama

Ekstrak ZIP, lalu masuk ke folder proyeknya (yang berisi `run.py`):

```powershell
cd C:\Proyek\aibox-sekolah
git init -b main
git add .
git status
```

**Berhenti dan periksa daftarnya.** Tidak boleh ada `.env`, folder `data/`, atau `.venv/`. Ketiganya sudah diabaikan
lewat `.gitignore`. Jika aman:

```powershell
git commit -m "Prototipe AI Box v0.1.0"
git remote add origin https://github.com/USERNAME/aibox-sekolah.git
git push -u origin main
```

Jendela browser akan terbuka untuk login GitHub. Setelah itu, muat ulang halaman repo untuk memastikan filenya masuk.

## C. Saat menerima ZIP versi baru

1. Ekstrak ZIP baru ke folder **sementara**, misalnya `C:\Proyek\baru`.
2. Pastikan perubahan Anda sendiri sudah di-commit. `git status` harus menampilkan "nothing to commit".

   ```powershell
   cd C:\Proyek\aibox-sekolah
   git status
   ```

3. Salin versi baru ke folder proyek. Perintah ini juga menghapus file kode yang sudah tidak dipakai, tetapi
   menjaga riwayat Git, database, dan pengaturan Anda:

   ```powershell
   robocopy C:\Proyek\baru\aibox-sekolah C:\Proyek\aibox-sekolah /MIR /XD .git .venv data /XF .env
   ```

   Periksa urutannya: folder **baru** ditulis lebih dulu, folder **proyek** belakangan.

4. Lihat apa saja yang berubah, jalankan tes, lalu push:

   ```powershell
   git status
   git diff --stat
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   .venv\Scripts\python -m pytest
   git add .
   git commit -m "Perbarui ke v0.2.0"
   git push
   ```

5. Beri tanda versi supaya mudah kembali:

   ```powershell
   git tag v0.2.0
   git push origin v0.2.0
   ```

## D. Jika ada masalah

| Pesan atau keadaan | Solusi |
|---|---|
| `remote origin already exists` | `git remote set-url origin https://github.com/USERNAME/aibox-sekolah.git` |
| `rejected ... fetch first` | `git pull --rebase origin main`, lalu `git push` |
| `Repository not found` | Periksa nama repo, dan pastikan login dengan akun yang benar |
| Ingin membatalkan perubahan yang belum di-commit | `git restore .` (perubahan itu hilang permanen) |
| `.env` atau `data` ikut masuk `git add`, belum di-commit | `git restore --staged .env data` |

Jika `.env` atau database **sudah terlanjur di-push**, menghapus filenya saja tidak cukup karena masih ada di riwayat.
Segera ganti password yang terkait, dan jika isinya data siswa, hapus repo itu lalu buat ulang.

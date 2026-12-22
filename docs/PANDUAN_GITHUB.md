# Panduan push ke GitHub

Semua perintah bisa dijalankan di **cmd** atau PowerShell. Ganti `USERNAME` dengan akun GitHub Anda.

## A. Persiapan (sekali saja)

1. Pasang Git dari <https://git-scm.com/downloads>, lalu buka jendela cmd baru.
2. Kenalkan diri Anda ke Git:

   ```bat
   git config --global user.name "Nama Anda"
   git config --global user.email "email-akun-github@contoh.com"
   ```

3. Di <https://github.com/new>, buat repo bernama `aibox-sekolah`. Pilih **Private** dan **jangan** centang README,
   .gitignore, atau license, supaya repo benar-benar kosong.

## B. Push pertama

Ekstrak ZIP, lalu masuk ke folder proyeknya (yang berisi `run.py`):

```bat
cd /d C:\Users\aoe\Downloads\aibox-sekolah
git init -b main
git add .
git status
```

**Berhenti dan periksa daftarnya.** Tidak boleh ada `.env`, folder `data/`, atau `.venv/`. Ketiganya sudah diabaikan
lewat `.gitignore`. Jika aman:

```bat
git commit -m "Prototipe AI Box v0.2.0"
git remote add origin https://github.com/USERNAME/aibox-sekolah.git
git push -u origin main
```

Jendela browser akan terbuka untuk login GitHub. Setelah itu, muat ulang halaman repo untuk memastikan filenya masuk.

## C. Saat menerima ZIP versi baru

Contoh ini memakai folder proyek `C:\Users\aoe\Downloads\aibox-sekolah`. Sesuaikan jika folder Anda berbeda.

1. Hentikan AI Box dengan **Ctrl+C**.
2. Ekstrak ZIP baru ke folder **sementara**, misalnya `C:\Users\aoe\Downloads\aibox-baru`. Di dalamnya harus ada
   `aibox-sekolah\run.py`.
3. Jika proyek sudah memakai Git, simpan dulu perubahan Anda sendiri:

   ```bat
   cd /d C:\Users\aoe\Downloads\aibox-sekolah
   git status
   ```

   Lanjutkan setelah muncul "nothing to commit". Jika belum, jalankan `git add .` lalu `git commit -m "Perubahan saya"`.

4. Salin versi baru ke folder proyek:

   ```bat
   robocopy "C:\Users\aoe\Downloads\aibox-baru\aibox-sekolah" "C:\Users\aoe\Downloads\aibox-sekolah" /MIR /XD .git .venv data /XF .env hasil-*.csv akun-baru-*.xlsx
   ```

   **Periksa urutannya:** folder **baru** di depan, folder **proyek** di belakang. `/MIR` menghapus file lain di folder
   proyek yang tidak ada di versi baru. Yang dijaga: `.git`, `.venv`, `data`, `.env`, hasil uji, dan file akun baru.
   Pindahkan dulu file pribadi lain dari folder itu.

5. Pasang komponennya, lalu coba:

   ```bat
   cd /d C:\Users\aoe\Downloads\aibox-sekolah
   pasang.bat
   jalankan.bat
   ```

6. Jika berjalan baik, hentikan dengan Ctrl+C dan push:

   ```bat
   git status
   git add .
   git commit -m "Perbarui ke v0.2.0"
   git push
   git tag v0.2.0
   git push origin v0.2.0
   ```

   Belum pernah push sama sekali? Kerjakan bagian A dan B, bukan langkah 6.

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

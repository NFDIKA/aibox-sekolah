# Catatan versi

## v0.2.0

**Tampilan**

- Semua halaman memakai rancangan baru: sampul buku per mapel, kain bermotif, dan huruf buku untuk isi modul.
- Tutor menampilkan bagian modul yang dibaca AI di samping jawabannya. Di HP, ketuk nama bagiannya.
- Kotak tulis tidak lagi menutupi jawaban. Pertanyaan naik ke atas dan jawabannya langsung terlihat.
- Tampilan terang menjadi bawaan. Mode gelap ada di menu nama pengguna.

**Tutor dan guru**

- Jawaban tidak lagi dibuka dengan sapaan berulang, dan instruksi pertanyaan pancingan diperketat.
- Model AI dimuat saat aplikasi menyala dan bertahan 30 menit di memori (`AIBOX_AI_KEEP_ALIVE`).
- Guru bisa mengoreksi jawaban yang sudah terkirim. Pengetahuan tutor ikut diganti.
- Ada konfirmasi sebelum jawaban guru dipakai untuk siswa lain.
- Paket soal mencatat model pembuatnya. Hasil AI tiruan ditandai jelas.

**Pemasangan**

- `pasang.bat` dan `jalankan.bat`.
- Mendukung Python 3.11 (numpy 2.4.6).
- Database versi lama diperbarui otomatis, dengan salinan cadangan.
- `AIBOX_ACCENT_COLOR` diganti `AIBOX_BRAND_COLOR`. Nilai lama di `.env` diabaikan dan boleh dihapus.

## v0.1.0

Prototipe pertama: login, pengguna, kelas, modul, tutor, pertanyaan ke guru, dan pembuat soal.

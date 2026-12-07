# Audit ekstraksi awal

Sumber: keluaran `prepare.py` dengan PyMuPDF 1.25.4. `manifest.json` mengikat ID ke PDF asli dengan SHA-256. `audit_halaman.csv` berisi satu baris per halaman; indikator otomatis adalah daftar untuk diperiksa, bukan sertifikat kelengkapan.

| Dokumen | Halaman PDF | Chunk awal |
|---|---:|---:|
| ACR22 | 2 | 42 |
| BTS15 | 64 | 453 |
| BTS15C | 1 | 3 |
| FLE17 | 16 | 104 |
| ESTI25 | 13 | 71 |
| **Jumlah** | **96** | **673** |

- **Lung-RADS PDF 1:** 15 chunk teks untuk keseluruhan dokumen dan 27 baris tabel tambahan. Pada baris `ACR22:p1:t1r12`, hasil parser menyatukan kategori 3, baris nodul solid, dan kolom tata laksana. Ini pemeriksaan teknis satu contoh terhadap halaman visual, bukan verifikasi manusia terhadap soal atau audit seluruh tabel.
- **BTS:** PDF 7 adalah halaman cetak ii1, PDF 8 adalah ii2. Halaman PDF 2 dan 64 menghasilkan nol karakter; h. 61 dan 62 hanya menghasilkan teks pendek “Notes”. Gambar dan panah dalam algoritme tidak otomatis menjadi bukti tekstual; periksa misalnya gambar 1 h. 8. Bahan sampul, daftar isi, dan referensi masih dapat menjadi kandidat pengganggu di indeks awal.
- **BTS15C:** h. 1 memuat koreksi referensi dan klarifikasi klinis. Hubungkan ke bagian relevan BTS15 saat memeriksa kunci; jangan menghapus dokumen utama.
- **ESTI:** h. 5 hanya menghasilkan 79 karakter teks. Baca gambar asli sebelum memutuskan apakah transkripsi diperlukan. Tidak menganggap halaman yang pendek berarti kosong secara klinis.
- **Fleischner:** dokumen menyebut salinan yang dikoreksi; bekukan berkas ini dengan hash, jangan membuat soal tentang versi lama yang tidak ada dalam korpus.

Sebelum Test: audit potongan bukti wajib dengan PDF visual (terutama operator ambang, satuan, catatan, kategori dan arah panah). Tandai `utuh`, `rusak`, `tidak_terekstrak`, atau `transkripsi_terverifikasi` dan simpan lokasi/perubahan. Fase awal belum menjalankan OCR atau memvalidasi keseluruhan korpus secara manual.

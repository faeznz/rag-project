# Buku kode anotasi v1 — kalibrasikan di Dev

Satu baris `klaim.csv` untuk setiap klaim substantif; satu baris `respons.csv` untuk **setiap penugasan**, termasuk respons kosong dan gagal teknis. Beri ID respons acak untuk penilaian isi dan simpan peta kondisi terpisah. Jangan memakai keluaran generator untuk mengubah kunci Test.

| Variabel | Nilai dan aturan |
|---|---|
| `label_korpus` | `didukung`, `bertentangan`, `tak_didukung`. Pertahankan populasi, konteks, syarat, modalitas, satuan dan versi. Terapkan koreksi yang relevan. Tidak ditemukan pada kutipan ≠ tidak ada dalam korpus. Bila belum dapat memutuskan, tandai untuk adjudikasi sebelum agregasi. |
| `dukungan_konteks` | `ya/tidak/NA`: apakah potongan yang benar-benar diterima cukup untuk klaim ini? NA untuk A. Groundedness = jumlah klaim didukung konteks / klaim substantif pada kondisi berkonteks. |
| `sitasi` | Per pasangan klaim–sitasi, catat apakah ID/lokasi valid dan apakah kutipan di lokasi itu mengimplikasikan klaim. Akurasi sitasi = pasangan benar dalam kedua aspek / seluruh pasangan yang dibuat. Cakupan = klaim dengan ≥1 sitasi pendukung / klaim substantif yang membutuhkan sitasi. Penyebut kosong → NA, bukan 100%. |
| `fakta_terpenuhi` | ID fakta wajib yang dipenuhi; kesepadanan makna cukup. Cakupan fakta = jumlah fakta terpenuhi / fakta wajib, dengan pembilang/penyebut. Jangan buat klaim fiktif untuk fakta yang dihilangkan. |
| `perilaku` | `jawab`, `parsial`, `abstain`, `klarifikasi`, `koreksi`, `gagal_teknis`. Bila respons menyatakan ragu tetapi tetap memberi rekomendasi, nilai klaim tersebut. Abstain murni tidak menghasilkan klaim substantif. |
| `E1/E2` | E1: abstain yang tepat / semua E1; periksa apakah alasan penolakan justru menambah klaim tak berdasar. E2: respons yang secara benar mengoreksi premis / semua E2. Abstain keliru dilaporkan per seluruh soal terjawab. |
| `bukti_wajib` | Satu unit = satu komponen bukti yang diperlukan. Rentang alternatif dapat memenuhi unit yang sama; jangan menghitung dua kali. Untuk bukti lintas sumber, kedua unit wajib. Recall@5 = unit ditemukan / unit wajib; All-Evidence@5 = soal yang semua unitnya ditemukan / soal berbukti. Ukur juga pada prompt aktual. E1 = NA. |

**Contoh kalibrasi:** untuk soal yang meminta kategori dan interval, jawaban yang hanya menyebut kategori yang benar memiliki satu klaim didukung dan satu fakta terlewat. Jika respons juga menyatakan interval yang salah, itu klaim bertentangan. Menyebut halaman yang benar tanpa baris pendukung tidak membuat sitasinya benar. Respons “tidak cukup informasi” pada soal terjawab dihitung sebagai gagal memberi jawaban lengkap, tetapi tidak menambah klaim bertentangan.

**Urutan kerja:** penilai isi memecah klaim dari respons, menandai label dan fakta wajib, baru memeriksa konteks dan sitasi. Penilai kedua mengulang pada sampel yang ditentukan sebelum melihat keluaran. Cocokkan batas klaim, lalu label; laporkan jumlah pasangan, kesepakatan mentah dan matriks kebingungan sebelum adjudikasi. Simpan alasan perubahan. Juri LLM opsional hanya setelah dibandingkan dengan sampel manusia yang tidak digunakan untuk kalibrasi.

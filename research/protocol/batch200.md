# Batch 200 — desain tiga kondisi dan prosedur eksekusi

**Rilis v3 tanpa petunjuk sumber.** [Soal v3](../data/batch200_v3/soal.csv) hanya memuat ID dan pertanyaan. ID digunakan untuk memasangkan jawaban; hanya teks pertanyaan dikirim untuk pencarian dan tanya jawab. A menerima satu pesan pengguna. B0 dan B mencari di seluruh korpus menggunakan teks yang sama, lalu menerima kutipan hasil pencarian beserta ID aslinya. Instruksi sistem RAG tidak menyebut nama pedoman. Nama sumber yang muncul pada bukti hasil pencarian adalah bagian dari perlakuan RAG. Penilai tetap dapat mencocokkan ID dengan asal usulan dari rilis lama; setelah petunjuk sumber dihapus, periksa kemungkinan lebih dari satu pedoman atau jawaban sah sebelum membuka respons.

Eksekusi v3 dari root repo, setelah aset ONNX dan korpus lokal siap (direktori keluaran harus baru):

```sh
uv run --no-project --env-file .env research/.venv/bin/python research/experiments/run.py --provider api --batch200 research/data/batch200_v3/soal.csv --out research/results/batch200_v3
research/.venv/bin/python research/experiments/audit200.py research/results/batch200_v3 --out research/results/batch200_v3/audit_teknis.json --csv research/results/batch200_v3/jawaban_200.csv
```

**Arsip v1/v2.** Uraian dan perintah di bawah menjelaskan eksekusi terdahulu.

**Populasi kerja:** 200 pertanyaan sintetis, bukan pasien atau 200 aturan independen. GPT-6.2 Astra menyusun pertanyaan dari lima PDF. Komposisi: 50 Lung-RADS; 60 BTS utama; 4 BTS bersama koreksi; 40 Fleischner; 40 ESTI; 6 calon di luar cakupan. Ada 42 kelompok topik awal; pengelompokan keluarga bukti dan tipe soal final ditentukan penelaah tanpa melihat keluaran. Beberapa aturan pernah dibahas saat persiapan sehingga ini tidak boleh disebut Test independen dari pilot lama.

**Rilis dan revisi A:** Semua kondisi mengikuti ID [200 soal beku](../data/batch200/soal.csv). Untuk A versi 2, hapus hanya awalan `Acuan: <sumber>. ` dari setiap soal. Kirim sisanya persis sebagai satu pesan `user`. Tidak ada pesan `system`, riwayat, kutipan, label `Pertanyaan:`, atau metadata. Nama pedoman yang disebut di dalam kalimat soal sendiri tetap menjadi bagian pertanyaan. B0 dan B memakai bentuk soal dan instruksi v1.

**Perlakuan:** B0 mengindeks teks asli dan metadata; B menambahkan pengantar AI hanya saat pengindeksan. Keduanya memakai 673 potongan sama, embedding dan reranker ONNX lokal, BM25, FAISS, RRF k=60, maksimal 20 kandidat dan 5 kutipan asli. Run v2 mengambil 400 rekaman B0/B dari v1 sesudah memeriksa korpus, rilis dan konfigurasi generator. Hanya 200 permintaan baru A yang dikirim ke model. Token B0/B dalam audit v2 adalah penggunaan dari v1.

**Pengacakan dan kegagalan:** seed 17 mengacak urutan soal. Dalam v2, A dijalankan pada waktu terpisah dari B0/B; kondisi akhir tidak diselingi dalam satu run. Suhu 0, batas keluaran yang diminta 200 token. Tulis satu baris per pasangan termasuk kegagalan; kode `ok` bukan penilaian isi.

**Reproduksi dari root repo** (jangan menjalankan ulang semata untuk melihat status):

```sh
uv run --no-project --env-file .env research/.venv/bin/python research/experiments/run.py \
  --provider api --batch200 research/data/batch200/soal.csv --reuse-rag-from research/results/batch200_v1 \
  --out research/results/batch200_ulangan
```

Untuk lingkungan baru, instal `research/requirements.txt` pada Python 3.12, jalankan `prepare.py` serta `sh research/experiments/download_models.sh`. Perintah di atas membaca `BACKUP_CHAT_BASE_URL`, `BACKUP_CHAT_MODEL`, dan `BACKUP_CHAT_API_KEY` dari environment. Gunakan direktori baru. Jika proses terhenti, `--resume-missing-from <direktori_run_asal>` melanjutkan penugasan yang belum tercatat berdasarkan hash korpus, pertanyaan dan konfigurasi; gabungkan arsip hanya setelah memeriksa setiap pasangan tepat sekali.

Audit arsip dengan `research/.venv/bin/python research/experiments/audit200.py research/results/batch200_v2`. Pemeriksaan mencakup 600 pasangan unik, kecocokan teks pertanyaan, satu pesan pengguna pada A, serta kutipan asli pada B0/B.

**Hasil generasi:** pada direktori [v2](../results/batch200_v2/) CSV `jawaban_200.csv` dibuat sesudah audit, dengan kolom pertanyaan aktual A dan pertanyaan B0/B terpisah. Status `lengkap` menyatakan ketersediaan jawaban, bukan kebenaran isi.

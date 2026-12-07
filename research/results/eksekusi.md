# Catatan eksekusi — 7 Desember 2026

## Yang sudah dijalankan

1. Menginventarisasi lima PDF, menghitung SHA-256 dan mengekstrak 96 halaman. Hasil parser awal adalah 673 chunk termasuk 27 representasi baris tabel ACR. Rincian dan keterbatasan dapat diperiksa di [audit ekstraksi](../data/audit_ekstraksi.md).
2. Menyusun 12 draf Dev bahasa Indonesia dengan kunci AI dan lokasi halaman. Berkas pertanyaan untuk manusia dipisahkan dari kunci. Penelusuran awal `BPJS`, `JKN`, dan `rupiah` pada teks chunk tidak menemukan kecocokan; ini **belum** membuktikan label E1. Keputusan manusia masih kosong.
3. Menjalankan smoke end-to-end satu kueri teknis pada Mac Apple M1 dengan RAM fisik 8 GiB: 10 chunk total (dua pertama per PDF), Ollama 0.40.18, Gemma 3 1B, ONNX Runtime 1.20.0 CPU, E5-small dan reranker mMARCO MiniLMv2 int8 arm64. A mengirim nol potongan; B0 dan B masing-masing mengirim lima. Ketiga permintaan menghasilkan respons. C tidak dijalankan karena belum ada potongan yang disetujui manusia.

Lihat [metadata run](smoke_v1/run.json) dan [jejak + respons mentah](smoke_v1/responses.jsonl). RSS puncak proses Python sekitar 854 MiB; angka ini **tidak mencakup** proses Ollama dan memori sistem. Angka waktu per kueri tunggal tidak digunakan untuk estimasi median/p95 atau perbandingan kecepatan.

Secara terpisah, [probe B0 pada seluruh korpus](probe_B0.json) berhasil membangun indeks atas **673 chunk** dan mererank 20 kandidat menjadi lima secara lokal. Pemuatan model dan pembangunan indeks dingin memakan **76,67 detik**; satu pencarian dengan reranking **2,28 detik**; puncak RSS proses **801 MiB**. Untuk kueri Indonesia ini BM25 tidak mengembalikan kandidat berskor positif, sehingga semua kandidat berasal dari embedding. Periksa pola ini pada berbagai soal Dev; satu kueri tidak menentukan bahwa BM25 perlu dihilangkan. Probe ini tidak mengukur kualitas jawaban maupun Recall@5 karena tidak memiliki kunci dan tidak melakukan generasi.

## Temuan untuk pilot

Percobaan awal prompt pengayaan menghasilkan respons kosong. Setelah instruksi eksplisit diletakkan kembali sesudah kutipan target, 10 pengantar smoke berhasil dibuat. Sebagian pengantar memberi deskripsi dokumen yang terlalu umum; ada yang menyebut angka/tahun walau tidak diminta. Audit kesetiaan pengantar dan truncation pada Dev sebelum menetapkan model pengayaan. Teks pengantar tidak menjadi bukti generator. B0 dan B bisa memberikan jawaban sama pada smoke: dengan sepuluh chunk dan kapasitas calon 20, semua chunk masuk reranker. Ini menguji jalur perangkat lunak, **bukan uji yang bisa mengidentifikasi manfaat pengayaan**.

## Ulangan smoke dengan API

Pada [run API](smoke_api_v2/run.json), `cx/gpt-6-luna` dipakai untuk sepuluh pengantar indeks B dan jawaban A/B0/B; embedding dan reranker tetap lokal. Hash sampel korpus dan soal identik dengan smoke Gemma. Ketiga [respons](smoke_api_v2/responses.jsonl) berstatus `ok`, berakhir `stop`, dan tidak memperlihatkan pengulangan seperti keluaran Gemma. B0 dan B menyertakan sitasi dan menjawab berbeda meskipun prompt akhirnya identik; perbedaan itu tidak dapat diatribusikan pada pengayaan. Validitas sitasi belum dinilai. API melaporkan 289 completion tokens untuk A meski `max_tokens=200` diminta; penerapan batas dan cara server menghitung token perlu diperiksa sebelum eksperimen utama.

Perintah dari root repositori (gunakan direktori keluaran baru untuk setiap run):

```sh
uv run --no-project --env-file .env research/.venv/bin/python research/experiments/run.py \
  --smoke --provider api --out research/results/smoke_api_ulangan
```

Percobaan API pertama (`smoke_api_v1`) berhenti dengan HTTP 403; run lengkap di atas menggunakan header eksplisit untuk klien dan tipe respons JSON.

## Belum diukur

Belum ada hasil QA Dev terverifikasi, statistik antarpenilai, anotasi per klaim, skor Test, atau kesimpulan efektivitas. Review manusia atas soal, bukti dan keluarga aturan menjadi langkah berikutnya. Anggaran kerja manusia dan kinerja lokal pada beban penuh harus diukur sebelum ukuran Test dikunci.

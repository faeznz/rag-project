# Penelitian Contextual RAG untuk pedoman nodul paru

**Status: persiapan korpus dan uji teknis; 12 soal Dev menunggu penelaah manusia.** Belum ada hasil tentang halusinasi atau keunggulan suatu kondisi. Semua isi klinis berasal dari lima PDF dalam `knowledge/`. Folder ini mandiri dari aplikasi.

## Mulai dari sini

| Untuk | Buka |
|---|---|
| Membaca laporan | [Bab I — Pendahuluan](report/BAB_01_Pendahuluan.md) · [Bab II — Landasan Teori](report/BAB_02_Landasan_Teori.md) · [Bab III — Metodologi](report/BAB_03_Metodologi.md) · [Pustaka metodologi](report/references.bib) |
| **Menjadi penelaah** | [Instruksi dua putaran](protocol/telaah_manusia.md), [12 soal tanpa kunci](data/benchmark/dev_soal.csv), [lembar jawaban mandiri](data/benchmark/telaah.csv), dan [PDF asli](knowledge/) |
| Memeriksa korpus | [Manifest + checksum](data/manifest.json), [audit per halaman](data/audit_halaman.csv), [catatan audit](data/audit_ekstraksi.md) |
| Menilai respons sesudah review | [Rubrik](protocol/penilaian.md) serta templat `protocol/respons.csv`, `klaim.csv`, dan `sitasi.csv` |
| Melihat apa yang sudah dijalankan | [Catatan eksekusi](results/eksekusi.md) |

**Urutan ilmiah:** A = tanpa dokumen, B0 = RAG tanpa pengayaan, B = RAG dengan pengayaan, C = bukti asli terverifikasi manusia pada subset. B–A menguji sistem lengkap; B–B0 menguji nilai tambah pengayaan. Penelaah menjawab soal dari PDF lebih dahulu sebelum membuka `dev_kunci_draf.csv`. Jangan membagikan keluaran model pada tahap itu.

## Reproduksi teknis

Jalankan dari `research/` pada macOS Apple Silicon, Python 3.12. Unduhan hanya untuk dependensi dan bobot model. Setelah tersedia, ekstraksi, pencarian, reranking, pengayaan dan generasi pilot dapat berjalan lokal. Astra digunakan untuk penyusunan draf benchmark. Untuk Ollama aktif pada alamat lokal default, sediakan model `gemma3:1b` atau pilih model yang sama untuk semua kondisi dengan `--model`.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python experiments/prepare.py
sh experiments/download_models.sh
.venv/bin/python experiments/run.py --smoke --out results/smoke_ulangan
.venv/bin/python experiments/probe_full.py --out results/probe_B0_ulangan.json
```

`prepare.py` menulis ulang **turunan** manifest, audit, halaman, dan chunk dari PDF yang sama; tidak menyentuh lembar telaah. Gunakan versi PyMuPDF yang dicantumkan bila ingin mereproduksi jumlah chunk. `work/` dan `.models/` adalah artefak lokal yang dapat dibangun ulang. Cache pengayaan bergantung pada digest model/prompt/input; simpan cache dan log versi yang dibekukan untuk Test. Untuk mereproduksi pengukuran indeks dingin, jalankan di salinan kerja tanpa cache. Langkah smoke memakai satu kueri teknis dan dua chunk pertama per PDF; bukan pengujian atas 12 soal.

## Menjalankan Dev setelah review

1. Salin `data/benchmark/telaah.csv` menjadi `data/benchmark/telaah_dev_v1.csv` dan isi kedua putaran. Akhiri setiap ID dengan `terima` atau `gugur` disertai alasan; untuk soal diterima, isi pula kolom final meskipun isinya sama dengan draf. Identitas penelaah dan tanggal wajib. Jika revisi mengubah keluarga aturan atau tipe soal, revisi metadata dalam **versi benchmark baru** sebelum merilis.
2. Untuk subset C, buat `data/benchmark/oracle_dev_v1.json` dalam bentuk `{"D01": [{"id": "ACR22:p1:<lokasi>", "text": "<potongan asli terverifikasi>"}]}`. Ganti placeholder dengan lokasi dan isi sebenarnya. Entri E1 tidak boleh ada; kutipan majemuk disajikan sebagai daftar. Kunci jawaban dan alasan penelaah tidak masuk teks oracle.
3. Bangun rilis dan jalankan eksperimen. Skrip menolak telaah kosong. Pengayaan pertama pada seluruh korpus jauh lebih lama daripada smoke; model dan cache dapat dipersiapkan terpisah lewat `experiments/engine.py`.

```sh
.venv/bin/python experiments/release_dev.py --review data/benchmark/telaah_dev_v1.csv \
  --oracle data/benchmark/oracle_dev_v1.json --out work/dev_v1.json
.venv/bin/python experiments/run.py --dev work/dev_v1.json --out results/dev_v1
```

4. Anotasi manusia menggunakan templat: `fakta_wajib` dan `fakta_terpenuhi` pada tabel respons adalah **jumlah** fakta, dicocokkan dahulu ke daftar fakta kunci. `status_teknis` adalah `ok` atau `gagal_teknis`. Setelah adjudikasi, `python experiments/analyze.py <respons_final.csv> <klaim_final.csv>` menghitung estimasi utama dan interval keluarga untuk A/B0/B. Metrik tambahan dan subset C ditabulasi menurut rubrik; contoh keluaran smoke tidak masuk tabel ilmiah.
5. Gunakan hasil Dev untuk memutuskan ukuran dan komposisi Test, model akhir, metode chunking final, dan kelayakan memori/latensi. Bekukan manifest, split keluarga, subset C, prompt, rubrik dan rencana analisis. Test adalah rilis baru terpisah; runner yang disediakan saat ini hanya menerima smoke atau Dev. Penyusunan Bab IV–V menunggu hasil Test dan anotasi yang sah.

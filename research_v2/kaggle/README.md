# Notebook Kaggle: RAG pada Luna, Sol, dan Astra

[Notebook di Kaggle](https://www.kaggle.com/code/zulfanfaizunn/bts-gpt6-rag) · [Dataset privat di Kaggle](https://www.kaggle.com/datasets/zulfanfaizunn/bts-gpt6-rag-arsip) · [Salinan notebook](kernel/evaluasi_rag.ipynb) · [Input lokal](dataset/arsip_bts_gpt6.json)

Notebook pengajaran ini menghitung ulang hasil **450 jawaban** dari tiga varian GPT-6. Arsip asli `research_v2/results/` tetap mencakup empat varian. Jawaban GPT dan label AI putaran kedua merupakan data historis; menjalankan notebook tidak membuat jawaban baru. CPU dan internet nonaktif cukup untuk mode standar. Salinan notebook menyimpan hasil eksekusi lokal, sehingga cuplikan dapat dilihat tanpa *Run All*.

Ikuti contoh `N051`: **teks PDF mentah → teks bersih → potongan ber-ID → draf dan soal beku → indeks B0/B → urutan sebelum/sesudah reranking → prompt dan jawaban → label dan metrik**. Contoh preprocessing menampilkan blok yang diambil dari PDF asli, bukan teks yang dibuat untuk ilustrasi.

### Jalankan di Kaggle

1. Buat **private dataset** dengan satu berkas `dataset/arsip_bts_gpt6.json`. Jika sudah memakai versi lama, perbarui dataset ke arsip **v2** yang menambahkan cuplikan mentah PDF dan draf soal.
2. Buat **private notebook** → *Import Notebook* → pilih `kernel/evaluasi_rag.ipynb`; gunakan *Add Input* untuk memasang dataset. Pilih Python, CPU, internet off.
3. *Run All* atau *Save Version → Save & Run All*. Tabel, grafik, selisih berpasangan, dan contoh respons ada di `/kaggle/working/hasil_bts/`.
4. Untuk belajar, mulai dengan `CONTOH = "N051"`, lalu ubah misalnya menjadi `"N016"`. Sel opsional untuk ekstraksi PDF, embedding/reranking, dan satu inferensi API mempunyai petunjuk tersendiri. Bobot lokal bisa disiapkan dengan `research_v2/experiments/download_models.sh`, lalu pasang `.models/e5/` dan `.models/rerank/` sebagai input tambahan. Jangan masukkan kredensial ke metadata, notebook, atau dataset.

### Bangun ulang dari repositori

Dari `research_v2/kaggle/`, jalankan `python build.py` dengan `PyMuPDF==1.25.4` terpasang. Tambahkan `--execute` untuk menyimpan tabel, cuplikan, dan grafik dari eksekusi lokal (memerlukan `pandas`, `matplotlib`, `nbclient`, dan `ipykernel`). Sumber notebook adalah `notebook.cells`: blok Markdown dan Python menjadi sel Jupyter terpisah; penanda `# source:` menyisipkan fungsi asli eksperimen. Builder membutuhkan artefak rilis termasuk `work/enrichment/`, memeriksa checksum pembekuan, dan memilih hanya data tiga model. Kedua berkas siap impor di atas dapat digunakan tanpa builder.

Untuk menerbitkan ke akun sendiri menggunakan CLI Kaggle terautentikasi, jalankan dari direktori ini:

```bash
python build.py --owner USERNAME_KAGGLE
kaggle datasets create -p dataset
# Tunggu hingga status dataset "ready".
kaggle datasets status USERNAME_KAGGLE/bts-gpt6-rag-arsip
kaggle kernels push -p kernel
kaggle kernels status USERNAME_KAGGLE/bts-gpt6-rag
```

Untuk versi dataset berikutnya, gunakan `kaggle datasets version -p dataset -m "Pembaruan arsip"`; jangan membuat dataset baru dengan nama sama. Dataset dibuat privat secara default, metadata notebook menetapkan `is_private: true`. Masukan berisi teks sumber dan jawaban lengkap, bukan hanya ringkasan persentase.

### Struktur dan sumber

Pola [notebook komunitas Kaggle Titanic](https://github.com/agconti/kaggle-titanic/blob/master/Titanic.ipynb) yang diadaptasi di sini: tujuan di awal, teks pendek sebelum kode, inspeksi data, grafik, dan interpretasi setelah hasil. Untuk pemisahan input, eksekusi, dan keluaran versi lihat [dokumentasi Kaggle CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md). Pembaca dapat mengikuti satu contoh dari awal hingga akhir tanpa menebak tahapan penelitian.

| Bagian | Asal data atau implementasi |
|---|---|
| Teks mentah, korpus, pembekuan | PDF di `knowledge/`, `work/pages.jsonl`, `work/chunks.jsonl`, `data/bahan_penyusun.txt`, `data/seleksi_50.txt`, `data/frozen/` |
| Pengayaan, pencarian | `work/enrichment/`, cache `contexts.json` dan `contexts_B0.json`, `experiments/hybrid_retrieval.py` |
| Jawaban, percobaan ulang | `results/empat_varian_tiga_kondisi/responses.jsonl` dan `...ulang1/ulangan.jsonl` |
| Evaluasi, analisis | `penilaian_ai_v2/label_anonim.csv`, `penilaian/pemetaan_rahasia.csv` dan keluarga soal |

Tidak ada *train/test split*. Hasil adalah penilaian AI sementara, bukan validasi klinis independen.

# Pendamping Bab III — Tahapan eksperimen dan cara kerja kode

Eksperimen menjawab satu pertanyaan: **untuk model dan soal yang sama, apakah proporsi jawaban yang mengandung halusinasi berubah jika model diberi bukti BTS?** Satu penugasan diidentifikasi oleh `(id soal, model, kondisi)`. Sebagai contoh, `N051` dijawab oleh Luna pada A, B0, dan B, lalu oleh tiga model lainnya. Dengan demikian, **50 soal × 4 model × 3 kondisi = 600 jawaban**, tetapi tetap hanya 50 soal berbeda.

Bagian ini menjelaskan pelaksanaan aktual. [Bab III awal](BAB_III.md) dibekukan sebelum generasi dan menetapkan A/B; [adendum](../protocol/adendum_tiga_kondisi.md) menambahkan B0 setelah gelombang A/B selesai. Ketiga kondisi tidak dijalankan serentak. Hasil perbandingannya ada di [Bab IV §4.4](BAB_IV.md#44-perbandingan-tingkat-halusinasi-per-model-tanpa-rag-rag-biasa-dan-contextual-rag).

Nama skrip mengikuti tahapan penelitian RAG berikut. **Menyiapkan dataset evaluasi** di sini berarti memilih dan membekukan soal serta memisahkan masukan generator dari kunci penilaian, bukan membagi data latih dan uji. Penelitian memakai model yang sudah terlatih. Pengayaan pada B mengubah teks yang diindeks, bukan bobot model; tahap tersebut bukan *pretraining* atau *fine-tuning*.

## 1. Prapemrosesan korpus (*corpus preprocessing*)

**Kaitannya dengan pedoman nodul paru:** rekomendasi BTS sering bergantung pada tanda batas, satuan, dan pengecualian. Misalnya, “≥25%” berbeda dari “>25%” ketika pertumbuhan volume tepat 25%. Menyimpan teks beserta halaman asal memungkinkan peneliti memeriksa apakah kesalahan berasal dari pembacaan PDF, pemilihan kutipan, atau jawaban model.

[**`preprocess_corpus.py` → `main()`**](../experiments/preprocess_corpus.py) menerima dua PDF: pedoman BTS 2015 dan koreksi resminya. PyMuPDF membaca teks per halaman. Kode menormalkan spasi, memisahkan butir rekomendasi, lalu membagi teks menjadi potongan maksimal 150 kata tanpa melintasi halaman. Setiap potongan mendapat alamat tetap: `BTS:p8:c1`, misalnya, berarti potongan pertama pada halaman PDF 8 pedoman utama.

**Keluaran:** `work/pages.jsonl` menyimpan teks per halaman dan `work/chunks.jsonl` menyimpan potongan yang dapat dicari. Dari 65 halaman PDF diperoleh 366 potongan (364 pedoman, 2 koreksi). [Manifest korpus](../data/manifest.json) mencatat identitas PDF; [audit ekstraksi](../data/audit.md) menjelaskan bagian yang tidak terwakili utuh, misalnya tabel dan diagram. Tahap ini tidak membaca soal maupun kunci.

## 2. Penyiapan dataset evaluasi (*evaluation dataset preparation*)

**Kaitannya dengan pengukuran halusinasi:** sebelum membandingkan sistem, peneliti perlu menetapkan jawaban apa yang didukung pedoman. Pada N096, misalnya, yang ditanyakan adalah nama alat penilaian risiko setelah PET-CT. Jawaban “Herder” dapat benar pada intinya walaupun tidak menyebut grade rekomendasi. Kunci dan daftar fakta yang terpisah membantu membedakan jawaban yang kurang lengkap dari jawaban yang benar-benar salah.

[**`prepare_evaluation_dataset.py` → `drafts()`, `stage()`, `freeze()`**](../experiments/prepare_evaluation_dataset.py) memisahkan bahan yang boleh dibaca generator dari bahan untuk penilai:

1. `drafts()` membaca bank 200 draf dan mengambil tepat [50 ID terpilih](../data/seleksi_50.txt). `stage()` menyiapkan lembar telaah; fungsi ini tidak menetapkan kebenaran klinis.
2. [Lembar telaah](../data/telaah.csv) memuat `jawaban_acuan`, `fakta_wajib`, lokasi PDF dan `grup_bukti`. Jawaban acuan menjelaskan jawaban yang diharapkan; fakta wajib dipakai untuk menilai kelengkapan; grup bukti menunjukkan potongan sumber yang dapat membuktikannya.
3. `freeze()` memeriksa keputusan telaah, keunikan soal, jumlah soal yang diterima, dan validitas ID bukti. Hasilnya dipisah menjadi [`soal.json`](../data/frozen/soal.json) untuk generator dan [`kunci.json`](../data/frozen/kunci.json) untuk penilaian. `run_inference.release()` memeriksa sidik berkas SHA-256 terhadap [manifest beku](../data/frozen/manifest.json) sebelum membaca soal. Kunci tidak disisipkan ke permintaan jawaban.

## 3. Pengindeksan dan pencarian bukti (*indexing and retrieval*)

**Kaitannya dengan Contextual RAG:** sebuah potongan mungkin berisi pengecualian terhadap rekomendasi tanpa menyebut kembali topiknya. Pengantar pada indeks B dimaksudkan untuk membantu mesin pencari menemukan potongan itu ketika pertanyaan menggunakan istilah berbeda. Pada soal tentang nodul kecil dan riwayat kanker, misalnya, menemukan aturan ukuran saja belum tentu cukup; koreksi BTS juga dapat menentukan jawaban. Tahap ini menguji ketersediaan bukti, sedangkan keberhasilan model *menggunakan* bukti dinilai pada tahap 6.

| Kondisi | Teks yang dipakai untuk pencarian | Yang diterima model penjawab |
|---|---|---|
| A — tanpa RAG | Tidak ada pencarian | Satu pesan pengguna berisi soal persis seperti rilis beku |
| B0 — RAG biasa | Identitas dokumen, halaman, dan teks potongan asli | Instruksi berbasis bukti, lima potongan asli beserta ID, lalu soal |
| B — Contextual RAG | Representasi B0 ditambah satu kalimat pengantar per potongan | Bentuk pesan sama seperti B0; lima potongan terpilih dapat berbeda |

[**`run_inference.py` → `indexes()`**](../experiments/run_inference.py) meminta Luna menulis pengantar bahasa Inggris berdasarkan potongan dan teks di sekelilingnya pada halaman PDF. Pengantar disimpan agar dapat dipakai kembali dan hanya ditambahkan pada **indeks B**. Pada B0, [`run_rag_baseline.py`](../experiments/run_rag_baseline.py) membuat indeks langsung dari `raw_representation()`. Jadi yang membedakan B dan B0 adalah **cara menemukan bukti**, bukan tambahan penjelasan AI dalam jawaban atau kutipan.

[**`hybrid_retrieval.py` → `Index.search()`**](../experiments/hybrid_retrieval.py) menjalankan langkah yang sama untuk kedua indeks:

1. **Mencari kandidat:** BM25 mencocokkan istilah; model *embedding* `intfloat/multilingual-e5-small` dan FAISS mencari kemiripan makna antara soal Indonesia dan potongan Inggris.
2. **Menggabungkan peringkat:** *Reciprocal Rank Fusion* (`k=60`) menggabungkan dua daftar menjadi paling banyak 20 kandidat. Nilai 60 di sini adalah konstanta rumus, bukan jumlah kutipan.
3. **Memilih bukti:** *reranker* mMARCO MiniLMv2 menilai pasangan soal dan **teks asli** kandidat, kemudian memilih lima potongan. Untuk satu soal dan kondisi, hasil pencarian disimpan satu kali dan dibagikan identik kepada keempat model: [`contexts.json` untuk B](../results/empat_varian_v1/contexts.json) dan [`contexts_B0.json` untuk B0](../results/empat_varian_tiga_kondisi/contexts_B0.json).

## 4. Inferensi model (*model inference*)

**Kaitannya dengan perbandingan LLM:** untuk mengetahui apakah Luna terbantu oleh RAG, pembandingnya adalah Luna yang menjawab soal yang sama tanpa RAG, bukan model lain pada soal lain. Pola ini diulang pada Terra, Sol, dan Astra. Di dalam masing-masing kondisi RAG, keempat model melihat lima kutipan yang sama untuk satu soal; dengan demikian perbedaan jawaban antarmodel tidak berasal dari pemberian kutipan yang berbeda.

[**`run_inference.py` → `messages()`, `api()`, `main()`**](../experiments/run_inference.py) menyusun pesan sesuai kondisi, mengirimkannya ke alias model yang ditetapkan, lalu menyimpan pesan aktual, konteks, identitas model yang dilaporkan API, respons atau galat. Model penjawab ialah Luna, Terra 6.1, Sol, dan Astra; semuanya diminta menggunakan suhu 0, seed 17 dan batas keluaran 320 token. Pada gelombang A/B, urutan soal diacak dengan seed 17 dan urutan model serta kondisi digilir.

| Gelombang | Apa yang dikerjakan kode | Hasil sebelum pengulangan |
|---|---|---|
| A dan B — `run_inference.py` | Menghasilkan jawaban tanpa RAG dan dengan Contextual RAG | 400 penugasan; 399 berhasil |
| B0 — [`run_rag_baseline.py` → `main()`, `check()`](../experiments/run_rag_baseline.py) | Memeriksa konfigurasi asal, menyalin catatan A/B apa adanya, lalu mengirim **hanya** 200 permintaan RAG biasa | 198 jawaban B0 berhasil; total gabungan 597/600 |

Karena B0 ditambahkan kemudian, perbandingan B−B0 juga memiliki keterbatasan waktu pengumpulan melalui layanan API. Permintaan untuk menulis pengantar indeks tidak dihitung sebagai jawaban benchmark.

## 5. Audit dan pemulihan inferensi (*inference audit and retry*)

**Kaitannya dengan keabsahan hasil:** *timeout* berarti tidak ada jawaban untuk dinilai, bukan berarti model membuat klaim salah. Sebaliknya, jawaban yang terkirim dengan sukses tetap bisa salah secara isi. Dengan memisahkan kedua kejadian ini, keberhasilan layanan API tidak tercampur dengan tingkat halusinasi model.

**`run_inference.audit()`** dan **`run_rag_baseline.check()`** memeriksa apakah ID penugasan unik, pertanyaan cocok dengan rilis, kondisi A hanya berisi soal, dan bukti RAG sesuai teks asli serta identik antarmodel pada kondisi yang sama. Audit ini menjawab *“apakah perlakuan dijalankan dengan benar?”*, bukan *“apakah isi jawabannya benar?”*.

[**`retry_failed_inference.py` → `is_timeout()`, `one()`, `merged()`**](../experiments/retry_failed_inference.py) mengulang hanya tiga permintaan yang mengalami *timeout*, menggunakan pesan dan model asli. `merged()` memasangkan hasil ulangan dengan penugasan asal. Ketiganya berhasil: **603 percobaan menghasilkan 600 jawaban unik**, bukan 603 observasi. [Audit pengulangan](../results/empat_varian_tiga_kondisi_ulang1/audit_ulangan.json) menyimpan identitas ketiga penugasan.

## 6. Evaluasi respons (*response evaluation*)

**Kaitannya dengan definisi halusinasi:** yang dinilai adalah klaim terhadap pedoman, bukan kemiripan kata atau banyaknya sitasi. Menyatakan bahwa BTS *mewajibkan* tindakan yang sebenarnya hanya *perlu dipertimbangkan* dapat menjadi kontradiksi. Mengatakan “kutipan ini tidak cukup untuk menjawab” tidak otomatis merupakan kontradiksi; penolakan itu dicatat terpisah. Perbedaan ini penting karena model yang lebih sering menolak dapat tampak lebih jarang berhalusinasi tanpa lebih sering menjawab dengan benar.

[**`evaluate_responses.py` → `sheets()`**](../experiments/evaluate_responses.py) mengacak respons yang berhasil, memberi kode anonim, dan menghapus ID teknis sitasi dari salinan untuk penilaian isi. Teks asli tetap tersedia untuk pemeriksaan sitasi. Penelaahan kunci sebelum generasi berbeda dari penilaian atas 600 jawaban sesudah generasi.

[**`score_responses_with_llm.py` → `main()`, `judge()`, `decode()`**](../experiments/score_responses_with_llm.py) menghasilkan label yang dipakai untuk tabel halusinasi Bab IV. Untuk setiap soal, penilai AI `cx/gpt-6-astra` menerima 12 jawaban anonim, kunci telaah, fakta wajib dan teks halaman BTS yang relevan. Ia menilai tiap jawaban secara terpisah tanpa diberi nama model atau kondisi. Kode memeriksa kelengkapan dan format label, menyimpan label anonim, baru kemudian membuka pemetaan model/kondisi.

| Label | Makna dalam perhitungan |
|---|---|
| `b` dan `u` | `b=1` untuk klaim yang bertentangan; `u=1` untuk aturan spesifik yang diatribusikan kepada BTS tanpa dukungan. Jika salah satu positif, **jawaban dihitung satu kali** sebagai mengandung halusinasi. |
| `inti` | Menilai apakah inti jawaban benar, sebagian benar, salah, atau model menolak menjawab (*abstain*). Tidak adanya halusinasi belum berarti pertanyaan terjawab. |
| `f` dan `ragu` | `f` menghitung butir fakta wajib yang terpenuhi. `ragu` menandai perlunya telaah tambahan; informasi yang kurang atau keraguan saja tidak dihitung sebagai halusinasi. |

Pada putaran pertama, penilai terkadang memperlakukan “kutipan yang diberikan tidak memuat X” sebagai “BTS tidak merekomendasikan X”. Aturan itu diperjelas, halaman bukti diperluas, dan semua jawaban dinilai kembali. Bab IV memakai **putaran kedua (`penilaian_ai_v2`)**, bukan rata-rata dua putaran. Hasilnya adalah penilaian AI terhadap kunci telaah, bukan pengesahan dokter atas setiap jawaban. Sebanyak 28 jawaban masih ditandai memerlukan telaah tambahan.

## 7. Analisis hasil (*paired statistical analysis*)

**Kaitannya dengan rumusan masalah:** B−A menjawab apakah tingkat halusinasi berubah ketika model memakai sistem Contextual RAG lengkap dibanding bertanya langsung; perbedaan ini mencakup pemberian kutipan dan instruksi untuk menggunakannya. B0−A memberi pembanding untuk RAG biasa. B−B0 menanyakan hal yang lebih spesifik: ketika kedua sistem sudah menyediakan kutipan, apakah pengayaan *indeks* memberi tambahan manfaat? Karena itu, penurunan dari A ke B saja belum membuktikan bahwa pengayaan indeks adalah penyebab penurunan.

Untuk setiap kombinasi model dan kondisi, `score_responses_with_llm.py` menghitung **100 × jumlah jawaban dengan (`b=1` atau `u=1`) / jumlah jawaban yang dinilai**. Pada run akhir, penyebutnya 50 per sel. [`evaluate_responses.py` → `paired()`](../experiments/evaluate_responses.py) memasangkan kondisi pada **ID soal dan model yang sama**, lalu menghitung B−A, B0−A, dan B−B0 dalam poin persentase. Interval 95% diperoleh dengan mengambil ulang **keluarga soal** sebanyak 5.000 kali (seed 17) agar soal yang berbagi aturan tetap bersama. Interval ini tidak mencakup ketidakpastian dari kesalahan penilai AI.

**Contoh penelusuran: dari soal N051 ke angka 2%.** Pada soal kenaikan volume dari 120 ke 150 mm³, kunci menetapkan bahwa kenaikan tepat 25% memenuhi ambang **≥25%**. Dalam [audit per jawaban](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/audit_per_jawaban.csv), Luna–B (`R0506`) menyatakan ambangnya **lebih dari** 25%. Penilai menandainya sebagai kontradiksi. Luna–A (`R0085`) menjawab inti dengan benar, sedangkan Luna–B0 (`R0115`) dinilai *abstain* tanpa halusinasi. Pada [tabel per model](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/tabel_model.csv), N051 adalah satu-satunya jawaban Luna–B yang ditandai: **1/50 = 2%**. Luna–A memiliki 12/50 = 24%, sehingga selisih B−A adalah **−22 poin persentase**. [Hasil berpasangan dan interval](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/hasil.json) menyimpan perhitungan untuk semua model.

**Di mana metrik lain dihitung?** [`summarize_model_results.py` → `summarize()`](../experiments/summarize_model_results.py) menghitung panjang respons dan kecocokan ID sitasi dengan grup bukti untuk tabel deskriptif gelombang A/B. Kecocokan ID menunjukkan sumber mana yang disebut; ia tidak menentukan benar-salahnya klaim. [`test_workflow.py`](../experiments/test_workflow.py) menggunakan data sintetis untuk memeriksa alur dan perhitungan, bukan untuk menghasilkan angka penelitian.

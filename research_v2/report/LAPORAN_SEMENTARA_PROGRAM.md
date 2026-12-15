# Laporan Sementara Program: Evaluasi Contextual RAG pada Tanya Jawab Pedoman Nodul Paru

**Status per 14 Desember 2026:** program telah menghasilkan dan menilai 600 jawaban. Menurut penilai AI, jawaban yang mengandung halusinasi ditemukan pada **25/200 jawaban tanpa RAG (12,5%)**, **1/200 dengan RAG biasa (0,5%)**, dan **1/200 dengan Contextual RAG (0,5%)**. Hasil ini bersifat sementara: kunci soal telah ditelaah, tetapi label atas jawaban model belum divalidasi secara independen oleh klinisi.

## 1. Tujuan dan ruang lingkup

Program ini menguji dua pertanyaan. Pertama, ketika LLM yang sama menjawab soal yang sama, apakah pemberian kutipan pedoman mengubah tingkat halusinasinya? Kedua, bila sistem sudah menggunakan RAG, apakah menambahkan konteks pada **indeks pencarian** memberi manfaat tambahan dibanding mencari langsung pada teks asli?

Sumber klinis dibatasi pada pedoman nodul paru British Thoracic Society (BTS) 2015 dan koreksi resminya. Empat model—Luna, Terra 6.1, Sol, dan Astra—masing-masing menjawab 50 pertanyaan berbahasa Indonesia dalam tiga kondisi. **Unit perbandingannya adalah soal yang sama dalam satu model**, bukan 600 soal independen. Program menggunakan model yang sudah terlatih; tidak ada tahap pelatihan ulang.

## 2. Struktur program

| Lokasi dalam `research_v2/` | Fungsi |
|---|---|
| [`knowledge/`](../knowledge/) | Dua PDF asli yang menjadi sumber klinis. |
| [`data/`](../data/) | Bank dan seleksi soal, [lembar telaah](../data/telaah.csv), [soal beku](../data/frozen/soal.json), serta [kunci beku](../data/frozen/kunci.json). |
| `work/` | Hasil antara: teks per halaman, potongan dokumen ber-ID, indeks pencarian, dan pengantar untuk Contextual RAG. |
| [`experiments/`](../experiments/) | Kode prapemrosesan, pencarian bukti, generasi jawaban, audit, dan evaluasi. |
| [`protocol/`](../protocol/) | Aturan telaah dan penilaian, termasuk definisi halusinasi dan desain tiga kondisi. |
| [`results/`](../results/README.md) | Arsip pesan dan jawaban model, pengulangan permintaan gagal, label per jawaban, dan tabel perbandingan. |
| [`report/`](./) | Naskah metodologi, pembahasan hasil, dan laporan program ini. |

## 3. Alur dan cara kerja

```mermaid
flowchart TD
    PDF["Pedoman BTS dan koreksi"] --> C["366 potongan teks ber-ID"]
    C --> I0["Indeks teks asli"]
    C --> I1["Indeks teks dengan pengantar AI"]
    Q["50 soal beku"] --> A["A: pertanyaan langsung"]
    Q --> B0["B0: cari lima kutipan asli"]
    Q --> B["B: cari lima kutipan asli"]
    I0 --> B0
    I1 --> B
    A --> M["Luna, Terra 6.1, Sol, Astra"]
    B0 --> M
    B --> M
    M --> R["Audit dan pengulangan timeout: 600 jawaban unik"]
    R --> E["Penilaian isi secara anonim"]
    K["Kunci telaah dan halaman bukti BTS"] --> E
    E --> T["Tabel per model dan kondisi"]
```

| Tahap | Proses dan keluaran |
|---|---|
| **1. Menyiapkan korpus** | `preprocess_corpus.py` membaca 65 halaman dari dua PDF. Teks yang diindeks dipecah menjadi 366 potongan maksimal 150 kata tanpa melintasi halaman. ID seperti `BTS:p8:c1` memungkinkan kutipan ditelusuri ke PDF. |
| **2. Menyiapkan soal dan kunci** | `prepare_evaluation_dataset.py` memeriksa 50 soal terpilih dari 200 draf, lalu membekukan pertanyaan dan kunci secara terpisah. Generator menerima soal; kunci, fakta wajib, dan lokasi bukti dipakai oleh penilai. |
| **3. Mencari bukti** | `hybrid_retrieval.py` menggabungkan pencarian kata kunci (BM25) dan pencarian makna multibahasa (E5/FAISS). Setelah peringkat digabungkan, *reranker* menilai maksimal 20 kandidat dan memilih lima potongan asli. Pada B, Luna menulis pengantar untuk membantu pencarian; pengantar itu tidak diberikan sebagai bukti kepada model penjawab. A melewati tahap pencarian. |
| **4. Menghasilkan jawaban** | `run_inference.py` menjalankan A dan B terlebih dahulu (400 penugasan). `run_rag_baseline.py` kemudian menambahkan B0 (200 penugasan). Pada A, model hanya menerima satu pesan berisi soal. Pada B0 dan B, instruksi menjawab dan anggaran kutipan sama; dalam satu kondisi, keempat model membaca lima kutipan yang identik untuk soal yang sama. |
| **5. Mengaudit keluaran** | Program memeriksa kecocokan soal, pesan, dan konteks. Dari 600 penugasan awal, 597 berhasil. `retry_failed_inference.py` mengulang tiga permintaan yang mengalami *timeout* dengan masukan semula. Ketiganya berhasil: **603 percobaan pengiriman jawaban, 600 jawaban unik**. |
| **6. Menilai isi** | `evaluate_responses.py` menyamarkan identitas model dan kondisi. `score_responses_with_llm.py` menggunakan Astra untuk membandingkan jawaban dengan kunci telaah dan halaman BTS. Ketepatan inti, halusinasi, dan penolakan menjawab dicatat terpisah. |
| **7. Membandingkan kondisi** | Untuk setiap model dan kondisi, jumlah jawaban dengan sedikitnya satu klaim bertentangan atau aturan BTS tanpa dukungan dibagi 50. Fungsi `paired()` menghitung selisih pada soal berpasangan. **B−A** membandingkan sistem lengkap dengan bertanya langsung; **B−B0** membandingkan pengayaan indeks dengan RAG biasa. |

Rincian fungsi dan berkas keluaran setiap tahap tersedia pada [Pendamping Bab III](BAB_III_Tahapan_Eksperimen.md).

## 4. Hasil sementara

**Tabel 1. Jawaban yang ditandai mengandung halusinasi menurut penilai AI.** Penyebut setiap sel model adalah 50 jawaban. Nilai negatif pada kolom selisih berarti lebih sedikit jawaban ditandai dengan Contextual RAG.

| Model | Tanpa RAG (A) | RAG biasa (B0) | Contextual RAG (B) | Selisih B−A | Selisih B−B0 |
|---|---:|---:|---:|---:|---:|
| Luna | 12/50 (24%) | 1/50 (2%) | 1/50 (2%) | −22 poin persentase | 0 |
| Terra 6.1 | 3/50 (6%) | 0/50 (0%) | 0/50 (0%) | −6 poin persentase | 0 |
| Sol | 7/50 (14%) | 0/50 (0%) | 0/50 (0%) | −14 poin persentase | 0 |
| Astra | 3/50 (6%) | 0/50 (0%) | 0/50 (0%) | −6 poin persentase | 0 |
| **Total deskriptif** | **25/200 (12,5%)** | **1/200 (0,5%)** | **1/200 (0,5%)** | **−12 poin persentase** | **0** |

Pada benchmark ini, penilai menandai lebih sedikit halusinasi dengan RAG daripada tanpa RAG pada keempat model. **Tidak terlihat penurunan tambahan pada proporsi halusinasi ketika B dibandingkan dengan B0.** Proporsi yang sama tidak membuktikan kedua sistem setara: satu kesalahan B0 terjadi pada N161, sedangkan satu kesalahan B terjadi pada N051.

Untuk menilai kegunaan jawaban, program juga memeriksa apakah **inti pertanyaan dijawab dengan benar**. Jumlahnya **152/200 (76%)** pada A, **180/200 (90%)** pada B0, dan **184/200 (92%)** pada B. Jawaban yang menolak menjawab dapat bebas dari klaim salah tanpa menjawab inti soal.

### Sorotan per model: Astra dan Luna

Kedua model menjawab 50 soal yang sama. Baca kolom **halusinasi** dari atas ke bawah untuk melihat perubahan ketika RAG digunakan. Baca kolom **inti benar** untuk melihat apakah model juga menjawab yang ditanyakan. Kedua kolom bukan kebalikan satu sama lain: model bisa tidak membuat klaim keliru karena memilih tidak menjawab.

**Astra — hasil pada 50 soal**

| Kondisi | Jawaban dengan halusinasi ↓ | Jawaban dengan inti benar ↑ |
|---|---:|---:|
| Tanpa RAG | 3/50 (6%) | 46/50 (92%) |
| RAG biasa | 0/50 (0%) | 46/50 (92%) |
| Contextual RAG | 0/50 (0%) | 47/50 (94%) |

Pada Astra, penilai tidak menemukan halusinasi pada kedua kondisi RAG. Dibanding RAG biasa, Contextual RAG menghasilkan **satu jawaban inti benar lebih banyak**, tanpa perubahan jumlah jawaban yang ditandai berhalusinasi.

**Luna — hasil pada 50 soal**

| Kondisi | Jawaban dengan halusinasi ↓ | Jawaban dengan inti benar ↑ |
|---|---:|---:|
| Tanpa RAG | 12/50 (24%) | 28/50 (56%) |
| RAG biasa | 1/50 (2%) | 45/50 (90%) |
| Contextual RAG | 1/50 (2%) | 45/50 (90%) |

Pada Luna, perbandingan tanpa RAG dengan Contextual RAG menunjukkan **11 jawaban berhalusinasi lebih sedikit** dan **17 jawaban inti benar lebih banyak**. Hasil agregat RAG biasa dan Contextual RAG sama untuk kedua metrik, meskipun jawaban yang salah tidak selalu terjadi pada soal yang sama.

### Contoh: dari satu jawaban ke angka di tabel

Pada **N051**, model ditanya apakah perubahan volume nodul dari 120 menjadi 150 mm³ mencapai ambang pertumbuhan bermakna. Kenaikannya tepat 25%; kunci BTS menyebut **≥25%**, jadi jawabannya **ya**. Luna tanpa RAG menjawab benar. Dengan RAG biasa, Luna menghitung 25% tetapi menyatakan tidak dapat memastikan ambangnya: ini dinilai sebagai penolakan menjawab, bukan halusinasi. Dengan Contextual RAG, Luna menjawab **tidak** karena menafsirkan ambang sebagai **>25%**. Padahal kutipan yang dipilih menyatakan *“at least a 25% change”*. Pada kasus ini, pencarian menemukan bukti, tetapi model keliru menggunakan bukti itu. Jawaban inilah yang menghasilkan **1/50** pada sel Luna–B.

Sebagai pembanding pada **soal yang sama**, ketiga jawaban Astra dinilai benar pada intinya dan tidak ditandai berhalusinasi. Pada B0, Astra menyatakan keterbatasan kutipan tetapi tetap memberikan jawaban inti yang benar; Luna memilih tidak menyimpulkan. Contoh ini memperlihatkan perbedaan yang tidak tampak dari persentase halusinasi saja.

## 5. Berkas hasil dan tindak lanjut

- **Untuk melihat jawaban asli:** [`responses.jsonl`](../results/empat_varian_tiga_kondisi/responses.jsonl) menyimpan 600 catatan percobaan awal; [`ulangan.jsonl`](../results/empat_varian_tiga_kondisi_ulang1/ulangan.jsonl) menyimpan tiga respons pengganti. Isi model ada pada kolom `response`.
- **Untuk memeriksa satu keputusan penilaian:** buka [audit 600 jawaban](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/audit_per_jawaban.csv), lalu filter berdasarkan `id`, `model`, dan `kondisi`. Bandingkan `jawaban` dengan `acuan`, kemudian baca label dan `catatan`.
- **Untuk merekap angka:** gunakan [tabel per model](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/tabel_model.csv) dan [hasil berpasangan beserta interval kepercayaan](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/hasil.json). Interpretasi lengkap tersedia di [Bab IV](BAB_IV.md).

**Mengapa hasilnya sementara?** Penilai AI berasal dari keluarga model yang diuji dan juga menilai jawaban Astra. Pada putaran pertama, penilai terkadang menyamakan “kutipan saya tidak cukup” dengan “BTS tidak memiliki rekomendasi”. Setelah aturan diperjelas dan halaman bukti diperluas, seluruh jawaban dinilai ulang; angka laporan ini memakai putaran kedua. Selain itu, B0 dikumpulkan pada waktu berbeda dari A/B. Langkah berikutnya adalah meminta penelaah independen memeriksa **28 jawaban yang ditandai ragu** serta sampel jawaban berlabel positif dan negatif sebelum menarik kesimpulan akhir.

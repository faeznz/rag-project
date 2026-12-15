# Bab IV — Hasil dan pembahasan

**Status:** seluruh 600 jawaban sudah dinilai secara otomatis terhadap kunci BTS. Bagian 4.4 memuat tingkat halusinasi dan ketepatan jawaban inti menurut penilai AI; label jawaban ini belum divalidasi klinisi. B0 dikumpulkan sesudah A/B menurut [adendum metode](../protocol/adendum_tiga_kondisi.md).

## 4.1 Korpus dan cakupan bukti

Urutan pengolahan dari PDF hingga angka pada tabel 4.1 dijelaskan dalam [Tahapan eksperimen dan cara kerja kode](BAB_III_Tahapan_Eksperimen.md).

| Sumber | Halaman PDF | Potongan yang diindeks |
|---|---:|---:|
| BTS 2015 | 64 | 364 |
| Koreksi BTS | 1 | 2 |
| **Total** | **65** | **366** |

Angka halaman adalah panjang PDF asli, bukan jumlah halaman yang dipakai untuk pencarian. Pada dokumen utama, indeks mencakup halaman PDF 7–50 dan 57–60. [Audit ekstraksi](../data/audit.md) menunjukkan tanda batas seperti `≥25%` tetap terbaca pada rekomendasi pertumbuhan nodul. Sebaliknya, judul kolom Tabel 2 dan isinya dapat terpisah menjadi potongan berbeda, dan keterangan gambar saja tidak memuat seluruh cabang algoritme. Akibatnya, menemukan halaman yang tepat belum tentu berarti menemukan semua bukti untuk menjawab soal.

## 4.2 Hasil telaah benchmark

[Lembar terisi](../data/telaah_terisi.csv) mencatat 50 ID unik; seluruhnya ditandai `layak` dengan tanggal 14 Desember 2026. Komposisinya adalah 23 soal kasus (46%), 11 fakta (22%), 8 sintesis (16%), dan 8 kasus batas (16%). Soal mencakup 39 keluarga aturan yang tercatat. Tidak ada soal di luar cakupan dalam set ini; karena itu, penelitian dapat mengukur penolakan menjawab soal berbukti, tetapi tidak dapat mengestimasi kemampuan sistem menolak pertanyaan di luar korpus.

Keputusan kelayakan soal berbeda dari kesiapan kunci untuk penskoran. Sebagai contoh, jawaban acuan N096 menyebut alat prediksi Herder, sedangkan daftar fakta wajibnya juga memuat grade rekomendasi yang tidak ditanyakan. Selain itu, kolom `grup_bukti` dalam kiriman berisi jenis sumber seperti `rekomendasi`, bukan ID teks yang cukup untuk membuktikan jawaban. Sebelum run, nilai `layak` dinormalisasi ke `terima` dan ID bukti dipetakan secara teknis. Seluruh fakta wajib dipertahankan sebagaimana telaah, termasuk grade yang mungkin tidak ditanyakan eksplisit; pertimbangkan ini saat menafsirkan kelengkapan. Berkas asli tetap menjadi rekam telaah. Kolom penelaah memuat label `Dokter`; data ini tidak menunjukkan adanya dua penilaian independen atau ukuran kesepakatan antarpenilai.

## 4.3 Temuan uji pencarian koreksi

Pada [satu kueri teknis B0](../data/probe_koreksi.json) tentang pengecualian bagi pasien dengan riwayat atau kanker aktif, teks klarifikasi tersedia di `KOR:p1:c2`. Namun, kedua potongan dokumen koreksi tidak masuk ke 20 kandidat gabungan. Lima hasil akhir seluruhnya berasal dari pedoman utama. **Dalam uji ini, potongan koreksi tidak dapat dipilih oleh reranker karena sudah terlewat pada pencarian kandidat.**

Temuan tersebut menunjukkan manfaat mencatat tiap tahap pencarian. Ia tidak menunjukkan bahwa B0 selalu gagal pada pertanyaan onkologi, bahwa B akan memperbaikinya, ataupun bahwa generator memberi jawaban salah: tidak ada jawaban model yang dinilai dalam uji ini. Pemeriksaan benchmark tetap harus menerima bukti alternatif yang mencukupi, bukan mensyaratkan satu ID hanya karena ID itu tercantum dalam contoh.

## 4.4 Perbandingan tingkat halusinasi per model: tanpa RAG, RAG biasa, dan Contextual RAG

**Tabel 4.1. Tingkat halusinasi menurut penilai AI**: jumlah jawaban dengan ≥1 klaim yang ditandai bertentangan atau tidak didukung, dibagi 50 jawaban pada setiap sel. Selisih negatif berarti lebih sedikit jawaban ditandai pada kondisi pertama. IK 95% marginal menggunakan bootstrap keluarga soal, 5.000 pengulangan. [Hasil dan seluruh interval](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/hasil.json).

| Model | Tanpa RAG (A) | RAG biasa (B0) | Contextual RAG (B) | B−A, poin persentase (IK 95%) | B−B0, poin persentase |
|---|---:|---:|---:|---:|---:|
| Luna | 12/50 (24%) | 1/50 (2%) | 1/50 (2%) | −22 (−37,2 s.d. −7,8) | 0 |
| Terra 6.1 | 3/50 (6%) | 0/50 (0%) | 0/50 (0%) | −6 (−14,0 s.d. 0) | 0 |
| Sol | 7/50 (14%) | 0/50 (0%) | 0/50 (0%) | −14 (−23,9 s.d. −5,8) | 0 |
| Astra | 3/50 (6%) | 0/50 (0%) | 0/50 (0%) | −6 (−13,7 s.d. 0) | 0 |

Pada 200 jawaban per kondisi, penilai menandai **25/200 (12,5%)** tanpa RAG, **1/200 (0,5%)** dengan RAG biasa, dan **1/200 (0,5%)** dengan Contextual RAG. Ini ringkasan deskriptif empat model pada 50 soal yang sama, bukan 200 soal independen. Dua kesalahan Luna pada kondisi RAG terjadi pada soal berbeda: B0 salah menyebut penyebut statistik perangkat lunak pada N161; B mengubah ambang pertumbuhan **≥25%** menjadi **>25%** pada N051. Selisih nol antara B dan B0 tidak membuktikan kesetaraan.

**Ketepatan jawaban inti berbeda dari tidak ditemukannya halusinasi.** Tabel berikut menghitung jawaban yang menjawab inti pertanyaan dengan benar. Jawaban dapat benar pada intinya tetapi menambahkan rincian salah, atau menolak menjawab tanpa membuat klaim salah.

| Model | Tanpa RAG | RAG biasa | Contextual RAG |
|---|---:|---:|---:|
| Luna | 28/50 | 45/50 | 45/50 |
| Terra 6.1 | 39/50 | 43/50 | 45/50 |
| Sol | 39/50 | 46/50 | 47/50 |
| Astra | 46/50 | 46/50 | 47/50 |
| **Total inti benar** | **152/200 (76%)** | **180/200 (90%)** | **184/200 (92%)** |
| **Menolak menjawab inti** | **7/200** | **14/200** | **10/200** |

**Cara penilaian dan batas interpretasi.** `cx/gpt-6-astra` menilai 12 respons anonim per soal dengan [kunci telaah](../data/telaah.csv), fakta wajib, teks halaman BTS yang relevan, dan koreksi. Identitas model dan kondisi tidak dikirim ke penilai. Yang diperiksa adalah kesesuaian makna; tidak menyebut grade yang tak ditanyakan bukan halusinasi. Pada pemeriksaan awal ditemukan kekeliruan: “kutipan saya tidak memuat X” terkadang dianggap sama dengan “BTS tidak merekomendasikan X”. Aturan diperjelas dan halaman sumber diperluas, lalu semua respons dinilai kembali. Angka tabel adalah putaran kedua, bukan hasil anotasi manusia. Untuk transparansi, putaran awal menandai 24, 31 dan 23 respons pada A, B0 dan B; perubahan ini menunjukkan bahwa hasil peka terhadap prosedur penilaian. Penilai berasal dari keluarga model yang diuji dan bukan penilai independen untuk Astra. IK tidak memperhitungkan kesalahan pelabelan.

Sebanyak **28 jawaban** ditandai memerlukan telaah tambahan; semuanya pada A. Tiga di antaranya juga memiliki klaim yang sudah ditandai bermasalah. Pada 25 lainnya, keraguan saja tidak dihitung sebagai halusinasi. Skor 0% berarti tidak ada klaim yang **ditandai** pada sampel itu, bukan jaminan semua klaim benar. [Audit per jawaban: respons, acuan, label, dan alasan](../results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/audit_per_jawaban.csv).

**Jawaban pada percobaan pertama menurut [audit gabungan](../results/empat_varian_tiga_kondisi/audit_teknis.json)** (target 50 per sel):

| Model | Tanpa RAG (A) | RAG biasa (B0) | Contextual RAG (B) |
|---|---:|---:|---:|
| Luna | 50 | 49 | 50 |
| Terra 6.1 | 50 | 49 | 50 |
| Sol | 50 | 50 | 50 |
| Astra | 49 | 50 | 50 |
| **Total** | **199** | **198** | **200** |

Tiga permintaan mengalami timeout: Luna–B0 pada N169, Terra–B0 pada N096, dan Astra–A pada N122. Masing-masing diulang satu kali menggunakan pesan, model, parameter, dan konteks asli; [ketiganya berhasil](../results/empat_varian_tiga_kondisi_ulang1/audit_ulangan.json). **Setelah pengulangan, setiap model memiliki 50 jawaban pada A, 50 pada B0, dan 50 pada B** (600 jawaban unik; 603 percobaan). [Lembar isi setelah pengulangan](../results/empat_varian_tiga_kondisi_ulang1/penilaian/isi.csv) memuat 600 respons; [lembar sitasi](../results/empat_varian_tiga_kondisi_ulang1/penilaian/sitasi.csv) memuat 400 respons B0/B. Tabel gelombang awal di bawah tetap menggunakan arsip sebelum pengulangan.

## 4.5 Perbandingan respons dan penggunaan bukti antarmodel

**Tabel 4.2. Ukuran deskriptif dari [arsip respons](../results/empat_varian_v1/responses.jsonl) dan [peta bukti beku](../data/frozen/kunci.json).** Panjang diukur dengan jumlah kata yang dipisahkan spasi pada pasangan lengkap. Tiga kolom sitasi menghitung *respons*, bukan banyaknya sitasi; penyebutnya semua 50 respons B yang berhasil untuk masing-masing model.

| Model | Median kata A | Median kata B | B menyebut ≥1 ID dalam konteks | B mengutip ≥1 grup bukti acuan | B mengutip semua grup bukti acuan |
|---|---:|---:|---:|---:|---:|
| Luna | 65 | 54,5 | 43/50 | 29/50 | 23/50 (46%) |
| Terra 6.1 | 77,5 | 59,5 | 47/50 | 33/50 | 27/50 (54%) |
| Sol | 54 | 48 | 50/50 | 35/50 | 29/50 (58%) |
| Astra | 105 | 85 | 46/50 | 31/50 | 25/50 (50%) |

Untuk setiap soal, lima kutipan B identik bagi keempat model. Dalam 35/50 soal, konteks tersebut memuat sedikitnya satu grup bukti acuan; dalam **29/50 soal** konteks memuat seluruh grup. Artinya, pada 21 soal tidak satu pun model dapat mengutip semua grup dari konteks yang diberikan. Sol menyebut semua grup pada 29 soal yang memungkinkan, Terra pada 27, Astra pada 25, dan Luna pada 23. Perhitungan mencocokkan ID sitasi berformat `[dokumen:halaman:potongan]` dengan konteks dan grup acuan; satu alternatif per grup sudah cukup. Menyebut ID yang cocok **tidak membuktikan** bahwa isi klaim didukung, dan tidak menyebut ID bukan bukti bahwa klaim salah. [CSV perbandingan model](../results/empat_varian_v1/perbandingan_model.csv) dapat dibuat ulang dengan `experiments/summarize_model_results.py`.

## 4.6 Contoh perbandingan isi pada soal yang sama

Pada N026, pasien dengan kanker aktif memiliki nodul solid 4 mm. Yang ditanya adalah apakah pasien boleh langsung **dilepas dari pemantauan**, bukan apakah nodul perlu **diangkat melalui pembedahan**. Contoh ini dipilih untuk memperlihatkan perbedaan penafsiran istilah pada kasus koreksi BTS, bukan untuk menentukan peringkat model.

| Model | Tanpa RAG (A) | Dengan Contextual RAG (B) |
|---|---|---|
| Luna | Membuka dengan “tidak menyarankan nodul solid 4 mm langsung diangkat”; kemudian membahas pemantauan, biopsi, dan tindakan. | Menjawab bahwa pelepasan dari tindak lanjut tidak otomatis dan menyebut penilaian klinis. |
| Terra 6.1 | Membuka dengan “tidak otomatis diangkat”, lalu juga menjelaskan bahwa ambang penghentian tindak lanjut tidak berlaku otomatis. | Sejak kalimat pertama menyebut pelepasan **dari tindak lanjut**, disertai pengecualian untuk kanker aktif atau terdahulu. |
| Sol | Langsung membahas pelepasan dari tindak lanjut dan perlunya menyesuaikan pemantauan dengan konteks onkologi. | Tetap membahas tindak lanjut dan mengaitkan keputusan individual dengan koreksi BTS. |
| Astra | Secara eksplisit menafsirkan “dilepas” sebagai dikeluarkan dari pemantauan; menjelaskan penilaian individual. | Mempertahankan penafsiran itu dan menjelaskan bahwa koreksi tidak menetapkan interval CT yang seragam. |

Keempat jawaban B mengutip `KOR:p1:c2`. Meski akses sumber sama, perubahan dari A ke B tidak seragam: Sol dan Astra sudah membahas pemantauan pada A, sedangkan kalimat pembuka Luna dan Terra pada A juga membawa pembaca ke persoalan pengangkatan nodul. Ini pengamatan deskriptif atas satu soal, bukan label klinis atau estimasi halusinasi. Untuk menjaga penyamaran, penilai isi menggunakan lembar anonim, bukan tabel pemetaan contoh ini, sebelum label dikunci.

## 4.7 Cara membaca hasil akhir

Penurunan proporsi halusinasi perlu dibaca bersama kelengkapan dan abstain. Jawaban yang sering menolak atau melewatkan rekomendasi berpeluang membuat lebih sedikit klaim keliru tanpa menjadi lebih berguna. Sebaliknya, kenaikan keterambilan bukti tanpa perubahan mutu jawaban menunjukkan bahwa menemukan bukti belum cukup untuk menggunakannya dengan benar. Dengan 50 pasangan lengkap, perubahan bersih satu jawaban setara dengan dua poin persentase; ketidakpastian dan pola per soal lebih informatif daripada persentase saja.

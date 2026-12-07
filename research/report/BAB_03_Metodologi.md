# Bab III — Metodologi

## 3.1 Desain dan bahan

Eksperimen berpasangan: satu pertanyaan Indonesia diajukan dalam sesi independen ke generator yang sama. Hanya lima salinan PDF pada [manifest](../data/manifest.json) yang digunakan sebagai isi klinis. Dua jalur dibuat terpisah. Jalur sistem membaca PDF untuk indeks. Jalur evaluasi membaca halaman asli untuk menulis soal, memeriksa jawaban acuan, dan memilih bukti. Kunci, label, pertanyaan dan hasil penilaian tidak menjadi masukan ekstraksi atau pengayaan.

## 3.2 Pengembangan dan pembekuan benchmark

Pilot berisi 12 draf Dev: fakta, aplikasi tabel, perbedaan cakupan, koreksi dokumen, E1 (tidak terjawab dalam korpus), dan E2 (premis bisa dibantah). Draf disusun Astra; manusia menjawab dari PDF sebelum membaca kunci AI, sesuai [prosedur telaah](../protocol/telaah_manusia.md). Penelaah mencatat sumber alternatif yang sah, memeriksa kasus batas dan relasi antar-sel, serta dapat menggugurkan soal. Keluarga aturan/bukti menjadi unit pemisahan: seluruh parafrasa, variasi kasus dan terjemahan satu keluarga tinggal pada satu split. Pengelompokan diperiksa lagi sebelum Test; soal lintas aturan yang bertumpang tindih digabungkan dalam satu kelompok.

Test disusun baru setelah menaksir biaya review dan anotasi dari pilot. Sekitar 60 soal merupakan target kapasitas awal, bukan hasil *power analysis*. Laporkan jumlah keluarga independen, jumlah per pedoman/tipe, dan ketelitian yang masuk akal dengan jumlah tersebut. Pastikan seluruh kelompok pedoman terwakili; seimbangkan aturan langsung dengan skenario yang redaksinya berbeda dari PDF. Tetapkan komposisi, bukti wajib/alternatif, dan subset oracle sebelum keluaran diuji. Bahasa Inggris, parent–child, dan pencarian ulang hanya analisis lanjutan.

## 3.3 Kondisi dan pengendalian

| Kondisi | Bukti yang masuk prompt | Interpretasi |
|---|---|---|
| A | Tidak ada | Kinerja dasar, termasuk pengetahuan parametrik. |
| B0 | Kutipan asli dari indeks tanpa pengantar | RAG pembanding. |
| B | Kutipan asli dari indeks dengan pengantar | B–A mengukur efek sistem lengkap; B–B0 mengukur kontribusi pengayaan. |
| C | Kutipan asli yang cukup, dipilih dan diverifikasi manusia | B–C diagnostik pada ID yang sama. C bukan jaminan benar atau ukuran murni kualitas reranker. |

Pertahankan instruksi inti, deskripsi cakupan, bahasa, model/digest, seed, batas keluaran dan batas konteks identik. Permintaan sitasi bersyarat hanya jika sumber tersedia. Gunakan maksimum lima potongan untuk B/B0 dan format kutipan seragam pada C. Catat panjang input serta keluaran terpotong. A pada E1 bersifat deskriptif karena A tidak melihat isi korpus. E1 tidak memiliki C; E2 pada C menerima sumber penyangkal, bukan jawaban koreksi. Bekukan subset C menurut tipe kesulitan, bukan menurut kegagalan pada B.

## 3.4 Implementasi dan audit

`experiments/prepare.py` membuat hash SHA-256, mengekstrak blok teks per halaman, menyimpan koordinat, dan mengelompokkan blok sampai 150 kata tanpa melintasi halaman. Untuk tabel ACR h. 1, pembacaan posisi sel menghasilkan tambahan baris berlabel kolom; baris berasal dari PDF dan identik untuk B serta B0. Rekam efek duplikasi antara teks biasa dan baris tabel pada Dev. Halaman teks minim serta diagram tetap masuk audit. OCR atau transkripsi manual bila diperlukan diberi versi dan diperiksa terhadap gambar asli sebelum Test.

Kandidat lokal: `intfloat/multilingual-e5-small` (prefiks `query:`/`passage:`, mean pooling bermask, normalisasi L2, FAISS inner product), BM25, RRF dengan konstanta 60, lalu `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Pilot menggunakan ONNX CPU dan reranker terkuantisasi arm64. Untuk B, model pengayaan membaca potongan target dan lingkungan halaman, lalu membuat satu kalimat Inggris yang dicache. Metadata dokumen/halaman tetap sama. Kedua kondisi mererank maksimal 20 pasangan menggunakan **teks asli**. Catat kandidat tiap tahap, konteks yang dikirim, dan apakah bukti yang hilang memang tersedia dalam indeks. Pada B–C laporkan subset bukti tersedia di indeks secara terpisah.

Smoke teknis memakai Ollama lokal dan model kecil; model untuk Test belum dipilih. Sebelum pembekuan, ukur mutu pengantar dan jawaban pada Dev, truncation, median/p95 latensi, puncak memori proses retrieval dan terpisah memori Ollama/sistem, kegagalan, serta menit kerja penilai. RSS proses Python saja bukan RAM seluruh pipeline. Bekukan pemilihan model, prompt, anggaran token, versi dependensi dan konfigurasi berdasarkan Dev.

## 3.5 Hasil utama dan penilaian

Pada soal terjawab (termasuk E2), agregasi utama adalah rasio jumlah klaim bertentangan atau tak didukung terhadap semua klaim substantif pada respons sukses secara teknis. Laporkan kategori terpisah, pembilang, penyebut, banyaknya soal tanpa klaim, dan panjang respons. Klaim panjang mendapat bobot melalui jumlah klaim; analisis sensitivitas dapat menampilkan rata-rata per soal dengan klaim dan jumlah pasangan yang tersisa. E1 dilaporkan terpisah agar komposisi soal jebakan tidak mengubah estimasi utama.

Angka pendamping wajib adalah **keberhasilan per soal**: jumlah soal terjawab dengan seluruh fakta wajib dan tanpa klaim bermasalah dibagi seluruh soal terjawab yang ditugaskan. Penolakan dan gagal teknis tidak menyumbang keberhasilan; gagal teknis juga ditabelkan terpisah dan tidak diberi label kesalahan klinis. Tampilkan analisis sensitivitas hanya pada pasangan yang keduanya sukses secara teknis. Definisi groundedness, sitasi, penolakan dan retrieval ada pada [rubrik](../protocol/penilaian.md).

## 3.6 Analisis dan ancaman validitas

Laporkan B–A dan B–B0 dalam poin persentase. Ambil ulang keluarga soal dengan pengembalian 5.000 kali (seed 17), membawa semua kondisi, soal, dan klaim milik keluarga yang terpilih. Pada setiap sampel hitung ulang pembilang dan penyebut setiap kondisi, lalu selisih. Sajikan persentil 2,5/97,5; bila penyebut nol tandai tak terdefinisi dan laporkan banyaknya replikasi tersebut. Interval adalah marginal per kontras, bukan uji konfirmatori berganda. Jika keluarga terlalu sedikit, utamakan angka deskriptif. Selisih B–C hanya berlaku pada subset, bukan estimasi seluruh Test.

Sumber bias mencakup pemilihan soal oleh satu AI, kemungkinan pedoman sudah dikenal generator, ketidaklengkapan ekstraksi, dan penilai yang mengenali gaya sitasi. Kalibrasi pemecahan klaim dan label di Dev. Untuk Test, acak dan samarkan respons untuk penilaian isi; audit sitasi pada putaran lain. Ambil sampel berstrata untuk penilaian ganda, laporkan kesepakatan pra-adjudikasi dan bedakan sengketa segmentasi dari sengketa label. Jika hanya satu penilai tersedia, nyatakan keterbatasan; jangan menyatakan reliabilitas antarpenilai. Penelaah nonklinis memverifikasi kesesuaian dokumen, bukan keselamatan klinis.

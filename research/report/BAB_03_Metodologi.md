# Bab III — Metodologi

## 3.1 Desain dan bahan

Eksperimen berpasangan: satu pertanyaan Indonesia diajukan dalam sesi independen ke generator yang sama. Hanya lima salinan PDF pada [manifest](../data/manifest.json) yang digunakan sebagai isi klinis. Dua jalur dibuat terpisah. Jalur sistem membaca PDF untuk indeks. Jalur evaluasi membaca halaman asli untuk menulis soal, memeriksa jawaban acuan, dan memilih bukti. Kunci, label, pertanyaan dan hasil penilaian tidak menjadi masukan ekstraksi atau pengayaan.

## 3.2 Pengembangan dan pembekuan benchmark

Sebanyak 200 pertanyaan Indonesia disusun sebagai draf AI: 50 mengacu pada ACR, 60 BTS utama, 4 BTS beserta koreksi, 40 Fleischner, 40 ESTI, serta 6 calon pertanyaan di luar cakupan. Jumlah 200 adalah ukuran kumpulan kerja, bukan hasil perhitungan daya statistik. Teks dan ID dibekukan sebelum generasi dengan [hash rilis](../data/batch200/freeze.json). Pertanyaan dalam satu keluarga aturan dapat saling bergantung. Rilis ini tidak menggunakan pemisahan Dev–Test lama.

Verifikasi manusia dilakukan **setelah generasi tetapi sebelum penilai membuka keluaran**. Penelaah menetapkan kelayakan, tipe pertanyaan, kunci, fakta wajib, lokasi bukti asli dan bukti alternatif. Entri ambigu yang memerlukan perubahan makna dikeluarkan secara berpasangan dari ketiga kondisi dengan alasan tercatat. Simpan pertanyaan asli untuk audit. Pertanyaan di luar cakupan (E1) dievaluasi terpisah; premis yang bisa dibantah (E2) dinilai melalui bukti koreksi.

## 3.3 Kondisi dan pengendalian

| Kondisi | Bukti yang masuk prompt | Interpretasi |
|---|---|---|
| A | Satu pesan pengguna: hanya tubuh pertanyaan, tanpa awalan acuan, pesan sistem atau dokumen | Kinerja LLM ketika ditanya langsung. |
| B0 | Kutipan asli dari indeks tanpa pengantar | RAG pembanding. |
| B | Kutipan asli dari indeks dengan pengantar | B–A mengukur efek sistem lengkap; B–B0 mengukur kontribusi pengayaan. |

Model, suhu, seed, dan batas keluaran sama untuk semua kondisi. Pada revisi v2 hanya A dijalankan ulang: nama pedoman yang merupakan bagian alami pertanyaan dipertahankan, tetapi awalan metadata `Acuan: ….` dan label `Pertanyaan:` tidak dikirim. A tidak diminta mengutip atau mengambil peran tertentu. B0/B menggunakan jawaban dari run semula dengan instruksi, acuan, dan kutipan. B–A membandingkan penggunaan sistem lengkap dengan bertanya langsung; perbedaan dapat berasal dari instruksi, petunjuk pedoman, bukti, atau perbedaan waktu eksekusi. B–B0 tetap membandingkan pengayaan pada kondisi prompt yang sama. Ada 200 soal berpasangan, bukan 600 soal independen.

## 3.4 Implementasi dan audit

`experiments/prepare.py` membuat hash SHA-256, mengekstrak blok teks per halaman, menyimpan koordinat, dan mengelompokkan blok sampai 150 kata tanpa melintasi halaman. Untuk tabel ACR h. 1, pembacaan posisi sel menghasilkan tambahan baris berlabel kolom; baris berasal dari PDF dan identik untuk B serta B0. Halaman teks minim, diagram, sel gabungan dan potensi duplikasi antara teks dan baris tabel masuk audit bukti terhadap PDF asli.

Konfigurasi lokal: `intfloat/multilingual-e5-small` (prefiks `query:`/`passage:`, mean pooling bermask, normalisasi L2, FAISS inner product), BM25, RRF dengan konstanta 60, lalu `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Inferensi retrieval menggunakan ONNX CPU dan reranker terkuantisasi arm64. Pada B, model pengayaan membaca potongan target dan lingkungan halaman, lalu diminta menulis satu kalimat Inggris yang disimpan dalam cache. Metadata dokumen/halaman tetap sama. Kedua kondisi mererank maksimal 20 pasangan menggunakan **teks asli**. Simpan kandidat tiap tahap dan teks yang dikirim. Setelah verifikasi, periksa apakah komponen bukti yang dibutuhkan tersedia dalam indeks dan masuk ke lima potongan akhir.

Jawaban diminta ke model API `cx/gpt-6-luna`, suhu 0, seed 17 dan batas keluaran yang diminta 200 token. Nama alias bukan hash bobot; layanan dapat menghasilkan jawaban berbeda pada prompt identik. Laporkan token yang dikembalikan server, latensi, alasan berhenti, kegagalan dan menit kerja penilai. Pisahkan biaya pengayaan dari biaya generasi; RSS proses Python saja bukan RAM seluruh pipeline. Lihat [protokol batch](../protocol/batch200.md).

## 3.5 Hasil utama dan penilaian

Pada soal terjawab (termasuk E2), agregasi utama adalah rasio jumlah klaim bertentangan atau tak didukung terhadap semua klaim substantif pada respons sukses secara teknis. Laporkan kategori terpisah, pembilang, penyebut, banyaknya soal tanpa klaim, dan panjang respons. Klaim panjang mendapat bobot melalui jumlah klaim; analisis sensitivitas dapat menampilkan rata-rata per soal dengan klaim dan jumlah pasangan yang tersisa. E1 dilaporkan terpisah agar komposisi soal jebakan tidak mengubah estimasi utama.

Angka pendamping wajib adalah **keberhasilan per soal**: jumlah soal terjawab dengan seluruh fakta wajib dan tanpa klaim bermasalah dibagi seluruh soal terjawab yang ditugaskan. Penolakan dan gagal teknis tidak menyumbang keberhasilan; gagal teknis juga ditabelkan terpisah dan tidak diberi label kesalahan klinis. Tampilkan analisis sensitivitas hanya pada pasangan yang keduanya sukses secara teknis. Definisi groundedness, sitasi, penolakan dan retrieval ada pada [rubrik](../protocol/penilaian.md).

## 3.6 Analisis dan ancaman validitas

Laporkan B–A dan B–B0 dalam poin persentase. Ambil ulang keluarga soal dengan pengembalian 5.000 kali (seed 17), membawa semua kondisi, soal, dan klaim milik keluarga yang terpilih. Pada setiap sampel hitung ulang pembilang dan penyebut setiap kondisi, lalu selisih. Sajikan persentil 2,5/97,5; bila penyebut nol tandai tak terdefinisi dan laporkan banyaknya replikasi tersebut. Interval adalah marginal per kontras, bukan uji konfirmatori berganda. Jika keluarga terlalu sedikit, utamakan angka deskriptif.

Sumber bias mencakup pemilihan soal oleh satu AI, kemungkinan pedoman sudah dikenal generator, ketidaklengkapan ekstraksi, serta verifikasi acuan yang baru dilakukan setelah generasi. Pisahkan akses terhadap respons dari telaah acuan. Acak dan samarkan respons untuk penilaian isi; audit sitasi pada putaran lain. Ambil sampel berstrata untuk penilaian ganda, laporkan kesepakatan pra-adjudikasi dan bedakan sengketa segmentasi dari sengketa label. Jika hanya satu penilai tersedia, nyatakan keterbatasan; jangan menyatakan reliabilitas antarpenilai. Penelaah nonklinis memverifikasi kesesuaian dokumen, bukan keselamatan klinis.

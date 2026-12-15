# Bab III — Metodologi

## 3.1 Benchmark dan pembekuan

Unit analisis adalah soal (50 soal Indonesia, 39 keluarga awal), bukan respons independen. Dari 200 draf dipilih sekurangnya satu per keluarga berbukti dan variasi aturan batas atau lintas tahap. Soal luar cakupan tidak disertakan. Jumlah soal mengikuti kapasitas telaah, bukan perhitungan daya. Korpus klinis hanya BTS 2015 beserta koreksi. Tidak ada jawaban eksperimen lama sebagai masukan.

[Telaah terisi](../data/telaah_terisi.csv) dipertahankan utuh. Atas keputusan sebelum run, jawaban acuan dan fakta wajib digunakan persis seperti kiriman, termasuk grade saat tercantum. Ini dapat menurunkan skor kelengkapan respons singkat meski inti jawabannya benar; hal tersebut tidak otomatis dihitung sebagai halusinasi. Normalisasi `layak` menjadi `terima` dan [pemetaan teknis](../data/pemetaan_bukti.csv) jenis sumber ke grup ID potongan dilakukan pada salinan. Pemetaan teknis bukan telaah klinis kedua. Alternatif bukti per grup dipisahkan `|`; semua grup yang dipisahkan `;` diperlukan dalam audit bukti. Soal dan kunci dibekukan terpisah; generator hanya membaca soal.

## 3.2 Model dan intervensi

Desain 50 soal × empat alias API × dua kondisi (A dan B), sehingga ada **400 penugasan**. Alias yang terdaftar di katalog router pada saat persiapan: `cx/gpt-6-luna`, `cx/gpt-6.1-terra`, `cx/gpt-6-sol`, `cx/gpt-6-astra`. Untuk Terra dipilih versi 6.1 karena alias `cx/gpt-6-terra` tidak terdaftar. Keempatnya dibandingkan sebagai varian layanan keluarga GPT-6, **bukan** empat ukuran model dengan snapshot atau versi minor identik. Catat identitas model yang dilaporkan server pada setiap respons; alias bukan identitas bobot. Gunakan suhu 0, seed 17, batas keluaran yang diminta 320 token, satu jawaban per sel.

**A:** hanya satu pesan pengguna berisi pertanyaan, tanpa riwayat, konteks atau instruksi sistem. **B:** pertanyaan identik, instruksi untuk menjawab berdasarkan sumber, dan lima potongan teks BTS asli. Pengayaan indeks selalu menggunakan Luna: satu pengantar Inggris per potongan, berdasarkan isi dan lingkungan halaman, batas 64 token. Pengantar bukan kutipan yang dibaca generator. Biaya persiapan pengantar terpisah dari 400 permintaan jawaban.

Ekstraksi per blok PyMuPDF (maksimal 150 kata, tanpa melintasi halaman). Pencarian menggunakan E5-small multibahasa lokal, FAISS inner product, BM25, RRF k=60, maksimal 20 kandidat. Reranker mMARCO MiniLMv2 ONNX int8 menilai teks asli. Kueri B diproses sekali per soal; kelima potongan disimpan bersama jejaknya **sebelum** generasi dan dipakai ulang persis untuk semua model. Urutan soal diacak dengan seed 17, urutan model dirotasi dan urutan A/B digilir. Simpan `(id,model,arm)`, pesan, kutipan, durasi, token, alasan berhenti, dan kegagalan. Pemulihan hanya mengisi penugasan yang belum tercatat; jangan mengganti respons berdasarkan isinya.

## 3.3 Penilaian dan estimasi

Penilai isi menerima teks soal, respons dengan ID teknis sitasi disamarkan, kunci dan fakta wajib, tanpa identitas model atau kondisi. Gunakan [rubrik](../protocol/rubrik.md) dan kedua PDF. Audit sitasi dilakukan kemudian pada teks asli. Jika penilaian ganda tersedia, laporkan kesepakatan sebelum adjudikasi; satu label profesi pada lembar telaah tidak membuktikan adanya dua penelaah.

Untuk tiap model, ukur proporsi jawaban dengan ≥1 klaim bertentangan atau dinyatakan sebagai aturan BTS tanpa dukungan. Estimasi utama adalah **B−A pada model yang sama**, dalam poin persentase, hanya pada pasangan lengkap. Sajikan juga jumlah berubah dari bermasalah menjadi tidak bermasalah dan sebaliknya, serta penyebut. Nilai negatif menunjukkan lebih sedikit jawaban bermasalah dengan sistem lengkap. Tampilkan empat estimasi berdampingan; beda besaran di antara estimasi bersifat deskriptif, bukan bukti efek tier murni atau uji interaksi. Tidak ada B0 sehingga efek pengayaan tidak bisa dipisahkan dari akses kutipan dan instruksi.

IK persentil marginal 95% diperoleh dengan bootstrap keluarga soal berpasangan sebanyak 5.000 kali, seed 17; pertahankan semua soal keluarga terpilih dalam tiap sampel. Tidak ada interval bila hanya satu keluarga. Laporkan abstain, fakta wajib terpenuhi, dukungan dan cakupan sitasi serta kegagalan teknis. Hit bukti top-5 dilaporkan sekali per soal karena konteks yang sama digunakan empat kali; temukan apakah kesalahan terjadi saat pencarian atau penggunaan bukti. Sebanyak 400 penugasan bukan 400 soal independen atau validasi keselamatan klinis.

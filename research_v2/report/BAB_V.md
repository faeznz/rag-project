# Bab V — Kesimpulan dan saran

## 5.1 Kesimpulan berdasarkan data yang tersedia

Penelitian ini telah menyiapkan korpus BTS 2015 beserta koreksinya dan memilih 50 soal berbahasa Indonesia. Seluruh soal tercatat layak pada lembar telaah. Audit teknis menunjukkan bahwa tersedianya aturan di indeks tidak menjamin potongan yang memuat aturan itu akan ditemukan: pada satu kueri, potongan koreksi yang relevan tidak masuk ke kandidat B0.

**Pada benchmark ini, penilaian AI menemukan lebih sedikit jawaban berhalusinasi dengan Contextual RAG daripada tanpa RAG pada keempat model.** Penurunan absolutnya 22 poin persentase pada Luna, 6 pada Terra, 14 pada Sol, dan 6 pada Astra. Namun, dibanding RAG biasa, tidak ditemukan penurunan tambahan: masing-masing sistem menghasilkan satu jawaban yang ditandai dari 200 respons. Tidak ada dasar untuk menyatakan kedua sistem setara atau aman secara klinis. Ketepatan inti pada Contextual RAG mencapai 184/200, dibanding 180/200 pada RAG biasa dan 152/200 tanpa RAG. [Tabel, IK, dan prosedur penilaian](BAB_IV.md#44-perbandingan-tingkat-halusinasi-per-model-tanpa-rag-rag-biasa-dan-contextual-rag).

Label tersebut merupakan hasil penilaian AI atas kunci telaah, bukan pengesahan klinis terhadap 600 jawaban. Pemeriksaan awal menunjukkan bahwa cara penilai memperlakukan pernyataan keterbatasan konteks sangat memengaruhi hasil. Langkah validasi yang paling informatif adalah memeriksa 28 respons yang ditandai ragu serta sampel respons positif dan negatif secara buta terhadap sistem.

## 5.2 Keterbatasan

Benchmark dipilih secara terarah dari satu pedoman dan koreksinya. Sejumlah soal menggunakan aturan yang berdekatan, sehingga 50 soal tidak mewakili 50 sumber bukti independen. Pengujian dirancang untuk empat alias keluarga GPT-6, satu respons per kondisi per soal, dan satu pasangan bahasa: pertanyaan Indonesia terhadap sumber Inggris. Hasil akhir tidak dapat digunakan untuk menyimpulkan keunggulan pada model lain, pedoman lain, atau keputusan pasien. Penyembunyian label kondisi juga tidak menjamin gaya jawaban tidak dikenali oleh penilai.

## 5.3 Saran dan syarat penarikan kesimpulan

1. **Gunakan kunci beku.** Pertahankan fakta wajib dari telaah asli. Catat apabila bukti hanya ada pada gambar dan tidak terwakili dalam indeks.
2. **Audit ketiga kondisi pada rilis yang sama.** Tambahkan 200 penugasan B0 ke 400 penugasan gelombang awal. Laporkan kegagalan teknis sebelum menghitung perbedaan A, B0 dan B pada setiap model. Karena B0 dikumpulkan kemudian, perbedaan waktu layanan tidak dapat dipisahkan sepenuhnya dari perbedaan kondisi.
3. **Jawab rumusan utama berdasarkan B−A.** Nyatakan besarnya selisih tingkat halusinasi dengan dan tanpa Contextual RAG, IK 95%, penyebut, dan perubahan kelengkapan. Sajikan B−A secara terpisah pada empat model. Jika hasil belum membedakan kedua kondisi secara meyakinkan, simpulkan bahwa bukti pada benchmark ini belum memadai untuk memastikan perbedaan, bukan bahwa kedua sistem terbukti setara.

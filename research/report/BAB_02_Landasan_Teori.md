# Bab II — Landasan Teori dan Penelitian Terdahulu

## 2.1 Dokumen klinis dan cakupannya

| ID | Sumber primer | Implikasi bagi penilaian |
|---|---|---|
| ACR22 | ACR Lung-RADS v2022, tabel h. PDF 1 dan catatan h. 2 | Interpretasi baris memerlukan kategori, judul kolom, dan kadang catatan. |
| FLE17 | MacMahon dkk., Fleischner Society 2017, h. PDF 1 | Judul membatasi cakupan pada nodul insidental di CT; jangan mengganti konteks dengan program skrining. Salinan menyebut koreksi versi daring pada 13 Maret 2017. |
| BTS15 | Callister dkk., BTS 2015, misalnya h. PDF 7–8 (ii1–ii2) | Halaman fisik PDF tidak sama dengan halaman tercetak. Ringkasan rekomendasi dan pembahasan dapat mengandung bukti alternatif. |
| BTS15C | *Correction*, Thorax 70:1188, h. PDF 1 | Selain memperbaiki referensi 74, dokumen mengklarifikasi bahwa tindak lanjut di bawah ambang ukuran pada riwayat atau kanker aktif perlu dipertimbangkan menurut penilaian klinis. Koreksi tidak mengganti seluruh pedoman. |
| ESTI25 | Snoeckx dkk., rekomendasi ESTI, judul dan abstrak h. PDF 1 | Dokumen membahas hasil skrining kanker paru dengan LDCT. Pertanyaan perbandingan perlu menamai konteks masing-masing. |

Identitas berkas yang dimaksud dicatat dalam [manifest](../data/manifest.json). Satu kalimat di pedoman lain bukan bukti cukup jika syarat penerapannya berbeda.

## 2.2 Kebenaran relatif terhadap korpus dan dukungan konteks

Unit penilaian isi adalah **klaim atomik**, yaitu satu pernyataan yang dapat diuji dengan mempertahankan syarat, negasi, dan satuannya. Dalam satu jawaban, klasifikasi dapat benar sedangkan interval tindak lanjut keliru. Menilai seluruh paragraf sebagai satu fakta menyembunyikan perbedaan tersebut. Sebaliknya, memisahkan angka dari syaratnya menghasilkan unit yang tak bermakna.

Ada tiga pertanyaan yang dinilai secara terpisah: apakah klaim sesuai dengan pedoman yang berlaku; apakah klaim didukung konteks yang benar-benar diberikan kepada model; dan apakah lokasi yang dicantumkan di dekat klaim mendukungnya. Model dapat menjawab benar dari ingatan tanpa dukungan kutipan, atau setia mengulangi potongan hasil ekstraksi yang ternyata salah. Tidak menyebut fakta penting merupakan omisi; mengaku fakta itu tidak diperlukan dapat menjadi kontradiksi.

## 2.3 Pencarian, pengayaan, dan generasi

BM25 menilai kecocokan kata, sehingga singkatan atau kategori yang identik dapat membantu tetapi terjemahan dapat menghilangkan kecocokan. Embedding multibahasa membandingkan representasi makna kueri dan potongan. *Reciprocal rank fusion* menggabungkan posisi kandidat di kedua daftar tanpa menganggap skor keduanya berada pada skala yang sama. *Cross-encoder* lalu menilai pasangan pertanyaan–potongan secara langsung, dengan biaya lebih tinggi sehingga hanya diterapkan pada kandidat teratas.

Pada B, pengantar buatan model ditambahkan ke kedua representasi pencarian. Pada B0, pengantar dihilangkan. Reranker, generator dan penilai sitasi tetap membaca sumber asli. Pendekatan [Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval) menjadi referensi teknis; penggunaan lingkungan teks pendek di halaman sumber pada pilot merupakan adaptasi, bukan replikasi metode dokumen utuh.

## 2.4 Posisi terhadap penelitian terdahulu

| Studi | Relevansi dan perbedaan |
|---|---|
| [Sieber dkk., European Journal of Radiology (2026)](https://doi.org/10.1016/j.ejrad.2026.112807) | Menguji pertanyaan ACR RADS dengan pemberian konteks. Penelitian ini membekukan sumber dan menguji kontribusi pengayaan indeks, tidak menggunakan pencarian web saat menjawab. |
| [Vollmer dkk., Diagnostics (2026)](https://doi.org/10.3390/diagnostics16152456) | Mendukung pemakaian generator yang sama pada soal yang sama dalam evaluasi pedoman. Sitasi dapat membocorkan kondisi kepada penilai; anonimisasi tidak dijadikan bukti pembutaan penuh. |
| [Vladika dkk., JMIR (2026)](https://doi.org/10.2196/92090) | Pemeriksaan fakta atomik menginspirasi rubrik. Di sini anotasi tidak dipakai untuk memperbaiki respons yang sedang dibandingkan. |
| [Hu dkk., JMDH (2026)](https://doi.org/10.2147/JMDH.S640102) | Keterlacakan sumber dan keandalan kesimpulan berbeda. Lokasi sitasi dan dukungan maknanya dinilai terpisah. |
| [Presacan dkk., npj Digital Medicine (2026)](https://doi.org/10.1038/s41746-026-02882-1) | Penolakan bergantung pada kecukupan informasi. Keberhasilan menahan diri harus dibaca bersama risiko terlalu sering menolak. |

Celah yang diteliti adalah kontribusi tambahan pengayaan pada korpus ini, saat klaim, kelengkapan dan perilaku penolakan diperiksa bersama. Seleksi pustaka ini terarah; bukan tinjauan sistematis ataupun dasar klaim “penelitian pertama”.

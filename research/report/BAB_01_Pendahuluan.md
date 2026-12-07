# Bab I — Pendahuluan

**Judul:** Evaluasi Pengaruh Contextual Retrieval-Augmented Generation terhadap Halusinasi LLM pada Tanya Jawab Pedoman Nodul Paru

## 1.1 Latar belakang

Informasi yang diperlukan untuk menjawab pertanyaan pedoman tidak selalu berada dalam satu kalimat. Dalam tabel Lung-RADS v2022, kategori, ciri nodul, dan tindak lanjut berada dalam kolom yang berbeda; beberapa sel berlaku untuk beberapa baris. Dalam pedoman BTS, sebagian makna rekomendasi baru jelas bila dokumen utama dibaca bersama koreksinya. Karena itu, jawaban yang menyebut istilah dan angka yang benar belum tentu menjawab pertanyaan dengan benar. Hubungan antara temuan, populasi, kondisi pemeriksaan, dan tindakan sama pentingnya dengan angka yang dikutip.

LLM tanpa dokumen dapat mengandalkan pengetahuan yang diperoleh selama pelatihan, tetapi sumber yang mendasari jawabannya tidak dapat diamati secara langsung. *Retrieval-augmented generation* (RAG) menyediakan kutipan sebelum model menjawab. Sistem ini dapat gagal pada dua tahap: kutipan yang diperlukan tidak sampai ke model, atau kutipan sudah tersedia tetapi model menarik kesimpulan yang tidak didukung. Pada pertanyaan berbahasa Indonesia terhadap pedoman berbahasa Inggris, perbedaan istilah menjadi hambatan tambahan bagi pencarian.

Contextual Retrieval berupaya mengatasi hilangnya konteks dengan menambahkan keterangan singkat sebelum sebuah potongan diindeks. Keterangan tersebut mungkin membantu mengidentifikasi tempat suatu aturan dalam pedoman, tetapi juga dapat memperkenalkan istilah yang keliru. Desain penelitian harus membedakan manfaat **memiliki akses dokumen** dari manfaat **menambahkan keterangan tersebut**. Membandingkan RAG dengan model tanpa dokumen saja tidak cukup untuk memisahkan keduanya.

## 1.2 Rumusan masalah dan tujuan

1. Seberapa besar perbedaan proporsi klaim bermasalah dan keberhasilan menjawab antara Contextual RAG dan generator yang sama tanpa dokumen (**B–A**)?
2. Seberapa besar perbedaan kedua ukuran tersebut ketika hanya pengayaan indeks yang diubah (**B–B0**)?
3. Pada soal dengan bukti terverifikasi, apa yang terjadi bila bukti itu diberikan langsung (**C**)? Di tahap mana bukti hilang pada pencarian otomatis?
4. Bagaimana sistem menangani soal tanpa jawaban dalam korpus dan soal yang premisnya bertentangan dengan pedoman?

Tujuan utama adalah mengestimasi arah dan besar dua selisih pertama, bukan membuktikan bahwa pengayaan pasti unggul. Tujuan diagnostik adalah menghubungkan kesalahan jawaban dengan jejak ekstraksi, pencarian, pemeringkatan, dan penggunaan bukti.

## 1.3 Kontribusi dan batasan

Luaran yang dituju ialah benchmark Indonesia berbantuan AI dengan verifikasi manusia, pasangan indeks yang hanya berbeda pada pengayaan, dan protokol penilaian per klaim serta per soal. Jika pengayaan tidak memperbaiki kinerja, hasil itu tetap menjawab pertanyaan penelitian kedua.

Kelima PDF di `research/knowledge/` menjadi batas pengetahuan klinis. Artikel metodologi tidak ikut menjawab soal. Skenario bersifat sintetis; studi tidak menganalisis citra atau data pasien. Hasil tidak menunjukkan prevalensi kesalahan pada praktik nyata, kelengkapan seluruh pedoman mutakhir, ataupun kelayakan penggunaan klinis. Dataset dan artefak aplikasi lama tidak menjadi sampel atau pembanding.

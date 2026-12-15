# Bab I — Pendahuluan

**Judul: Evaluasi Pengaruh Contextual Retrieval-Augmented Generation terhadap Halusinasi LLM pada Tanya Jawab Pedoman Nodul Paru**

## 1.1 Latar belakang

Dalam pedoman nodul paru, makna rekomendasi bergantung pada hubungan antara temuan CT, karakteristik pasien, ambang risiko, dan tindakan. Sebagai contoh, membaca aturan ukuran dalam [BTS 2015](https://doi.org/10.1136/thoraxjnl-2015-207168) saja dapat menghasilkan kesimpulan bahwa semua nodul di bawah ambang dapat dilepas. [Koreksi resminya](https://doi.org/10.1136/thoraxjnl-2015-207168corr1) mengklarifikasi bahwa pada pasien dengan riwayat atau kanker aktif, tindak lanjut di bawah ambang perlu dipertimbangkan berdasarkan penilaian klinis. Mengatakan “selalu lepas” maupun “selalu pantau” menghilangkan syarat tersebut.

Sistem yang mengambil kutipan sebelum menjawab dapat gagal pada dua tahap. Pertama, mesin pencari dapat menemukan aturan umum tetapi melewatkan koreksinya. Kedua, model dapat menerima kedua kutipan tetapi salah menerjemahkan pilihan bersyarat menjadi kewajiban. Penelitian ini membedakan kedua tahap dengan mengamati bukti yang benar-benar masuk ke permintaan model dan menilai jawaban terhadap pedoman, bukan terhadap kutipan semata.

## 1.2 Rumusan masalah

1. Seberapa besar perbedaan tingkat halusinasi ketika LLM menjawab pertanyaan tentang pedoman nodul paru BTS dengan Contextual RAG dan tanpa RAG?
2. Pada Luna, Terra, Sol, dan Astra, seberapa besar perbedaan tingkat halusinasi antara RAG biasa dan tanpa RAG, serta antara Contextual RAG dan RAG biasa?
3. Seberapa sering RAG biasa dan Contextual RAG menemukan seluruh bukti yang diperlukan untuk menjawab pertanyaan dalam lima kutipan teratas?

Tingkat halusinasi diukur sebagai proporsi jawaban yang mengandung sedikitnya satu klaim substantif yang bertentangan dengan pedoman atau dinyatakan sebagai aturan BTS tanpa dukungan dalam pedoman.

## 1.3 Tujuan dan manfaat

Tujuan utama ialah mengukur seberapa besar penggunaan Contextual RAG mengubah proporsi jawaban berhalusinasi dibandingkan dengan bertanya langsung kepada LLM tanpa RAG. Hipotesis arah: proporsi pada B lebih rendah daripada pada A; besar selisih dan ketidakpastiannya tetap dilaporkan bila hasilnya nol atau berlawanan arah. Efek B−A dihitung per model; perbedaan antarvarian dibaca secara deskriptif.

Manfaat metodologis penelitian ini adalah menyediakan cara membedakan perbaikan pencarian bukti dari perbaikan jawaban. Jika pengayaan lebih sering menemukan koreksi tetapi model masih salah menjawab, masalah berikutnya terletak pada penggunaan bukti. Sebaliknya, jika koreksi tidak pernah masuk ke konteks, mengubah instruksi menjawab saja tidak memperbaiki bukti yang hilang.

## 1.4 Batasan

Objek penelitian adalah jawaban teks Indonesia dari empat alias keluarga GPT-6 atas 50 soal berbasis BTS 2015 beserta koreksi berbahasa Inggris. Penelitian tidak menilai pasien, diagnosis dari citra, seluruh panduan klinis terkini, atau keselamatan penggunaan pada pasien. Hasil hanya berlaku untuk versi korpus, konfigurasi, dan benchmark yang diuji.

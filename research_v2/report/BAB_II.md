# Bab II — Landasan teori dan penelitian terkait

## 2.1 Pedoman dan definisi halusinasi

[Pedoman BTS](https://doi.org/10.1136/thoraxjnl-2015-207168) mencakup penilaian risiko awal, surveilans, penaksiran pertumbuhan, PET-CT, biopsi, dan pilihan tata laksana. [Koreksinya](https://doi.org/10.1136/thoraxjnl-2015-207168corr1) dibaca bersama pedoman utama. Keduanya berfungsi sebagai standar untuk menilai apa yang dikatakan BTS, bukan untuk menyatakan bahwa suatu anjuran berlaku universal.

Penelitian ini membedakan tiga kejadian. **Kontradiksi** terjadi bila jawaban bertentangan dengan rekomendasi yang berlaku pada skenario soal. **Rincian tidak didukung** terjadi bila model menyatakan sesuatu sebagai aturan BTS tanpa dasar yang ditemukan dalam kedua PDF. **Ketidaklengkapan** terjadi bila jawaban melewatkan fakta yang ditanya tanpa menyatakan fakta yang salah. Dua kejadian pertama membentuk ukuran operasional halusinasi. Kesamaan kata dengan kunci bukan syarat jawaban benar.

## 2.2 RAG biasa dan pengayaan indeks

Dalam RAG biasa, dokumen dipecah menjadi potongan yang dapat dicari. BM25 membantu kecocokan istilah, sedangkan representasi multibahasa membantu kueri Indonesia mencari teks sumber Inggris. Penggabungan peringkat dan pemeringkatan ulang memilih bukti yang diberikan ke generator. Jika suatu aturan terpisah dari judul, populasi sasaran atau pengecualian, potongan tersebut dapat kehilangan makna. [Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval) menambahkan pengantar ke teks yang diindeks. Pengantar ini dapat membantu pencarian topik atau justru mengarahkan pencarian ke potongan yang keliru. Karena dihasilkan AI, pengantar tidak dipakai sebagai bukti dan tidak diberikan ke generator jawaban.

## 2.3 Penelitian rujukan dan posisi penelitian ini

[Vollmer et al.](https://doi.org/10.3390/diagnostics16152456) membandingkan model yang sama dengan dan tanpa akses pedoman, menggunakan jawaban acuan yang diverifikasi sebelum pengumpulan respons. Penilaian isi dipisahkan dari kemampuan sistem menemukan bukti; penyamaran label tidak menjamin penilai tidak mengenali gaya sistem. Penelitian ini mengadaptasi desain berpasangan tetapi mengganti domain, bahasa dan perlakuan utama. Keempat model masing-masing menjadi pembanding bagi dirinya sendiri.

Vollmer menggunakan 50 soal utama pada pedoman kanker rongga mulut. Dalam penelitian ini, jumlah yang sama dipilih untuk memungkinkan telaah mendalam, bukan karena kedua benchmark memiliki daya statistik yang sama. Pertanyaan utamanya adalah apakah tingkat halusinasi pada tanya jawab BTS berbeda ketika LLM menggunakan sistem Contextual RAG dibandingkan ketika LLM hanya menerima pertanyaan. Penelitian ini tidak memisahkan efek pengayaan dari efek akses dokumen.

## 2.4 Kerangka berpikir

Pengayaan dapat mengubah urutan kandidat, lalu mengubah bukti yang diterima model, dan akhirnya mengubah klaim dalam jawaban. Setiap langkah dapat diperiksa terpisah. Bukti yang berhasil ditemukan belum tentu digunakan dengan benar; jawaban benar juga dapat muncul tanpa potongan acuan. Karena itu, ukuran hasil utama adalah isi jawaban, sedangkan keterambilan bukti dan ketepatan sitasi membantu menjelaskan hasil tersebut.

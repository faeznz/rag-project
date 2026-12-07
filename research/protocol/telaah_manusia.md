# Paket telaah Dev v1 (12 soal)

**Putaran pertama:** berikan hanya [soal](../data/benchmark/dev_soal.csv), [lima PDF](../knowledge/) dan lembar `telaah.csv`. Jangan sertakan kunci AI, hasil retrieval, atau keluaran model. Penelaah menuliskan jawaban mandiri, bagian/halaman PDF, syarat atau catatan kaki, dan menit kerja. Jika tidak ada jawaban, rekam istilah serta bagian yang diperiksa di kelima dokumen. Halaman PDF dihitung mulai 1.

**Putaran kedua:** buka `data/benchmark/dev_kunci_draf.csv`. Bandingkan dengan jawaban mandiri. Simpan keputusan `terima`, `revisi`, atau `gugur`, alasan, fakta wajib final, bukti alternatif, inisial dan tanggal. Pertanyaan yang berubah makna diperiksa kembali. Simpan draf awal; gunakan versi baru untuk revisi. Kasus interpretatif yang belum terselesaikan tidak masuk evaluasi utama.

Untuk subset C yang dipilih **sebelum melihat keluaran**, salin rentang sumber asli yang cukup (termasuk header, unit, dan pengecualian); untuk tabel, periksa transkripsi sel terhadap halaman visual. Jangan gunakan jawaban Indonesia sebagai teks oracle. E1 tidak memiliki oracle. Contoh pilihan awal Dev: D01 (tabel), D04 (premis), D08 (koreksi), D10 (dua dokumen). Apabila soal gugur, catat alasan sebelum run.

**Provenance Dev:** draf v1 ditulis oleh GPT-6.2 Astra, berdasarkan PDF di `knowledge/`. Instruksi penyusunan: tulis soal baru dalam bahasa Indonesia dari PDF asli; pisahkan fakta yang harus dijawab dan lokasi sumber; sertakan skenario tabel, dokumen panjang, perbedaan cakupan, premis salah serta satu calon di luar cakupan. Tidak ada penelaah manusia yang telah dinyatakan menyetujui draf ini.

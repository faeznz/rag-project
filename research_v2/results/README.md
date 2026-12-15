# Status eksperimen empat varian

**Hasil penilaian AI tersedia:** [tabel 12 kombinasi model/kondisi](empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/tabel_model.csv) · [audit 600 jawaban beserta kunci dan alasan](empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/audit_per_jawaban.csv) · [hasil berpasangan dan IK](empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/hasil.json). Lembar untuk anotasi manusia tetap terpisah.

**Setelah pengulangan timeout:** tiga percobaan tambahan berhasil. Tersedia 600 jawaban unik dari 603 percobaan API jawaban; setiap model memiliki 50 jawaban pada masing-masing kondisi. [Audit pengulangan](empat_varian_tiga_kondisi_ulang1/audit_ulangan.json) · [lembar isi 600 jawaban](empat_varian_tiga_kondisi_ulang1/penilaian/isi.csv) · [lembar sitasi 400 jawaban](empat_varian_tiga_kondisi_ulang1/penilaian/sitasi.csv). Untuk anotasi dan analisis, gunakan `empat_varian_tiga_kondisi_ulang1`.

**Sebelum pengulangan:** [audit gabungan](empat_varian_tiga_kondisi/audit_teknis.json) mencatat 600 penugasan dan 597 respons berhasil (A: 199, B0: 198, B: 200). Sebanyak 198 dari 200 permintaan tambahan RAG biasa berhasil; dua timeout pada Luna–N169 dan Terra–N096.

Rilis [50 soal BTS](../data/frozen/soal.json) dibekukan sebelum permintaan jawaban. **Generasi dan audit teknis selesai: 400 penugasan unik tercatat, 399 jawaban berhasil, satu timeout pada N122 di Astra tanpa RAG (A).** [Audit per model](empat_varian_v1/audit_teknis.json) · [arsip respons](empat_varian_v1/responses.jsonl).

Folder percobaan awal `empat_varian/` dihapus karena berhenti dengan HTTP 403 sebelum menghasilkan jawaban. `empat_varian_v1/` dipertahankan: audit run tiga kondisi memverifikasi arsip A/B terhadap `responses.jsonl` aslinya, dan penilaian AI menggunakan halaman sumber dari `contexts.json`.

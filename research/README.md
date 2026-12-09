# Evaluasi Contextual RAG untuk pedoman nodul paru

**Generasi selesai: 200/200 soal memiliki jawaban di ketiga kondisi (600/600 jawaban).** Pada A, seluruh permintaan baru hanya berisi teks pertanyaan sebagai satu pesan pengguna. B0 dan B masing-masing memakai 200 jawaban dari v1. [Hasil per soal (CSV)](results/batch200_v2/jawaban_200.csv) · [Audit teknis v2](results/batch200_v2/audit_teknis.json). Isi jawaban belum dinilai secara klinis.

[Run v1](results/batch200_v1/) adalah arsip sumber B0/B. Jawaban A dari v1 memakai instruksi sistem dan awalan acuan, sehingga tidak digunakan sebagai kondisi A langsung.

| Artefak | Fungsi |
|---|---|
| [200 pertanyaan](data/batch200/soal.csv) · [manifest pembekuan](data/batch200/freeze.json) | Q001–Q200, kelompok aturan dan asal usulan; lokasi PDF belum terverifikasi. |
| [Protokol dan rekam eksekusi](protocol/batch200.md) | Desain, perintah, arti keluaran dan prosedur telaah setelah generasi. |
| [Run aktif](results/batch200_v2/) | `run.json` untuk konfigurasi dan asal B0/B; `responses.jsonl` untuk respons/galat serta pesan aktual kondisi A. |
| [Bab I](report/BAB_01_Pendahuluan.md) · [Bab II](report/BAB_02_Landasan_Teori.md) · [Bab III](report/BAB_03_Metodologi.md) | Pertanyaan penelitian, landasan teori dan metodologi aktif. |
| [Lima PDF](knowledge/) · [manifest](data/manifest.json) · [audit ekstraksi](data/audit_ekstraksi.md) | Satu-satunya korpus klinis eksperimen. |
| [Rubrik](protocol/penilaian.md) | Penilaian isi, bukti, sitasi, dan abstain setelah acuan dibekukan. |

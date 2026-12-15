# Evaluasi Pengaruh Contextual Retrieval-Augmented Generation terhadap Halusinasi LLM pada Tanya Jawab Pedoman Nodul Paru

**Desain diperluas: 50 soal beku × 4 model × 3 kondisi = 600 penugasan.** Gelombang awal mencatat 400 penugasan A/B (399 berhasil). Sebanyak 200 penugasan **RAG biasa (B0)** diluncurkan terpisah, menggunakan soal, empat model dan konfigurasi yang sama. Lihat [metodologi awal](report/BAB_III.md), [adendum tiga kondisi](protocol/adendum_tiga_kondisi.md), dan [run gabungan](results/empat_varian_tiga_kondisi/).

- [Laporan sementara program: struktur, alur, cara kerja, dan hasil](report/LAPORAN_SEMENTARA_PROGRAM.md)
- [Notebook Kaggle: alur kode dan analisis subset tiga model GPT-6 (450 jawaban)](kaggle/README.md)
- [Hasil akhir dan arsip eksperimen](results/README.md)
- [Pertanyaan](data/frozen/soal.json) · [manifest pembekuan](data/frozen/manifest.json) · [telaah asli](data/telaah_terisi.csv) · [peta bukti teknis](data/pemetaan_bukti.csv)
- [Dua PDF asli](knowledge/) · [audit ekstraksi](data/audit.md)
- [Bab I](report/BAB_I.md) · [Bab II](report/BAB_II.md) · [Bab III](report/BAB_III.md) · [Bab IV](report/BAB_IV.md) · [Bab V](report/BAB_V.md)
- [Pendamping Bab III: tujuh tahap eksperimen, fungsi kode, dan contoh penelusuran hasil](report/BAB_III_Tahapan_Eksperimen.md)
- [Rubrik](protocol/rubrik.md) · [panduan telaah](protocol/telaah.md)

### Nama skrip menurut tahap penelitian

| Tahap | Skrip dalam `experiments/` |
|---|---|
| Prapemrosesan korpus | [`preprocess_corpus.py`](experiments/preprocess_corpus.py) |
| Penyiapan dan pembekuan dataset evaluasi | [`prepare_evaluation_dataset.py`](experiments/prepare_evaluation_dataset.py) |
| Pengindeksan dan pencarian bukti | [`hybrid_retrieval.py`](experiments/hybrid_retrieval.py) |
| Inferensi tanpa RAG / Contextual RAG dan pembanding RAG biasa | [`run_inference.py`](experiments/run_inference.py), [`run_rag_baseline.py`](experiments/run_rag_baseline.py) |
| Pengulangan permintaan yang gagal karena timeout | [`retry_failed_inference.py`](experiments/retry_failed_inference.py) |
| Evaluasi respons dan penilaian AI | [`evaluate_responses.py`](experiments/evaluate_responses.py), [`score_responses_with_llm.py`](experiments/score_responses_with_llm.py) |
| Analisis berpasangan dan rangkuman deskriptif | `evaluate_responses.py` (`paired()`); [`summarize_model_results.py`](experiments/summarize_model_results.py) untuk panjang respons dan sitasi |

Nama historis `run.py`, `retrieval.py`, dan `tambah_b0.py` adalah tautan ke skrip yang sama agar pemeriksaan SHA-256 pada arsip eksperimen tetap berlaku. Untuk melihat hasil tanpa menjalankan inferensi ulang, buka [tabel per model](results/empat_varian_tiga_kondisi_ulang1/penilaian_ai_v2/tabel_model.csv).

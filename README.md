# RAG Pedoman Nodul Paru

Untuk **penelitian 200 soal** (A/B0/B), lihat [direktori penelitian](research/README.md). Petunjuk di bawah ini untuk aplikasi web dan dataset prototipe.

Prototipe penelitian privat. Input pembangunan indeks hanya lima file `.txt` di `Dataset_Nodul_Paru_v1.1/2_Korpus_Teks/`. QA, chunk dan indeks bawaan tidak dibaca.

## Jalankan lokal

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python rag.py chunk --target 256 --overlap 32
python -m unittest -v
```

`artifacts/corpus.json` menyimpan chunk dan metadata, termasuk rentang baris 1-based dan hash sumber. Halaman yang tidak diketahui bernilai `null`. Khusus transkripsi ESTI yang dikumpulkan dalam satu bagian, posisi sisipan tidak dianggap sebagai halaman figur asli.

Isi `OPENROUTER_API_KEY` dan `RAG_PASSWORD` di `.env`. Jika file belum ada, salin `.env.example` menjadi `.env`. Aplikasi, CLI indeks, dan evaluator membaca `.env` otomatis. Variabel yang sudah diatur di shell didahulukan.

Untuk memilih model, ubah ID di `.env`:

Dengan `CHAT_PROVIDER=backup`, pengayaan, pertanyaan lanjutan, dan pembuatan jawaban langsung memakai `BACKUP_CHAT_BASE_URL` dan `BACKUP_CHAT_MODEL`. Isi `BACKUP_CHAT_API_KEY`, lalu restart server. Set `CHAT_PROVIDER=openrouter` untuk memakai OpenRouter sebagai jalur utama dan beralih ke router cadangan saat chat terkena HTTP 429. Router cadangan tidak aktif saat `OPENROUTER_ZDR=1`. Embedding dan reranking tetap memakai OpenRouter.

| Variabel | Model default |
|---|---|
| `OPENROUTER_CHAT_MODEL` | `openai/gpt-5.4` |
| `OPENROUTER_EMBED_MODEL` | `qwen/qwen3-embedding-8b` |
| `OPENROUTER_RERANK_MODEL` | `cohere/rerank-5-pro` |

Server memeriksa `OPENROUTER_EMBED_MODEL` setiap dua detik. Saat model berubah, server membangun ulang indeks untuk strategi aktif di latar belakang dan chat menunggu hingga indeks siap (HTTP 503 sementara). Indeks yang belum tersedia juga dibuat saat startup, asalkan `python rag.py chunk` sudah dijalankan. Status `starting`, `building`, `ready`, atau `failed` tersedia di `/health` setelah login. Jika rebuild gagal, perbaiki penyebabnya lalu mulai ulang server untuk mencoba kembali. Gunakan satu worker dan jangan jalankan build CLI bersamaan dengan build otomatis. Jika `OPENROUTER_EMBED_MODEL` ditetapkan di shell sebelum startup, nilainya didahulukan dari `.env` dan tidak berubah saat file diedit.

Setelah mengganti model chat atau reranker, mulai ulang aplikasi. Untuk memperkaya ulang chunk dengan LLM baru, jalankan `python rag.py index contextual` saat server berhenti. Pilih model chat yang mendukung keluaran JSON serta model embedding dan reranker yang mendukung endpoint masing-masing di OpenRouter.

Untuk memulai dengan biaya lebih kecil:

```sh
RAG_STRATEGY=hybrid .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Gunakan `.venv/bin/python -m uvicorn` agar server memakai dependensi proyek, termasuk FAISS, meskipun Conda `base` juga aktif.

Atur `RAG_PASSWORD` juga sebelum menjalankan server. Username default `researcher`, dapat diganti dengan `RAG_USER`. Untuk akses dari VPS, gunakan SSH tunnel atau reverse proxy HTTPS. Jangan membuka port HTTP Basic langsung ke internet.

Buka http://127.0.0.1:8000 dan masuk melalui dialog browser. Mode dan tema dapat diubah dari halaman. Riwayat percakapan hanya ada di tab; muat ulang halaman atau klik **Hapus percakapan** untuk mengosongkannya.

Chat menampilkan dua saran pertanyaan acak bertopik Lung-RADS dan Fleischner. Model chat aktif menyusun kumpulan saran yang dipakai bersama hingga satu jam per proses server. Pembuatan kumpulan baru memakai satu panggilan chat jika berhasil; saran bawaan tersedia jika model tidak bisa digunakan. Tidak ada pertanyaan pengguna atau isi korpus yang dikirim untuk membuat saran.

Tab **Embedding** menampilkan cuplikan vektor indeks aktif per chunk dan hingga 60 aktivitas terbaru dari build saat ini, termasuk hasil pengayaan dan cuplikan vektor per batch. Selama build, tab memperbarui log setiap dua detik. Log aktivitas disimpan di memori server. Tab **Sumber** menampilkan potongan teks korpus dengan filter pedoman dan lokasi asal. Tab **Konfigurasi** menampilkan strategi, ID model, dan parameter chunking tanpa kredensial.

Untuk pipeline lengkap, mulai server dengan `RAG_STRATEGY=contextual` (default). Build pertama melakukan hingga satu panggilan pengayaan per chunk yang belum ada di cache, lalu embedding secara batch. Saat embedding berubah, pengayaan yang sudah tersimpan digunakan kembali. Panggilan API menggunakan kredit OpenRouter. `OPENROUTER_ZDR=1` mengharuskan rute ZDR dan menolak pengumpulan data; panggilan akan gagal jika tidak ada rute yang cocok. Gunakan hanya teks yang boleh diproses oleh penyedia.

API privat melalui HTTP Basic: `POST /api/chat` dengan JSON `{"question":"Pertanyaan Anda","mode":"mandiri"}`. Untuk `"mode":"lanjutan"`, kirim `"history"` sebagai daftar hingga enam pertanyaan terdahulu, dari terlama ke terbaru. Mode mandiri mengabaikan riwayat. Respons memuat jawaban, status, ID chunk yang ditemukan dan lokasi sitasi. Kode memvalidasi ID sitasi; dukungan substantif tetap perlu dinilai.

## Evaluasi penelitian

Tab **Uji QA** membaca `Dataset_Nodul_Paru_v1.1/3_QA/rilis/qa_full_150_release.jsonl`. Pilih bahasa dan split, lalu klik **Tes** pada satu soal untuk menjalankan pipeline aktif dalam mode mandiri. Kecocokan status ditandai otomatis; periksa fakta kunci dan sitasi untuk memberi penilaian manual **Sesuai**, **Sebagian sesuai**, atau **Tidak sesuai**. Penilaian tersimpan selama tab browser tidak dimuat ulang. Label, bukti, dan jawaban acuan tidak menjadi input model saat tes, dan file QA tidak masuk indeks. Setiap klik menjalankan satu tes melalui penyedia yang dikonfigurasi.

Siapkan JSONL soal independen. Tiap baris berisi `id`, `split` (`dev`/`test`), `language` (`id`/`en`), `question`, dan `evidence` (daftar `{doc,start,end,quote}`; kosong jika di luar cakupan). `doc` adalah nama berkas tanpa `.txt`; `start` dan `end` merujuk ke rentang baris kutipan di file korpus. Simpan `gold_key_facts` dan `expected_behavior` untuk penilaian jawaban terpisah. Jangan kirim label tersebut ke chatbot.

```sh
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy dense
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy hybrid
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy rerank
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy contextual --generate
```

Tiga strategi pertama memakai indeks `raw`; strategi `contextual` memakai indeks terpisah dari chunk yang sama. Evaluator menghitung Evidence Recall@5 dan All-evidence@5 per bahasa. `--generate` menambahkan jawaban dan waktu per soal untuk audit manual fakta, perilaku, dan sitasi. Bekukan konfigurasi sebelum memakai `--split test`.

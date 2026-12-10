# RAG Pedoman Nodul Paru

Chat menjalankan tiga metode dari [eksperimen Batch 200 v3](research/protocol/batch200.md). Pilih metode di sebelah tombol **Kirim**:

- **A:** kirim satu pertanyaan langsung ke model, tanpa RAG.
- **B0 (bawaan):** cari kutipan dengan indeks teks asli.
- **B:** cari kutipan dengan indeks yang diperkaya pengantar konteks. Model tetap menerima teks kutipan asli.

## Jalankan lokal

Isi `BACKUP_CHAT_BASE_URL`, `BACKUP_CHAT_MODEL`, `BACKUP_CHAT_API_KEY`, dan `RAG_PASSWORD` di `.env`. Salin `.env.example` jika belum ada. Untuk memakai versi pustaka eksperimen yang sama, gunakan Python 3.12:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r research/requirements.txt
```

Jika aset penelitian belum ada, siapkan korpus dan model ONNX. B0 dapat membangun indeks saat pertama kali dipilih. Untuk B, pakai cache pengayaan lengkap dari eksperimen dengan konfigurasi API yang sama, atau siapkan sebelum membuka chat:

```sh
.venv/bin/python research/experiments/prepare.py
sh research/experiments/download_models.sh
.venv/bin/python -m research.experiments.web --prepare B
```

Persiapan B dapat memanggil API untuk setiap chunk yang belum ada di cache. Jika batch penelitian sedang menyiapkan pengayaan yang sama, tunggu sampai selesai sebelum menjalankan persiapan B. Metode A tidak memerlukan korpus atau model ONNX.

## Frontend

Root frontend adalah `ui/` (React + Vite). Tailwind v4 memakai `ui/style.css`. `ui/components.json` menempatkan komponen shadcn di `ui/components/ui/`; alias `@/` merujuk ke `ui/` di Vite dan TypeScript. Dengan begitu CLI dan impor seperti `@/components/ui/textarea` memakai berkas yang sama. `AiInput` dipakai di halaman chat; contoh pemakaian mandiri ada di `ui/components/ui/demo.tsx`.

Konfigurasi shadcn dan TypeScript sudah tersedia. Untuk menambah komponen dari direktori `ui/`, jalankan `npx shadcn@latest add <nama-komponen>`. Untuk membuat struktur yang sama pada proyek Vite React TS baru, pasang `tailwindcss @tailwindcss/vite`, aktifkan plugin di konfigurasi Vite, impor Tailwind di CSS, pasang alias `@/` di Vite dan tsconfig, lalu jalankan `npx shadcn@latest init` dan `npx shadcn@latest add textarea`.

Gunakan Node.js 20.19+ atau 22.12+.

```sh
npm --prefix ui ci
npm --prefix ui run build
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Buka http://127.0.0.1:8000 dan login sebagai `researcher` (atau nilai `RAG_USER`) dengan `RAG_PASSWORD`. Setiap pesan diproses mandiri seperti eksperimen v3; riwayat di layar tidak dikirim ke model. Untuk dev frontend, jalankan `npm --prefix ui run dev` di terminal lain, login di http://127.0.0.1:5173/health, lalu buka http://127.0.0.1:5173/. Jika FastAPI memakai port lain, atur `RAG_DEV_BACKEND`, misalnya `RAG_DEV_BACKEND=http://127.0.0.1:8001 npm --prefix ui run dev`.

API chat privat menerima `POST /api/chat` dengan JSON `{"question":"Pertanyaan Anda","arm":"B0"}`. Respons memuat metode, jawaban mentah, dan lokasi kutipan yang cocok dengan hasil pencarian.

## Pipeline prototipe lama

Bagian ini untuk pemanggil API lama dan evaluator, bukan untuk pilihan metode di composer. Korpus lama memakai lima berkas `.txt` di `Dataset_Nodul_Paru_v1.1/2_Korpus_Teks/`. Siapkan dengan `.venv/bin/python rag.py chunk --target 256 --overlap 32` dan isi `OPENROUTER_API_KEY` di `.env`.

Untuk memilih model, ubah ID di `.env`:

Dengan `CHAT_PROVIDER=backup`, pengayaan, pertanyaan lanjutan, dan pembuatan jawaban langsung memakai `BACKUP_CHAT_BASE_URL` dan `BACKUP_CHAT_MODEL`. Isi `BACKUP_CHAT_API_KEY`, lalu restart server. Set `CHAT_PROVIDER=openrouter` untuk memakai OpenRouter sebagai jalur utama dan beralih ke router cadangan saat chat terkena HTTP 429. Router cadangan tidak aktif saat `OPENROUTER_ZDR=1`. Embedding dan reranking tetap memakai OpenRouter.

| Variabel | Model default |
|---|---|
| `OPENROUTER_CHAT_MODEL` | `openai/gpt-5.4` |
| `OPENROUTER_EMBED_MODEL` | `qwen/qwen3-embedding-8b` |
| `OPENROUTER_RERANK_MODEL` | `cohere/rerank-5-pro` |

Server memeriksa `OPENROUTER_EMBED_MODEL` setiap dua detik. Saat model berubah, server membangun ulang indeks untuk strategi aktif di latar belakang dan chat menunggu hingga indeks siap (HTTP 503 sementara). Indeks yang belum tersedia juga dibuat saat startup, asalkan `python rag.py chunk` sudah dijalankan. Status `starting`, `building`, `ready`, atau `failed` tersedia di `/health` setelah login. Jika rebuild gagal, perbaiki penyebabnya lalu mulai ulang server untuk mencoba kembali. Gunakan satu worker dan jangan jalankan build CLI bersamaan dengan build otomatis. Jika `OPENROUTER_EMBED_MODEL` ditetapkan di shell sebelum startup, nilainya didahulukan dari `.env` dan tidak berubah saat file diedit.

Setelah mengganti model chat atau reranker, mulai ulang aplikasi. Untuk memperkaya ulang chunk dengan LLM baru, jalankan `python rag.py index contextual` saat server berhenti. Pilih model chat yang mendukung keluaran JSON serta model embedding dan reranker yang mendukung endpoint masing-masing di OpenRouter.

Untuk mengaktifkan strategi lama bagi permintaan API yang tidak mengirim `arm`, mulai server dengan strategi eksplisit, misalnya:

```sh
RAG_STRATEGY=hybrid .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Gunakan `.venv/bin/python -m uvicorn` agar server memakai dependensi proyek, termasuk FAISS, meskipun Conda `base` juga aktif.

Atur `RAG_PASSWORD` juga sebelum menjalankan server. Username default `researcher`, dapat diganti dengan `RAG_USER`. Untuk akses dari VPS, gunakan SSH tunnel atau reverse proxy HTTPS. Jangan membuka port HTTP Basic langsung ke internet.

Untuk inspeksi teknis lewat HTTP Basic, gunakan `GET /api/inspect/embedding`, `GET /api/inspect/sources`, atau `GET /api/inspect/config`.

Untuk pipeline lama dengan pengayaan, mulai server dengan `RAG_STRATEGY=contextual`. Build pertama melakukan hingga satu panggilan pengayaan per chunk yang belum ada di cache, lalu embedding secara batch. Saat embedding berubah, pengayaan yang sudah tersimpan digunakan kembali. Panggilan API menggunakan kredit OpenRouter. `OPENROUTER_ZDR=1` mengharuskan rute ZDR dan menolak pengumpulan data; panggilan akan gagal jika tidak ada rute yang cocok. Gunakan hanya teks yang boleh diproses oleh penyedia.

API privat melalui HTTP Basic: `POST /api/chat` dengan JSON `{"question":"Pertanyaan Anda","mode":"mandiri"}`. Untuk `"mode":"lanjutan"`, kirim `"history"` sebagai daftar hingga enam pertanyaan terdahulu, dari terlama ke terbaru. Mode mandiri mengabaikan riwayat. Respons memuat jawaban, status, ID chunk yang ditemukan dan lokasi sitasi. Kode memvalidasi ID sitasi; dukungan substantif tetap perlu dinilai.

## Evaluasi penelitian

API evaluasi privat membaca `Dataset_Nodul_Paru_v1.1/3_QA/rilis/qa_full_150_release.jsonl`. Gunakan `GET /api/qa` untuk daftar soal dan `POST /api/qa/{qa_id}/test` dengan JSON `{"language":"id"}` atau `{"language":"en"}` untuk menguji satu soal dalam mode mandiri. Respons memuat hasil model dan acuan untuk dibandingkan. Label, bukti, dan jawaban acuan tidak menjadi input model saat tes, dan file QA tidak masuk indeks.

Siapkan JSONL soal independen. Tiap baris berisi `id`, `split` (`dev`/`test`), `language` (`id`/`en`), `question`, dan `evidence` (daftar `{doc,start,end,quote}`; kosong jika di luar cakupan). `doc` adalah nama berkas tanpa `.txt`; `start` dan `end` merujuk ke rentang baris kutipan di file korpus. Simpan `gold_key_facts` dan `expected_behavior` untuk penilaian jawaban terpisah. Jangan kirim label tersebut ke chatbot.

```sh
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy dense
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy hybrid
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy rerank
python evaluate.py pertanyaan-baru.jsonl --split dev --strategy contextual --generate
```

Tiga strategi pertama memakai indeks `raw`; strategi `contextual` memakai indeks terpisah dari chunk yang sama. Evaluator menghitung Evidence Recall@5 dan All-evidence@5 per bahasa. `--generate` menambahkan jawaban dan waktu per soal untuk audit manual fakta, perilaku, dan sitasi. Bekukan konfigurasi sebelum memakai `--split test`.

"""Generasi batch 200 A/B0/B dengan retrieval lokal."""
import argparse
import json
import os
import platform
import random
import re
import resource
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np
import onnxruntime as ort
from rank_bm25 import BM25Okapi
from tokenizers import Tokenizer

if __package__:
    from .engine import (ANSWER_TOKENS, ROOT, MODEL, OPTIONS, SYSTEM, BLIND_SYSTEM, answer_input,
                         corpus, digest, enriched, generate, messages, model_digest, page_contexts)
    from .freeze200 import ARMS, load_batch, sha
else:
    from engine import (ANSWER_TOKENS, ROOT, MODEL, OPTIONS, SYSTEM, BLIND_SYSTEM, answer_input,
                        corpus, digest, enriched, generate, messages, model_digest, page_contexts)
    from freeze200 import ARMS, load_batch, sha


class Encoder:
    def __init__(self, name, artifact):
        folder = ROOT / ".models" / name
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tok.enable_truncation(max_length=512)
        self.tok.enable_padding(pad_id=self.tok.token_to_id("<pad>"), pad_token="<pad>")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(folder / artifact), opts, providers=["CPUExecutionProvider"])

    def forward(self, texts):
        enc = self.tok.encode_batch(texts)
        mask = np.array([row.attention_mask for row in enc], dtype=np.int64)
        feed = {"input_ids": np.array([row.ids for row in enc], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.array([row.type_ids for row in enc], dtype=np.int64)}
        output = self.session.run(None, {i.name: feed[i.name] for i in self.session.get_inputs()})[0]
        return output, mask

    def embed(self, texts):
        batches = []
        for i in range(0, len(texts), 4):
            output, mask = self.forward(texts[i:i+4])
            pooled = (output * mask[:, :, None]).sum(1) / mask.sum(1)[:, None]
            batches.append((pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).astype("float32"))
        return np.vstack(batches)


def tokenize(text):
    return re.findall(r"\w+|[<>≤≥]", text.casefold())


def raw_representation(chunk):
    return f"{chunk['doc']} p.{chunk['page']}\n{chunk['text']}"


def retrieval_models():
    return Encoder("e5", "model.onnx"), Encoder("rerank", "model_qint8_arm64.onnx")


class Index:
    def __init__(self, chunks, representations, embedder):
        self.chunks = chunks
        self.embedder = embedder
        key = digest(json.dumps(["614241f622f53c4eeff9890bdc4f31cfecc418b3", "pool-v1",
                                 ort.__version__, representations], ensure_ascii=False))
        folder = ROOT / "work/index"
        folder.mkdir(exist_ok=True)
        path = folder / (key + ".faiss")
        if path.exists():
            self.dense = faiss.read_index(str(path))
        else:
            vectors = embedder.embed(["passage: " + s for s in representations])
            self.dense = faiss.IndexFlatIP(vectors.shape[1])
            self.dense.add(vectors)
            faiss.write_index(self.dense, str(path))
        self.sparse = BM25Okapi([tokenize(s) for s in representations])

    def search(self, question, ranker):
        k = min(20, len(self.chunks))
        _, dense = self.dense.search(self.embedder.embed(["query: " + question]), k)
        scores = self.sparse.get_scores(tokenize(question))
        sparse = [int(i) for i in np.argsort(-scores, kind="stable")[:k] if scores[i] > 0]
        fusion = Counter()
        for ranking in (dense[0].tolist(), sparse):
            for position, i in enumerate(ranking, 1):
                fusion[i] += 1 / (60 + position)
        candidates = sorted(fusion, key=lambda i: (-fusion[i], i))[:k]
        rescored = []
        for start in range(0, len(candidates), 2):
            ids = candidates[start:start+2]
            logits, _ = ranker.forward([(question, self.chunks[i]["text"]) for i in ids])
            rescored.extend(zip(ids, logits.reshape(-1).tolist()))
        best = sorted(rescored, key=lambda pair: -pair[1])[:5]
        return ([{"id": self.chunks[i]["id"], "text": self.chunks[i]["text"]} for i, _ in best],
                dict(dense=[self.chunks[i]["id"] for i in dense[0]], bm25=[self.chunks[i]["id"] for i in sparse],
                     rrf=[self.chunks[i]["id"] for i in candidates],
                     rerank=[(self.chunks[i]["id"], score) for i, score in rescored]))


def schedule(questions, arms):
    rng = random.Random(OPTIONS["seed"])
    items = list(questions)
    rng.shuffle(items)
    jobs = []
    for i, q in enumerate(items):
        order = arms[i % len(arms):] + arms[:i % len(arms)]
        jobs.extend((a, q) for a in order)
    return jobs


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--batch200", type=Path, required=True, help="CSV rilis beku 200 soal")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--model")
    cli.add_argument("--provider", choices=["ollama", "api"], default="ollama")
    cli.add_argument("--resume-missing-from", type=Path, help="Lewati penugasan yang telah tercatat pada run sebelumnya")
    cli.add_argument("--reuse-rag-from", type=Path, help="Salin respons B0/B dari run kompatibel dan jalankan A saja")
    cli.add_argument("--enrich-workers", choices=[1, 2, 3], type=int, default=1)
    args = cli.parse_args()
    if args.reuse_rag_from and args.resume_missing_from:
        cli.error("Pilih satu sumber lanjutan")
    if args.provider == "api":
        for key in ("BACKUP_CHAT_BASE_URL", "BACKUP_CHAT_MODEL", "BACKUP_CHAT_API_KEY"):
            if not os.getenv(key):
                cli.error(f"{key} belum diatur")
        args.model = args.model or os.environ["BACKUP_CHAT_MODEL"]
    else:
        args.model = args.model or MODEL
    questions = load_batch(args.batch200)
    blind = set(questions[0]) == {'id', 'pertanyaan'}
    if blind and args.reuse_rag_from:
        cli.error('Rilis tanpa acuan harus menggunakan jawaban baru')
    chunks = corpus()
    rev = (model_digest(args.model) if args.provider == "ollama" else
           "api-alias:" + digest(os.environ["BACKUP_CHAT_BASE_URL"] + "|" + args.model))
    pages = page_contexts()
    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(mode="Batch200_draf", provider=args.provider, model=args.model, revision=rev, options=OPTIONS,
                arms=ARMS, started_utc=datetime.now(timezone.utc).isoformat(), enrich_workers=args.enrich_workers,
                system=BLIND_SYSTEM if blind else SYSTEM, chunks=len(chunks), platform=platform.platform(),
                corpus_hash=digest(json.dumps(chunks, ensure_ascii=False)),
                questions_hash=digest(json.dumps(questions, ensure_ascii=False)), index_seconds={})
    jobs = schedule(questions, ARMS)
    meta["prompt_A"] = "shared_blind_question" if blind else "user_only_without_source_prefix"
    meta.update(batch_sha256=sha(args.batch200), max_tokens_diminta=ANSWER_TOKENS,
                verifikasi="ditunda", model_embedding="intfloat/multilingual-e5-small",
                reranker="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", rrf_k=60, kandidat=20, top_k=5)
    if args.resume_missing_from:
        prev = json.loads((args.resume_missing_from / "run.json").read_text())
        if any(prev.get(k) != meta[k] for k in (
                 "mode", "arms", "provider", "model", "revision", "system", "prompt_A", "questions_hash", "corpus_hash", "options")):
            raise ValueError("Pemulihan memerlukan kondisi dan konfigurasi batch identik")
        records = [json.loads(s) for s in (args.resume_missing_from / "responses.jsonl").read_text().splitlines()]
        existing = {(r["arm"], r["id"]) for r in records}
        if len(existing) != len(records) or existing - {(a, q["id"]) for a, q in jobs}:
            raise ValueError("Penugasan lama tidak cocok")
        jobs = [(a, q) for a, q in jobs if (a, q["id"]) not in existing]
        meta["continued_from"] = args.resume_missing_from.name
    meta["assignments"] = [(a, q["id"]) for a, q in jobs]
    inherited = []
    if args.reuse_rag_from:
        if __package__:
            from .audit200 import audit
        else:
            from audit200 import audit
        audit([args.reuse_rag_from])
        previous = json.loads((args.reuse_rag_from / "run.json").read_text())
        if any(meta[k] != previous[k] for k in ("batch_sha256", "corpus_hash", "revision", "model", "provider", "system", "options", "max_tokens_diminta")):
            raise ValueError("Konfigurasi asal B0/B tidak cocok")
        inherited = [r for r in map(json.loads, (args.reuse_rag_from / "responses.jsonl").read_text().splitlines())
                     if r["arm"] in ("B0", "B")]
        jobs = [(a, q) for a, q in jobs if a == "A"]
        meta["reuse_rag_from"] = args.reuse_rag_from.name
        meta["inherited_rows"] = len(inherited)
    def save_meta():
        meta["peak_rss_process_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        (args.out / "run.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    save_meta()
    needs_index = {arm for arm, _ in jobs} & {"B0", "B"}
    if needs_index:
        enc, rank = retrieval_models()
    bases = [raw_representation(c) for c in chunks]
    indexes = {}
    for arm in ARMS:
        if arm in needs_index:
            before = time.perf_counter()
            texts = bases
            if arm == "B":
                with ThreadPoolExecutor(max_workers=args.enrich_workers) as pool:
                    texts = []
                    # Hentikan penjadwalan bila satu batch gagal, pertahankan cache sukses.
                    for start in range(0, len(chunks), args.enrich_workers):
                        batch = chunks[start:start+args.enrich_workers]
                        intros = pool.map(lambda c: enriched(c, pages, args.model, rev, args.provider), batch)
                        texts.extend(i + "\n" + b for i, b in zip(intros, bases[start:start+len(batch)]))
            indexes[arm] = Index(chunks, texts, enc)
            meta["index_seconds"][arm] = time.perf_counter() - before
    with (args.out / "responses.jsonl").open("x") as out:
        for row in inherited:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        out.flush()
        for arm, q in jobs:
            index = indexes.get(arm)
            question = q["pertanyaan"]
            row = dict(id=q["id"], arm=arm, question=question)
            try:
                t = time.perf_counter()
                contexts, trace = index.search(question, rank) if index else ([], {})
                row.update(trace=trace, contexts=contexts, retrieval_seconds=time.perf_counter()-t)
                system, prompt = answer_input(arm, question, contexts, blind)
                if blind and index:
                    row['retrieval_query'] = question
                if blind or arm == "A":
                    row["messages"] = messages(system, prompt)
                row["prompt"] = prompt
                result = generate(args.model, system, prompt, ANSWER_TOKENS, args.provider)
                row.update(result)
                if (result["prompt_eval_count"] or 0) >= OPTIONS["num_ctx"] - ANSWER_TOKENS:
                    raise ValueError("Prompt mendekati batas; konteks aktual tidak terjamin")
                row.update(status="ok")
            except (ValueError, OSError, RuntimeError) as exc:
                row.update(status="gagal_teknis", error=str(exc))
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
    meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
    records = [json.loads(s) for s in (args.out / "responses.jsonl").read_text().splitlines()]
    if len(records) != len(meta["assignments"]) or {(r["arm"], r["id"]) for r in records} != set(map(tuple, meta["assignments"])):
        raise ValueError("Arsip penugasan batch tidak lengkap")
    meta["status_teknis"] = {a: dict(Counter(r["status"] for r in records if r["arm"] == a)) for a in ARMS}
    save_meta()


if __name__ == "__main__":
    main()

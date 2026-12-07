"""Smoke tanpa kunci atau run Dev setelah review. Retrieval selalu lokal."""
import argparse
import json
import os
import platform
import re
import resource
import sys
import time
from collections import Counter
from pathlib import Path

import faiss
import numpy as np
import onnxruntime as ort
from rank_bm25 import BM25Okapi
from tokenizers import Tokenizer

from engine import ROOT, MODEL, OPTIONS, SYSTEM, corpus, digest, enriched, generate, model_digest, page_contexts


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


def reviewed_questions(path):
    rows = json.loads(path.read_text())
    for q in rows:
        if q.get("split") != "Dev" or q.get("status") != "terima" or not q.get("penelaah"):
            raise ValueError(f"Item belum terverifikasi untuk Dev: {q.get('id')}")
        if q.get("oracle") and (q["tipe"] == "E1" or any(not e.get("id") or not e.get("text")
                                                         for e in q["oracle"])):
            raise ValueError("Oracle harus berupa potongan asli dengan lokasi, hanya untuk soal berbukti")
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Daftar Dev kosong atau ID ganda")
    return rows


def main():
    cli = argparse.ArgumentParser()
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument("--smoke", action="store_true")
    choice.add_argument("--dev", type=Path, help="JSON rilis Dev hasil telaah")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--model")
    cli.add_argument("--provider", choices=["ollama", "api"], default="ollama")
    args = cli.parse_args()
    if args.provider == "api":
        for key in ("BACKUP_CHAT_BASE_URL", "BACKUP_CHAT_MODEL", "BACKUP_CHAT_API_KEY"):
            if not os.getenv(key):
                cli.error(f"{key} belum diatur")
        args.model = args.model or os.environ["BACKUP_CHAT_MODEL"]
    else:
        args.model = args.model or MODEL
    questions = ([{"id": "SMOKE", "pertanyaan": "Pedoman apa yang membahas skrining dengan LDCT?"}]
                 if args.smoke else reviewed_questions(args.dev))
    chunks = corpus(args.smoke)
    rev = (model_digest(args.model) if args.provider == "ollama" else
           "api-alias:" + digest(os.environ["BACKUP_CHAT_BASE_URL"] + "|" + args.model))
    pages = page_contexts()
    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(mode="smoke" if args.smoke else "Dev", provider=args.provider, model=args.model, revision=rev, options=OPTIONS,
                system=SYSTEM, chunks=len(chunks), platform=platform.platform(),
                corpus_hash=digest(json.dumps(chunks, ensure_ascii=False)),
                questions_hash=digest(json.dumps(questions, ensure_ascii=False)), index_seconds={})
    def save_meta():
        meta["peak_rss_process_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        (args.out / "run.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    save_meta()
    enc = Encoder("e5", "model.onnx")
    rank = Encoder("rerank", "model_qint8_arm64.onnx")
    bases = [f"{c['doc']} p.{c['page']}\n{c['text']}" for c in chunks]
    with (args.out / "responses.jsonl").open("x") as out:
        for arm in ("A", "B0", "B", "C"):
            index = None
            if arm in ("B0", "B"):
                before = time.perf_counter()
                texts = bases if arm == "B0" else [enriched(c, pages, args.model, rev, args.provider) + "\n" + base
                                                   for c, base in zip(chunks, bases)]
                index = Index(chunks, texts, enc)
                meta["index_seconds"][arm] = time.perf_counter() - before
            for q in questions:
                if arm == "C" and not q.get("oracle"):
                    continue
                question = q["pertanyaan"]
                row = dict(id=q["id"], arm=arm, question=question)
                try:
                    t = time.perf_counter()
                    contexts, trace = index.search(question, rank) if index else (q.get("oracle", []) if arm == "C" else [], {})
                    row.update(trace=trace, contexts=contexts, retrieval_seconds=time.perf_counter()-t)
                    prompt = "\n\n".join([f"[{c['id']}] {c['text']}" for c in contexts] + ["Pertanyaan: " + question])
                    row["prompt"] = prompt
                    result = generate(args.model, SYSTEM, prompt, 200, args.provider)
                    if (result["prompt_eval_count"] or 0) >= OPTIONS["num_ctx"] - 200:
                        raise ValueError("Prompt mendekati batas; konteks aktual tidak terjamin")
                    row.update(status="ok", **result)
                except (ValueError, OSError, RuntimeError) as exc:
                    row.update(status="gagal_teknis", error=str(exc))
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
    save_meta()


if __name__ == "__main__":
    main()

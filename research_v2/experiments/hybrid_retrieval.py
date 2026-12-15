"""Retriever lokal; adaptasi implementasi penelitian awal, cache dan korpus v2 terisolasi."""
import json
import re
from collections import Counter
from hashlib import sha256

import faiss
import numpy as np
import onnxruntime as ort
from rank_bm25 import BM25Okapi
from tokenizers import Tokenizer

from common import ROOT


def digest(text):
    return sha256(text.encode()).hexdigest()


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



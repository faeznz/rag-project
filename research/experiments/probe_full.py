"""Uji B0 seluruh korpus pada satu kueri teknis, tanpa benchmark atau generator."""
import argparse
import json
import resource
import sys
import time
from pathlib import Path

import onnxruntime
from engine import corpus
from run import Encoder, Index


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    items = corpus()
    t = time.perf_counter()
    enc = Encoder("e5", "model.onnx")
    rank = Encoder("rerank", "model_qint8_arm64.onnx")
    idx = Index(items, [f"{c['doc']} p.{c['page']}\n{c['text']}" for c in items], enc)
    built = time.perf_counter()
    q = "Bagaimana pedoman membedakan konteks skrining dengan konteks temuan insidental?"
    ctx, trace = idx.search(q, rank)
    out = dict(mode="probe_B0_bukan_Dev", chunks=len(items), query=q, trace=trace,
               top=[c["id"] for c in ctx], setup_and_index_seconds=built-t,
               query_seconds=time.perf_counter()-built, onnxruntime=onnxruntime.__version__,
               peak_rss_process_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024))
    with args.out.open("x") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()

"""Audit berkas keluaran batch lengkap, tanpa menilai isi klinis."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from engine import BLIND_SYSTEM, corpus, direct_question, messages
from freeze200 import ARMS, BASE, BLIND, load_batch, sha


def batch_path(run):
    meta = json.loads((run / 'run.json').read_text())
    return (BLIND if meta.get('prompt_A') == 'shared_blind_question' else BASE) / 'soal.csv'


def audit(runs):
    path = batch_path(runs[0])
    qs = {q["id"]: q["pertanyaan"] for q in load_batch(path)}
    chunks = {c["id"]: c["text"] for c in corpus()}
    expected = {(qid, a) for qid in qs for a in ARMS}
    statuses = {a: Counter() for a in ARMS}
    usage = {a: Counter() for a in ARMS}
    actual, snapshots = set(), []
    for i, run in enumerate(runs):
        meta = json.loads((run / "run.json").read_text())
        blind = meta.get('prompt_A') == 'shared_blind_question'
        if blind and (meta.get('reuse_rag_from') or meta['system'] != BLIND_SYSTEM):
            raise ValueError('Run tanpa acuan menggunakan konfigurasi yang keliru')
        if (meta.get("batch_sha256") != sha(path) or meta.get("arms") != ARMS or
                (i == len(runs)-1 and not meta.get("finished_utc"))):
            raise ValueError(f"Run belum selesai atau bukan rilis yang dimaksud: {run}")
        snapshots.append([meta[k] for k in ("corpus_hash", "provider", "revision", "system", "options")] + [meta.get("prompt_A")])
        if snapshots[-1] != snapshots[0]:
            raise ValueError("Konfigurasi antar-run tidak sama")
        for line in (run / "responses.jsonl").read_text().splitlines():
            r = json.loads(line)
            key = r["id"], r["arm"]
            if key in actual or key not in expected or r["question"] != qs[key[0]]:
                raise ValueError(f"Penugasan ganda/berbeda: {key}")
            actual.add(key)
            arm = key[1]
            direct = arm == "A" and meta.get("prompt_A") == "user_only_without_source_prefix"
            if direct and (r.get("messages") != [{"role": "user", "content": direct_question(qs[key[0]])}]
                           or r.get("contexts") != []):
                raise ValueError(f"A harus hanya berisi satu pesan pertanyaan: {key}")
            if r["status"] not in ("ok", "gagal_teknis"):
                raise ValueError(f"Status asing: {key}")
            statuses[arm][r["status"]] += 1
            if r["status"] == "ok":
                ctx = r["contexts"]
                if (arm == "A" and ctx) or (arm != "A" and not 1 <= len(ctx) <= 5):
                    raise ValueError(f"Konteks tidak sesuai: {key}")
                if any(chunks[c["id"]] != c["text"] for c in ctx):
                    raise ValueError(f"Teks bukan potongan asli: {key}")
                prompt = qs[key[0]] if blind and arm == 'A' else direct_question(qs[key[0]]) if direct else "\n\n".join(
                    [f"[{c['id']}] {c['text']}" for c in ctx] + ["Pertanyaan: " + qs[key[0]]])
                if blind and (r.get('messages') != messages(None if arm == 'A' else BLIND_SYSTEM, prompt)
                              or (arm != 'A' and r.get('retrieval_query') != qs[key[0]])):
                    raise ValueError(f"Pesan atau kueri tidak sesuai rilis tanpa acuan: {key}")
                if prompt != r["prompt"] or not r["response"].strip():
                    raise ValueError(f"Prompt atau isi respons tidak sesuai: {key}")
            for k in ("prompt_eval_count", "eval_count"):
                if isinstance(r.get(k), int):
                    usage[arm][k] += r[k]
    if expected != actual:
        raise ValueError(f"{len(expected-actual)} penugasan tidak tersimpan")
    return dict(pertanyaan=len(qs), penugasan=len(actual), status_teknis=statuses,
                token_dilaporkan=usage, verifikasi_klinis="belum_dilakukan")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("runs", type=Path, nargs="+")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--csv", type=Path, help="Ringkasan jawaban per soal untuk skenario A langsung")
    args = cli.parse_args()
    result = json.dumps(audit(args.runs), indent=2) + "\n"
    if args.csv:
        blind = batch_path(args.runs[0]).parent == BLIND
        if not blind and not all(json.loads((p / "run.json").read_text()).get("prompt_A") == "user_only_without_source_prefix" for p in args.runs):
            cli.error("Ekspor ini khusus skenario A langsung")
        rows = {(r["id"], r["arm"]): r for p in args.runs
                for r in map(json.loads, (p / "responses.jsonl").read_text().splitlines())}
        with args.csv.open("x", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", *(["pertanyaan"] if blind else ["pertanyaan_A", "pertanyaan_B0_B"]), "status_generasi", "jawaban_A", "jawaban_B0", "jawaban_B"])
            for q in load_batch(batch_path(args.runs[0])):
                answers = [rows[q["id"], a] for a in ARMS]
                failed = [r["arm"] for r in answers if r["status"] != "ok"]
                w.writerow([q["id"], *([] if blind else [direct_question(q["pertanyaan"])]), q["pertanyaan"],
                            "gagal: " + ",".join(failed) if failed else "lengkap",
                            *[r.get("response", "") for r in answers]])
    if args.out:
        with args.out.open("x") as f:
            f.write(result)
    print(result)

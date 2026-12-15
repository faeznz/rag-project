"""Tambahkan B0 pada salinan run beku A/B. Jalankan satu proses per direktori."""
import argparse
from collections import Counter
import hashlib
import json
import os
import random
import re
import shutil
import time

from common import DATA, ROOT, WORK, MODELS, dumps, lines, sha
from run import LIMIT, SYSTEM, api, audit, messages, now, release

PARENT = ROOT/"results/empat_varian_v1"
OUT = ROOT/"results/empat_varian_tiga_kondisi"
ARMS3 = ["A","B0","B"]


def check(folder, qs, complete=True):
    cfg = json.loads((folder/"config.json").read_text())
    parent_log = PARENT/"responses.jsonl"
    log = folder/"responses.jsonl"
    if (sha(parent_log) != cfg["parent_sha256"] or
            not log.read_bytes().startswith(parent_log.read_bytes())):
        raise ValueError("Catatan asli A/B berubah")
    base = audit(PARENT,qs)
    wanted = {(q["id"],m):q["pertanyaan"] for q in qs for m in MODELS}
    seen = set()
    chunks = {c["id"]:c["text"] for c in lines(WORK/"chunks.jsonl")}
    contexts = json.loads((folder/"contexts_B0.json").read_text())
    counts = base["per_model"]
    for m in MODELS:
        counts[m]["B0"] = Counter()
    for r in lines(log)[base["penugasan"]:]:
        k = (r["id"],r["model"])
        if k not in wanted or k in seen or r["arm"]!="B0" or r["question"]!=wanted[k]:
            raise ValueError(f"Penugasan B0 tidak sesuai: {k}")
        ctx, trace = contexts[k[0]]
        if (len({c["id"] for c in ctx})!=5 or any(chunks.get(c["id"])!=c["text"] for c in ctx)
                or r["contexts"]!=ctx or r["trace"]!=trace or r["messages"]!=messages("B0",wanted[k],ctx)):
            raise ValueError(f"Bukti/prompt B0 tidak sesuai: {k}")
        if r["status"] not in ("ok","gagal_teknis") or (r["status"]=="ok" and not r["response"].strip()):
            raise ValueError(f"Status/isi B0 tidak sah: {k}")
        counts[k[1]]["B0"][r["status"]]+=1
        seen.add(k)
    if complete and seen!=set(wanted):
        raise ValueError("Penugasan B0 belum lengkap")
    return dict(jumlah_soal=len(qs),penugasan=base["penugasan"]+len(seen),per_model=counts)


def main(resume):
    qs = release()
    audit(PARENT,qs)
    cfg = json.loads((PARENT/"config.json").read_text())
    assert cfg["models"]==list(MODELS) and cfg["arms"]==["A","B"]
    assert cfg["system_rag"]==SYSTEM and (cfg["seed"],cfg["temperature"],cfg["max_tokens"])==(17,0,LIMIT)
    assert cfg["release"]==sha(DATA/"frozen/manifest.json")
    assert all(sha(ROOT/"experiments"/n)==h for n,h in cfg["code"].items())
    assert os.environ["BACKUP_CHAT_API_KEY"] and hashlib.sha256(os.environ["BACKUP_CHAT_BASE_URL"].encode()).hexdigest()==cfg["endpoint_hash"]
    cfg.update(arms=ARMS3, parent=PARENT.name, parent_sha256=sha(PARENT/"responses.jsonl"),
               adendum_sha256=sha(ROOT/"protocol/adendum_tiga_kondisi.md"), tambahan_sha256=sha(ROOT/"experiments/tambah_b0.py"))
    log = OUT/"responses.jsonl"
    if resume:
        if json.loads((OUT/"config.json").read_text())!=cfg:
            raise ValueError("Konfigurasi resume berbeda")
    else:
        OUT.mkdir(exist_ok=False)
        (OUT/"config.json").write_text(dumps(cfg)+"\n")
        shutil.copyfile(PARENT/"responses.jsonl",log)
    random.Random(17).shuffle(qs)
    cache = OUT/"contexts_B0.json"
    if not cache.exists():
        from retrieval import Index, raw_representation, retrieval_models
        enc,rank = retrieval_models()
        chunks = lines(WORK/"chunks.jsonl")
        idx = Index(chunks,[raw_representation(c) for c in chunks],enc)
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(dumps({q["id"]:idx.search(q["pertanyaan"],rank) for q in qs}))
        tmp.replace(cache)
    shared = json.loads(cache.read_text())
    check(OUT,qs,complete=False)
    done = {(r["id"],r["model"]) for r in lines(log) if r["arm"]=="B0"}
    with log.open("a") as out:
        for i,q in enumerate(qs):
            ctx,trace = shared[q["id"]]
            for model in MODELS[i%4:]+MODELS[:i%4]:
                if (q["id"],model) in done:
                    continue
                msg = messages("B0",q["pertanyaan"],ctx)
                row = dict(id=q["id"],model=model,arm="B0",question=q["pertanyaan"],utc=now(),
                           contexts=ctx,trace=trace,messages=msg)
                start = time.monotonic()
                try:
                    row.update(api(msg,LIMIT,model),status="ok")
                    row["citations"] = re.findall(r"\[((?:BTS|KOR):p\d+:c\d+)\]",row["response"])
                except (OSError,ValueError,KeyError,IndexError,RuntimeError) as exc:
                    row.update(status="gagal_teknis",error=str(exc))
                row["total_seconds"] = time.monotonic()-start
                out.write(dumps(row)+"\n")
                out.flush()
    result = check(OUT,qs)
    (OUT/"audit_teknis.json").write_text(dumps(result)+"\n")
    print(dumps(result))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume",action="store_true")
    main(parser.parse_args().resume)

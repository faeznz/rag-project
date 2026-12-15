"""Satu percobaan tambahan hanya untuk timeout, tanpa menimpa arsip primer."""
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from common import DATA, ROOT, dumps, lines, sha
from run_inference import LIMIT, api, now, release
from run_rag_baseline import OUT as SOURCE, check

DEST = SOURCE.with_name(SOURCE.name+"_ulang1")


def key(r):
    return r["id"],r["model"],r["arm"]


def is_timeout(r):
    return r["status"]=="gagal_teknis" and "timed out" in r.get("error","").lower()


def merged(folder, qs):
    cfg = json.loads((folder/"config.json").read_text())
    if cfg["sumber_sha256"]!=sha(SOURCE/"responses.jsonl"):
        raise ValueError("Arsip sumber berbeda")
    check(SOURCE,qs)
    rows = {key(r):r for r in lines(SOURCE/"responses.jsonl")}
    eligible = {k for k,r in rows.items() if is_timeout(r)}
    seen = set()
    for attempt in lines(folder/"ulangan.jsonl"):
        k = key(attempt)
        if k not in eligible or k in seen or attempt["messages"]!=rows[k]["messages"]:
            raise ValueError("Percobaan ulang tidak sesuai")
        seen.add(k)
        if attempt["status"]=="ok" and attempt["response"].strip():
            rows[k] = {n:v for n,v in rows[k].items() if n!="error"} | attempt
        elif attempt["status"]!="gagal_teknis":
            raise ValueError("Status ulangan tidak sah")
    if seen!=eligible:
        raise ValueError("Percobaan ulang belum lengkap")
    return rows


def one(row):
    r = {n:row[n] for n in ("id","model","arm","messages")}
    r.update(utc=now(),percobaan=2)
    start = time.monotonic()
    try:
        r.update(api(r["messages"],LIMIT,r["model"]),status="ok")
        r["citations"] = re.findall(r"\[((?:BTS|KOR):p\d+:c\d+)\]",r["response"])
    except (OSError, ValueError, KeyError, IndexError, RuntimeError) as exc:
        r.update(status="gagal_teknis",error=str(exc))
    r["total_seconds"] = time.monotonic()-start
    return r


if __name__=="__main__":
    qs = release()
    check(SOURCE,qs)
    cfg = json.loads((SOURCE/"config.json").read_text())
    assert sha(DATA/"frozen/manifest.json")==cfg["release"]
    assert sha(ROOT/"experiments/run.py")==cfg["code"]["run.py"]
    assert hashlib.sha256(os.environ["BACKUP_CHAT_BASE_URL"].encode()).hexdigest()==cfg["endpoint_hash"]
    assert os.environ["BACKUP_CHAT_API_KEY"]
    jobs = [r for r in lines(SOURCE/"responses.jsonl") if is_timeout(r)]
    if not jobs:
        raise SystemExit("Tidak ada timeout")
    DEST.mkdir(exist_ok=False)
    cfg.update(sumber_ulangan=SOURCE.name,sumber_sha256=sha(SOURCE/"responses.jsonl"))
    (DEST/"config.json").write_text(dumps(cfg)+"\n")
    with (DEST/"ulangan.jsonl").open("x") as log, ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(one,jobs):
            log.write(dumps(r)+"\n")
            log.flush()
    rows = merged(DEST,qs)
    audit = dict(penugasan=len(rows),ulangan=len(jobs),berhasil_setelah_ulangan=sum(r["status"]=="ok" for r in rows.values()),
                 detail=[{n:r[n] for n in ("id","model","arm","status")} for r in lines(DEST/"ulangan.jsonl")])
    (DEST/"audit_ulangan.json").write_text(dumps(audit)+"\n")
    print(dumps(audit))

"""Jalankan hanya rilis yang sudah dibekukan. Masukan generator terpisah dari kunci."""
import argparse
import hashlib
import json
import os
import random
import re
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from common import ARMS, DATA, MODELS, ROOT, WORK, dumps, lines, sha

SYSTEM = ("Jawab dalam bahasa Indonesia berdasarkan kutipan yang relevan. "
          "Cantumkan ID kutipan di dekat klaim. Jika bukti tidak cukup, nyatakan keterbatasannya.")
INTRO = ("Write one short English sentence describing the target passage within its page. "
         "Do not add clinical recommendations, thresholds, or an answer. Return only the sentence.")
LIMIT = 320


def now():
    return datetime.now(timezone.utc).isoformat()


def release():
    d = DATA/"frozen"
    if not (d/"manifest.json").is_file():
        raise ValueError("Belum ada rilis terverifikasi; lengkapi telaah lalu bekukan sebelum generasi.")
    lock = json.loads((d/"manifest.json").read_text())
    for name, checksum in lock["sha256"].items():
        if sha(ROOT/name) != checksum:
            raise ValueError("Berkas berubah setelah pembekuan: "+name)
    qs = json.loads((d/"soal.json").read_text())
    if len(qs) != lock["diterima"] or any(set(q) != {"id","pertanyaan"} for q in qs):
        raise ValueError("Masukan publik tidak sesuai rilis")
    return qs


def messages(arm, q, ctx):
    if arm == "A":
        if ctx:
            raise ValueError("A tidak boleh menerima konteks")
        return [{"role":"user","content":q}]
    return [{"role":"system","content":SYSTEM}, {"role":"user","content":"\n\n".join(
        [f"[{c['id']}] {c['text']}" for c in ctx]+[q])}]


def api(msg, limit, model):
    body = dict(model=model, messages=msg, temperature=0, seed=17, max_tokens=limit)
    req = urllib.request.Request(os.environ["BACKUP_CHAT_BASE_URL"].rstrip("/")+"/chat/completions",
            data=dumps(body).encode(), headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":"research-bts/2.0",
            "Authorization":"Bearer "+os.environ["BACKUP_CHAT_API_KEY"]})
    with urllib.request.urlopen(req, timeout=180) as res:
        payload = json.load(res)
    choice = payload["choices"][0]
    answer = choice["message"]["content"]
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Respons model kosong")
    return dict(response=answer, api_model=payload.get("model"), finish_reason=choice.get("finish_reason"),
                usage=payload.get("usage"))


def indexes(chunks, config):
    from retrieval import Index, raw_representation, retrieval_models
    enc, rank = retrieval_models()
    pages = {(p["doc"],p["page"]):p["text"] for p in lines(WORK/"pages.jsonl")}
    orig = [raw_representation(c) for c in chunks]
    cache = WORK/"enrichment"
    cache.mkdir(exist_ok=True)
    def augment(pair):
        c,raw = pair
        pg = pages[c["doc"],c["page"]]
        start = max(0,pg.find(c["text"][:80])-850)
        prompt = f"{c['doc']}, p.{c['page']}\nPage excerpt: {pg[start:start+2300]}\nTarget passage: {c['text']}"
        msg = [{"role":"system","content":INTRO},{"role":"user","content":prompt}]
        key = hashlib.sha256(dumps([msg,config["enricher"],config["endpoint_hash"],17,0,64]).encode()).hexdigest()
        f = cache/(key+".json")
        if not f.exists():
            value = dict(id=c["id"], messages=msg, **api(msg,64,config["enricher"]))
            tmp = f.with_suffix(".tmp")
            tmp.write_text(dumps(value))
            tmp.replace(f)
        return json.loads(f.read_text())["response"]+"\n"+raw
    augmented = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i in range(0,len(chunks),3):
            augmented.extend(pool.map(augment,zip(chunks[i:i+3],orig[i:i+3])))
    return Index(chunks,augmented,enc), rank


def audit(folder, qs):
    chunks = {c["id"]:c["text"] for c in lines(WORK/"chunks.jsonl")}
    records = lines(folder/"responses.jsonl")
    expected = {(q["id"],m,a):q["pertanyaan"] for q in qs for m in MODELS for a in ARMS}
    seen = set()
    contexts_by_id = {}
    for r in records:
        k = (r["id"],r["model"],r["arm"])
        if k not in expected or k in seen or r["question"] != expected[k]:
            raise ValueError(f"Penugasan tidak sesuai: {k}")
        seen.add(k)
        ctx = r.get("contexts",[])
        if r["status"] not in ("ok","gagal_teknis") or any(chunks.get(c["id"]) != c["text"] for c in ctx):
            raise ValueError(f"Status/konteks tidak sah: {k}")
        if r["status"] == "ok" or "messages" in r:
            if r["messages"] != messages(k[2],expected[k],ctx):
                raise ValueError(f"Prompt berubah: {k}")
        if k[2]=="B" and (len(ctx)!=5 or contexts_by_id.setdefault(k[0],ctx)!=ctx):
            raise ValueError(f"Konteks B tidak identik/lengkap: {k}")
        if r["status"] == "ok" and not r["response"].strip():
            raise ValueError(f"Isi kosong/panjang konteks keliru: {k}")
    if seen != set(expected):
        raise ValueError(f"{len(expected)-len(seen)} pasangan belum tercatat")
    return dict(jumlah_soal=len(qs), penugasan=len(seen), per_model={m:{a:dict(Counter(
        r["status"] for r in records if r["model"]==m and r["arm"]==a)) for a in ARMS} for m in MODELS})


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--name", default="utama")
    cli.add_argument("--resume", action="store_true")
    cli.add_argument("--audit", action="store_true")
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+",args.name):
        cli.error("Gunakan nama direktori sederhana")
    qs = release()
    folder = ROOT/"results"/args.name
    if args.audit:
        print(dumps(audit(folder,qs)))
        return
    for var in ("BACKUP_CHAT_API_KEY","BACKUP_CHAT_BASE_URL"):
        if not os.getenv(var):
            cli.error("Belum disetel: "+var)
    config = dict(models=list(MODELS), arms=list(ARMS), enricher=MODELS[0], endpoint_hash=hashlib.sha256(
        os.environ["BACKUP_CHAT_BASE_URL"].encode()).hexdigest(), release=sha(DATA/"frozen/manifest.json"),
        system_rag=SYSTEM, system_A=None, seed=17, temperature=0, max_tokens=LIMIT,
        code={n:sha(ROOT/"experiments"/n) for n in ("run.py","retrieval.py")})
    rng = random.Random(17)
    rng.shuffle(qs)
    jobs = []
    for i,q in enumerate(qs):
        ms = MODELS[i%4:]+MODELS[:i%4]
        for j,m in enumerate(ms):
            order = ARMS if (i//4+j)%2==0 else ARMS[::-1]
            jobs.extend((q,m,a) for a in order)
    log = folder/"responses.jsonl"
    if args.resume:
        if json.loads((folder/"config.json").read_text()) != config:
            raise ValueError("Konfigurasi pemulihan berbeda")
        existing = lines(log)
    else:
        folder.mkdir(exist_ok=False)
        (folder/"config.json").write_text(dumps(config)+"\n")
        log.touch(exist_ok=False)
        existing = []
    done = {(r["id"],r["model"],r["arm"]) for r in existing}
    if len(done)!=len(existing) or not done <= {(q["id"],m,a) for q,m,a in jobs}:
        raise ValueError("Arsip lama ganda atau tidak sesuai")
    jobs = [(q,m,a) for q,m,a in jobs if (q["id"],m,a) not in done]
    cache = folder/"contexts.json"
    if not cache.exists():
        idx,rank = indexes(lines(WORK/"chunks.jsonl"),config)
        shared = {q["id"]:idx.search(q["pertanyaan"],rank) for q in qs}
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(dumps(shared))
        tmp.replace(cache)
    shared = json.loads(cache.read_text())
    with log.open("a") as out:
        for q,model,arm in jobs:
            row = dict(id=q["id"],model=model,arm=arm,question=q["pertanyaan"],utc=now())
            start = time.monotonic()
            try:
                ctx,trace = ([],{}) if arm=="A" else shared[q["id"]]
                row.update(contexts=ctx,trace=trace,messages=messages(arm,q["pertanyaan"],ctx),
                           retrieval_seconds=time.monotonic()-start)
                row.update(api(row["messages"],LIMIT,model), status="ok")
                row["citations"] = re.findall(r"\[((?:BTS|KOR):p\d+:c\d+)\]",row["response"])
            except (OSError,ValueError,KeyError,IndexError,RuntimeError) as exc:
                row.update(status="gagal_teknis",error=str(exc))
            row["total_seconds"] = time.monotonic()-start
            out.write(dumps(row)+"\n")
            out.flush()
    (folder/"audit_teknis.json").write_text(dumps(audit(folder,qs))+"\n")


if __name__ == "__main__":
    main()

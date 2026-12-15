"""Susun lembar anonim; analisis hanya setelah anotasi dan audit teknis lengkap."""
import argparse
import json
import random
import re
import secrets
from collections import defaultdict

import numpy as np

from common import DATA, MODELS, ROOT, csvout, dumps, lines, readcsv, sha
from run_inference import audit, release

LABELS = ("bertentangan","tak_didukung","fakta_terpenuhi","abstain","penelaah","catatan_klaim")


def load(folder):
    qs = release()
    cfg = json.loads((folder/"config.json").read_text())
    if cfg["release"] != sha(DATA/"frozen/manifest.json"):
        raise ValueError("Run tidak cocok dengan rilis")
    if "sumber_ulangan" in cfg:
        from retry_failed_inference import merged
        records = merged(folder,qs)
        gold = {r["id"]:r for r in json.loads((DATA/"frozen/kunci.json").read_text())}
        return gold, records
    if cfg.get("arms")==["A","B0","B"]:
        from run_rag_baseline import check
        check(folder,qs)
    else:
        audit(folder,qs)
    gold = {r["id"]:r for r in json.loads((DATA/"frozen/kunci.json").read_text())}
    records = {(r["id"],r["model"],r["arm"]):r for r in lines(folder/"responses.jsonl")}
    return gold, records


def sheets(folder):
    gold,records = load(folder)
    out = folder/"penilaian"
    out.mkdir(exist_ok=False)
    order = [key for key,r in records.items() if r["status"]=="ok"]
    secrets.SystemRandom().shuffle(order)
    content, mapping, citations = [], [], []
    for n,(qid,model,a) in enumerate(order,1):
        code = f"R{n:04}"
        r,g = records[qid,model,a],gold[qid]
        visible = re.sub(r"\[(?:BTS|KOR):p\d+:c\d+\]","",r["response"]).strip()
        content.append(dict(kode=code,pertanyaan=r["question"],jawaban=visible,
                            acuan=g["jawaban_acuan"],fakta_wajib=g["fakta_wajib"]))
        mapping.append(dict(kode=code,id=qid,model=model,arm=a))
        if a != "A":
            citations.append(dict(kode=code,jawaban_asli=r["response"],konteks=dumps(r["contexts"]),
                                  jumlah_sitasi="",jumlah_mendukung="",klaim_perlu_sitasi="",klaim_tersitasi_benar=""))
    csvout(out/"isi.csv",content,["kode","pertanyaan","jawaban","acuan","fakta_wajib",*LABELS])
    csvout(out/"pemetaan_rahasia.csv",mapping,["kode","id","model","arm"])
    csvout(out/"sitasi.csv",citations,["kode","jawaban_asli","konteks","jumlah_sitasi","jumlah_mendukung",
                                     "klaim_perlu_sitasi","klaim_tersitasi_benar"])


def binary(v):
    if v not in ("0","1"):
        raise ValueError("Label biner wajib 0 atau 1")
    return int(v)


def paired(gold, labels, model, treatment, reference):
    group = defaultdict(list)
    for q,g in gold.items():
        t, r = (q,model,treatment), (q,model,reference)
        if t in labels and r in labels:
            group[g["keluarga"]].append(100*(labels[t]["bermasalah"]-labels[r]["bermasalah"]))
    gs = list(group.values())
    vals = [x for v in gs for x in v]
    def diff(draw):
        return sum(sum(v) for v in draw)/sum(len(v) for v in draw)
    rng = random.Random(17)
    ci = (np.percentile([diff(rng.choices(gs,k=len(gs))) for _ in range(5000)],
                        [2.5,97.5]).tolist() if len(gs)>1 else None)
    return dict(n_pasangan=len(vals),keluarga=len(gs),selisih_pp=diff(gs) if vals else None,
                **{"hanya_"+reference:vals.count(-100),"hanya_"+treatment:vals.count(100)},IK95=ci)


def analyze(folder, isi_saja=False):
    gold,records = load(folder)
    p = folder/"penilaian"
    mapping = {r["kode"]:(r["id"],r["model"],r["arm"]) for r in readcsv(p/"pemetaan_rahasia.csv")}
    labels, by_arm = {}, defaultdict(list)
    for r in readcsv(p/"isi.csv"):
        k = mapping[r["kode"]]
        g = gold[k[0]]
        if k in labels or not r["penelaah"].strip():
            raise ValueError("Label ganda/tanpa penelaah")
        wrong,extra,abst = (binary(r[n]) for n in ("bertentangan","tak_didukung","abstain"))
        if (wrong or extra) and not r["catatan_klaim"].strip():
            raise ValueError("Sertakan kutipan klaim dan alasan")
        total = len(g["fakta_wajib"].split("|"))
        covered = int(r["fakta_terpenuhi"])
        if not 0<=covered<=total:
            raise ValueError("Jumlah fakta terpenuhi di luar rentang")
        labels[k] = dict(bermasalah=int(wrong or extra),bertentangan=wrong,tak_didukung=extra,
                         kelengkapan=covered/total,abstain=abst)
        by_arm[k[1],k[2]].append(labels[k])
    if set(labels)!={k for k,r in records.items() if r["status"]=="ok"}:
        raise ValueError("Anotasi belum lengkap")
    summary = {f"{model}:{a}":
               dict(n=len(rs),n_halusinasi=sum(r["bermasalah"] for r in rs),
                    **{m:sum(r[m] for r in rs)/len(rs) for m in rs[0]})
               for (model,a),rs in by_arm.items()}
    rag_arms = sorted({arm for _,_,arm in records if arm!="A"})
    pairs = [("B","A")] + ([("B0","A"),("B","B0")] if "B0" in rag_arms else [])
    contrasts = {f"selisih_{t}_minus_{r}_per_model":{model:paired(gold,labels,model,t,r)
                 for model in MODELS} for t,r in pairs}
    result = dict(per_model_kondisi=summary,**contrasts)
    if isi_saja:
        return result
    retrieval = {}
    for a in rag_arms:
        hits = []
        for q,g in gold.items():
            ids = {c["id"] for c in records[q,MODELS[0],a]["contexts"]}
            hits.append([bool(ids.intersection(group)) for group in g["grup_bukti"]])
        retrieval[a] = dict(n=len(hits),minimal_satu=sum(any(h) for h in hits),semua_unit=sum(all(h) for h in hits))
    citations = defaultdict(lambda:[0,0,0,0])
    seen = set()
    for r in readcsv(p/"sitasi.csv"):
        key = mapping[r["kode"]]
        counts = [int(r[k]) for k in ("jumlah_mendukung","jumlah_sitasi","klaim_tersitasi_benar","klaim_perlu_sitasi")]
        if key in seen or key[2]=="A" or not 0<=counts[0]<=counts[1] or not 0<=counts[2]<=counts[3]:
            raise ValueError("Anotasi sitasi tidak sah")
        seen.add(key)
        for i,v in enumerate(counts):
            citations[f"{key[1]}:{key[2]}"][i] += v
    if seen!={k for k in labels if k[2]!="A"}:
        raise ValueError("Audit sitasi belum lengkap")
    return dict(**result,retrieval_top5=retrieval,
                sitasi={a:dict(benar=n,total=t,klaim_tercakup=c,klaim_memerlukan=d) for a,(n,t,c,d) in citations.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action",choices=("lembar","analisis-isi","analisis"))
    cli.add_argument("--name",default="utama")
    args = cli.parse_args()
    folder = ROOT/"results"/args.name
    if args.action=="lembar":
        sheets(folder)
    else:
        isi_saja = args.action=="analisis-isi"
        result = analyze(folder,isi_saja)
        with (folder/("analisis_isi.json" if isi_saja else "analisis.json")).open("x") as f:
            f.write(dumps(result)+"\n")

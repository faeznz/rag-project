"""Metrik pendamping dari anotasi teradjudikasi; NA bila penyebut nol."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from analyze import read, summarize


def boolean(value):
    if value not in ("ya", "tidak"):
        raise ValueError(f"Label belum diputuskan: {value!r}")
    return value == "ya"


def fraction(n, d):
    return {"n": n, "d": d, "rasio": n/d if d else None}


def evaluate(rows, claims, cites):
    summarize(rows, claims)  # Pasangan utama lengkap, ID klaim unik, label final.
    resp = {r["id_respons"]: r for r in rows}
    by_claim = {(c["id_respons"], c["id_klaim"]): c for c in claims}
    supported = set()
    observed = set()
    counts = defaultdict(Counter)
    for s in cites:
        rid, cid, sid = s["id_respons"], s["id_klaim"], s["id_sitasi"]
        pair = rid, cid
        if pair not in by_claim or not sid or (rid, cid, sid) in observed:
            raise ValueError("Pasangan klaim–sitasi tidak dikenal atau ganda")
        observed.add((rid, cid, sid))
        loc, entails = boolean(s["lokasi_valid"]), boolean(s["mendukung_klaim"])
        z = counts[rid]
        z.update(pasangan=1, sitasi_benar=int(loc and entails))
        if loc and entails:
            supported.add(pair)
    for pair, c in by_claim.items():
        rid = pair[0]
        z = counts[rid]
        z.update(klaim=1, bermasalah=int(c["label_korpus"] != "didukung"))
        if resp[rid]["kondisi"] != "A":
            z.update(grounded=int(boolean(c["dukungan_konteks"])), dinilai_grounded=1)
            if boolean(c["perlu_sitasi"]):
                z.update(wajib_sitasi=1, tercakup=int(pair in supported))
    for r in rows:
        z = counts[r["id_respons"]]
        ok = r["status_teknis"] == "ok"
        if r["status_teknis"] not in ("ok", "gagal_teknis") or (not ok and z["klaim"]):
            raise ValueError("Status teknis dan klaim tidak konsisten")
        if r["tipe"] == "E1":
            if r["kondisi"] == "C":
                raise ValueError("E1 tidak memiliki oracle")
            z.update(e1=1, abstain_tepat=int(ok and r["perilaku"] == "abstain" and not z["bermasalah"]))
            continue
        total, hit = int(r["fakta_wajib"]), int(r["fakta_terpenuhi"])
        if total < 1 or not 0 <= hit <= total or (not ok and hit):
            raise ValueError("Jumlah fakta tidak sah")
        z.update(answerable=1, fakta=total, terpenuhi=hit,
                 sukses=int(ok and hit == total and z["klaim"] > 0 and not z["bermasalah"]),
                 abstain_keliru=int(ok and r["perilaku"] == "abstain"))
        if r["tipe"] == "E2":
            z.update(e2=1, koreksi=int(ok and r["perilaku"] == "koreksi" and hit == total and not z["bermasalah"]))
        if r["kondisi"] in ("B0", "B"):
            total, top, prompt = [int(r[k]) for k in ("bukti_wajib", "bukti_ditemukan_top5", "bukti_dalam_prompt")]
            if not (total > 0 and 0 <= prompt <= top <= total):
                raise ValueError("Jumlah unit bukti tidak konsisten")
            z.update(unit=total, top=top, prompt=prompt, soal_retrieval=1,
                     all_top=int(top == total), all_prompt=int(prompt == total))
    oracle_ids = {r["id_soal"] for r in rows if r["kondisi"] == "C"}
    if (sum(r["kondisi"] == "C" for r in rows) != len(oracle_ids)
            or oracle_ids - {r["id_soal"] for r in rows if r["kondisi"] == "B"}):
        raise ValueError("Penugasan C ganda atau tidak memiliki pasangan")
    metrics = {"kelengkapan": ("terpenuhi", "fakta"), "berhasil": ("sukses", "answerable"),
               "groundedness": ("grounded", "dinilai_grounded"), "akurasi_sitasi": ("sitasi_benar", "pasangan"),
               "cakupan_sitasi": ("tercakup", "wajib_sitasi"), "abstain_E1": ("abstain_tepat", "e1"),
               "abstain_keliru": ("abstain_keliru", "answerable"), "koreksi_E2_lengkap": ("koreksi", "e2"),
               "recall_top5": ("top", "unit"), "recall_prompt": ("prompt", "unit"),
               "semua_bukti_top5": ("all_top", "soal_retrieval"), "semua_bukti_prompt": ("all_prompt", "soal_retrieval")}
    out = {}
    for name, subset in (("seluruh", rows), ("subset_C", [r for r in rows if r["id_soal"] in oracle_ids])):
        arms = defaultdict(Counter)
        for r in subset:
            arms[r["kondisi"]].update(counts[r["id_respons"]])
        out[name] = {a: {m: fraction(z[n], z[d]) for m, (n, d) in metrics.items()} for a, z in arms.items()}
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for label in ("respons", "klaim", "sitasi"):
        cli.add_argument(label, type=Path)
    args = cli.parse_args()
    print(json.dumps(evaluate(read(args.respons), read(args.klaim), read(args.sitasi)), indent=2))

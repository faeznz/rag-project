"""Estimasi hasil utama dari anotasi manusia final (bukan juri otomatis)."""
import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ARMS = ("A", "B0", "B")
LABELS = ("didukung", "bertentangan", "tak_didukung")


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def ratio(n, d):
    return n / d if d else None


def summarize(responses, claims):
    ids = {r["id_respons"] for r in responses}
    if not ids or len(ids) != len(responses):
        raise ValueError("Diperlukan anotasi respons final dengan ID unik.")
    labels = defaultdict(Counter)
    seen = set()
    for c in claims:
        key = c["id_respons"], c["id_klaim"]
        if key in seen or key[0] not in ids or c["label_korpus"] not in LABELS:
            raise ValueError(f"Klaim tak sah/belum diadjudikasi: {key}")
        seen.add(key)
        labels[key[0]][c["label_korpus"]] += 1
    groups = defaultdict(dict)
    family = {}
    item_types = {}
    for r in responses:
        a, q, fam = r["kondisi"], r["id_soal"], r["keluarga"]
        if a not in (*ARMS, "C") or not fam or not q:
            raise ValueError("Kondisi/soal/keluarga tidak sah")
        if a == "C":
            continue  # Analisis C terpisah menurut subset yang ditetapkan.
        if (a in groups[q] or family.setdefault(q, fam) != fam
                or item_types.setdefault(q, r["tipe"]) != r["tipe"]):
            raise ValueError(f"Duplikat atau metadata pasangan berbeda: {q}")
        counts = labels[r["id_respons"]]
        n = sum(counts.values())
        bad = counts["bertentangan"] + counts["tak_didukung"]
        ok = r["status_teknis"] == "ok"
        if r["status_teknis"] not in ("ok", "gagal_teknis") or (not ok and n):
            raise ValueError(f"Status teknis tidak konsisten: {q}/{a}")
        z = Counter(soal=1, gagal_teknis=int(not ok))
        if r["tipe"] == "E1":
            z.update(E1=1, abstain_E1=int(ok and r["perilaku"] == "abstain" and bad == 0))
        else:
            total, hit = int(r["fakta_wajib"]), int(r["fakta_terpenuhi"])
            if total < 1 or not 0 <= hit <= total:
                raise ValueError(f"Jumlah fakta tidak sah: {q}/{a}")
            z.update(terjawab=1, lengkap_benar=int(ok and hit == total and n > 0 and not bad),
                     klaim=n, bertentangan=counts["bertentangan"], tak_didukung=counts["tak_didukung"],
                     tanpa_klaim=int(ok and not n), abstain_keliru=int(ok and r["perilaku"] == "abstain"))
        groups[q][a] = z
    families = defaultdict(lambda: defaultdict(Counter))
    for q, arms in groups.items():
        if set(arms) != set(ARMS):
            raise ValueError(f"Pasangan belum lengkap: {q}")
        for a, z in arms.items():
            families[family[q]][a].update(z)
    if not families:
        raise ValueError("Tidak ada pasangan A/B0/B.")
    return list(families.values())


def metrics(z):
    return dict(klaim_bermasalah=ratio(z["bertentangan"] + z["tak_didukung"], z["klaim"]),
                lengkap_benar=ratio(z["lengkap_benar"], z["terjawab"]))


def aggregate(groups):
    totals = {a: Counter() for a in ARMS}
    for g in groups:
        for a in ARMS:
            totals[a].update(g[a])
    return totals


def contrast(totals):
    m = {a: metrics(z) for a, z in totals.items()}
    return {f"B-{a}:{k}": None if None in (m["B"][k], v) else 100*(m["B"][k]-v)
            for a in ("A", "B0") for k, v in m[a].items()}


def analyze(groups, reps=5000):
    rng = random.Random(17)
    totals = aggregate(groups)
    diff = contrast(totals)
    draws = defaultdict(list)
    for _ in range(reps):
        for k, v in contrast(aggregate(rng.choices(groups, k=len(groups)))).items():
            if v is not None:
                draws[k].append(v)
    def percentile(xs, fraction):
        pos = (len(xs)-1)*fraction
        i = int(pos)
        return xs[i] + (xs[min(i+1, len(xs)-1)]-xs[i])*(pos-i)
    result = {}
    for k, v in diff.items():
        xs = sorted(draws[k])
        result[k] = dict(estimasi_pp=v, interval_95_pp=[percentile(xs, f) for f in (.025, .975)] if xs else None,
                         replikasi_tak_terdefinisi=reps-len(xs))
    return dict(keluarga=len(groups), jumlah=totals, proporsi={a: metrics(z) for a, z in totals.items()},
                kontras=result, replikasi=reps, seed=17)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("respons", type=Path)
    cli.add_argument("klaim", type=Path)
    args = cli.parse_args()
    print(json.dumps(analyze(summarize(read(args.respons), read(args.klaim))), indent=2))

"""Ringkasan Bab IV dari run terarsip tanpa memberi label klinis pada respons."""
from collections import defaultdict
from statistics import median

from common import csvout
from evaluate_responses import load


def summarize(folder):
    gold, records = load(folder)  # Periksa rilis beku, pasangan, pesan dan identitas konteks.
    by_model = defaultdict(lambda: {"A": {}, "B": {}})
    for (qid, model, arm), row in records.items():
        if row["status"] == "ok":
            by_model[model][arm][qid] = row
    result = []
    for model, arms in sorted(by_model.items()):
        paired = arms["A"].keys() & arms["B"].keys()
        valid = any_gold = all_gold = 0
        for qid, row in arms["B"].items():
            cited = set(row["citations"]) & {c["id"] for c in row["contexts"]}
            hits = [bool(cited.intersection(unit)) for unit in gold[qid]["grup_bukti"]]
            valid += bool(cited)
            any_gold += any(hits)
            all_gold += bool(hits) and all(hits)
        result.append(dict(model=model, n_pasangan=len(paired), n_B=len(arms["B"]),
                           **{f"median_kata_{a}": median(len(arms[a][q]["response"].split()) for q in paired)
                              if paired else None for a in ("A","B")},
                           B_sitasi_ada_di_konteks=valid, B_sitasi_minimal_satu_grup=any_gold,
                           B_sitasi_seluruh_grup=all_gold))
    return result


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    rows = summarize(args.folder)
    csvout(args.csv, rows, list(rows[0]))

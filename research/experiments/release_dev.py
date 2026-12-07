"""Gabungkan hasil kerja manusia, bukan jawaban usulan AI, untuk pilot Dev."""
import argparse
import csv
import json
from pathlib import Path

from engine import ROOT


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--oracle", type=Path, help="JSON: ID soal → daftar {id, text} dari PDF yang telah diperiksa")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    base = ROOT / "data/benchmark"
    drafts = {q["id"]: q for q in rows(base / "dev_kunci_draf.csv")}
    reviews = rows(args.review)
    if len(reviews) != len(drafts) or {r["id"] for r in reviews} != drafts.keys():
        parser.error("Review harus memuat setiap ID Dev tepat sekali.")
    oracle = json.loads(args.oracle.read_text()) if args.oracle else {}
    accepted = []
    for r in reviews:
        if r["keputusan"] == "gugur" and r["alasan"].strip() and r["penelaah"].strip():
            continue
        required = ("jawaban_mandiri", "bukti_mandiri_atau_pemeriksaan_cakupan", "pertanyaan_final",
                    "jawaban_final", "fakta_wajib_final", "bukti_final_dan_alternatif", "penelaah", "tanggal")
        if r["keputusan"] != "terima" or any(not r[k].strip() for k in required):
            parser.error(f"{r['id']}: menunggu telaah lengkap (revisi harus diperiksa kembali).")
        d = drafts[r["id"]]
        accepted.append(dict(id=r["id"], split="Dev", status="terima", pertanyaan=r["pertanyaan_final"],
                             penelaah=r["penelaah"], tipe=d["tipe"], keluarga=d["keluarga"],
                             oracle=oracle.get(r["id"], [])))
    if not accepted or set(oracle) - {r["id"] for r in accepted if r["tipe"] != "E1"}:
        parser.error("Tidak ada soal diterima atau subset oracle tidak sah.")
    with args.out.open("x") as f:
        json.dump(accepted, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()

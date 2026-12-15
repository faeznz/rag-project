"""Menyiapkan telaah mandiri dan membekukan keputusan manusia yang lengkap."""
import argparse
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path

from common import DATA, WORK, csvout, dumps, lines, protected, readcsv, sha

FIELDS = ["id", "pertanyaan", "tipe", "keluarga", "keputusan", "alasan", "jawaban_acuan",
          "fakta_wajib", "lokasi_pdf", "grup_bukti", "penelaah", "tanggal"]
TARGET = 50


def drafts():
    rows = []
    for s in (DATA/"bahan_penyusun.txt").read_text().splitlines():
        if not s.strip() or s.startswith("# Draf "):
            continue
        if s.startswith("# "):
            family, evidence = s[2:].split("|")
        else:
            kind, question, draft = s.split("|")
            rows.append(dict(id=f"N{len(rows)+1:03}", pertanyaan=question, tipe=kind,
                             keluarga=family, lokasi_kandidat=evidence, pokok_draf_AI=draft))
    if len(rows) != 200 or len({r["pertanyaan"].casefold() for r in rows}) != len(rows):
        raise ValueError("Draf harus memuat 200 pertanyaan berbeda")
    bank = {r["id"]:r for r in rows}
    ids = (DATA/"seleksi_50.txt").read_text().splitlines()
    if len(ids) != TARGET or len(set(ids)) != TARGET or any(i not in bank or bank[i]["tipe"] == "abstain" for i in ids):
        raise ValueError("Seleksi utama harus memuat tepat 50 ID berbeda dari bank soal berbukti")
    return [bank[i] for i in ids]


def stage():
    rows = drafts()
    csvout(DATA/"telaah.csv", [{k:r[k] for k in FIELDS[:4]} for r in rows], FIELDS)
    print(f"{len(rows)} draf, {len(set(r['keluarga'] for r in rows))} kelompok usulan", Counter(r["tipe"] for r in rows))


def freeze():
    if (DATA/"frozen").exists():
        raise ValueError("Rilis sudah ada")
    rows = readcsv(DATA/"telaah.csv")
    if [r["id"] for r in rows] != [r["id"] for r in drafts()]:
        raise ValueError("Semua ID draf harus diputuskan")
    ids = {r["id"] for r in lines(WORK/"chunks.jsonl")}
    qs, gold = [], []
    for r in rows:
        if r["keputusan"] not in {"terima","gugur"} or not r["penelaah"].strip() or not r["alasan"].strip():
            raise ValueError(f"{r['id']}: telaah manusia belum lengkap")
        date.fromisoformat(r["tanggal"])
        if r["keputusan"] == "gugur":
            continue
        for k in ("keluarga","pertanyaan","tipe","jawaban_acuan","fakta_wajib","lokasi_pdf","grup_bukti"):
            if not r[k].strip():
                raise ValueError(f"{r['id']}: {k} kosong")
        groups = [] if r["grup_bukti"] == "NA" else [v.split("|") for v in r["grup_bukti"].split(";")]
        if r["tipe"] not in {"batas","kasus","sintesis","fakta"}:
            raise ValueError("Rilis utama hanya menerima soal berbukti")
        if not groups:
            raise ValueError("Soal berbukti memerlukan grup bukti")
        if any(chunk not in ids and chunk != "TIDAK_TERINDEKS" for g in groups for chunk in g):
            raise ValueError(f"{r['id']}: ID chunk tidak dikenal")
        qs.append({k:r[k].strip() for k in ("id","pertanyaan")})
        gold.append(dict(r, grup_bukti=groups))
    if len(qs) != TARGET or len({re.sub(r"\W+"," ",q["pertanyaan"].casefold()).strip() for q in qs}) != TARGET:
        raise ValueError("Rilis memerlukan 50 soal berbeda yang diterima setelah telaah")
    with TemporaryDirectory(dir=DATA) as tmp:
        d = Path(tmp)/"frozen"
        d.mkdir()
        for name, data in (("soal",qs),("kunci",gold)):
            (d/f"{name}.json").write_text(dumps(data)+"\n")
        lock = dict(utc=datetime.now(timezone.utc).isoformat(), diterima=len(qs), gugur=len(rows)-len(qs),
                    sha256={**protected(), **{f"data/frozen/{n}.json":sha(d/f"{n}.json") for n in ("soal","kunci")}})
        (d/"manifest.json").write_text(dumps(lock)+"\n")
        d.rename(DATA/"frozen")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=("stage","freeze"))
    args = cli.parse_args()
    (stage if args.action == "stage" else freeze)()

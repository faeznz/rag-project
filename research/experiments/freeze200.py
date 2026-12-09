"""Periksa rilis beku 200 pertanyaan sebelum generasi atau audit."""
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "data/batch200"
ARMS = ["A", "B0", "B"]
BLIND = BASE.with_name('batch200_v3')


def check_blind(rows):
    for q in rows:
        if set(q) != {'id', 'pertanyaan'} or re.search(
            r'acuan\s*:|lung[\s-]*rads|fleischner|\b(?:bts|acr|esti|fle)(?:\d+[a-z]?)?\b|kelima (?:pdf|dokumen)|pedoman ini',
            q['pertanyaan'], re.I):
            raise ValueError(f"Petunjuk sumber/metadata pada {q['id']}")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(rows, blind=False):
    if len(rows) != 200 or {q["id"] for q in rows} != {f"Q{i:03}" for i in range(1, 201)}:
        raise ValueError("Harus tepat 200 ID unik Q001–Q200")
    forms = set()
    for q in rows:
        if not q["pertanyaan"].strip() or (not blind and (not q["keluarga"].strip() or q["status"] != "draf_belum_diverifikasi")):
            raise ValueError(f"Item tidak sah: {q['id']}")
        norm = re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", q["pertanyaan"]).casefold()).strip()
        if norm in forms:
            raise ValueError("Duplikat: " + q["id"])
        forms.add(norm)


def load_batch(path):
    manifest = json.loads(path.with_name("freeze.json").read_text())
    if sha(path) != manifest["sha256_soal"] or manifest["arms"] != ARMS:
        raise ValueError("Soal atau kondisi berbeda dari rilis beku")
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    blind = manifest.get('format') == 'blind_v3'
    if blind:
        check_blind(rows)
    validate(rows, blind)
    return rows


if __name__ == "__main__":
    print(f"{len(load_batch(BASE / 'soal.csv'))} pertanyaan; hash rilis sesuai.")

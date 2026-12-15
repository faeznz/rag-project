import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, WORK = ROOT / "data", ROOT / "work"
ARMS = ("A", "B")
MODELS = ("cx/gpt-6-luna", "cx/gpt-6.1-terra", "cx/gpt-6-sol", "cx/gpt-6-astra")
DOCS = {"BTS": "bts2015.pdf", "KOR": "bts2015_koreksi.pdf"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dumps(x):
    return json.dumps(x, ensure_ascii=False)


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def readcsv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def csvout(path, rows, fields):
    with path.open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def protected():
    files = [ROOT / "knowledge" / name for name in DOCS.values()]
    files += [WORK / n for n in ("pages.jsonl", "chunks.jsonl")]
    files += [ROOT / "protocol/rubrik.md", ROOT / "report/BAB_III.md",
               DATA / "manifest.json", DATA / "bahan_penyusun.txt", DATA / "seleksi_50.txt", DATA / "telaah.csv",
               DATA / "telaah_terisi.csv", DATA / "pemetaan_bukti.csv"]
    return {str(p.relative_to(ROOT)): sha(p) for p in files}

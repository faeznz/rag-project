"""Bangun satu input privat dan notebook Kaggle dari rilis eksperimen, tanpa akses jaringan."""
import argparse
import ast
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUN = ROOT / "results/empat_varian_tiga_kondisi"
FINAL = ROOT / "results/empat_varian_tiga_kondisi_ulang1"
MODELS = {f"cx/gpt-6-{name}" for name in ("luna", "sol", "astra")}
SLUG = "bts-gpt6-rag"
DATA = "bts-gpt6-rag-arsip"


def load(path):
    return json.loads(path.read_text())


def jsonl(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write(path, obj, indent=None):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=indent) + "\n")


def select(row, *keys):
    return {k: row[k] for k in keys}


def raw_previews(documents):
    """Ambil cuplikan per halaman dari PDF asli, bukan dari teks yang sudah bersih."""
    import fitz

    previews = []
    for doc in documents:
        with fitz.open(ROOT / "knowledge" / doc["file"]) as pdf:
            for n, page in enumerate(pdf, 1):
                for block in page.get_text("blocks"):
                    if block[6] == 0 and block[4].strip():
                        previews.append(dict(doc=doc["doc"], page=n, text=block[4][:400]))
                        break
    return previews


def bundle():
    sys.path.insert(0, str(ROOT / "experiments"))
    try:
        from prepare_evaluation_dataset import drafts
    finally:
        sys.path.pop(0)

    frozen = ROOT / "data/frozen"
    lock = load(frozen / "manifest.json")
    for name, checksum in lock["sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Rilis berubah: {name}")
    attempts = []
    for path in [RUN / "responses.jsonl", FINAL / "ulangan.jsonl"]:
        for r in jsonl(path):
            if r["model"] in MODELS:
                attempts.append(dict(**select(r, "id", "model", "arm", "status"),
                                     ulangan=path.name == "ulangan.jsonl",
                                     response=r.get("response", "")))
    mapping = [r for r in rows(FINAL / "penilaian/pemetaan_rahasia.csv") if r["model"] in MODELS]
    codes = {r["kode"] for r in mapping}
    judged = [r for r in rows(FINAL / "penilaian_ai_v2/label_anonim.csv") if r["kode"] in codes]
    assert len(mapping) == len(codes) == len(judged) == 450
    chunks = jsonl(ROOT / "work/chunks.jsonl")
    intros = [load(p) for p in (ROOT / "work/enrichment").glob("*.json")]
    enrichment = {r["id"]: r["response"] for r in intros}
    assert len(enrichment) == len(chunks) == 366 and set(enrichment) == {c["id"] for c in chunks}
    documents = load(ROOT / "data/manifest.json")
    questions = load(frozen / "soal.json")
    selected_drafts = drafts()
    assert {r["id"] for r in selected_drafts} == {r["id"] for r in questions}
    return dict(format="bts-gpt6-rag/v2", documents=documents,
                 pages=jsonl(ROOT / "work/pages.jsonl"), raw_previews=raw_previews(documents),
                 chunks=chunks, intros=enrichment, drafts=selected_drafts,
                 questions=questions,
                keys=[select(r, "id", "pertanyaan", "tipe", "keluarga", "jawaban_acuan", "fakta_wajib",
                             "lokasi_pdf", "grup_bukti") for r in load(frozen / "kunci.json")],
                contexts={"B0": load(RUN / "contexts_B0.json"),
                          "B": load(ROOT / "results/empat_varian_v1/contexts.json")},
                attempts=attempts, labels=judged, mapping=mapping,
                system=load(RUN / "config.json")["system_rag"],
                release_sha256=hashlib.sha256((frozen / "manifest.json").read_bytes()).hexdigest())


def notebook():
    """Bagian #[source] mengambil definisi asli, agar algoritme tidak menyimpang."""
    blocks = re.split(r"^# %% (md|py)\n", (HERE / "notebook.cells").read_text(), flags=re.M)
    cells = []
    for kind, body in zip(blocks[1::2], blocks[2::2]):
        def expand(match):
            filename, symbol = match.groups()
            source = (ROOT / "experiments" / filename).read_text()
            node = next(n for n in ast.parse(source).body if getattr(n, "name", None) == symbol)
            return ast.get_source_segment(source, node)
        body = re.sub(r"^# source: ([\w.]+) (\w+)$", expand, body.strip(), flags=re.M)
        cell = dict(cell_type="markdown" if kind == "md" else "code", metadata={},
                    id=hashlib.sha256(body.encode()).hexdigest()[:12], source=body.splitlines(True))
        if kind == "py":
            compile(body, "<cell>", "exec")
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)
    return dict(nbformat=4, nbformat_minor=5, cells=cells,
                metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                          "language_info": {"name": "python"}})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", help="Username Kaggle untuk metadata unggah privat")
    parser.add_argument("--execute", action="store_true", help="Simpan output Run All lokal di notebook")
    args = parser.parse_args()
    k, d = HERE / "kernel", HERE / "dataset"
    for directory in [k, d]:
        directory.mkdir(exist_ok=True)
    nb = notebook()
    write(d / "arsip_bts_gpt6.json", bundle())
    if args.execute:
        import nbformat
        from nbclient import NotebookClient

        document = nbformat.reads(json.dumps(nb), as_version=4)
        executed = NotebookClient(document, timeout=180, record_timing=False,
                                  resources={"metadata": {"path": str(k)}}).execute(
            env={**os.environ, "MPLBACKEND": "module://matplotlib_inline.backend_inline"}
        )
        nb = json.loads(nbformat.writes(executed))
    write(k / "evaluasi_rag.ipynb", nb, 1)
    if args.owner:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", args.owner):
            parser.error("Username Kaggle tidak valid")
        did = f"{args.owner}/{DATA}"
        write(d / "dataset-metadata.json", {"title": "BTS GPT6 RAG Arsip", "id": did,
                                            "licenses": [{"name": "other"}]}, 2)
        write(k / "kernel-metadata.json", dict(id=f"{args.owner}/{SLUG}", title="BTS GPT6 RAG",
              code_file="evaluasi_rag.ipynb", language="python", kernel_type="notebook",
              is_private=True, enable_gpu=False, enable_internet=False, dataset_sources=[did]), 2)
    print(f"Notebook: {k / 'evaluasi_rag.ipynb'}\nInput: {d / 'arsip_bts_gpt6.json'}")


if __name__ == "__main__":
    main()

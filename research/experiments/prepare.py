"""Inventaris dan ekstraksi pilot. Tidak membaca direktori benchmark."""
import csv
import hashlib
import json
import re
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
DOCS = {
    "ACR22": "lungrads2022_acr.pdf",
    "BTS15": "bts2015.pdf",
    "BTS15C": "bts2015_koreksi.pdf",
    "FLE17": "fleischner2017.pdf",
    "ESTI25": "Nodule-management-recommendation-European-Society-of-Thoracic-Imaging-2025.pdf",
}


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def extract():
    knowledge, work, data = (ROOT / d for d in ("knowledge", "work", "data"))
    if {p.name for p in knowledge.glob("*.pdf")} != set(DOCS.values()):
        raise ValueError("Daftar PDF berbeda dari korpus lima dokumen.")
    work.mkdir(exist_ok=True)
    data.mkdir(exist_ok=True)
    manifest, pages, chunks, audit = [], [], [], []
    for doc_id, name in DOCS.items():
        path = knowledge / name
        with fitz.open(path) as pdf:
            manifest.append(dict(doc=doc_id, file="knowledge/" + name, pages=len(pdf),
                                 bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            for n, page in enumerate(pdf, 1):
                blocks = [(b[5], b[:4], b[4].strip()) for b in page.get_text("blocks")
                          if b[6] == 0 and b[4].strip()]
                pages.append(dict(doc=doc_id, page=n, blocks=blocks))
                # Offset kata dalam blok + ID blok menjaga lokasi asal; urutan PDF
                # adalah baseline, bukan transkripsi semantik tabel/gambar.
                buf, refs = [], []
                def flush():
                    if buf:
                        chunks.append(dict(id=f"{doc_id}:p{n}:c{len(page_chunks)+1}",
                                           doc=doc_id, page=n, blocks=list(refs), text="\n".join(buf)))
                        page_chunks.append(1)
                    buf.clear()
                    refs.clear()
                page_chunks = []
                for bid, _, text in blocks:
                    words = text.split()
                    for start in range(0, len(words), 150):
                        part = words[start:start+150]
                        if len(" ".join(buf).split()) + len(part) > 150:
                            flush()
                        buf.append(" ".join(part))
                        refs.append([bid, start, start+len(part)])
                flush()
                # Transkripsi tabel pilot: hubungan sel gabungan berasal dari
                # koordinat PDF, bukan dari aturan atau jawaban klinis.
                if doc_id == "ACR22" and n == 1:
                    for ti, table in enumerate(page.find_tables().tables, 1):
                        grid = table.extract()
                        headers = [" ".join((c or "").split()) for c in grid[0]]
                        for ri in range(1, len(grid)):
                            row_cells = [c for c in table.rows[ri].cells if c]
                            y = (max(c[1] for c in row_cells) + min(c[3] for c in row_cells)) / 2
                            values, refs = [], []
                            for col, header in enumerate(headers):
                                for j in range(ri, -1, -1):
                                    rect = table.rows[j].cells[col]
                                    if rect and rect[1] <= y <= rect[3]:
                                        value = " ".join((grid[j][col] or "").split())
                                        values.append(f"{header}: {value}")
                                        refs.append(rect)
                                        break
                            if values:
                                chunks.append(dict(id=f"{doc_id}:p{n}:t{ti}r{ri}", doc=doc_id,
                                                   page=n, cells=refs, text="\n".join(values)))
                                page_chunks.append(1)
                raw = "\n".join(b[2] for b in blocks)
                flags = []
                if len(raw.strip()) < 100:
                    flags.append("teks_minim")
                if re.search(r"\b(table|figure)\s*\d+", raw, re.I):
                    flags.append("rujukan_tabel_gambar")
                if not raw.strip() or page.get_images():
                    flags.append("periksa_visual")
                audit.append([doc_id, n, len(raw), len(page_chunks), "|".join(flags)])
    (data / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    write_jsonl(work / "pages.jsonl", pages)
    write_jsonl(work / "chunks.jsonl", chunks)
    with (data / "audit_halaman.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dokumen", "halaman_pdf", "karakter_teks", "jumlah_chunk", "indikator_otomatis"])
        w.writerows(audit)
    print(f"PyMuPDF {fitz.VersionBind}: {len(manifest)} PDF, {len(pages)} halaman, {len(chunks)} chunk.")


if __name__ == "__main__":
    extract()

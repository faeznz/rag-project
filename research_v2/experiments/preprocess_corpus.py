"""Ekstraksi deterministik tanpa membaca soal, kunci atau keluaran model."""
import csv
import re
import unicodedata

import fitz

from common import DATA, DOCS, ROOT, WORK, dumps, sha


def text(s):
    return " ".join(unicodedata.normalize("NFKC", s).split())


def main():
    if (DATA / "frozen").exists():
        raise ValueError("Korpus sudah dibekukan")
    folder = ROOT / "knowledge"
    if {p.name for p in folder.glob("*.pdf")} != set(DOCS.values()):
        raise ValueError("Diharapkan BTS dan koreksinya saja")
    WORK.mkdir(exist_ok=True)
    manifest, pages, chunks, audit = [], [], [], []
    for doc, name in DOCS.items():
        with fitz.open(folder / name) as pdf:
            manifest.append(dict(doc=doc, file=name, sha256=sha(folder/name), pages=len(pdf)))
            for n, page in enumerate(pdf, 1):
                raw = page.get_text()
                active = doc == "KOR" or 7 <= n <= 50 or 57 <= n <= 60
                blocks = [text(b[4]) for b in page.get_text("blocks") if b[6] == 0 and text(b[4])]
                if doc == "KOR":
                    blocks = " ".join(blocks).split("Thorax 2015;70:1188. doi:")[0:1]
                # Pertahankan pemisah rekomendasi dalam teks PDF dua kolom.
                fragments = [s.strip() for b in blocks for s in re.split(r"(?=▸)", b) if s.strip()]
                source = " ".join(fragments)
                pages.append(dict(doc=doc, page=n, indexed=active, text=source))
                pagechunks = []
                if active:
                    buf = []
                    for frag in fragments:
                        words = frag.split()
                        for pos in range(0, len(words), 150):
                            part = words[pos:pos+150]
                            if len(buf) + len(part) > 150:
                                pagechunks.append(" ".join(buf))
                                buf = []
                            buf.extend(part)
                    if buf:
                        pagechunks.append(" ".join(buf))
                for j, passage in enumerate(pagechunks, 1):
                    chunks.append(dict(id=f"{doc}:p{n}:c{j}", doc=doc, page=n, text=passage))
                audit.append((doc, n, active, len(raw), len(pagechunks),
                              bool(re.search(r"\b(table|figure)\s+\d+", raw, re.I)),
                              bool(page.get_images()), "periksa_PDF" if active else "luar_indeks"))
    for name, rows in (("pages", pages), ("chunks", chunks)):
        (WORK/f"{name}.jsonl").write_text("".join(dumps(r)+"\n" for r in rows))
    (DATA/"manifest.json").write_text(dumps(manifest)+"\n")
    with (DATA/"audit_halaman.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow("dokumen halaman_pdf diindeks karakter chunk rujukan_visual gambar status".split())
        w.writerows(audit)
    print(f"{len(pages)} halaman; {len(chunks)} chunk")


if __name__ == "__main__":
    main()

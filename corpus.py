import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

CORPUS = Path(__file__).parent / 'Dataset_Nodul_Paru_v1.1/2_Korpus_Teks'
DOCUMENTS = {
    'lungrads2022_acr': 'ACR Lung-RADS v2022',
    'fleischner2017': 'Fleischner Society 2017',
    'bts2015': 'BTS 2015',
    'bts2015_koreksi': 'Koreksi BTS 2015',
    'esti2025': 'ESTI 2025',
}


@dataclass
class Block:
    page: int | None
    section: str
    kind: str
    lines: list


def blocks(doc, lines):
    page, section, kind, pending = None, '', 'text', []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        marker = re.fullmatch(r'\[PAGE (\d+)\]', line)
        heading = re.fullmatch(r'--- (.+) ---', line)
        transition = None
        if marker:
            transition = (int(marker[1]), '', 'text')
        elif doc == 'lungrads2022_acr' and line.startswith('=== '):
            transition = (2, 'Notes', 'text') if 'NOTES (page 2' in line else (1, 'Assessment table', 'table')
        elif heading:
            name = heading[1]
            new_kind = 'table' if doc == 'lungrads2022_acr' or name.startswith('TABLE ') else 'figure'
            # ESTI transcriptions are inserted together under page 10, not necessarily at their original page.
            transition = (None if doc == 'esti2025' else page, name, new_kind)
        elif doc == 'esti2025' and 'converted from the page images to structured text' in line:
            transition = (None, 'Table 1 and Figures 4–6: transcription introduction', 'table')
        elif doc == 'fleischner2017' and '(summary table, converted from the page image' in line:
            transition = (page, 'Summary table: scope and exclusions', 'table')
        elif doc == 'fleischner2017' and kind == 'table':
            if line == 'Recommendations for Managing':
                transition = (page, 'General recommendations', 'text')
            elif re.fullmatch(r'[AB]: .*NODULES', line):
                transition = (page, line[3:], 'table')
            elif re.fullmatch(r'(Single|Multiple).+:', line):
                transition = (page, f'{section.split(" / ")[0]} / {line[:-1]}', 'table')
        if transition:
            if pending:
                yield Block(page, section, kind, pending)
            page, section, kind = transition
            pending = []
            if not marker:
                pending.append((number, line))
            continue
        if not line or re.match(r'^(SOURCE:|DOCUMENT TYPE:|YEAR:|ORGANIZATION:|TOTAL PDF PAGES:|EXTRACTION NOTE:|SKIPPED BLANK PAGES:|Page \d+ of \d+$)', line):
            continue
        if page is not None or section:
            pending.append((number, line))
    if pending:
        yield Block(page, section, kind, pending)


def units(block):
    if block.kind != 'text':
        for n, text in block.lines:
            yield n, n, text
        return
    # Most source lines are PDF line wraps; only actual sentence boundaries form units.
    parts = []
    for n, line in block.lines:
        for part in re.split(r'(?<=[.!?])\s+(?=[A-Z“])', line):
            parts.append((n, part))
    sentence = []
    for n, piece in parts:
        sentence.append((n, piece))
        if re.search(r'[.!?][)”\"]?$', piece) and not re.search(r'\b(?:Fig|Dr|et al|e\.g|i\.e)\.$', piece):
            yield sentence[0][0], n, ' '.join(text for _, text in sentence)
            sentence = []
    if sentence:
        yield sentence[0][0], sentence[-1][0], ' '.join(text for _, text in sentence)


def chunk_corpus(folder=CORPUS, target=256, overlap=32):
    import tiktoken

    if not 0 <= overlap < target:
        raise ValueError('Overlap harus lebih kecil dari target token.')
    encode = tiktoken.get_encoding('o200k_base').encode_ordinary
    count = lambda text: len(encode(text))
    chunks, hashes = [], {}
    for doc, title in DOCUMENTS.items():
        file = f'{doc}.txt'
        raw = (folder / file).read_bytes()
        hashes[file] = hashlib.sha256(raw).hexdigest()
        ordinal = 0
        for block in blocks(doc, raw.decode('utf-8-sig').splitlines()):
            group = []
            separator = '\n' if block.kind != 'text' else ' '

            def join(items):
                return separator.join(item[2] for item in items)

            def emit(items):
                nonlocal ordinal
                ordinal += 1
                text = join(items)
                chunks.append(dict(id=f'{doc}-{ordinal:04d}', doc=doc, title=title, file=file,
                                   page=block.page, section=block.section, kind=block.kind, tokens=count(text),
                                   start=items[0][0], end=items[-1][1], text=text))

            for start, end, text in units(block):
                if block.kind == 'text' and count(text) > target:
                    words = re.findall(r'\S+\s*', text)
                    pieces, piece = [], ''
                    for word in words:
                        if piece and count((piece + word).rstrip()) > target:
                            pieces.append(piece.rstrip())
                            piece = ''
                        piece += word
                    if piece:
                        pieces.append(piece.rstrip())
                else:
                    pieces = [text]
                for piece in pieces:
                    item = (start, end, piece)
                    if group and count(join(group + [item])) > target:
                        emit(group)
                        tail = []
                        if block.kind == 'text':
                            for prev in reversed(group):
                                proposed = [prev] + tail
                                if count(join(proposed)) > overlap or count(join(proposed + [item])) > target:
                                    break
                                tail = proposed
                        group = tail
                    group.append(item)
            if group:
                emit(group)
        if not ordinal:
            raise ValueError(f'Tidak ada chunk yang dihasilkan dari {file}.')
    return chunks, {'sources': hashes, 'tokenizer': 'o200k_base', 'target': target, 'overlap': overlap}


def dump(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)

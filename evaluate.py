import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from rag import ARTIFACTS, Retriever, answer, dump

VARIANTS = {'dense': 'raw', 'hybrid': 'raw', 'rerank': 'raw', 'contextual': 'contextual'}


def evidence_recall(chunks, evidence):
    def normalized(text):
        return ' '.join(text.casefold().split())

    matches = [any(chunk['doc'] == ref['doc'] and chunk['start'] <= ref['start']
                   and chunk['end'] >= ref['end'] and normalized(ref['quote']) in normalized(chunk['text'])
                   for chunk in chunks) for ref in evidence]
    return mean(matches) if matches else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('cases', type=Path, help='JSONL label independen; lihat README')
    parser.add_argument('--split', choices=['dev', 'test'], required=True)
    parser.add_argument('--strategy', choices=VARIANTS, required=True)
    parser.add_argument('--generate', action='store_true', help='Panggil LLM dan ekspor jawaban untuk dinilai')
    args = parser.parse_args()
    cases = [json.loads(line) for line in args.cases.read_text(encoding='utf-8').splitlines() if line.strip()]
    cases = [case for case in cases if case['split'] == args.split]
    if not cases:
        parser.error('Tidak ada soal pada split yang dipilih.')
    retriever = Retriever(VARIANTS[args.strategy])
    by_id = {chunk['id']: chunk for chunk in retriever.chunks}
    rows = []
    for case in cases:
        start = perf_counter()
        if args.generate:
            result = answer(retriever, case['question'], args.strategy)
            ids = result['retrieved']
        else:
            ids = [c['id'] for c in retriever.search(case['question'], args.strategy)]
            result = {}
        elapsed = perf_counter() - start
        rows.append(dict(id=case['id'], language=case['language'], retrieved=ids,
                         recall=evidence_recall([by_id[i] for i in ids], case['evidence']),
                         latency_ms=round(elapsed * 1000), result=result))
    summary = {}
    for lang in sorted({row['language'] for row in rows}):
        group = [row for row in rows if row['language'] == lang]
        values = [row['recall'] for row in group if row['recall'] is not None]
        summary[lang] = {'cases': len(group), 'cases_with_evidence': len(values),
                         'EvidenceRecall@5': mean(values) if values else None,
                         'AllEvidence@5': mean(v == 1 for v in values) if values else None}
    path = ARTIFACTS / f'eval-{args.split}-{args.strategy}-{"answers" if args.generate else "retrieval"}.json'
    dump(path, {'strategy': args.strategy, 'split': args.split, 'summary': summary, 'rows': rows})
    print(json.dumps(summary, indent=2))
    print(path)


if __name__ == '__main__':
    main()

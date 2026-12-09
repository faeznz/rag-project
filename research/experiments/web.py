"""Serve one question with the Batch 200 v3 pipeline, without batch logging."""
import json
import os
import re
from threading import Lock

from .engine import (ANSWER_TOKENS, OPTIONS, ROOT, answer_input, corpus, digest,
                     enriched, generate, page_contexts)

_lock = Lock()
_indexes = {}
_models = None


class NotReady(RuntimeError):
    pass


def configuration():
    keys = ('BACKUP_CHAT_BASE_URL', 'BACKUP_CHAT_MODEL', 'BACKUP_CHAT_API_KEY')
    if missing := [key for key in keys if not os.getenv(key)]:
        raise NotReady('Atur ' + ', '.join(missing) + ' di .env lalu restart server.')
    url, model = (os.environ[key] for key in keys[:2])
    return model, 'api-alias:' + digest(url + '|' + model)


def get_index(arm, model, revision, *, prepare=False):
    global _models
    key = (arm, revision if arm == 'B' else None)
    # ponytail: satu lock untuk inisialisasi indeks lokal; pisahkan jika ada kebutuhan multi-worker.
    with _lock:
        if key not in _indexes:
            try:
                from .run import Index, raw_representation, retrieval_models
                chunks = corpus()
                texts = [raw_representation(chunk) for chunk in chunks]
                if arm == 'B':
                    pages = page_contexts()
                    try:
                        texts = [enriched(chunk, pages, model, revision, 'api', cached_only=not prepare)
                                 + '\n' + text for chunk, text in zip(chunks, texts)]
                    except FileNotFoundError as exc:
                        raise NotReady('Pengayaan metode B belum lengkap. Siapkan indeks B di server, lalu coba lagi.') from exc
                if _models is None:
                    if any(not (ROOT / '.models' / name).is_file() for name in (
                        'e5/model.onnx', 'e5/tokenizer.json', 'rerank/model_qint8_arm64.onnx', 'rerank/tokenizer.json',
                    )):
                        raise NotReady('Model ONNX belum tersedia. Jalankan research/experiments/download_models.sh.')
                    _models = retrieval_models()
                _indexes[key] = Index(chunks, texts, _models[0])
            except ModuleNotFoundError as exc:
                raise NotReady('Dependensi pencarian belum terpasang. Instal requirements.txt di server.') from exc
            except FileNotFoundError as exc:
                raise NotReady('Korpus eksperimen belum disiapkan. Jalankan research/experiments/prepare.py.') from exc
        return _indexes[key], _models[1]


def answer_question(arm, question):
    model, revision = configuration()
    contexts, sources = [], []
    if arm != 'A':
        index, ranker = get_index(arm, model, revision)
        contexts, _ = index.search(question, ranker)
    system, prompt = answer_input(arm, question, contexts)
    result = generate(model, system, prompt, ANSWER_TOKENS, 'api')
    if (result.get('prompt_eval_count') or 0) >= OPTIONS['num_ctx'] - ANSWER_TOKENS:
        raise ValueError('Prompt mendekati batas konteks.')
    text = result['response']
    if contexts:
        cited = set(re.findall(r'\[([^\[\]]+)\]', text))
        verified = cited & {context['id'] for context in contexts}
        if verified:
            files = {row['doc']: row['file'] for row in json.loads((ROOT / 'data/manifest.json').read_text())}
            sources = [dict(id=chunk['id'], title=chunk['doc'], page=chunk['page'],
                            file=files[chunk['doc']]) for chunk in index.chunks if chunk['id'] in verified]
    return dict(arm=arm, answer=text, sources=sources)


if __name__ == '__main__':
    import argparse
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description='Siapkan indeks web dari korpus penelitian.')
    parser.add_argument('--prepare', required=True, choices=('B0', 'B'))
    args = parser.parse_args()
    load_dotenv(ROOT.parent / '.env')
    try:
        get_index(args.prepare, *configuration(), prepare=True)
    except NotReady as exc:
        parser.exit(1, f'{exc}\n')
    print(f'Indeks {args.prepare} siap.')

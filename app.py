import asyncio
import json
import logging
import os
import secrets
from collections import Counter, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from itertools import count
from pathlib import Path
from random import sample
from threading import Lock
from time import monotonic
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, StringConstraints

import rag
from corpus import CORPUS, DOCUMENTS
from rag import ModelError, Retriever, answer, build, embedding_model
from research.experiments import web as research_web

log = logging.getLogger('uvicorn.error')
INDEX_POLL_SECONDS = 2
QA_FILE = CORPUS.parent / '3_QA/rilis/qa_full_150_release.jsonl'
SUGGESTION_EXAMPLES = (
    'Apa itu Lung-RADS?',
    'Kapan pedoman Fleischner digunakan?',
)
FALLBACK_SUGGESTIONS = SUGGESTION_EXAMPLES + (
    'Apa tujuan kategori Lung-RADS dalam skrining kanker paru?',
    'Apa perbedaan cakupan Lung-RADS dan pedoman Fleischner?',
    'Jenis nodul apa yang dibahas dalam pedoman Fleischner?',
    'Bagaimana pedoman Fleischner membedakan nodul solid dan subsolid?',
)


class Suggestions:
    def __init__(self):
        self.questions = FALLBACK_SUGGESTIONS
        self.refresh_after = 0.0
        self.lock = Lock()

    def choose(self):
        if monotonic() >= self.refresh_after and self.lock.acquire(blocking=False):
            try:
                if monotonic() >= self.refresh_after:
                    try:
                        self.questions = self.generate()
                    except ModelError as exc:
                        self.refresh_after = monotonic() + max(60, getattr(exc, 'retry_in', 0))
                    else:
                        self.refresh_after = monotonic() + 3600
            finally:
                self.lock.release()
        return sample(self.questions, 2)

    @staticmethod
    def generate():
        result = rag.chat(
            'Buat 8 pertanyaan pembuka pendek, beragam dan alami dalam bahasa Indonesia untuk '
            'menelusuri ACR Lung-RADS v2022 atau Fleischner Society 2017. Gunakan contoh sebagai '
            'inspirasi tanpa menyalinnya dan seimbangkan kedua topik. Jangan memberi jawaban, saran '
            'klinis, atau memakai kasus pasien. Maksimum 140 karakter per pertanyaan. '
            'Kembalikan hanya objek JSON dengan kunci questions berisi array string.',
            {'examples': SUGGESTION_EXAMPLES}, structured=True, max_tokens=700,
        )
        entries = result.get('questions') if isinstance(result, dict) else None
        if not isinstance(entries, list):
            raise ModelError('Format saran pertanyaan tidak valid.')
        unique = {}
        for item in entries[:16]:
            if isinstance(item, str):
                text = ' '.join(item.split())
                if 8 <= len(text) <= 140 and text.endswith('?'):
                    unique.setdefault(text.casefold(), text)
        if len(unique) < 4:
            raise ModelError('Saran pertanyaan valid terlalu sedikit.')
        return tuple(unique.values())


def load_or_build(variant, model, progress, activity):
    try:
        return Retriever(variant, model)
    except (OSError, RuntimeError, ValueError, KeyError):
        log.info('Membangun indeks %s dengan embedding %s.', variant, model)
        build(variant, model, progress, activity)
        return Retriever(variant, model)


async def watch_index(app, variant, stop):
    previous = None
    while not stop.is_set():
        try:
            model = embedding_model()
        except OSError:
            model = previous
        if model != previous:
            previous = model
            events = deque(maxlen=60)
            app.state.index_events = events
            app.state.index_progress = None
            app.state.index = (model, None, 'building', 'Memeriksa indeks untuk model embedding aktif…')

            def activity(message, **data):
                events.append({'id': next(app.state.index_event_sequence),
                               'at': datetime.now(timezone.utc).isoformat(), 'message': message, **data})

            activity('Memeriksa indeks yang tersimpan', model=model)

            def progress(stage, done, total):
                app.state.index_progress = {'stage': stage, 'done': done, 'total': total}
                app.state.index = (model, None, 'building', f'{stage}: {done}/{total} chunk selesai.')

            try:
                search = await asyncio.to_thread(load_or_build, variant, model, progress, activity)
            except (OSError, RuntimeError, ValueError, KeyError, ModelError) as exc:
                log.warning('Indeks %s gagal disiapkan: %s', variant, exc)
                reason = str(exc) if isinstance(exc, ModelError) else 'Periksa korpus dan log server.'
                activity(f'Pembuatan indeks gagal: {reason}')
                app.state.index = (model, None, 'failed', f'Indeks gagal disiapkan. {reason}')
            else:
                activity(f'Indeks siap: {search.index.ntotal} vektor', model=model)
                app.state.index = (model, search, 'ready', '')
        try:
            await asyncio.wait_for(stop.wait(), timeout=INDEX_POLL_SECONDS)
        except TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app):
    strategy = os.getenv('RAG_STRATEGY', 'research')
    app.state.strategy = strategy
    app.state.suggestions = Suggestions()
    app.state.index_events = deque(maxlen=60)
    app.state.index_event_sequence = count(1)
    app.state.index_progress = None
    app.state.index = (None, None, 'starting', 'Indeks sedang disiapkan. Coba lagi sebentar.')
    stop = asyncio.Event()
    task = None
    if strategy in {'dense', 'hybrid', 'rerank', 'contextual'}:
        task = asyncio.create_task(watch_index(app, 'contextual' if strategy == 'contextual' else 'raw', stop))
    elif strategy == 'research':
        app.state.index = (None, None, 'on_demand', 'Indeks penelitian dimuat saat dipakai.')
    else:
        app.state.index = (None, None, 'failed', 'RAG_STRATEGY tidak valid.')
    try:
        yield
    finally:
        stop.set()
        if task:
            await task


app = FastAPI(title='RAG Nodul Paru', docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
security = HTTPBasic()
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


def authenticate(credentials: Annotated[HTTPBasicCredentials, Depends(security)]):
    password = os.getenv('RAG_PASSWORD')
    if not password:
        raise HTTPException(503, 'RAG_PASSWORD belum diatur.')
    valid_user = secrets.compare_digest(credentials.username.encode(), os.getenv('RAG_USER', 'researcher').encode())
    valid_password = secrets.compare_digest(credentials.password.encode(), password.encode())
    if not (valid_user and valid_password):
        raise HTTPException(401, 'Akses ditolak.', headers={'WWW-Authenticate': 'Basic'})


class ChatRequest(BaseModel):
    question: Question
    arm: Literal['A', 'B0', 'B'] | None = None
    mode: Literal['mandiri', 'lanjutan'] = 'mandiri'
    history: list[Question] = Field(default_factory=list, max_length=6)


class QATestRequest(BaseModel):
    language: Literal['id', 'en']


UI_DIST = Path(__file__).with_name('ui') / 'dist'


@app.get('/', dependencies=[Depends(authenticate)], response_class=FileResponse)
def page():
    index = UI_DIST / 'index.html'
    if not index.is_file():
        raise HTTPException(503, 'Frontend belum dibangun. Jalankan npm --prefix ui run build.')
    return FileResponse(index, headers={
        'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
        'Content-Security-Policy': "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    })


@app.get('/ui/{asset}', dependencies=[Depends(authenticate)], response_class=FileResponse)
def ui_asset(asset: str):
    file = UI_DIST / 'ui' / asset
    if Path(asset).name != asset or file.suffix not in {'.js', '.css', '.otf'} or not file.is_file():
        raise HTTPException(404, 'Aset tidak ditemukan.')
    return FileResponse(file, headers={'X-Content-Type-Options': 'nosniff'})


@app.get('/health', dependencies=[Depends(authenticate)])
def health(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    model, _, state, _ = app.state.index
    return {'status': 'ok', 'index_status': state, 'embedding_model': model,
            'progress': app.state.index_progress if state == 'building' else None}


PageNumber = Annotated[int, Query(ge=1)]
PAGE_SIZE = 10


def page_rows(rows, page):
    start = (page - 1) * PAGE_SIZE
    return rows[start:start + PAGE_SIZE], len(rows)


@app.get('/api/inspect/{view}', dependencies=[Depends(authenticate)])
def inspect(view: Literal['embedding', 'sources', 'config'], response: Response,
            page: PageNumber = 1, doc: str = ''):
    response.headers['Cache-Control'] = 'no-store'
    model, search, state, detail = app.state.index
    if view == 'embedding':
        events = list(app.state.index_events.copy())
        if search is None:
            return {'state': state, 'detail': detail, 'events': events,
                    'progress': app.state.index_progress if state == 'building' else None}
        rows, total = page_rows(search.chunks, page)
        start = (page - 1) * PAGE_SIZE
        return {'state': state, 'model': search.model, 'dimension': search.index.d, 'events': events,
                'total': total, 'page_size': PAGE_SIZE,
                'rows': [{'id': chunk['id'], 'title': chunk['title'], 'section': chunk['section'],
                          'values': search.index.reconstruct(start + i)[:12].tolist()}
                         for i, chunk in enumerate(rows)]}
    try:
        corpus = rag.load(rag.ARTIFACTS / 'corpus.json')
    except (OSError, ValueError):
        corpus = None
    if view == 'config':
        manifest = corpus.get('manifest', {}) if corpus else {}
        return {'strategy': app.state.strategy, 'state': state, 'detail': detail,
                'chunks_by_doc': dict(Counter(chunk['doc'] for chunk in corpus['chunks'])) if corpus else {},
                'chat_model': rag.configured_chat_model(), 'embedding_model': model or embedding_model(),
                'rerank_model': rag.RERANK, 'enrichment_model': search.enrichment if search else None,
                'tokenizer': manifest.get('tokenizer'), 'target': manifest.get('target'),
                'overlap': manifest.get('overlap'), 'dimension': search.index.d if search else None}
    if doc and doc not in DOCUMENTS:
        raise HTTPException(404, 'Pedoman tidak ditemukan.')
    docs = [{'id': key, 'title': title} for key, title in DOCUMENTS.items()]
    if corpus is None:
        return {'documents': docs, 'rows': [], 'total': 0, 'page_size': PAGE_SIZE,
                'detail': 'Korpus belum siap. Jalankan python rag.py chunk di server.'}
    rows, total = page_rows([chunk for chunk in corpus['chunks'] if not doc or chunk['doc'] == doc], page)
    return {'documents': docs, 'rows': rows, 'total': total, 'page_size': PAGE_SIZE}


@app.get('/api/suggestions', dependencies=[Depends(authenticate)])
def suggestions(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return {'questions': app.state.suggestions.choose()}


def run_answer(question, history=()):
    strategy = app.state.strategy
    if strategy not in {'dense', 'hybrid', 'rerank', 'contextual'}:
        raise HTTPException(503, 'RAG_STRATEGY tidak valid.')
    _, search, state, detail = app.state.index
    if search is None:
        headers = {'Retry-After': str(max(1, int(INDEX_POLL_SECONDS)))} if state in {'starting', 'building'} else None
        raise HTTPException(503, detail, headers=headers)
    try:
        return answer(search, question, strategy, history)
    except ModelError as exc:
        raise HTTPException(502, str(exc)) from None


@app.post('/api/chat', dependencies=[Depends(authenticate)])
def ask(payload: ChatRequest, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    if payload.arm is not None or app.state.strategy == 'research':
        try:
            return research_web.answer_question(payload.arm or 'B0', payload.question)
        except research_web.NotReady as exc:
            raise HTTPException(503, str(exc)) from None
        except Exception as exc:
            log.warning('Chat eksperimen %s gagal (%s).', payload.arm or 'B0', type(exc).__name__)
            raise HTTPException(502, 'Metode ini gagal dijalankan. Periksa model atau aset penelitian di server, lalu coba lagi.') from None
    return run_answer(payload.question, payload.history if payload.mode == 'lanjutan' else ())


def qa_cases():
    try:
        with QA_FILE.open(encoding='utf-8-sig') as file:
            return [json.loads(line) for line in file if line.strip()]
    except (OSError, ValueError):
        raise HTTPException(503, 'Dataset QA rilis tidak bisa dibaca di server.') from None


@app.get('/api/qa', dependencies=[Depends(authenticate)])
def list_qa(response: Response, page: PageNumber = 1, split: Literal['all', 'dev', 'test'] = 'all',
            language: Literal['id', 'en'] = 'id', q: Annotated[str, Query(max_length=200)] = ''):
    response.headers['Cache-Control'] = 'no-store'
    needle = q.strip().casefold()
    matches = []
    for case in qa_cases():
        text = case['question'][language]
        if split != 'all' and case['split'] != split:
            continue
        if needle not in case['qa_id'].casefold() and needle not in text.casefold():
            continue
        matches.append({'id': case['qa_id'], 'split': case['split'], 'type': case['question_type'],
                        'question': text})
    rows, total = page_rows(matches, page)
    return {'rows': rows, 'total': total, 'page_size': PAGE_SIZE}


@app.post('/api/qa/{qa_id}/test', dependencies=[Depends(authenticate)])
def test_qa(qa_id: str, payload: QATestRequest, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    case = next((row for row in qa_cases() if row['qa_id'] == qa_id), None)
    if case is None:
        raise HTTPException(404, 'Soal QA tidak ditemukan.')
    result = run_answer(case['question'][payload.language])
    return {'result': result, 'reference': {'answer': case['gold']['answer'],
            'key_facts': case['gold']['key_facts'], 'status': case['expected_behavior'],
            'evidence': case['evidence']}}

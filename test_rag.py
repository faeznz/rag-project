import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from io import BytesIO
from threading import Event
from time import monotonic, sleep
from urllib.error import HTTPError
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import rag
from corpus import chunk_corpus
from evaluate import evidence_recall


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {'BACKUP_CHAT_API_KEY': ''}))
        self.enterContext(patch.object(rag, 'CHAT_PROVIDER', 'openrouter'))

    def test_backup_only_chat_uses_one_request_without_openrouter(self):
        with (patch.object(rag, 'CHAT_PROVIDER', 'backup'),
              patch.object(rag, 'backup_chat', return_value=('https://backup.example/v1', 'cx/gpt-6-luna')),
              patch.object(rag, 'request_api', return_value={'choices': [{'message': {'content': 'OK'}}]}) as send):
            self.assertEqual(rag.chat('system', {}), 'OK')
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.args[:2], ('chat/completions', 'cx/gpt-6-luna'))
            self.assertEqual(send.call_args.kwargs['backup_url'], 'https://backup.example/v1')

    def test_backup_recovers_from_timeout_and_labels_non_json(self):
        backup = 'https://backup.example/v1'
        with (patch.dict(os.environ, {'BACKUP_CHAT_API_KEY': 'test'}),
              patch.object(rag, 'sleep') as pause,
              patch.object(rag, 'urlopen', side_effect=[TimeoutError(), BytesIO(b'{}'), BytesIO(b'<html>')])):
            self.assertEqual(rag.request_api('chat/completions', 'test', {}, backup_url=backup), {})
            pause.assert_called_once_with(5)
            with self.assertRaisesRegex(rag.ModelError, 'Router cadangan .*bukan JSON'):
                rag.request_api('chat/completions', 'test', {}, backup_url=backup)
            pause.assert_called_once_with(5)

    def test_chat_429_routes_to_backup_with_separate_key_during_cooldown(self):
        throttle = HTTPError('https://openrouter.ai', 429, 'Too Many Requests', {'Retry-After': '180'}, None)
        ok = b'{"choices":[{"message":{"content":"Context."}}]}'
        config = {'OPENROUTER_API_KEY': 'primary-test', 'OPENROUTER_ZDR': '0',
                  'BACKUP_CHAT_API_KEY': 'backup-test', 'BACKUP_CHAT_MODEL': 'cx/gpt-6-luna',
                  'BACKUP_CHAT_BASE_URL': 'https://router.faeznz.my.id/v1'}
        with (patch.dict(os.environ, config), patch.object(rag, 'primary_chat_retry_at', 0),
              patch.object(rag, 'monotonic', return_value=100),
              patch.object(rag, 'urlopen', side_effect=[throttle, BytesIO(ok), BytesIO(ok)]) as request):
            for _ in range(2):
                self.assertEqual(rag.chat('system', {'target': 'sample'}), 'Context.')
            primary, backup, next_call = [call.args[0] for call in request.call_args_list]
            self.assertEqual(primary.get_header('Authorization'), 'Bearer primary-test')
            self.assertEqual(backup.full_url, 'https://router.faeznz.my.id/v1/chat/completions')
            self.assertEqual(backup.get_header('Authorization'), 'Bearer backup-test')
            self.assertEqual(json.loads(backup.data)['model'], 'cx/gpt-6-luna')
            self.assertEqual(next_call.full_url, backup.full_url)
            self.assertEqual(rag.primary_chat_retry_at, 280)

    def test_openrouter_429_waits_then_recovers(self):
        throttled = HTTPError('https://openrouter.ai', 429, 'Too Many Requests', {'Retry-After': '12'}, None)
        with (patch.dict(os.environ, {'OPENROUTER_API_KEY': 'test'}),
              patch.object(rag, 'urlopen', side_effect=[throttled, BytesIO(b'{"choices": []}')]),
              patch.object(rag, 'sleep') as pause):
            self.assertEqual(rag.api('chat/completions', 'test'), {'choices': []})
            pause.assert_called_once_with(12)

    def test_enrichment_truncation_then_content_parts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(rag, 'ARTIFACTS', Path(tmp)):
            rag.dump(Path(tmp) / 'corpus.json', {'chunks': [dict(id='test-0001', title='Test', doc='test',
                     page=1, section='', kind='text', text='A test passage.')]})
            with patch.object(rag, 'api', side_effect=[
                {'choices': [{'finish_reason': 'length', 'message': {'reasoning': 'internal', 'content': None}}]},
                {'choices': [{'message': {'content': [{'type': 'text', 'text': 'Context.'}]}}]},
                {'data': [{'index': 0, 'embedding': [1, 0]}]},
            ]) as api:
                self.assertEqual(rag.build('contextual'), 1)
                self.assertEqual([c.kwargs['max_tokens'] for c in api.call_args_list[:2]], [300, 1200])
            self.assertEqual(list(rag.load(Path(tmp) / 'context-cache.json').values()), ['Context.'])

    def test_corpus_structure(self):
        chunks, manifest = chunk_corpus()
        self.assertEqual(len(manifest['sources']), 5)
        self.assertEqual(len({c['id'] for c in chunks}), len(chunks))
        def locate(doc, section):
            return next(c for c in chunks if c['doc'] == doc and section in c['section'])
        self.assertEqual(locate('lungrads2022_acr', 'Lung-RADS 4A')['page'], 1)
        self.assertEqual(locate('fleischner2017', 'Single nodule, HIGH risk')['kind'], 'table')
        self.assertIsNone(locate('esti2025', 'Fig. 5')['page'])
        self.assertIsNone(locate('bts2015', 'BTS FIGURE 1')['page'])
        self.assertEqual({c['page'] for c in chunks if c['doc'] == 'bts2015_koreksi'}, {1})

    def test_suggestions_use_chat_model_and_sample_from_cached_questions(self):
        questions = [
            'Apa tujuan Lung-RADS?', 'Bagaimana kategori Lung-RADS disusun?',
            'Apa cakupan pedoman Fleischner?', 'Apa yang dibahas Fleischner tentang nodul subsolid?',
        ]
        content = json.dumps({'questions': [*questions, questions[0].upper(), None, 'Bukan pertanyaan']})
        response = {'choices': [{'message': {'content': content}}]}
        env = {'RAG_USER': 'test', 'RAG_PASSWORD': 'test-password', 'RAG_STRATEGY': 'disabled'}
        with (patch.dict(os.environ, env), patch.object(rag, 'api', return_value=response) as api,
              patch.object(app, 'sample', side_effect=[questions[:2], questions[2:]]) as choose,
              TestClient(app.app) as client):
            self.assertEqual(client.get('/api/suggestions').status_code, 401)
            for expected in (questions[:2], questions[2:]):
                result = client.get('/api/suggestions', auth=('test', 'test-password'))
                self.assertEqual(result.json(), {'questions': expected})
                self.assertEqual(result.headers['Cache-Control'], 'no-store')
            api.assert_called_once()
            self.assertEqual(api.call_args.args, ('chat/completions', rag.CHAT))
            self.assertEqual(json.loads(api.call_args.kwargs['messages'][1]['content'])['examples'],
                             list(app.SUGGESTION_EXAMPLES))
            self.assertEqual([call.args for call in choose.call_args_list], [(tuple(questions), 2)] * 2)

    def test_suggestions_fall_back_and_back_off_on_invalid_model_response(self):
        suggestions = app.Suggestions()
        with (patch.object(rag, 'chat', return_value={'questions': ['Terlalu sedikit?']}) as chat,
              patch.object(app, 'monotonic', return_value=100)):
            for _ in range(2):
                selected = suggestions.choose()
                self.assertEqual(len(set(selected)), 2)
                self.assertTrue(set(selected).issubset(app.FALLBACK_SUGGESTIONS))
            chat.assert_called_once()

    def test_lung_rads_category_overview_supplies_whole_table_to_chat(self):
        chunks, _ = chunk_corpus()
        retriever = rag.Retriever.__new__(rag.Retriever)
        retriever.chunks = chunks
        table = [chunk for chunk in chunks if chunk['doc'] == 'lungrads2022_acr' and chunk['page'] == 1]
        by_section = {chunk['section'].split(':', 1)[0]: chunk['id'] for chunk in table}
        cited = [by_section[section] for section in ('Lung-RADS 2', 'Lung-RADS 3', 'Lung-RADS 4A', 'Lung-RADS 4B')]
        reply = {'status': 'answer', 'answer': 'Ringkasan ' + ' '.join(f'[{cid}]' for cid in cited),
                 'sources': cited}
        question = 'Bagaimana Lung-RADS v2022 menggambarkan kategori temuan nodul?'
        with (patch.object(retriever, 'search') as search,
              patch.object(rag, 'chat', return_value=reply) as chat):
            result = rag.answer(retriever, question, 'hybrid')
            search.assert_not_called()
            expected = [chunk['id'] for chunk in table]
            self.assertGreater(len(expected), 5)
            self.assertEqual([chunk['id'] for chunk in chat.call_args.args[1]['excerpts']], expected)
            self.assertEqual(result['retrieved'], expected)
            self.assertEqual([chunk['id'] for chunk in result['sources']], cited)
        for targeted in (
            'Apa kriteria kategori 2 pada Lung-RADS v2022?',
            'Apa beda kategori 4A dan 4B pada Lung-RADS?',
            'Apa saja kategori Lung-RADS v1.1?',
            'Apa bedanya kategori Lung-RADS v2022 dan Fleischner?',
        ):
            with self.subTest(targeted=targeted):
                self.assertEqual(rag.lung_rads_overview(targeted, chunks), [])

    def test_qa_release_filters_and_tests_only_the_selected_question(self):
        env = {'RAG_USER': 'test', 'RAG_PASSWORD': 'test-password', 'RAG_STRATEGY': 'disabled'}
        auth = ('test', 'test-password')
        model = {'status': 'answer', 'answer': 'Jawaban simulasi', 'sources': [], 'retrieved': []}
        with (patch.dict(os.environ, env), patch.object(app, 'run_answer', return_value=model) as run,
              TestClient(app.app) as client):
            self.assertEqual(client.get('/api/qa').status_code, 401)
            self.assertEqual(client.post('/api/qa/QA-A-001/test', json={'language': 'en'}).status_code, 401)
            cases = client.get('/api/qa', auth=auth).json()
            self.assertEqual(cases['total'], 150)
            self.assertEqual(len(cases['rows']), cases['page_size'])
            self.assertEqual(client.get('/api/qa?split=dev', auth=auth).json()['total'], 30)
            filtered = client.get('/api/qa?split=test&q=qa-a-001&language=en', auth=auth).json()
            row, = filtered['rows']
            self.assertEqual(row['id'], 'QA-A-001')
            self.assertIn('nodule growth', row['question'])
            self.assertNotIn('gold', row)
            self.assertEqual(client.post('/api/qa/invalid/test', auth=auth, json={'language': 'en'}).status_code, 404)
            run.assert_not_called()
            response = client.post('/api/qa/QA-A-001/test', auth=auth, json={'language': 'en'})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['result'], model)
            self.assertEqual(response.json()['reference']['status'], 'answer')
            self.assertTrue(response.json()['reference']['evidence'])
            self.assertEqual(response.json()['reference']['key_facts'],
                             ['increase in mean diameter > 1.5 mm', 'within a 12-month interval'])
            run.assert_called_once_with(row['question'])
            with patch.object(app, 'QA_FILE', app.QA_FILE.with_name('missing.jsonl')):
                self.assertEqual(client.get('/api/qa', auth=auth).status_code, 503)

    def test_private_chat_and_both_modes_with_mock_openrouter(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(rag, 'ARTIFACTS', Path(tmp)), patch.dict(
                os.environ, {'RAG_USER': 'test', 'RAG_PASSWORD': 'test-password', 'RAG_STRATEGY': 'contextual'}):
            chunk = dict(id='bts2015_koreksi-0001', doc='bts2015_koreksi', title='Koreksi BTS 2015',
                         page=1, section='', kind='text', file='bts2015_koreksi.txt', start=7, end=8, tokens=6,
                         text='Kutipan sumber untuk pengujian.')
            rag.dump(Path(tmp) / 'corpus.json', {'chunks': [chunk]})
            env_file = Path(tmp) / '.env'
            env_file.write_text('OPENROUTER_EMBED_MODEL=embedding/first\n')
            calls = []
            embeddings = []
            rebuilding = Event()
            release = Event()

            def fake(endpoint, model, **data):
                calls.append(endpoint)
                if endpoint == 'embeddings':
                    embeddings.append(model)
                    if model == 'embedding/second' and not release.is_set():
                        rebuilding.set()
                        if not release.wait(3):
                            raise rag.ModelError('Rebuild tiruan melebihi waktu tunggu.')
                    vector = [1, 2, 3] if model == 'embedding/second' else [1, 2]
                    return {'data': [{'index': i, 'embedding': vector} for i, _ in enumerate(data['input'])]}
                if endpoint == 'rerank':
                    self.assertIn('KONTEKS SINTETIS', data['documents'][0])
                    return {'results': [{'index': 0}]}
                messages = data['messages']
                content = 'KONTEKS SINTETIS'
                if 'Rewrite' in messages[0]['content']:
                    content = 'Apa isi koreksi BTS?'
                elif 'response_format' in data:
                    self.assertNotIn('KONTEKS SINTETIS', messages[1]['content'])
                    content = json.dumps({'status': 'answer', 'answer': 'Ringkasan [bts2015_koreksi-0001]',
                                          'sources': ['bts2015_koreksi-0001']})
                return {'choices': [{'message': {'content': content}}]}

            with (patch.object(rag, 'api', side_effect=fake), patch.object(rag, 'ENV_FILE', env_file),
                  patch.object(rag, 'EMBED_OVERRIDE', None), patch.object(app, 'INDEX_POLL_SECONDS', .05),
                  TestClient(app.app) as client):
                self.assertEqual(client.get('/health').status_code, 401)
                header = {'Authorization': 'Basic ' + base64.b64encode(b'test:test-password').decode()}

                def wait_ready(model):
                    deadline = monotonic() + 3
                    while monotonic() < deadline:
                        state = client.get('/health', headers=header).json()
                        if state['index_status'] == 'ready' and state['embedding_model'] == model:
                            return
                        sleep(.01)
                    self.fail(f'Indeks tidak siap: {state}')

                wait_ready('embedding/first')
                self.assertEqual(client.get('/api/inspect/config').status_code, 401)
                config = client.get('/api/inspect/config', headers=header).json()
                self.assertEqual(config['embedding_model'], 'embedding/first')
                self.assertEqual(config['strategy'], 'contextual')
                self.assertNotIn('test-password', repr(config))
                source = client.get('/api/inspect/sources?doc=bts2015_koreksi', headers=header).json()
                self.assertEqual(source['rows'], [chunk])
                self.assertEqual(client.get('/api/inspect/sources?doc=esti2025', headers=header).json()['rows'], [])
                preview = client.get('/api/inspect/embedding', headers=header).json()
                self.assertEqual(preview['rows'][0]['id'], chunk['id'])
                self.assertAlmostEqual(preview['rows'][0]['values'][1], 2 / 5**.5)
                for mode, query in [('mandiri', 'Apa koreksinya?'), ('lanjutan', 'Apa isi koreksi BTS?')]:
                    calls.clear()
                    response = client.post('/api/chat', headers=header, json={
                        'mode': mode, 'question': 'Apa koreksinya?', 'history': ['BTS']})
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json()['query'], query)
                    self.assertEqual(response.json()['sources'][0]['page'], 1)
                    self.assertEqual(calls.count('chat/completions'), 1 if mode == 'mandiri' else 2)
                self.assertEqual(evidence_recall([chunk], [dict(doc=chunk['doc'], start=8, end=8,
                                                                quote='kutipan sumber')]), 1)
                calls.clear()
                env_file.write_text('OPENROUTER_EMBED_MODEL=embedding/second\n')
                try:
                    self.assertTrue(rebuilding.wait(3))
                    status = client.get('/health', headers=header).json()
                    self.assertEqual(status['index_status'], 'building')
                    loading = client.get('/api/inspect/embedding', headers=header).json()
                    self.assertEqual(loading['state'], 'building')
                    self.assertEqual(loading['progress'], {'stage': 'Embedding', 'done': 0, 'total': 1})
                    self.assertTrue(any(e.get('context') == 'KONTEKS SINTETIS' and e.get('chunk') == chunk['id']
                                        for e in loading['events']))
                    self.assertIn('Membuat embedding', loading['events'][-1]['message'])
                    blocked = client.post('/api/chat', headers=header, json={'question': 'Uji rebuild'})
                    self.assertEqual(blocked.status_code, 503)
                    self.assertEqual(blocked.headers['Retry-After'], '1')
                finally:
                    release.set()
                wait_ready('embedding/second')
                self.assertEqual(calls, ['embeddings'])  # Pengayaan dari cache.
                self.assertEqual(rag.load(Path(tmp) / 'contextual.json')['dimension'], 3)
                ready = client.get('/api/inspect/embedding', headers=header).json()
                self.assertEqual(ready['dimension'], 3)
                batch = next(event for event in ready['events'] if 'vectors' in event)
                self.assertEqual(batch['vectors'], [{'chunk': chunk['id'], 'values': ready['rows'][0]['values']}])
                response = client.post('/api/chat', headers=header, json={'question': 'Uji model baru'})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(embeddings[-2:], ['embedding/second', 'embedding/second'])


if __name__ == '__main__':
    unittest.main()

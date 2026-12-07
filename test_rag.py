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

import os
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app import app
from research.experiments import engine, web


class ResearchChatTest(unittest.TestCase):
    def test_each_arm_uses_v3_prompt_and_never_uses_conversation_history(self):
        question = 'Kapan pedoman digunakan?'
        chunk = {'id': 'ACR22:p1:c1', 'doc': 'ACR22', 'page': 1, 'text': 'Teks asli.'}
        index = Mock(chunks=[chunk])
        index.search.return_value = ([{'id': chunk['id'], 'text': chunk['text']}], {})
        ranker = object()
        settings = {'RAG_STRATEGY': 'research', 'RAG_USER': 'test', 'RAG_PASSWORD': 'test-password'}
        with (patch.dict(os.environ, settings), patch.object(web, 'configuration', return_value=('model', 'rev')),
              patch.object(web, 'get_index', return_value=(index, ranker)) as get_index,
              patch.object(web, 'generate', return_value={'response': 'Jawaban [ACR22:p1:c1] [palsu]'}) as generate,
              TestClient(app) as client):
            client.auth = ('test', 'test-password')
            for arm in ('A', 'B0', 'B'):
                with self.subTest(arm=arm):
                    get_index.reset_mock()
                    response = client.post('/api/chat', json={
                        'arm': arm, 'question': question, 'mode': 'lanjutan', 'history': ['Jangan ikut terkirim.'],
                    })
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()['arm'], arm)
                    if arm == 'A':
                        get_index.assert_not_called()
                        generate.assert_called_with('model', None, question, 200, 'api')
                        self.assertEqual(response.json()['sources'], [])
                    else:
                        get_index.assert_called_once_with(arm, 'model', 'rev')
                        index.search.assert_called_with(question, ranker)
                        generate.assert_called_with('model', engine.BLIND_SYSTEM,
                                                    '[ACR22:p1:c1] Teks asli.\n\nPertanyaan: ' + question, 200, 'api')
                        self.assertEqual([s['id'] for s in response.json()['sources']], ['ACR22:p1:c1'])
            self.assertEqual(client.post('/api/chat', json={'arm': 'X', 'question': question}).status_code, 422)
            get_index.side_effect = web.NotReady('Pengayaan belum siap.')
            generate.reset_mock()
            self.assertEqual(client.post('/api/chat', json={'arm': 'B', 'question': question}).status_code, 503)
            generate.assert_not_called()

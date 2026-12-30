"""Run in the server environment with FastAPI and httpx. No GPU required."""

import io
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

import tts_server as server

PATH = "/v1/audio/speech"
AUTH = {"Authorization": "Bearer demo"}
BODY = {"input": "private", "voice": "Vivian", "language": "English"}


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SOMI_TTS_TOKEN="demo"))
        self.load = self.enterContext(patch.object(server, "load_model"))
        self.generate = self.load.return_value.generate_custom_voice
        self.generate.return_value = ([np.zeros(128)], 22050)

    def test_missing_token_prevents_load(self):
        os.environ["SOMI_TTS_TOKEN"] = ""
        with self.assertRaises(RuntimeError), TestClient(server.app):
            pass
        self.load.assert_not_called()

    def test_rejects_before_validation(self):
        with TestClient(server.app) as client:
            self.assertEqual(client.post(PATH, content=b"bad").status_code, 401)
            self.assertEqual(client.post(PATH, headers={"Authorization": "Bearer wrong"}, json=BODY).status_code, 401)
            r = client.post(PATH, headers=AUTH, json={"input": "private" * 500})
            self.assertEqual(r.status_code, 422)
            self.assertNotIn("private", r.text)
            self.generate.assert_not_called()

    def test_wav(self):
        with TestClient(server.app) as client:
            r = client.post(PATH, headers=AUTH, json=BODY)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(sf.info(io.BytesIO(r.content)).samplerate, 22050)
            self.generate.assert_called_once_with(text="private", speaker="Vivian", language="English")

    def test_failure_is_generic(self):
        self.generate.side_effect = RuntimeError("private")
        with TestClient(server.app) as client:
            r = client.post(PATH, headers=AUTH, json=BODY)
            self.assertEqual(r.status_code, 500)
            self.assertNotIn("private", r.text)

    def test_gpu_work_does_not_block_authentication(self):
        started, release = Event(), Event()

        def generate(**kwargs):
            started.set()
            if not release.wait(4):
                raise RuntimeError()
            return [np.zeros(20)], 24000

        self.generate.side_effect = generate
        with TestClient(server.app) as client, ThreadPoolExecutor(2) as pool:
            first = pool.submit(client.post, PATH, headers=AUTH, json=BODY)
            try:
                self.assertTrue(started.wait(2))
                self.assertTrue(server.app.state.lock.locked())
                self.assertEqual(client.post(PATH, json=BODY).status_code, 401)
            finally:
                release.set()
            self.assertEqual(first.result().status_code, 200)

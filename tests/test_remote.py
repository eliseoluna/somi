import io
import json
import os
import unittest
from unittest.mock import patch

import httpx
import numpy as np
import soundfile as sf

from somi.tts import remote


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(url="http://127.0.0.1:8081/v1/audio/speech", voice="af_heart",
                           remote_voice="", remote_language="English")
        self.enterContext(patch.object(remote.settings, "get", side_effect=lambda _, k: self.config[k]))
        self.enterContext(patch.dict(os.environ, SOMI_TTS_TOKEN="synthetic"))
        client = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.client = self.enterContext(patch.object(remote.httpx, "Client", return_value=client))
        self.requests = []
        audio = io.BytesIO()
        sf.write(audio, np.zeros(100), 22050, format="WAV")
        self.audio = audio.getvalue()
        self.status = 200

    def respond(self, request):
        self.requests.append(request)
        return httpx.Response(self.status, content=self.audio)

    def test_authenticated_request_reads_actual_rate(self):
        self.config.update(remote_voice="Vivian", remote_language="Chinese")
        self.assertEqual(remote.synthesize("test"), (self.audio, 22050))
        request, = self.requests
        self.assertEqual(request.headers["authorization"], "Bearer synthetic")
        self.assertEqual(json.loads(request.content),
                         {"input": "test", "voice": "Vivian", "language": "Chinese"})
        self.assertFalse(self.client.call_args.kwargs["follow_redirects"])
        self.assertFalse(self.client.call_args.kwargs["trust_env"])

    def test_old_config_defaults_to_serena(self):
        remote.synthesize("test")
        self.assertEqual(json.loads(self.requests[0].content)["voice"], "Serena")

    def test_custom_voice(self):
        self.config.update(voice="Vivian", url="https://speech.invalid/v1/audio/speech")
        remote.synthesize("test")
        self.assertEqual(json.loads(self.requests[0].content)["voice"], "Vivian")

    def test_insecure_remote_and_missing_token_never_send_text(self):
        for url in ("http://speech.invalid", "http://localhost.example", "https://user@host"):
            self.config["url"] = url
            with self.assertRaises(ValueError):
                remote.synthesize("test")
        self.config["url"] = "http://localhost:8081"
        os.environ["SOMI_TTS_TOKEN"] = ""
        with self.assertRaises(ValueError):
            remote.synthesize("test")
        self.client.assert_not_called()

    def test_invalid_audio(self):
        self.audio = b"bad"
        with self.assertRaises(sf.SoundFileError):
            remote.synthesize("test")

    def test_unauthorized(self):
        self.status = 401
        with self.assertRaises(httpx.HTTPStatusError):
            remote.synthesize("test")

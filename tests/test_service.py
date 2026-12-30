import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
import psutil

from somi import service


class ServiceTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir="."))
        self.path = Path(root) / "config" / "server.pid"
        self.enterContext(patch.object(service, "PIDFILE", self.path))
        self.config = dict(backend="desktop", base_url="http://127.0.0.1:8080/v1",
                           llama_server_bin="llama-server", model_path="test.gguf", context="8192")
        self.enterContext(patch.object(service.settings, "get", side_effect=lambda _, k: self.config[k]))
        self.request = self.enterContext(patch.object(service.httpx, "get"))
        self.spawn = self.enterContext(patch.object(service.psutil, "Popen"))
        self.find = self.enterContext(patch.object(service.psutil, "Process"))
        self.proc = self.spawn.return_value
        self.proc.pid = 98765
        self.proc.create_time.return_value = 100.5
        self.proc.exe.return_value = "/bin/llama-server"
        self.proc.cmdline.return_value = ["llama-server", "-m", "test.gguf", "--host",
                                          "127.0.0.1", "--port", "8080", "-c", "8192"]
        self.proc.poll.return_value = None
        self.find.return_value = self.proc

    def test_health(self):
        for code, payload, healthy in [
            (200, {"data": [{"id": "row-1"}]}, True),
            (201, {"data": [{"id": "row-2"}]}, False),
            (500, {"data": [{"id": "row-3"}]}, False),
            (200, [{"id": "row-3"}], False),
            (200, {"data": {"id": "row-4"}}, False),
            (200, {"data": [{"id": 7}]}, False),
            (200, {"data": [{"id": ""}]}, False),
            (200, {"data": []}, False),
        ]:
            self.request.return_value = httpx.Response(code, json=payload)
            self.assertEqual(service.is_running(), healthy)
        self.request.return_value = httpx.Response(200, content=b"bad")
        self.assertFalse(service.is_running())
        self.request.side_effect = httpx.ConnectError("offline")
        self.assertFalse(service.is_running())

    def test_no_remote_management(self):
        for backend, url in [("api", "http://localhost:8080"), ("desktop", "http://remote.invalid")]:
            self.config.update(backend=backend, base_url=url)
            with self.assertRaises(ValueError):
                service.start()
        self.request.assert_not_called()
        self.spawn.assert_not_called()

    def start(self):
        with patch.object(service, "is_running", side_effect=[False, True]):
            service.start()

    @patch.dict("os.environ", SOMI_TTS_TOKEN="synthetic", DEEPSEEK_API_KEY="synthetic")
    def test_managed_lifecycle(self):
        self.start()
        self.assertNotIn("SOMI_TTS_TOKEN", self.spawn.call_args.kwargs["env"])
        self.assertNotIn("DEEPSEEK_API_KEY", self.spawn.call_args.kwargs["env"])
        self.assertEqual(self.spawn.call_args.args[0], self.proc.cmdline.return_value)
        self.assertEqual(json.loads(self.path.read_text())["created"], 100.5)
        service.stop()
        self.proc.terminate.assert_called_once()
        self.proc.wait.assert_called_once()
        self.assertFalse(self.path.exists())

    def test_never_kills_reused_pid_or_unverified_process(self):
        self.start()
        for field, value in [("created", 9), ("exe", "other"), ("arguments", ["other"])]:
            record = service._identity(self.proc)
            record[field] = value
            self.path.write_text(json.dumps(record))
            with self.assertRaises(RuntimeError):
                service.stop()
        for content in ["98765", "bad", "{}"]:
            self.path.write_text(content)
            with self.assertRaises(RuntimeError):
                service.stop()
        self.proc.terminate.assert_not_called()
        self.proc.kill.assert_not_called()

    def test_missing_process_clears_state(self):
        self.start()
        self.find.side_effect = psutil.NoSuchProcess(98765)
        service.stop()
        self.assertFalse(self.path.exists())

    def test_timeout_cleans_up(self):
        with patch.object(service, "is_running", return_value=False), patch.object(
            service.time, "monotonic", side_effect=[0, 61]
        ), self.assertRaises(TimeoutError):
            service.start()
        self.proc.terminate.assert_called_once()
        self.assertFalse(self.path.exists())

    def test_early_exit_cleans_up(self):
        self.proc.poll.return_value = 1
        with patch.object(service, "is_running", return_value=False), self.assertRaises(RuntimeError):
            service.start()
        self.assertFalse(self.path.exists())
        self.proc.terminate.assert_not_called()

    def test_external_server_is_never_owned(self):
        self.request.return_value = httpx.Response(200, json={"data": [{"id": "external"}]})
        service.start()
        service.stop()
        self.spawn.assert_not_called()
        self.find.assert_not_called()

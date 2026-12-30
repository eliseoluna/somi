"""Manage a desktop llama-server. Remote endpoints are never started or stopped."""

import argparse
import json
import os
import subprocess
import time
from urllib.parse import urlparse

import httpx
import psutil

from somi import settings

PIDFILE = settings.config_dir() / "llama-server.pid"


def _host_port() -> tuple[str, int]:
    url = urlparse(settings.get("llm", "base_url"))
    if (settings.get("llm", "backend") != "desktop" or url.scheme != "http"
            or url.hostname not in {"localhost", "127.0.0.1", "::1"}
            or url.username is not None or url.path.rstrip("/") not in {"", "/v1"}
            or url.query or url.fragment):
        raise ValueError("Desktop management requires a loopback HTTP endpoint.")
    return url.hostname, url.port if url.port is not None else 80


def is_running() -> bool:
    """Require an available model, not just a listening port."""
    host, port = _host_port()
    address = f"[{host}]" if ":" in host else host
    try:
        response = httpx.get(f"http://{address}:{port}/v1/models", timeout=1, trust_env=False)
        if response.status_code != 200:
            return False
        body = response.json()
    except (httpx.HTTPError, ValueError):
        return False
    data = body.get("data") if isinstance(body, dict) else None
    return isinstance(data, list) and any(
        isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"].strip()
        for item in data
    )


def _identity(proc):
    return {"pid": proc.pid, "created": proc.create_time(), "exe": proc.exe(),
            "arguments": proc.cmdline()[1:]}


def _managed():
    """Refuse legacy PID-only files, malformed state and reused process IDs."""
    try:
        record = json.loads(PIDFILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise RuntimeError("Invalid service state. Inspect the PID file.") from exc
    pid = record.get("pid") if isinstance(record, dict) else None
    if type(pid) is not int or pid <= 1 or pid == os.getpid():
        raise RuntimeError("Unverified service state. Inspect the PID file.")
    try:
        proc = psutil.Process(pid)
        identity = _identity(proc)
    except psutil.NoSuchProcess:
        PIDFILE.unlink(missing_ok=True)
        return None
    args = identity["arguments"]
    if (record != identity or args[::2] != ["-m", "--host", "--port", "-c"]
            or len(args) != 8 or args[3] not in {"localhost", "127.0.0.1", "::1"}):
        raise RuntimeError("Process identity changed. Inspect the PID file.")
    return proc


def _terminate(proc):
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except psutil.NoSuchProcess:
        pass
    except (psutil.TimeoutExpired, subprocess.TimeoutExpired):
        proc.kill()
        proc.wait(timeout=5)


def start() -> None:
    host, port = _host_port()
    if is_running():
        return
    if _managed() is not None:
        raise RuntimeError("Managed server is still running but unavailable.")
    model = settings.get("service", "model_path")
    binary = settings.get("service", "llama_server_bin")
    if not model or not binary:
        raise ValueError("Set service.model_path and service.llama_server_bin first.")
    args = [binary, "-m", model, "--host", host, "--port", str(port),
            "-c", settings.get("service", "context")]
    PIDFILE.parent.mkdir(parents=True, exist_ok=True)
    proc = None
    # Exclusive creation prevents concurrent starts from replacing live state.
    with PIDFILE.open("x", encoding="utf-8") as state:
        try:
            env = os.environ.copy()
            for key in ("SOMI_TTS_TOKEN", "SOMI_LLM_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY"):
                env.pop(key, None)
            proc = psutil.Popen(
                args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=os.name != "nt",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            json.dump(_identity(proc), state)
            state.flush()
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError("llama-server exited before becoming ready.")
                if is_running():
                    return
                time.sleep(1)
            raise TimeoutError("llama-server did not become ready within 60 seconds.")
        except BaseException:
            state.close()
            if proc is not None and proc.poll() is None:
                _terminate(proc)
            PIDFILE.unlink(missing_ok=True)
            raise


def stop() -> None:
    proc = _managed()
    if proc is not None:
        _terminate(proc)
        PIDFILE.unlink(missing_ok=True)


def restart() -> None:
    _host_port()
    stop()
    start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    actions = {"start": start, "stop": stop, "restart": restart, "status": is_running}
    parser.add_argument("action", choices=actions, nargs="?", default="status")
    action = parser.parse_args().action
    result = actions[action]()
    if action == "status":
        print("running" if result else "not running")

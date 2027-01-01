"""Bounded local requests over a Windows pipe owned by the core's user."""

from contextlib import contextmanager
import json
from threading import Thread
from time import monotonic, sleep

import pywintypes
import win32api
import win32con
import win32event
import win32file
import win32pipe
import win32security
import winerror


_LIMIT = 8192
_IO_MS = 750
_DISCONNECTED = {winerror.ERROR_BROKEN_PIPE, winerror.ERROR_NO_DATA,
                 winerror.ERROR_PIPE_NOT_CONNECTED}


class InstanceActive(Exception):
    """Another process owns the pipe name until it exits."""


@contextmanager
def _owned(handle):
    try:
        yield handle
    finally:
        handle.Close()


def endpoint():
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    with _owned(token):
        user, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
        session = win32security.GetTokenInformation(token, win32security.TokenSessionId)
    sid = win32security.ConvertSidToStringSid(user)
    return rf"\\.\pipe\Somi.{session}.{sid}", user


def _security(user):
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    acl = win32security.ACL()
    acl.AddAccessAllowedAce(win32security.ACL_REVISION, win32con.GENERIC_ALL, user)
    attributes.SECURITY_DESCRIPTOR.SetSecurityDescriptorOwner(user, False)
    attributes.SECURITY_DESCRIPTOR.SetSecurityDescriptorDacl(True, acl, False)
    return attributes


def _io(pipe, operation, *, stop=None, timeout=_IO_MS):
    """Complete or cancel the overlapped call before dropping its buffer."""
    with _owned(win32event.CreateEvent(None, True, False, None)) as event:
        pending = pywintypes.OVERLAPPED()
        pending.hEvent = event
        status, data = operation(pending)
        if status == winerror.ERROR_PIPE_CONNECTED:
            return b""
        if status not in (0, winerror.ERROR_IO_PENDING):
            raise pywintypes.error(status, "Somi IPC", "Pipe operation failed")
        if status == winerror.ERROR_IO_PENDING:
            handles = [event] if stop is None else [event, stop]
            try:
                if win32event.WaitForMultipleObjects(handles, False, timeout) != win32event.WAIT_OBJECT_0:
                    raise TimeoutError("Somi pipe operation cancelled or timed out.")
            except BaseException:
                try:
                    win32file.CancelIo(pipe)
                    win32file.GetOverlappedResult(pipe, pending, True)
                except pywintypes.error:
                    pass
                raise
        count = win32file.GetOverlappedResult(pipe, pending, False)
        return bytes(data[:count])


def _connect(pipe, pending):
    try:
        status = win32pipe.ConnectNamedPipe(pipe, pending)
    except pywintypes.error as exc:
        if exc.winerror != winerror.ERROR_PIPE_CONNECTED:
            raise
        status = exc.winerror
    return status, b""


def _write(pipe, payload, pending):
    status, _ = win32file.WriteFile(pipe, payload, pending)
    return status, b""


def _encode(data):
    payload = json.dumps(data, separators=(",", ":")).encode("ascii")
    if len(payload) > _LIMIT:
        raise ValueError("Somi message is too large.")
    return payload


class PipeServer:
    """Reserve the endpoint before loading models or starting the scheduler."""

    def __init__(self, handle_request, address=None):
        name, user = address or endpoint()
        self._handle_request = handle_request
        try:
            self._pipe = win32pipe.CreateNamedPipe(
                name, win32pipe.PIPE_ACCESS_DUPLEX | win32file.FILE_FLAG_OVERLAPPED
                | win32pipe.FILE_FLAG_FIRST_PIPE_INSTANCE,
                win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE
                | win32pipe.PIPE_REJECT_REMOTE_CLIENTS, 1, _LIMIT, _LIMIT, _IO_MS,
                _security(user),
            )
        except pywintypes.error as exc:
            if exc.winerror in (winerror.ERROR_ACCESS_DENIED, winerror.ERROR_PIPE_BUSY):
                raise InstanceActive from None
            raise
        self._stop = win32event.CreateEvent(None, True, False, None)
        self._thread = Thread(target=self._serve, name="somi-local-control")

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_):
        win32event.SetEvent(self._stop)
        self._thread.join()
        self._pipe.Close()
        self._stop.Close()

    def _serve(self):
        pipe = self._pipe
        while win32event.WaitForSingleObject(self._stop, 0) == win32event.WAIT_TIMEOUT:
            try:
                _io(pipe, lambda pending: _connect(pipe, pending),
                    stop=self._stop, timeout=win32event.INFINITE)
                data = _io(pipe, lambda pending: win32file.ReadFile(pipe, _LIMIT, pending))
                try:
                    reply = self._handle_request(json.loads(data))
                except (ValueError, RecursionError):
                    reply = {"error": "Invalid local command."}
                _io(pipe, lambda pending: _write(pipe, _encode(reply), pending))
                # DisconnectNamedPipe discards unread data. The client closes
                # after reading the reply, or this bounded read times out.
                _io(pipe, lambda pending: win32file.ReadFile(pipe, 1, pending))
            except (OSError, pywintypes.error):
                pass
            finally:
                try:
                    win32pipe.DisconnectNamedPipe(pipe)
                except pywintypes.error as exc:
                    if exc.winerror not in _DISCONNECTED:
                        raise


def request(message, *, address=None, timeout=2):
    name, user = address or endpoint()
    deadline = monotonic() + timeout
    while True:
        try:
            pipe = win32file.CreateFile(
                name, win32con.GENERIC_READ | win32con.GENERIC_WRITE | win32con.READ_CONTROL,
                0, None, win32con.OPEN_EXISTING,
                win32file.FILE_FLAG_OVERLAPPED | win32con.SECURITY_SQOS_PRESENT, None,
            )
            break
        except pywintypes.error as exc:
            if exc.winerror not in (winerror.ERROR_FILE_NOT_FOUND, winerror.ERROR_PIPE_BUSY):
                raise
            if monotonic() >= deadline:
                raise TimeoutError("Somi core is unavailable.") from None
            sleep(.03)
    with _owned(pipe):
        descriptor = win32security.GetSecurityInfo(
            pipe, win32security.SE_KERNEL_OBJECT, win32security.OWNER_SECURITY_INFORMATION,
        )
        if descriptor.GetSecurityDescriptorOwner() != user:
            raise PermissionError("Somi pipe is owned by a different user.")
        win32pipe.SetNamedPipeHandleState(pipe, win32pipe.PIPE_READMODE_MESSAGE, None, None)
        buffer = win32file.AllocateReadBuffer(_LIMIT)
        payload = _encode(message)
        reply = _io(pipe, lambda pending: win32pipe.TransactNamedPipe(pipe, payload, buffer, pending))
        result = json.loads(reply)
        if not isinstance(result, dict):
            raise ValueError("Invalid Somi response.")
        return result

"""Windows Credential Manager storage for separate Somi services."""

import sys

if sys.platform == "win32":
    import pywintypes
    import win32cred
    from winerror import ERROR_NOT_FOUND

    StorageError = pywintypes.error
else:
    StorageError = OSError

TARGET = "Somi/https://api.deepseek.com"
DEEPSEEK = "https://api.deepseek.com"


def read(*, target: str = TARGET) -> str:
    try:
        entry = win32cred.CredRead(target, win32cred.CRED_TYPE_GENERIC)
    except pywintypes.error as exc:
        if exc.winerror == ERROR_NOT_FOUND:
            return ""
        raise
    return entry["CredentialBlob"].decode("utf-16-le")


def save(key: str, *, target: str = TARGET) -> None:
    win32cred.CredWrite({
        "Type": win32cred.CRED_TYPE_GENERIC,
        "TargetName": target,
        "UserName": "Somi",
        "CredentialBlob": key,
        "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
    })


def forget(*, target: str = TARGET) -> None:
    try:
        win32cred.CredDelete(target, win32cred.CRED_TYPE_GENERIC)
    except pywintypes.error as exc:
        if exc.winerror != ERROR_NOT_FOUND:
            raise

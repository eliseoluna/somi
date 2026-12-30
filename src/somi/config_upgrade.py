"""Add missing template settings without reformatting user-authored TOML."""

from datetime import datetime
import os
from pathlib import Path
import tempfile
import tomllib

import tomlkit
from tomlkit.items import Comment, Table


def merge_missing(original: str, template: str) -> str:
    """Merge Somi's flat sections and verify the resulting values independently."""
    expected = tomllib.loads(original)
    doc = tomlkit.parse(original)
    source = tomlkit.parse(template)
    changed = False
    for section, defaults in source.items():
        if not isinstance(defaults, Table):
            raise ValueError("Expected a template section.")
        if section not in doc:
            doc.add(section, defaults)
            expected[section] = defaults.unwrap()
            changed = True
            continue

        target = doc[section]
        comments = []
        for key, item in defaults.value.body:
            if key is None:
                if isinstance(item, Comment):
                    comments.append(item)
                else:
                    comments.clear()
                continue
            if key.key not in target:
                if not isinstance(target, Table):
                    raise ValueError("Expected a regular TOML table.")
                for comment in comments:
                    target.append(None, comment)
                target.append(key, item)
                expected[section][key.key] = item.unwrap()
                changed = True
            comments.clear()

    if not changed:
        return original
    result = doc.as_string()
    if "\r\n" in original:
        result = result.replace("\r\n", "\n").replace("\n", "\r\n")
    if tomllib.loads(result) != expected:
        raise ValueError("Unexpected configuration change.")
    return result


def upgrade(path: Path, template: str) -> Path | None:
    """Back up the exact original bytes before replacing a changed file."""
    path = path.resolve(strict=True)
    original = path.read_bytes()
    try:
        updated = merge_missing(original.decode("utf-8"), template).encode("utf-8")
    except (ValueError, TypeError, tomlkit.exceptions.TOMLKitError):
        raise ValueError(f"Cannot safely upgrade {path}. Check the TOML. File unchanged.") from None
    if updated == original:
        return None

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = path.with_name(f"{path.name}.{stamp}.bak")
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    staged = Path(stream.name)
    try:
        with stream:
            stream.write(updated)
        with os.fdopen(os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(original)
        if backup.read_bytes() != original or path.read_bytes() != original:
            raise RuntimeError("Backup verification failed or configuration changed. Rerun setup.")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)
    return backup

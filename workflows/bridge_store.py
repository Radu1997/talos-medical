"""Content-addressed, restartable artifact publication for the three-stage harness."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

from onkorag.core.artifacts import file_sha256
from onkorag.research.atomic_io import write_json


def json_digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


class Digests:
    """Avoid rereading unchanged large bulk parts every time a watcher polls."""

    def __init__(self):
        self.files = {}

    def __call__(self, path):
        path = Path(path)
        stat = path.stat()
        version = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
        if path not in self.files or self.files[path][0] != version:
            digest = file_sha256(path)
            after = path.stat()
            if (after.st_ino, after.st_size, after.st_mtime_ns) != (stat.st_ino, stat.st_size, stat.st_mtime_ns):
                raise OSError(f"File changed while hashing: {path}")
            self.files[path] = version, digest
        return self.files[path][1]


def verify_files(root, files, digest):
    if not isinstance(files, dict) or not files:
        raise ValueError(f"Missing file inventory in {root}")
    base = root.resolve()
    for name, expected in files.items():
        path = (base / name).resolve()
        if not path.is_relative_to(base) or path == base or Path(name).is_absolute():
            raise ValueError(f"Invalid manifest path {name!r}")
        if digest(path) != expected:
            raise ValueError(f"Checksum mismatch: {path}")


@dataclass(frozen=True)
class Artifact:
    key: str
    directory: Path
    result: dict


class Backoff(Exception):
    """The same inputs recently failed and are eligible for a later retry."""


class Store:
    """Publish immutable stage directories under a caller-held worker slot."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.digest = Digests()

    def stage(self, name, identity, produce):
        key = json_digest({"stage": name, "inputs": identity})
        parent = self.root / "stages" / name
        parent.mkdir(parents=True, exist_ok=True)
        dest = parent / key
        if dest.exists():
            try:
                check = read_json(dest / "receipt.json")
                if check["key"] != key or check["inputs"] != identity or "result.json" not in check["files"]:
                    raise ValueError("Invalid cached receipt")
                verify_files(dest, check["files"], self.digest)
                return Artifact(key, dest, read_json(dest / "result.json"))
            except (FileNotFoundError, ValueError, KeyError, TypeError):
                quarantine = self.root / "quarantine"
                quarantine.mkdir(exist_ok=True)
                dest.rename(quarantine / f"{name}-{key}-{uuid.uuid4().hex}")

        failure = self.root / "retries" / name / (key + ".json")
        previous = read_json(failure) if failure.is_file() else {}
        if time.time() < previous.get("retry_at", 0):
            raise Backoff(previous["reason"])
        try:
            with tempfile.TemporaryDirectory(dir=parent, prefix=".work-") as tmp:
                stage = Path(tmp) / "publish"
                stage.mkdir()
                result = produce(stage)
                if not isinstance(result, dict):
                    raise ValueError(f"{name} returned no structured result")
                write_json(stage / "result.json", result)
                files = {p.relative_to(stage).as_posix(): file_sha256(p)
                         for p in sorted(stage.rglob("*")) if p.is_file()}
                write_json(stage / "receipt.json", {"key": key, "inputs": identity, "files": files})
                os.rename(stage, dest)
        except Exception as exc:
            attempts = previous.get("attempts", 0) + 1
            write_json(failure, {"attempts": attempts, "reason": f"{type(exc).__name__}: {exc}",
                                 "retry_at": time.time() + min(600, 5 * 2 ** min(attempts - 1, 7))})
            raise
        failure.unlink(missing_ok=True)
        return Artifact(key, dest, result)

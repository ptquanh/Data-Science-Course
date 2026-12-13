"""Filesystem transactions for local acquisition caches."""

from contextlib import contextmanager
import ctypes
import hashlib
import json
import os
from time import monotonic, sleep
from uuid import uuid4


@contextmanager
def exclusive(path, timeout=900):
    """Keep a permanent lock inode; the OS releases its lock on process exit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b", buffering=0) as lock:
        deadline = monotonic() + timeout
        while True:
            try:
                lock.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if monotonic() >= deadline:
                    raise TimeoutError(f"Checkpoint lock timed out: {path.name}") from None
                sleep(.05)
        try:
            yield
        finally:
            lock.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def sync(path):
    with path.open("r+b") as stream:
        os.fsync(stream.fileno())


def promote(stage, target):
    """Publish a flushed file on the same filesystem under the caller's lock."""
    sync(stage)
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        move = kernel.MoveFileExW
        move.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        move.restype = ctypes.c_int
        if not move(str(stage.resolve()), str(target.resolve()), 0x1 | 0x8):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        os.replace(stage, target)
        for directory in {stage.parent, target.parent}:
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    with stage.open("xb") as stream:
        stream.write(body)
        stream.flush()
    try:
        promote(stage, path)
    finally:
        stage.unlink(missing_ok=True)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def save(path, record):
    write(path, canonical(record) + b"\n")


def load(path):
    return json.loads(path.read_bytes()) if path.is_file() else None


"""Manifest helpers for the Electron Desktop release collector."""

import hashlib

MANIFEST = "build-manifest.json"
SUMS = "SHA256SUMS"


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def empty_directory(path):
    if path.is_symlink():
        raise ValueError("Output directories must not be symbolic links")
    if path.exists() and any(path.iterdir()):
        raise ValueError(f"Output directory is not empty: {path}")
    path.mkdir(parents=True, exist_ok=True)


def file_record(path):
    return {"name": path.name, "sha256": digest(path), "size": path.stat().st_size}

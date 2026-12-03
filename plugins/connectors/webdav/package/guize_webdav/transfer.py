"""Prototype a version-bound WebDAV transfer into local private storage."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os
import tempfile

from .transport import MAX_BODY_BYTES, SourceError
from .connector import FileVersion, WebDavConnector


@dataclass(frozen=True)
class CompletedRead:
    size_bytes: int
    sha256: str


def transfer_version(
    connector: WebDavConnector,
    version: FileVersion,
    destination: Path,
    *,
    chunk_bytes: int = 1024 * 1024,
) -> CompletedRead:
    if type(chunk_bytes) is not int or not 0 < chunk_bytes <= MAX_BODY_BYTES:
        raise ValueError("Invalid WebDAV transfer chunk size")
    if type(version.size_bytes) is not int or version.size_bytes < 0:
        raise SourceError("DAV_STAT_SIZE_REQUIRED")

    digest = sha256()
    with tempfile.TemporaryDirectory(prefix=".guize-transfer-", dir=destination.parent) as work:
        staged = Path(work) / "content"
        with staged.open("xb") as writer:
            if version.size_bytes <= chunk_bytes:
                payload = connector.read_full(version)
                writer.write(payload)
                digest.update(payload)
            else:
                for start in range(0, version.size_bytes, chunk_bytes):
                    final = min(start + chunk_bytes, version.size_bytes) - 1
                    payload = connector.read_range(version, start, final)
                    writer.write(payload)
                    digest.update(payload)
            writer.flush()
            os.fsync(writer.fileno())
        os.replace(staged, destination)
    return CompletedRead(version.size_bytes, digest.hexdigest())

"""Copy and replace fixture files inside the disposable storage volume."""

from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile


class FixtureCopyMismatch(ValueError):
    """A staged fixture differs from its expected length or digest."""


def fixture_path(root: Path, name: str, *, must_exist: bool) -> Path:
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts or "\\" in name or ":" in name:
        raise ValueError("Expected a relative Linux fixture path")
    boundary = root.resolve(strict=True)
    candidate = (boundary / relative).resolve(strict=must_exist)
    if candidate == boundary or not candidate.is_relative_to(boundary):
        raise ValueError("Fixture path escapes the disposable volume")
    return candidate


def copy_verified(
    root: Path,
    source: str,
    destination: str,
    *,
    expected_checksum: str,
    expected_bytes: int,
    replace: bool = False,
) -> dict[str, int | str]:
    """Stage a copy and publish it only after validating bytes and checksum."""
    origin = fixture_path(root, source, must_exist=True)
    target = fixture_path(root, destination, must_exist=False)
    if not origin.is_file() or origin == target or (target.exists() and origin.samefile(target)):
        raise ValueError("Expected distinct fixture files")
    temporary: Path | None = None
    observed = sha256()
    count = 0
    try:
        with origin.open("rb") as reader, NamedTemporaryFile(
            mode="wb", prefix=f".{target.name}.", dir=target.parent, delete=False,
        ) as writer:
            temporary = Path(writer.name)
            for block in iter(lambda: reader.read(1024 * 1024), b""):
                count += len(block)
                observed.update(block)
                writer.write(block)
            writer.flush()
            os.fsync(writer.fileno())
        checksum = "sha256:" + observed.hexdigest()
        if count != expected_bytes or checksum != expected_checksum:
            raise FixtureCopyMismatch("Fixture copy failed the expected byte count or checksum")
        if replace:
            temporary.replace(target)
        else:
            os.link(temporary, target)
        return {"bytes": count, "sha256": checksum}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

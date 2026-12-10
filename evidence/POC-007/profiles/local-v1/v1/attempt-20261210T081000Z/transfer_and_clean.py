"""Copy the complete new attempt and verify the disposal of staging files."""

from pathlib import Path
import shutil
import subprocess

from run_window import ATTEMPT, CONTROL, PORTS, ROOT, now, read, sha, write

DESTINATION = Path("/mnt/c/Users/13997/.codex/guize-poc007-r64-verify")
STAGING = Path("/mnt/c/Users/13997/.codex/poc007-r64-tools")
ARCHIVE = STAGING.parent / "poc007-r64-9d7c9e6d-source.tar"


def transfer():
    dst = DESTINATION / ATTEMPT.relative_to(ROOT)
    if dst.exists() or dst.parent.is_symlink():
        raise FileExistsError(f"New archive destination is already occupied: {dst}")
    if not (ATTEMPT / "execution.json").is_file():
        raise RuntimeError("The canonical execution must be assembled before transfer")
    for name in ("prepare_window.py", "launch_at_window.py", "finalize_capture.py", "transfer_and_clean.py"):
        target = ATTEMPT / name
        if not target.exists():
            shutil.copyfile(STAGING / name, target)
    retained = sorted(file for file in ATTEMPT.rglob("*") if file.is_file())
    if any(file.is_symlink() for file in ATTEMPT.rglob("*")):
        raise ValueError("Evidence archive contains a symbolic link")
    shutil.copytree(ATTEMPT, dst, copy_function=shutil.copyfile)
    rows = []
    for source in retained:
        relative = source.relative_to(ATTEMPT)
        copied = dst / relative
        size = source.stat().st_size
        checksum = sha(source)
        if copied.stat().st_size != size or sha(copied) != checksum:
            raise ValueError(f"Copied evidence differs from original: {relative}")
        rows.append({"path": (ATTEMPT.relative_to(ROOT) / relative).as_posix(),
                     "byteCount": size, "sha256": checksum})
    write(dst / "archive-transfer.json", {"verifiedAt": now(), "artifactCount": len(rows), "artifacts": rows})
    return dst


def cleanup(canonical):
    if CONTROL.resolve() != Path("/var/tmp/guize-poc007-r64-20261210") or CONTROL.is_symlink():
        raise ValueError("Native preparation path is outside the authorized round")
    if STAGING.resolve() != Path("/mnt/c/Users/13997/.codex/poc007-r64-tools") or STAGING.is_symlink():
        raise ValueError("Windows preparation path is outside the authorized round")
    if ARCHIVE.is_symlink() or not ARCHIVE.is_file():
        raise ValueError("Source transit archive does not match the staged file")
    recorded = read(canonical / "runtime-cleanup.json")
    if recorded["runtimeDirectoryPresent"] or recorded["openListProcessPresent"] or recorded["remainingListeners"]:
        raise ValueError("The runtime did not record a clean teardown")
    prefix = str(CONTROL)
    listeners = subprocess.check_output(["ss", "-H", "-ltnp"], text=True).splitlines()
    port_hits = [line for line in listeners if any(f":{port} " in line for port in PORTS)]
    processes = subprocess.check_output(["ps", "-eo", "pid=,args="], text=True).splitlines()
    process_hits = [line.split(maxsplit=1)[0] for line in processes if prefix in line]
    runtime_path = Path(recorded["runtimeDirectory"])
    if not runtime_path.is_relative_to(CONTROL) or runtime_path.exists() or process_hits or port_hits:
        raise RuntimeError("A fixture runtime, process or listener remains")
    shutil.rmtree(CONTROL)
    ARCHIVE.unlink()
    shutil.rmtree(STAGING)
    result = {
        "observedAt": now(), "ports": list(PORTS), "remainingFixtureListeners": port_hits,
        "remainingFixtureProcessIds": process_hits, "runtimeDirectoryPresent": runtime_path.exists(),
        "nativePreparationDirectoryPresent": CONTROL.exists(), "sourceTransitArchivePresent": ARCHIVE.exists(),
        "windowsPreparationDirectoryPresent": STAGING.exists(), "archiveVerified": True,
    }
    write(canonical / "staging-cleanup.json", result)
    if any(result[key] for key in ("runtimeDirectoryPresent", "nativePreparationDirectoryPresent",
                                  "sourceTransitArchivePresent", "windowsPreparationDirectoryPresent")):
        raise RuntimeError("A round-specific preparation file remains")
    print("Raw evidence copied byte-for-byte and temporary staging removed")


if __name__ == "__main__":
    cleanup(transfer())
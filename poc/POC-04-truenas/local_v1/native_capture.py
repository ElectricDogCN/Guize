"""Record a POC-004 child process against the collector's clock."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryFile
from time import monotonic_ns


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return "sha256:" + file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class CaptureClock:
    anchor_utc: datetime
    anchor_ns: int

    @classmethod
    def start(cls):
        return cls(datetime.now(timezone.utc), monotonic_ns())

    @classmethod
    def inherit(cls):
        utc, ticks = os.environ["GUIZE_POC004_CLOCK_ANCHOR"].split(" ")
        return cls(datetime.fromisoformat(utc), int(ticks))

    def exported_anchor(self) -> str:
        return f"{self.anchor_utc.isoformat()} {self.anchor_ns}"

    def utc(self, ns: int) -> str:
        elapsed = timedelta(microseconds=(ns - self.anchor_ns) // 1000)
        return (self.anchor_utc + elapsed).isoformat().replace("+00:00", "Z")


class ActionTiming:
    """Mark an action that finishes before its child collects supplementary evidence."""

    def __init__(self):
        self.descriptor = int(os.environ["GUIZE_POC004_TIMING_FD"])
        self.clock = CaptureClock.inherit()
        self.started = monotonic_ns()

    @property
    def started_at(self) -> str:
        return self.clock.utc(self.started)

    def finish(self) -> str:
        if self.descriptor is None:
            raise ValueError("The action has already finished")
        finished = monotonic_ns()
        record = f"{self.started} {finished}\n".encode("ascii")
        if os.write(self.descriptor, record) != len(record):
            raise OSError("Incomplete child action interval")
        os.close(self.descriptor)
        self.descriptor = None
        return self.clock.utc(finished)


def bounded_action_interval(receipt: bytes, process_started: int, process_finished: int) -> tuple[int, int]:
    if re.fullmatch(rb"[0-9]{1,20} [0-9]{1,20}\n", receipt) is None:
        raise ValueError("Expected one complete monotonic action interval")
    started, finished = map(int, receipt.split())
    if not process_started <= started < finished <= process_finished:
        raise ValueError("The action interval exceeds the observed child process interval")
    return started, finished


def capture_operation(
    operation: str,
    argv: list[str],
    *,
    build: str,
    clock: CaptureClock,
    cwd: Path,
    evidence_directory: Path,
    evidence_ref: str,
    timeout: float,
    input_bytes: bytes | None = None,
    child_action_timing: bool = False,
) -> tuple[dict, dict]:
    """Capture the actual command and verify the child's own result envelope."""
    relative = PurePosixPath(evidence_ref)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("Expected a repository-relative evidence directory")
    if not re.fullmatch(r"[a-z][a-z0-9_]*(?::[1-9][0-9]*)?", operation):
        raise ValueError("Invalid storage operation name")
    label = operation.replace(":", "-")
    stdout = evidence_directory / f"{label}.stdout"
    stderr = evidence_directory / f"{label}.stderr"

    with stdout.open("xb") as out, stderr.open("xb") as err, TemporaryFile(dir=evidence_directory) as timing:
        environment = dict(os.environ)
        environment.pop("GUIZE_POC004_TIMING_FD", None)
        environment.pop("GUIZE_POC004_CLOCK_ANCHOR", None)
        descriptors = ()
        if child_action_timing:
            environment["GUIZE_POC004_TIMING_FD"] = str(timing.fileno())
            environment["GUIZE_POC004_CLOCK_ANCHOR"] = clock.exported_anchor()
            descriptors = (timing.fileno(),)
        started = monotonic_ns()
        with subprocess.Popen(
            argv, cwd=cwd, stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
            stdout=out, stderr=err, env=environment, pass_fds=descriptors,
        ) as child:
            try:
                child.communicate(input_bytes, timeout=timeout)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate()
                raise
            finished = monotonic_ns()
        if child_action_timing:
            timing.seek(0)
            started, finished = bounded_action_interval(timing.read(43), started, finished)
    if stdout.stat().st_size > 262144 or stderr.stat().st_size > 65536:
        raise ValueError(f"Raw output exceeded the evidence bounds for {operation}")
    result = json.loads(stdout.read_bytes())
    child_pid = str(child.pid)
    if not isinstance(result, dict) or (
        result.get("schemaVersion"), result.get("kind"), result.get("operationId"),
        result.get("processId"), result.get("exitCode"),
    ) != (1, "local_storage_runtime_result", operation, child_pid, child.returncode):
        raise ValueError(f"Raw result does not match the observed process for {operation}")
    if not isinstance(result.get("details"), dict) or not result["details"]:
        raise ValueError(f"Raw result has no observation details for {operation}")

    record = {
        "operationId": operation,
        "processId": child_pid,
        "parentProcessId": str(os.getpid()),
        "commandArgs": list(argv),
        "toolBuild": build,
        "startedAt": clock.utc(started),
        "finishedAt": clock.utc(finished),
        "startedMonotonicNs": started,
        "finishedMonotonicNs": finished,
        "exitCode": child.returncode,
        "stdoutRef": (relative / stdout.name).as_posix(),
        "stdoutSha256": digest(stdout),
        "stderrRef": (relative / stderr.name).as_posix(),
        "stderrSha256": digest(stderr),
    }
    return record, result

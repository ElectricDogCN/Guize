"""Record the native collector's own exit and the original result bytes."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
from signal import SIGKILL, SIGTERM
import subprocess
import sys
from time import monotonic, monotonic_ns, sleep

from fixture_workspace import FixtureWorkspace
from native_capture import CaptureClock, digest


def stop_owned_group(group: int) -> None:
    """Reap any remaining processes in the collector's private session."""
    for signal in (SIGTERM, SIGKILL):
        try:
            os.killpg(group, signal)
        except ProcessLookupError:
            return
        deadline = monotonic() + 5
        while monotonic() < deadline:
            try:
                os.killpg(group, 0)
            except ProcessLookupError:
                return
            sleep(0.05)
    raise RuntimeError("A process remains in the collector's private process group")


def reap_owned_process(child: subprocess.Popen) -> None:
    if child.poll() is None:
        try:
            os.killpg(child.pid, SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=5)
    stop_owned_group(child.pid)


def capture_collector(scene: FixtureWorkspace, configuration: Path, *, timeout: float = 300) -> dict:
    settings, context = scene.settings, scene.settings["runtimeContext"]
    observer = settings["runtimeObserver"]
    program = Path(__file__).with_name("joint_runtime.py").resolve(strict=True)
    expected_prefix = [sys.executable, "-B", str(program), "--configuration", str(configuration)]
    if observer["commandArgs"] != expected_prefix or observer["collectorBuild"] != digest(program):
        raise ValueError("The native collector must match the approved command and script digest")
    refs = settings["nativeArtifacts"]
    args = [*expected_prefix, "--object-url", context["object"]["objectURL"], "--live-path", settings["livePath"],
            "--events-output", refs["collectorEvents"]]
    stdout = scene.record(refs["collectorRawStdout"])
    diagnostics = scene.record(refs["collectorRawStderr"])
    clock = CaptureClock.start()
    env = dict(os.environ, GUIZE_POC004_CLOCK_ANCHOR=clock.exported_anchor())
    with stdout.open("xb") as out, diagnostics.open("xb") as err:
        start = monotonic_ns()
        with subprocess.Popen(args, cwd=scene.retained, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                              start_new_session=True) as child:
            try:
                code = child.wait(timeout=timeout)
            finally:
                reap_owned_process(child)
            end = monotonic_ns()
            if code != 0:
                raise RuntimeError(f"The native collector exited with status {code}")
    events = scene.record(refs["collectorEvents"], present=True)
    if stdout.stat().st_size > 262144 or diagnostics.stat().st_size > 262144 or digest(events) != digest(stdout):
        raise ValueError("The collector event output must match the bounded original process output")
    parsed = json.loads(events.read_bytes())
    if parsed["processId"] != str(child.pid) or parsed["context"] != context or parsed["clockDomainId"] != observer["clockDomainId"]:
        raise ValueError("The native events must bind the observed collector identity and exact configuration")
    if any(not start <= row["startedMonotonicNs"] <= row["finishedMonotonicNs"] <= end for row in parsed["operations"]):
        raise ValueError("A native action occurred outside the observed collector lifetime")
    return {"schemaVersion": 1, "kind": "local_storage_runtime_execution", "context": context,
            "collectorBuild": observer["collectorBuild"], "clockDomainId": observer["clockDomainId"],
            "processId": str(child.pid), "commandArgs": args, "exitCode": code,
            "startedAt": clock.utc(start), "finishedAt": clock.utc(end), "startedMonotonicNs": start,
            "finishedMonotonicNs": end, "stdoutRef": refs["collectorEvents"], "stdoutSha256": digest(events),
            "stderrRef": refs["collectorRawStderr"], "stderrSha256": digest(diagnostics)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", type=Path, required=True)
    args = parser.parse_args()
    configuration = args.configuration.resolve(strict=True)
    scene = FixtureWorkspace(configuration)
    receipt = capture_collector(scene, configuration)
    path = scene.record(scene.settings["nativeArtifacts"]["runtimeExecution"])
    with path.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()

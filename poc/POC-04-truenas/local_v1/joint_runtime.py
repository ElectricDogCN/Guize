"""Capture the native POC-004 read, restart, replica and restore operations together."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep

from capacity_cycle import CapacityCycle
from fixture_workspace import FixtureWorkspace, wait_for_file
from lifecycle_controls import rejected_copies
from native_capture import CaptureClock, capture_operation, digest
from origin_read_observer import watch_file
from service_control import FixtureService, control_socket


class JointRuntime:
    def __init__(self, workspace: FixtureWorkspace, service: FixtureService, clock: CaptureClock):
        self.workspace = workspace
        self.settings = workspace.settings
        self.observer = self.settings["runtimeObserver"]
        self.service = service
        self.clock = clock
        self.refs = self.settings["nativeArtifacts"]

    def record(self, operation, kind, args, *, secret=None, timed=False, allowed_exits=(0,)):
        prefix = self.observer[kind + "CommandArgs"]
        command_file = Path(prefix[2]).resolve(strict=True)
        expected_tool = Path(__file__).with_name({"client": "http_capture.py", "control": "service_control.py",
                                                 "file": "lifecycle_capture.py"}[kind]).resolve(strict=True)
        build = self.observer[kind + "Build"]
        if prefix[:2] != [sys.executable, "-B"] or command_file != expected_tool or digest(command_file) != build:
            raise ValueError(f"The approved {kind} script and executable must match this collector")
        op, result = capture_operation(
            operation, [*prefix, *args], build=build, clock=self.clock, cwd=self.workspace.retained,
            evidence_directory=self.workspace.evidence, evidence_ref=self.workspace.evidence_ref,
            timeout=65, input_bytes=secret, child_action_timing=timed,
        )
        if op["exitCode"] not in allowed_exits:
            raise RuntimeError(f"Unexpected native exit {op['exitCode']} for {operation}")
        return op, result["details"]

    def http_refs(self, operation: str) -> tuple[str, str, str]:
        name = operation.replace(":", "-")
        base = f"{self.workspace.evidence_ref}/{name}"
        return f"{base}.request.json", f"{base}.headers", f"{base}.body"

    def request(self, operation: str, auth: str | None, *, allowed_exits=(0,)):
        request, headers, body = self.http_refs(operation)
        obj = self.settings["runtimeContext"]["object"]
        with self.workspace.record(request).open("x", encoding="utf-8") as stream:
            json.dump({"schemaVersion": 1, "kind": "local_storage_native_request", "requestId": operation,
                       "authRef": auth, **{key: obj[key] for key in ("objectURL", "sourceId", "objectId", "assetId", "versionId")}},
                      stream)
        arguments = ["--url", obj["objectURL"]]
        if auth is not None:
            arguments.extend(["--credential-ref", auth])
        arguments.extend(["--request", request, "--headers", headers, "--body", body])
        return self.record(operation, "client", arguments, secret=self.service.credential(auth, invalid=operation == "invalid_auth"),
                           timed=True, allowed_exits=allowed_exits)

    def read(self, operation: str, *, partial: bool = False):
        op, details = self.request(operation, self.settings["authorizedAuthRef"],
                                   allowed_exits=(18, 28, 56) if partial else (0,))
        size = details["responseBytes"]
        if details["statusCode"] != 200 or partial and not 0 < size < self.workspace.byte_count:
            raise ValueError(f"Expected a retained {'partial' if partial else 'complete'} HTTP 200 body for {operation}")
        if not partial and (size, details["responseSha256"]) != (self.workspace.byte_count, self.workspace.checksum):
            raise ValueError(f"Unexpected fixture bytes for {operation}")
        return op, details

    def read_controls(self):
        reports = {}
        live = self.workspace.live(self.settings["livePath"])
        auth = self.settings["authorizedAuthRef"]
        invalid = self.settings["invalidAuthRef"]
        total = self.workspace.byte_count
        controls = [("bounded", auth, 206, 8), ("suffix", auth, 206, 4),
                    ("unsatisfiable", auth, 416, self.settings["rangeDiagnostic"]["byteCount"]),
                    ("missing_auth", None, 401, 0), ("invalid_auth", invalid, 401, 0)]
        for name, credential_ref, status, size in controls:
            with watch_file(live) as observed_origin:
                op, details = self.request(name, credential_ref)
                events = observed_origin()
            if (details["statusCode"], details["responseBytes"]) != (status, size):
                raise ValueError(f"Unexpected registered fixture response for {name}")
            if name == "unsatisfiable" and details["responseSha256"] != self.settings["rangeDiagnostic"]["sha256"]:
                raise ValueError("Unexpected OpenList Range diagnostic bytes")
            if status in (401, 416) and events["readNotifications"] != 0:
                raise ValueError(f"The protected fixture was read unexpectedly for {name}")
            if status == 401 and events["openNotifications"] != 0:
                raise ValueError(f"The protected fixture was opened unexpectedly for {name}")
            if status == 206:
                with live.open("rb") as fixture:
                    if name == "suffix":
                        fixture.seek(total - size)
                    expected = fixture.read(size)
                if self.workspace.record(details["responseRef"], present=True).read_bytes() != expected:
                    raise ValueError(f"Returned fixture Range bytes differ for {name}")
                if events["openNotifications"] < 1 or events["readNotifications"] < 1:
                    raise ValueError(f"Expected observed native origin I/O for {name}")
            reports[name] = {"operation": op, "response": details, "sourceFileNotifications": events}
        return reports

    def wait_for_reads(self, pending: dict):
        deadline = monotonic() + 8
        bodies = [self.workspace.record(self.http_refs(name)[2]) for name in pending]
        while not all(path.is_file() and path.stat().st_size > 0 for path in bodies):
            if any(future.done() for future in pending.values()) or monotonic() >= deadline:
                raise RuntimeError("Both owned fixture transfers must be active before file operations")
            sleep(0.02)

    @contextmanager
    def retain_source_events(self, live_file, observations, label):
        with ExitStack() as watch:
            observe = None
            try:
                observe = watch.enter_context(watch_file(live_file))
            except (OSError, ValueError) as error:
                observations[label] = {"valid": False, "error": str(error)}
            try:
                yield
            finally:
                if observe is not None:
                    try:
                        observations[label] = {**observe(), "valid": True}
                    except (OSError, ValueError) as error:
                        observations[label] = {"valid": False, "error": str(error)}
                ref = f"{self.workspace.evidence_ref}/{label}-source-events.json"
                self.workspace.write_record(ref, observations[label])

    def joined_file_operations(self):
        refs = self.refs
        live = self.settings["livePath"]
        live_file = self.workspace.live(live)

        def file(operation, args):
            return self.record(operation, "file", args, timed=True)

        with ThreadPoolExecutor(max_workers=4) as workers:
            reads, origin = {}, {}
            # Only the owned HTTP service can read the fixture in this interval.
            # End the shared watch before backup or the other file operations start.
            with self.retain_source_events(live_file, origin, "concurrent_pair"):
                for name in ("concurrent_a", "concurrent_b"):
                    with self.retain_source_events(live_file, origin, name):
                        reads[name] = workers.submit(self.read, name)
                        self.wait_for_reads({name: reads[name]})
            backup = file("backup", ["backup", "--live", live, "--data", refs["backupData"], "--state", refs["backupState"]])
            migration = workers.submit(file, "migration", ["migrate", "--from-replica", self.settings["oldReplicaId"],
                                       "--to-replica", self.settings["newReplicaId"], "--pending", refs["pendingData"],
                                       "--data", refs["candidateData"], "--copying-state", refs["copyingState"],
                                       "--verified-state", refs["verifiedState"]])
            wait_for_file(self.workspace.record(refs["copyingState"]))
            mutated = file("mutate_live", ["mutate", "--live", live, "--readback", refs["changedData"]])
            restored = workers.submit(file, "restore", ["restore", "--backup-data", refs["backupData"],
                                      "--backup-state", refs["backupState"], "--live", live, "--state", refs["restoredState"]])
            wait_for_file(self.workspace.restore_ready)
            readback = file("readback", ["readback", "--live", live, "--data", refs["restoredData"]])
            results = [*(future.result() for future in reads.values()), migration.result(), backup, mutated,
                       restored.result(), readback]
        intervals = [(op["startedMonotonicNs"], op["finishedMonotonicNs"]) for op, _ in results[:3]]
        intervals.append((backup[0]["startedMonotonicNs"], readback[0]["finishedMonotonicNs"]))
        if max(left for left, _ in intervals) >= min(right for _, right in intervals):
            raise ValueError("The two reads, copy and restore did not have a common observed interval")
        return results, origin

    def collect(self, socket: Path):
        baseline_ref = self.refs["baselineState"]
        eviction_baseline_ref = self.refs["evictionBaselineState"]
        lifecycle_database = self.workspace.database()
        eviction_database = self.workspace.database("eviction")
        self.workspace.state(lifecycle_database, baseline_ref, self.workspace.baseline)
        self.workspace.state(eviction_database, eviction_baseline_ref, self.workspace.baseline)
        baseline = json.loads(self.workspace.record(baseline_ref, present=True).read_bytes())
        eviction_baseline = json.loads(self.workspace.record(eviction_baseline_ref, present=True).read_bytes())
        for state in (baseline, eviction_baseline):
            del state["observedAt"]
        if baseline != eviction_baseline:
            raise ValueError("The isolated cache and lifecycle cases must start at the same governed sample state")
        capacity = CapacityCycle(self.workspace).run(eviction_database, self.workspace.baseline)
        cases = rejected_copies(self.workspace, self.clock)
        initial = self.service.start(self.service.build)
        with control_socket(socket, self.service):
            controls = self.read_controls()
            with watch_file(self.workspace.live(self.settings["livePath"])) as observed_origin:
                full = self.read("full")
                controls["full"] = {"sourceFileNotifications": observed_origin()}
            if min(controls["full"]["sourceFileNotifications"][key] for key in ("openNotifications", "readNotifications")) < 1:
                raise ValueError("The complete read did not observe fixture origin I/O")
            partial = self.read("recovery:1", partial=True)
            stop = self.record("service_stop", "control", ["stop", "--pid", initial["serviceProcessId"]], timed=True)
            start = self.record("service_start", "control", ["start", "--service-build", self.service.build], timed=True)
            if start[1]["serviceProcessId"] == initial["serviceProcessId"]:
                raise ValueError("Expected a new fixture service process after restart")
            recovered = self.read("recovery:2")
            recovered_ref = self.refs["recoveredState"]
            self.workspace.state(self.workspace.database(), recovered_ref, self.workspace.baseline)
            concurrent, concurrent_origin = self.joined_file_operations()
        return [full, partial, stop, start, recovered, *concurrent], {
            "httpControls": controls, "copyRejections": cases,
            "baselineStateRef": baseline_ref, "recoveredStateRef": recovered_ref,
            "evictionBaselineStateRef": eviction_baseline_ref, "capacity": capacity,
            "catalogs": self.settings["database"]["catalogs"],
            "concurrentOriginNotifications": concurrent_origin,
        }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", type=Path, required=True)
    parser.add_argument("--object-url", required=True)
    parser.add_argument("--live-path", required=True)
    parser.add_argument("--events-output", required=True)
    args = parser.parse_args()
    scene = FixtureWorkspace(args.configuration)
    settings = scene.settings
    obj = settings["runtimeContext"]["object"]
    if (args.object_url, args.live_path) != (obj["objectURL"], settings["livePath"]):
        raise ValueError("Expected the registered URL and live fixture path")
    if Path.cwd().resolve() != scene.retained:
        raise ValueError("Run the native collector from the disposable evidence workspace")
    if [sys.executable, "-B", *sys.argv[:-6]] != settings["runtimeObserver"]["commandArgs"]:
        raise ValueError("The native collector command differs from the registered command")
    if digest(Path(__file__)) != settings["runtimeObserver"]["collectorBuild"]:
        raise ValueError("The native collector differs from the registered build")
    path = scene.record(args.events_output)
    provisioner_root = Path(__file__).resolve().parents[2] / "POC-06-baidu-cloud"
    sys.path.insert(0, str(provisioner_root))
    import provision_openlist

    clock = CaptureClock.inherit()
    service = FixtureService(scene.root, settings | {"objectURL": args.object_url}, provision_openlist)
    if service.argv != settings["runtimeObserver"]["serviceCommandArgs"]:
        raise ValueError("The owned OpenList command differs from the registered command")
    try:
        rows, auxiliary = JointRuntime(scene, service, clock).collect(scene.root / "control.sock")
        result = {"schemaVersion": 1, "kind": "local_storage_runtime_output", "context": settings["runtimeContext"],
                  "processId": str(os.getpid()), "clockDomainId": settings["runtimeObserver"]["clockDomainId"],
                  "operations": [op for op, _ in rows]}
        rendered = json.dumps(result, sort_keys=True) + "\n"
        with path.open("x", encoding="utf-8") as stream:
            stream.write(rendered)
        with scene.record(settings["nativeArtifacts"]["httpControls"]).open("x", encoding="utf-8") as stream:
            json.dump(auxiliary, stream, sort_keys=True)
            stream.write("\n")
        sys.stdout.write(rendered)
    finally:
        service.close()


if __name__ == "__main__":
    main()

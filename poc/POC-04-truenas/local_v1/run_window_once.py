"""Bootstrap and run one prior-approved POC-004 window in private Linux namespaces."""

from argparse import ArgumentParser, SUPPRESS
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

import yaml

from assemble_observations import assemble
from capture_window import capture_collector, reap_owned_process
from file_actions import copy_verified
from fixture_workspace import FixtureWorkspace
from native_capture import digest


def time_left(expires, operation_limit):
    cleanup_budget = 60
    remaining = (expires - datetime.now(timezone.utc)).total_seconds() - cleanup_budget
    if remaining <= 0:
        raise TimeoutError("The approved window has no remaining time for this phase and cleanup")
    return min(remaining, operation_limit)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def read_approved_inputs(args, draft, reviewer):
    resource = json.loads(args.resource_approval.read_bytes())
    sample = json.loads(args.sample_approval.read_bytes())
    profile = draft["settings"]["stateContext"]["acceptanceProfile"]
    local = draft["resourceConfigurationCandidate"]
    actual = resource["configuration"]
    if (resource["taskId"], resource["resourceId"], resource["acceptanceProfile"], resource["status"]) != (
            draft["taskId"], draft["resourceId"], profile, "approved"):
        raise ValueError("Expected a prior approval for this exact resource and local profile")
    if actual["draftSha256"] != digest(args.draft) or any(actual[key] != value for key, value in local.items()):
        raise ValueError("Resource approval does not bind the exact prospective settings")
    if resource["approvedBy"] != reviewer or sample["approver"] != reviewer:
        raise ValueError("The resource and immutable sample approvals must bind the task's independent reviewer")
    expected_sample = draft["sampleCandidate"]
    if (sample["taskId"], sample["sampleId"], sample["immutableId"], sample["decision"], sample["checksum"]) != (
            draft["taskId"], expected_sample["id"], expected_sample["immutableId"], "approved", expected_sample["checksum"]):
        raise ValueError("Expected an approval for the fixed immutable input")
    if digest(args.sample) != expected_sample["checksum"] or args.sample.stat().st_size != draft["sampleBytes"]:
        raise ValueError("The selected sample differs from the approved input")
    stamp = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    if not max(stamp(resource["approvedAt"]), stamp(sample["approvedAt"]), stamp(resource["validFrom"])) <= now < stamp(resource["validUntil"]):
        raise ValueError("The resource, sample and current time do not permit this execution window")
    return stamp(resource["validUntil"])


def seed_payloads(args, scene_settings, root, records):
    expected_size = scene_settings["sampleBytes"]
    expected_hash = scene_settings["sampleChecksum"]
    fixture_input = records / scene_settings["inputArtifactRef"]
    with args.sample.open("rb") as original, fixture_input.open("xb") as retained:
        shutil.copyfileobj(original, retained)
    payloads = scene_settings["baselinePayloads"].values()
    physical_paths = [records / ref for ref in payloads]
    physical_paths += [root / "volume" / scene_settings["livePath"], root / "volume" / scene_settings["capacity"]["liveCachePath"]]
    for destination in physical_paths:
        copy_verified(root, fixture_input.relative_to(root).as_posix(), destination.relative_to(root).as_posix(),
                      expected_checksum=expected_hash, expected_bytes=expected_size)
    return fixture_input


def initialize_database(command, timeout):
    completed = False
    with subprocess.Popen(command, start_new_session=True) as child:
        try:
            code = child.wait(timeout=timeout)
            if code != 0:
                raise subprocess.CalledProcessError(code, command)
            completed = True
        finally:
            if not completed:
                reap_owned_process(child)


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("draft", "resource-approval", "sample-approval", "sample", "bootstrap", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--inside-disposable-namespace", action="store_true", help=SUPPRESS)
    args = parser.parse_args()
    draft = json.loads(args.draft.read_bytes())
    project = Path(__file__).resolve().parents[3]
    registry = yaml.safe_load((project / "specs/coordination/active-work.yaml").read_bytes())
    entries = [entry for entry in registry["tasks"] if entry["taskId"] == draft["taskId"]]
    if len(entries) != 1 or entries[0]["status"] != "in_progress" or entries[0]["reviewer"] == entries[0]["implementer"]:
        raise ValueError("The active task must have its real independent reviewer")
    expires = read_approved_inputs(args, draft, entries[0]["reviewer"])
    settings = draft["settings"]
    interpreter = Path(sys.executable)
    cfg = Path(settings["runtimeObserver"]["commandArgs"][-1])
    root = cfg.parent
    module = Path(__file__).resolve().parent
    if root != Path("/var/tmp/guize-poc006-poc004-attempt001") or root.exists() or not root.is_absolute():
        raise ValueError("Expected a fresh approved POC-004 dedicated local directory")
    approved_commit = draft["acceptedActual"]
    subprocess.run(["git", "-C", str(project), "merge-base", "--is-ancestor", approved_commit, "HEAD"], check=True, timeout=15)
    for path, identity in draft["fixedGitObjects"].items():
        command = ["git", "-C", str(project), "rev-parse", f"HEAD:{path}"]
        if subprocess.check_output(command, text=True, timeout=10).strip() != identity:
            raise ValueError(f"The actual execution base differs from the approved Git object for {path}")
    for name, sha in draft["collectorSource"].items():
        if digest(module / name) != sha:
            raise ValueError(f"The executed module differs from the approved artifact {name}")
    for name, sha in draft["runtimeBinaryHashes"].items():
        if digest(Path(name)) != sha:
            raise ValueError(f"The executed tool or bootstrap differs from the approved artifact {Path(name).name}")
    if str(args.bootstrap.resolve(strict=True)) not in draft["runtimeBinaryHashes"]:
        raise ValueError("The database bootstrap must use the reviewed source")
    if not args.inside_disposable_namespace:
        identity = Path("/proc/self/ns/mnt").stat().st_ino
        env = dict(os.environ, GUIZE_POC004_PARENT_MOUNT_NAMESPACE=str(identity))
        executable = "/usr/bin/unshare"
        os.execve(executable, [executable, "--keep-caps", "-cmn", sys.executable, "-B", str(Path(__file__).resolve()),
                               "--inside-disposable-namespace", *sys.argv[1:]], env)
    if str(interpreter) not in draft["runtimeBinaryHashes"] or {n for _, n in socket.if_nameindex()} != {"lo"}:
        raise ValueError("Use the approved executable inside a loopback-only network namespace")
    parent_namespace = int(os.environ["GUIZE_POC004_PARENT_MOUNT_NAMESPACE"])
    if Path("/proc/self/ns/mnt").stat().st_ino == parent_namespace or os.getuid() == 0:
        raise ValueError("Use a private mount namespace for the disposable storage volume")
    subprocess.run(["/usr/sbin/ip", "link", "set", "lo", "up"], check=True, timeout=time_left(expires, 10))

    os.umask(0o077)
    args.output.mkdir(mode=0o700)
    started = datetime.now(timezone.utc)
    root.mkdir(mode=0o700)
    records, volume, instance = (root / name for name in ("records", "volume", "database"))
    records.mkdir()
    volume.mkdir()
    evidence = records / settings["evidencePrefix"]
    evidence.mkdir(parents=True)
    logs = evidence / "schema-bootstrap"
    logs.mkdir()
    pg = Path(settings["database"]["psql"]).parent
    pg_env = dict(os.environ)
    lib = pg.parents[2] / "x86_64-linux-gnu"
    pg_env["LD_LIBRARY_PATH"] = str(lib) + ":" + pg_env.get("LD_LIBRARY_PATH", "")
    mounted = False
    capture_complete = False
    try:
        subprocess.run(["/usr/bin/mount", "-t", "tmpfs", "-o",
                        f"size={settings['capacity']['watermarks']['capacityBytes']},mode=0700,nosuid,nodev,noexec",
                        "guize-poc004-fixture", str(volume)], check=True, timeout=time_left(expires, 10))
        mounted = True
        for folder in ("source", "capacity"):
            (volume / folder).mkdir()
        fixture_input = seed_payloads(args, settings, root, records)
        (root / "changed-control.bin").write_bytes(b"Guize POC-004 synthetic mutation control\n")
        write_json(cfg, settings)
        write_json(root / "capacity-context.json", {**settings["stateContext"], "openlistBuild": settings["openListBuild"]})
        initialize_database(["/usr/bin/bash", str(args.bootstrap), str(project / "data/migrations"), str(instance), str(logs),
                             approved_commit], time_left(expires, 160))
        scene = FixtureWorkspace(cfg)
        os.environ["LD_LIBRARY_PATH"] = pg_env["LD_LIBRARY_PATH"]
        socket_directory = instance / "socket"
        catalogs = settings["database"]["catalogs"]
        for case, catalog in catalogs.items():
            template = "template0" if case == "restored" else "poc006_trial_template"
            subprocess.run([str(pg / "createdb"), "-h", str(socket_directory), "--template", template, catalog],
                           check=True, timeout=time_left(expires, 20))
            if case != "restored":
                database = scene.database(case)
                database.seed(fixture_input, timeout=time_left(expires, 30))
        receipt = capture_collector(scene, cfg, timeout=time_left(expires, 300))
        write_json(scene.record(settings["nativeArtifacts"]["runtimeExecution"]), receipt)
        report_ref = assemble(scene)
        if datetime.now(timezone.utc) >= expires:
            raise TimeoutError("Observation exceeded the approved field window")
        write_json(evidence / "case-topology.json", {"catalogs": catalogs, "sha256": settings["sampleChecksum"],
                                                    "schemaBootstrapRef": "schema-bootstrap/resource.json",
                                                    "schemaBootstrapUse": "Reuse the pinned schema initializer only",
                                                    "inputArtifactRef": settings["inputArtifactRef"],
                                                    "nativeResultRef": report_ref, "casesAreIndependent": True})
        capture_complete = True
    finally:
        stopped = False
        exported = False
        try:
            if (instance / "data").is_dir():
                control = [str(pg / "pg_ctl"), "-D", str(instance / "data")]
                status = subprocess.run([*control, "status"], env=pg_env, capture_output=True, timeout=10)
                if status.returncode == 0:
                    with (logs / "postgres-stop.txt").open("xb") as stream:
                        subprocess.run([*control, "-m", "fast", "-w", "stop"], env=pg_env, timeout=25, check=True,
                                       stdout=stream, stderr=subprocess.STDOUT)
                elif status.returncode != 3:
                    raise RuntimeError("The disposable PostgreSQL process state could not be established")
            stopped = True
        finally:
            try:
                shutil.copytree(records, args.output / "records")
                exported = True
            finally:
                if mounted:
                    subprocess.run(["/usr/bin/umount", str(volume)], check=True, timeout=15)
        if root.resolve(strict=True) != root or os.path.ismount(volume):
            raise RuntimeError("The exact disposable root did not fully detach")
        if stopped and exported:
            shutil.rmtree(root)
        ended = datetime.now(timezone.utc)
        write_json(args.output / "field-window.json", {"startedAt": started.isoformat(), "finishedAt": ended.isoformat(),
                     "resourceValidUntil": expires.isoformat(), "withinApprovedWindow": ended <= expires,
                     "privateRootCleaned": not root.exists(), "captureCompleted": capture_complete})
    if ended > expires:
        raise TimeoutError("The complete field setup, capture and cleanup crossed the approved window")


if __name__ == "__main__":
    main()

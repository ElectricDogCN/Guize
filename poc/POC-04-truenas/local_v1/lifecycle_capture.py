"""Execute file lifecycle operations on the registered disposable fixture."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path

from file_actions import copy_verified, fixture_path
from fixture_workspace import FixtureWorkspace, wait_for_file
from native_capture import ActionTiming, digest


def backup(scene, args, timing):
    output = scene.record(args.data)
    copied = scene.copy(scene.live(args.live), output)
    database = scene.database()
    archive_ref = scene.settings["metadataBackupRef"]
    archive = scene.record(archive_ref)
    receipt = database.backup(archive)
    scene.write_record(archive_ref + ".backup.json", {"archiveRef": archive_ref, **receipt})
    timing.finish()
    sources = scene.baseline | {scene.settings["oldReplicaId"]: (args.data, output)}
    state_hash = scene.state(database, args.state, sources)
    return {"livePath": args.live, "sourceSha256": scene.checksum, "outputRef": args.data,
            "outputSha256": copied["sha256"], "stateRef": args.state, "stateSha256": state_hash}


def mutate(scene, args, timing):
    live = scene.live(args.live)
    if digest(live) != scene.checksum or live.samefile(scene.baseline[scene.settings["oldReplicaId"]][1]):
        raise ValueError("The live control must start with verified bytes and stay separate from the formal replica")
    control = scene.settings["changedFixture"]
    changed = fixture_path(scene.root, control["relativePath"], must_exist=True)
    output = scene.record(args.readback)
    if control["checksum"] == scene.checksum:
        raise ValueError("The mutation control must have different bytes")
    for source, target, replace in ((changed, live, True), (live, output, False)):
        copy_verified(scene.root, source.relative_to(scene.root).as_posix(), target.relative_to(scene.root).as_posix(),
                      expected_checksum=control["checksum"], expected_bytes=control["bytes"], replace=replace)
    timing.finish()
    return {"livePath": args.live, "beforeSha256": scene.checksum,
            "outputRef": args.readback, "outputSha256": digest(output)}


def restore(scene, args, timing):
    if args.state != scene.settings["restoredStateRef"]:
        raise ValueError("Unexpected restored state artifact")
    source = scene.record(args.backup_data, present=True)
    live = scene.live(args.live)
    old = scene.settings["oldReplicaId"]
    sources = scene.baseline | {old: (args.backup_data, source)}
    database = scene.database()
    backup_state = json.loads(scene.record(args.backup_state, present=True).read_bytes())
    candidate = scene.settings["newReplicaId"]
    pending_ref = scene.settings["nativeArtifacts"]["pendingData"]
    pending = scene.record(pending_ref, present=True)
    current = database.snapshot(sources | {candidate: (pending_ref, pending)}, scene.context)
    copying = [entry for entry in current["replicas"] if entry["replicaId"] == candidate]
    if len(copying) != 1 or copying[0]["state"] != "COPYING":
        raise ValueError("The governed candidate must actually be COPYING during backup restoration")
    current["replicas"] = [entry for entry in current["replicas"] if entry["replicaId"] != candidate]
    baseline_state = ("assets", "sourceMappings", "retention", "replicas", "caches")
    if any(current[field] != backup_state[field] for field in baseline_state):
        raise ValueError("The verified backup state changed before restoration")
    scene.copy(source, live, replace=True)
    archive_ref = scene.settings["metadataBackupRef"]
    archive = scene.record(archive_ref, present=True)
    receipt = scene.database("restored").restore(archive)
    scene.write_record(archive_ref + ".restore.json", {"archiveRef": archive_ref, **receipt})
    timing.finish()
    with scene.restore_ready.open("x", encoding="ascii") as receipt:
        receipt.write("restored\n")
    state = scene.record(args.state)
    wait_for_file(state)
    return {"livePath": args.live, "sourceRef": args.backup_data, "sourceSha256": digest(source),
            "stateRef": args.state, "stateSha256": digest(state)}


def readback(scene, args, timing):
    if not scene.restore_ready.is_file() or args.data != scene.settings["restoredDataRef"]:
        raise ValueError("Expected the observed restore action and its registered readback")
    output = scene.record(args.data)
    live = scene.live(args.live)
    copied = scene.copy(live, output)
    timing.finish()
    state_ref = scene.settings["restoredStateRef"]
    sources = scene.baseline | {scene.settings["oldReplicaId"]: (args.data, output)}
    restored_database = scene.database("restored")
    state_hash = scene.state(restored_database, state_ref, sources)
    return {"livePath": args.live, "outputRef": args.data, "outputSha256": copied["sha256"],
            "stateRef": state_ref, "stateSha256": state_hash}


def migrate(scene, args, timing):
    old = scene.settings["oldReplicaId"]
    new = scene.settings["newReplicaId"]
    if (args.from_replica, args.to_replica) != (old, new):
        raise ValueError("Unexpected old and new fixture replicas")
    old_ref, source = scene.baseline[old]
    pending = scene.record(args.pending)
    output = scene.record(args.data)
    database = scene.database()
    database.begin_migration()
    with source.open("rb") as initial, pending.open("xb") as partial:
        partial.write(initial.read(min(scene.byte_count // 2, 1024 * 1024)))
        partial.flush()
        os.fsync(partial.fileno())
    copying = scene.state(database, args.copying_state, scene.baseline | {new: (args.pending, pending)})
    scene.copy(source, output)
    # Preserve the actual COPYING state until the concurrent restore reads it.
    wait_for_file(scene.record(scene.settings["restoredStateRef"]))
    database.finish_migration(output)
    timing.finish()
    verified = scene.state(database, args.verified_state, scene.baseline | {new: (args.data, output)})
    return {"sourceRef": old_ref, "sourceSha256": digest(source), "pendingRef": args.pending,
            "pendingSha256": digest(pending), "outputRef": args.data, "outputSha256": digest(output),
            "copyingStateRef": args.copying_state, "copyingStateSha256": copying,
            "verifiedStateRef": args.verified_state, "verifiedStateSha256": verified}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", type=Path, required=True)
    commands = parser.add_subparsers(dest="verb", required=True)
    operations = (
        ("backup", "backup", backup, ("live", "data", "state")),
        ("mutate", "mutate_live", mutate, ("live", "readback")),
        ("restore", "restore", restore, ("backup-data", "backup-state", "live", "state")),
        ("readback", "readback", readback, ("live", "data")),
        ("migrate", "migration", migrate, ("from-replica", "to-replica", "pending", "data", "copying-state", "verified-state")),
    )
    for verb, operation, function, flags in operations:
        command = commands.add_parser(verb)
        command.set_defaults(operation=operation, run=function)
        for flag in flags:
            command.add_argument(f"--{flag}", required=True)
    args = parser.parse_args()
    scene = FixtureWorkspace(args.configuration)
    details = args.run(scene, args, ActionTiming())
    print(json.dumps({"schemaVersion": 1, "kind": "local_storage_runtime_result", "operationId": args.operation,
                      "processId": str(os.getpid()), "exitCode": 0, "details": details}))


if __name__ == "__main__":
    main()

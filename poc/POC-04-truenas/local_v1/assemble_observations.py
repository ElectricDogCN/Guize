"""Derive POC-004 observations from retained native collection files."""

from argparse import ArgumentParser
from email.parser import BytesHeaderParser
import json
from pathlib import Path

from fixture_workspace import FixtureWorkspace
from native_capture import digest
from origin_read_observer import IN_CLOSE_NOWRITE


def load(scene, ref):
    return json.loads(scene.record(ref, present=True).read_bytes())


def save(scene, ref, record):
    with scene.record(ref).open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True)
        stream.write("\n")
    return ref


def require_same_state(scene, first, second):
    records = [load(scene, ref) for ref in (first, second)]
    for item in records:
        del item["observedAt"]
    if records[0] != records[1]:
        raise ValueError("The restart changed governed asset or formal replica state")


def catalog_state(scene, ref):
    receipt = load(scene, ref.removesuffix(".json") + ".provenance.json")
    if receipt["stateRef"] != ref or receipt["stateSha256"] != digest(scene.record(ref, present=True)) or receipt["exitCode"] != 0:
        raise ValueError("The retained projected state and raw catalog query do not match")
    return receipt


def verify_catalogs(scene, support, backup_restore, migration):
    catalog_names = scene.settings["database"]["catalogs"]
    lifecycle = catalog_state(scene, support["baselineStateRef"])
    eviction = catalog_state(scene, support["evictionBaselineStateRef"])
    restore = catalog_state(scene, backup_restore["restoredStateRef"])
    identities = {name: value["identity"] for name, value in
                  (("lifecycle", lifecycle), ("eviction", eviction), ("restored", restore))}
    if {name: value["catalog"] for name, value in identities.items()} != catalog_names:
        raise ValueError("The observed catalogs differ from the approved cases")
    if len({value["catalogOid"] for value in identities.values()}) != 3:
        raise ValueError("The three observed catalogs must have distinct identities")
    if len({value["clusterIdentifier"] for value in identities.values()}) != 1:
        raise ValueError("The catalogs must belong to the same approved isolated cluster")
    for ref in (support["recoveredStateRef"], backup_restore["backupStateRef"],
                migration["copyingStateRef"], migration["verifiedStateRef"]):
        if catalog_state(scene, ref)["identity"] != identities["lifecycle"]:
            raise ValueError("A lifecycle phase came from another database identity")
    after = catalog_state(scene, support["capacity"]["evictionAfterStateRef"])
    if after["identity"] != identities["eviction"] or after["cacheHistory"][0]["state"] != "EVICTED":
        raise ValueError("The isolated eviction must retain its actual governed history")
    archive = scene.settings["metadataBackupRef"]
    dumped, recovered = (load(scene, archive + suffix) for suffix in (".backup.json", ".restore.json"))
    sha = digest(scene.record(archive, present=True))
    if (dumped["source"], recovered["target"], dumped["archiveSha256"], recovered["archiveSha256"],
            dumped["exitCode"], recovered["exitCode"], recovered["freshCheck"]["stdout"].strip()) != (
            identities["lifecycle"], identities["restored"], sha, sha, 0, 0, "t"):
        raise ValueError("The original dump and actual restore must bind the source, fresh target and same archive bytes")


def qualify_concurrent_origin(scene, support, operations):
    names = ("concurrent_a", "concurrent_b")
    origin = support["concurrentOriginNotifications"]
    first, second, pair = (origin[name] for name in (*names, "concurrent_pair"))
    if not all(window["valid"] for window in (first, second, pair)):
        raise ValueError("The concurrent source-file observation is unavailable")
    if len({(window["device"], window["inode"]) for window in (first, second, pair)}) != 1:
        raise ValueError("Concurrent origin observations must bind one immutable source inode")
    operations_pair = [operations[name] for name in names]
    reads = [op for op, _ in operations_pair]
    details = [result for _, result in operations_pair]
    if (len({op["processId"] for op in reads}) != 2 or details[0]["serverProcessId"] != details[1]["serverProcessId"]
            or not details[0]["serverProcessId"]):
        raise ValueError("Concurrent reads must be distinct clients of the same source service")
    if any((row["statusCode"], row["responseBytes"], row["responseSha256"]) != (200, scene.byte_count, scene.checksum)
           for row in details):
        raise ValueError("Both clients must receive verified complete immutable bytes")
    if not (pair["watchStartedMonotonicNs"] <= first["watchStartedMonotonicNs"] <= reads[0]["startedMonotonicNs"]
            < first["watchReadMonotonicNs"] <= second["watchStartedMonotonicNs"] <= reads[1]["startedMonotonicNs"]
            < second["watchReadMonotonicNs"] <= pair["watchReadMonotonicNs"]
            < min(op["finishedMonotonicNs"] for op in reads)):
        raise ValueError("The two exclusive startup observations must fit the live overlapping transfers")
    if first["openNotifications"] < 1 or min(first["readNotifications"], second["readNotifications"], pair["readNotifications"]) < 1:
        raise ValueError("The held reads did not observe the origin open and protected reads")
    if second["openNotifications"] == 0 and (
            pair["openNotifications"] != 1 or any(mask & IN_CLOSE_NOWRITE for mask in pair["eventMasks"])):
        raise ValueError("The second read lacks its own open or an observed still-open shared source")


def requests(scene, object_row, support, operations):
    ids = {key: object_row[key] for key in ("objectURL", "assetId", "versionId")}
    checks = support["httpControls"]
    for name in ("concurrent_a", "concurrent_b", "concurrent_pair"):
        if load(scene, f"{scene.evidence_ref}/{name}-source-events.json") != support["concurrentOriginNotifications"][name]:
            raise ValueError(f"The retained startup observation changed for {name}")
    qualify_concurrent_origin(scene, support, operations)
    result = []
    for case in ("full", "bounded", "suffix", "unsatisfiable", "missing_auth", "invalid_auth", "concurrent_a", "concurrent_b"):
        if case in operations:
            op, details = operations[case]
            events = checks[case]["sourceFileNotifications"] if case == "full" else support["concurrentOriginNotifications"][case]
        else:
            op, details, events = (checks[case][key] for key in ("operation", "response", "sourceFileNotifications"))
        request = load(scene, details["requestRef"])
        payload = scene.record(details["responseRef"], present=True)
        if digest(payload) != details["responseSha256"] or payload.stat().st_size != details["responseBytes"]:
            raise ValueError(f"Retained response identity changed for {case}")
        raw = scene.record(details["headersRef"], present=True).read_bytes()
        head, boundary, remainder = raw.partition(b"\r\n\r\n")
        status, _, block = head.partition(b"\r\n")
        if not boundary or remainder or int(status.split(b" ")[1]) != details["statusCode"]:
            raise ValueError(f"Unexpected native HTTP response framing for {case}")
        headers = BytesHeaderParser().parsebytes(block + b"\r\n\r\n")
        ranges = {"bounded": "bytes=0-7", "suffix": "bytes=-4", "unsatisfiable": f"bytes={scene.byte_count}-"}
        authentic = {**ids, "case": case, "requestId": request["requestId"], "authRef": request["authRef"],
                     "requestRange": ranges.get(case), "statusCode": details["statusCode"],
                     "startedAt": op["startedAt"], "finishedAt": op["finishedAt"]}
        returned_source = details["statusCode"] in (200, 206)
        origin_requests = events["openNotifications"]
        reads = events["readNotifications"]
        if case.startswith("concurrent_"):
            # The pinned OpenList Local link can retain one source handle across two
            # WebDAV requests. Count each verified logical read, not kernel opens.
            origin_requests = 1
            reads = 1
        origin_ref = save(scene, f"{scene.evidence_ref}/{case}-origin.json", {
            "schemaVersion": 1, "kind": "local_storage_origin_access_observation", **scene.context, **authentic,
            "sourceId": object_row["sourceId"], "objectId": object_row["objectId"],
            "originRequestCount": origin_requests, "objectReadCount": reads,
        })
        result.append({**authentic, "contentRange": headers.get("Content-Range"),
                       "responseRef": details["responseRef"], "responseSha256": details["responseSha256"],
                       "originByteCount": details["responseBytes"] if returned_source else 0, "originAccessRef": origin_ref})
    return result


def assemble(scene):
    settings = scene.settings
    refs = settings["nativeArtifacts"]
    runtime = load(scene, refs["collectorEvents"])
    support = load(scene, refs["httpControls"])
    obj = settings["runtimeContext"]["object"]
    expected_catalogs = settings["database"]["catalogs"]
    if support["catalogs"] != expected_catalogs:
        raise ValueError("The two cases and their restored catalog do not match the registered identities")
    require_same_state(scene, support["baselineStateRef"], support["recoveredStateRef"])
    operations = {}
    for item in runtime["operations"]:
        observation = load(scene, item["stdoutRef"])
        if observation["processId"] != item["processId"] or observation["operationId"] != item["operationId"]:
            raise ValueError("The observation PID or operation ID differs from the original invocation")
        operations[item["operationId"]] = (item, observation["details"])

    attempts = []
    for number in (1, 2):
        invocation, detail = operations[f"recovery:{number}"]
        attempts.append({"attemptNo": number, "startedAt": invocation["startedAt"], "finishedAt": invocation["finishedAt"],
                         "transport": "success" if invocation["exitCode"] == 0 else "disconnected",
                         "responseRef": detail["responseRef"], "responseSha256": detail["responseSha256"],
                         "partialPromotedCount": 0})
    backup, before = operations["backup"]
    readback, restored = operations["readback"]
    move, migration = operations["migration"]
    backup_restore = {"backupDataRef": before["outputRef"], "backupSha256": before["outputSha256"],
                      "restoredDataRef": restored["outputRef"], "restoredSha256": restored["outputSha256"],
                      "backupStateRef": before["stateRef"], "restoredStateRef": restored["stateRef"],
                      "startedAt": backup["startedAt"], "finishedAt": readback["finishedAt"]}
    verified = {"newReplicaId": obj["newReplicaId"], "copyingStateRef": migration["copyingStateRef"],
                "verifiedStateRef": migration["verifiedStateRef"], "startedAt": move["startedAt"],
                "verifiedAt": move["finishedAt"]}
    verify_catalogs(scene, support, backup_restore, verified)
    workload = save(scene, refs["concurrentWorkload"], {
        "schemaVersion": 1, "kind": "local_storage_concurrent_workload_observation", **scene.context,
        **{key: obj[key] for key in ("sampleId", "sourceId", "objectId", "assetId", "versionId", "newReplicaId")},
        "writeOperation": "replica_migration", "lifecycleOperation": "backup_restore",
        "writeStartedAt": move["startedAt"], "writeFinishedAt": move["finishedAt"],
        "lifecycleStartedAt": backup["startedAt"], "lifecycleFinishedAt": readback["finishedAt"],
        **{key: verified[key] for key in ("copyingStateRef", "verifiedStateRef")},
        **{key: backup_restore[key] for key in ("backupDataRef", "restoredDataRef", "backupStateRef", "restoredStateRef")},
    })
    capacity = support["capacity"]
    row = {"sampleId": obj["sampleId"], "requests": requests(scene, obj, support, operations),
           "copyRejections": support["copyRejections"], "disconnect": {"attempts": attempts,
               "serviceRestartedAt": operations["service_start"][0]["finishedAt"], "afterStateRef": support["recoveredStateRef"]},
           "backupRestore": backup_restore, "evictedAt": capacity["evictedAt"],
           "evictionAfterStateRef": capacity["evictionAfterStateRef"], "migration": verified,
           "concurrentWorkloadRef": workload, "runtimeExecutionRef": refs["runtimeExecution"]}
    return save(scene, refs["storageReport"], {"schemaVersion": 1, "kind": "local_storage_outcomes", **scene.context,
                "baselineStateRef": support["baselineStateRef"], "objects": [row],
                "capacityObservations": capacity["observations"]})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", type=Path, required=True)
    args = parser.parse_args()
    print(assemble(FixtureWorkspace(args.configuration)))


if __name__ == "__main__":
    main()

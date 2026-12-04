"""Retain rejected fixture copies and the governed state immediately after each control."""

import os
from time import monotonic_ns

from file_actions import FixtureCopyMismatch
from native_capture import digest


def rejected_copies(scene, clock):
    old = scene.settings["oldReplicaId"]
    _, sample = scene.baseline[old]
    obj = scene.settings["runtimeContext"]["object"]
    database = scene.database()
    outcomes = []
    for case in ("incomplete", "hash_mismatch"):
        start = clock.utc(monotonic_ns())
        ref = f"{scene.evidence_ref}/{case}.bin"
        invalid = scene.record(ref)
        partial = case == "incomplete"
        with sample.open("rb") as source, invalid.open("xb") as target:
            first = source.read(scene.byte_count // 2)
            if not partial:
                first = bytes([first[0] ^ 1]) + first[1:]
            target.write(first)
            if not partial:
                while block := source.read(1024 * 1024):
                    target.write(block)
            target.flush()
            os.fsync(target.fileno())
        destination = scene.record(f"{scene.evidence_ref}/rejected-{case}-promotion.bin")
        try:
            scene.copy(invalid, destination)
        except FixtureCopyMismatch:
            if destination.exists():
                raise RuntimeError(f"The {case} control left a visible formal promotion destination")
        else:
            raise RuntimeError(f"The {case} fixture reached the formal promotion destination")
        finish = clock.utc(monotonic_ns())
        state = f"{scene.evidence_ref}/{case}-state.json"
        scene.state(database, state, scene.baseline)
        outcomes.append({"case": case, "assetId": obj["assetId"], "versionId": obj["versionId"],
                         "payloadRef": ref, "sha256": digest(invalid), "expectedSha256": scene.checksum,
                         "promotionDecision": "rejected", "afterStateRef": state, "startedAt": start,
                         "finishedAt": finish})
    return outcomes

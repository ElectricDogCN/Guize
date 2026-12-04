"""Measure storage admission and cache eviction on the dedicated fixture volume."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from file_actions import fixture_path
from native_capture import digest


class CapacityCycle:
    def __init__(self, scene):
        self.scene = scene
        self.config = scene.settings["capacity"]
        self.observer = self.config["observer"]
        self.raw = self.config["watermarks"]
        self.root = fixture_path(scene.root, self.config["sandboxRoot"], must_exist=True)
        if self.root != scene.volume or not os.path.ismount(self.root):
            raise ValueError("Capacity measurements require the approved dedicated volume mount")
        self.ledger = fixture_path(scene.root, self.config["ledgerPath"], must_exist=False)
        self.prefix = self.observer["commandArgs"]
        program = Path(__file__).with_name("capacity_probe.py").resolve(strict=True)
        if self.prefix[:3] != [sys.executable, "-B", str(program)] or digest(program) != self.observer["collectorBuild"]:
            raise ValueError("The approved native capacity observer differs from the executed observer")
        self.observations = []
        self.reservations = []
        self.paused = False
        disk = os.statvfs(self.root)
        if disk.f_frsize * disk.f_blocks != self.raw["capacityBytes"]:
            raise ValueError("The native capacity of the dedicated volume differs from the approved limit")
        self.block_size = disk.f_frsize

    def free(self) -> int:
        stat = os.statvfs(self.root)
        return stat.f_frsize * stat.f_bavail

    def observe(self, phase: str) -> dict:
        free = self.free()
        reserved = sum(item["bytes"] for item in self.reservations if item["state"] == "active")
        if free - reserved < self.raw["safetyFloorBytes"] or reserved > self.raw["maxReservedBytes"]:
            raise ValueError("The isolated ledger would violate the approved free-space or reservation limit")
        if self.paused:
            self.paused = free < self.raw["resumeFreeBytes"]
        else:
            self.paused = free <= self.raw["pauseFreeBytes"]
        decision = "paused" if self.paused else "admitted"
        ledger = {"reservations": self.reservations, "admissionEvent": {"phase": phase, "admission": decision}}
        temporary = self.ledger.with_suffix(".next")
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(ledger, stream)
        temporary.replace(self.ledger)
        sequence = len(self.observations) + 1
        arguments = [*self.prefix, "--root", str(self.root), "--volume", self.observer["volumeId"],
                     "--sequence", str(sequence)]
        ref = f"{self.scene.evidence_ref}/capacity-{sequence}.json"
        output = self.scene.record(ref)
        with output.open("xb") as stream:
            subprocess.run(arguments, cwd=self.scene.retained, stdout=stream, check=True, timeout=15)
        capture = json.loads(output.read_bytes())
        disk = capture["disk"]
        if capture["admissionEvent"] != ledger["admissionEvent"] or capture["reservations"] != ledger["reservations"]:
            raise ValueError("The native capacity snapshot differs from the atomically published decision")
        if disk["fragmentSize"] * disk["availableBlocks"] != free:
            raise ValueError("Another write changed the dedicated volume during admission observation")
        observation = {"phase": phase, "admission": decision, "freeBytes": free, "reservedBytes": reserved,
                       "observedAt": capture["observedAt"], "telemetryRef": ref}
        self.observations.append(observation)
        return observation

    def fill_volume(self) -> None:
        target = self.raw["pauseFreeBytes"]
        free = self.free()
        active = self.reservations[0]["bytes"]
        if target % self.block_size or free <= target or target - active < self.raw["safetyFloorBytes"]:
            raise ValueError("The fixed watermark and reservation cannot be reached safely")
        path = fixture_path(self.root, self.config["fillPath"], must_exist=False)
        with path.open("xb") as stream:
            os.posix_fallocate(stream.fileno(), 0, free - target)
            os.fsync(stream.fileno())

    def run(self, database, payloads) -> dict:
        self.observe("baseline")
        self.reservations.append({"reservationId": "fixture-output", "bytes": self.config["reservationBytes"],
                                  "state": "active"})
        self.fill_volume()
        self.observe("fill")
        if self.observe("pause")["admission"] != "paused":
            raise ValueError("Fixture admission did not pause at the approved low watermark")

        cache = fixture_path(self.root, self.config["liveCachePath"], must_exist=True)
        reference = payloads["cache_poc004"][1]
        if cache.samefile(reference) or digest(cache) != self.scene.checksum:
            raise ValueError("Only the matching disposable cache file can be removed")
        evicted_at = datetime.now(timezone.utc).isoformat()
        revision = database.advance_cache_eviction(database.cache_revision(), "EVICTING")
        cache.unlink()
        database.advance_cache_eviction(revision, "EVICTED")
        state = self.config["evictedStateRef"]
        self.scene.state(database, state, payloads)
        provenance = self.scene.record(state.removesuffix(".json") + ".provenance.json", present=True)
        history = json.loads(provenance.read_bytes())["cacheHistory"]
        if len(history) != 1 or (history[0]["id"], history[0]["state"], history[0]["revision"]) != ("cache_poc004", "EVICTED", revision + 1):
            raise ValueError("The evicted cache row must remain in this case's governed history")
        self.observe("evict")
        if self.observe("resume")["admission"] != "admitted":
            raise ValueError("Fixture admission did not resume after actual cache removal")
        self.reservations[0]["state"] = "released"
        self.observe("resume")
        return {"observations": self.observations, "evictedAt": evicted_at, "evictionAfterStateRef": state}

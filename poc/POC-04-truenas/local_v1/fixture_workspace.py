"""Resolve the disposable storage volume, retained evidence and fixture database."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep

from db_capture import FixtureDatabase
from file_actions import copy_verified, fixture_path
from native_capture import digest


def wait_for_file(path: Path, timeout: float = 25) -> None:
    deadline = monotonic() + timeout
    while not path.is_file():
        if monotonic() >= deadline:
            raise TimeoutError(f"The disposable window did not produce {path.name}")
        sleep(0.02)


class FixtureWorkspace:
    def __init__(self, configuration: Path):
        configuration = configuration.resolve(strict=True)
        self.settings = json.loads(configuration.read_bytes())
        self.root = configuration.parent
        self.retained = fixture_path(self.root, self.settings["recordsDirectory"], must_exist=True)
        self.volume = fixture_path(self.root, self.settings["volumeDirectory"], must_exist=True)
        if self.retained in self.volume.parents or self.volume in self.retained.parents or self.volume == self.retained:
            raise ValueError("The live volume and retained evidence must be separate directories")
        self.evidence_ref = self.settings["evidencePrefix"]
        self.evidence = fixture_path(self.retained, self.evidence_ref, must_exist=True)
        self.byte_count = self.settings["sampleBytes"]
        self.checksum = self.settings["sampleChecksum"]
        self.context = self.settings["stateContext"]
        self.restore_ready = fixture_path(self.root, "restore-action.ready", must_exist=False)
        names = self.settings["database"]["catalogs"]
        if set(names) != {"lifecycle", "eviction", "restored"} or len(set(names.values())) != len(names):
            raise ValueError("Lifecycle, cache eviction and restored state require distinct fixture catalogs")
        self.baseline = {
            identity: (ref, self.record(ref, present=True))
            for identity, ref in self.settings["baselinePayloads"].items()
        }

    def record(self, ref: str, *, present: bool = False) -> Path:
        path = fixture_path(self.retained, ref, must_exist=present)
        if path == self.evidence or not path.is_relative_to(self.evidence):
            raise ValueError("Expected an evidence file in this window's retained directory")
        return path

    def live(self, relative: str, *, present: bool = True) -> Path:
        if relative != self.settings["livePath"]:
            raise ValueError("Unexpected object on the disposable volume")
        return fixture_path(self.volume, relative, must_exist=present)

    def copy(self, source: Path, target: Path, *, replace: bool = False) -> dict:
        return copy_verified(self.root, source.relative_to(self.root).as_posix(),
                             target.relative_to(self.root).as_posix(), expected_checksum=self.checksum,
                             expected_bytes=self.byte_count, replace=replace)

    def database(self, case: str = "lifecycle") -> FixtureDatabase:
        settings = self.settings["database"]
        socket = fixture_path(self.root, settings["socketDirectory"], must_exist=True)
        return FixtureDatabase(Path(settings["psql"]), self.root, socket, settings["catalogs"][case])

    def state(self, database: FixtureDatabase, ref: str, sources: dict) -> str:
        payload, provenance = database.observe(sources, self.context)
        identity = self.write_record(ref, payload)
        self.write_record(ref.removesuffix(".json") + ".provenance.json", {"stateRef": ref, "stateSha256": identity, **provenance})
        return identity

    def write_record(self, ref: str, payload: dict) -> str:
        output = self.record(ref)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(payload, stream, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temporary, output)
        finally:
            if temporary is not None:
                temporary.unlink()
        return digest(output)

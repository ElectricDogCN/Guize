"""Project governed metadata from the disposable POC-004 PostgreSQL database."""

import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from native_capture import digest


def bind_payloads(
    projection: dict,
    payloads: dict[str, tuple[str, Path]],
    context: dict,
) -> dict:
    """Bind each observed replica and cache row to its retained file bytes."""
    expected = {"observedAt", "assets", "sourceMappings", "retention", "replicas", "caches"}
    if projection.keys() != expected:
        raise ValueError("Unexpected governed state projection")
    if any(len(projection[key]) != 1 for key in ("assets", "sourceMappings", "retention")):
        raise ValueError("Expected one governed fixture asset, source mapping and retention record")
    state = {**context, **projection, "kind": "local_storage_state", "schemaVersion": 1}
    for collection, key in (("replicas", "replicaId"), ("caches", "cacheId")):
        state[collection] = []
        for row in projection[collection]:
            ref, path = payloads[row[key]]
            logical = PurePosixPath(ref)
            if logical.is_absolute() or not logical.parts or ".." in logical.parts:
                raise ValueError("Expected a repository-relative retained payload")
            observed = digest(path)
            if row["state"] != "COPYING" and observed != "sha256:" + str(row["verifiedHash"]):
                raise ValueError(f"Retained payload differs from governed checksum for {row[key]}")
            public_row = {name: value for name, value in row.items() if name != "verifiedHash"}
            state[collection].append(public_row | {"payloadRef": logical.as_posix(), "sha256": observed})
    return state


class FixtureDatabase:
    def __init__(self, psql: Path, root: Path, socket_directory: Path, database: str):
        root = root.resolve(strict=True)
        socket_directory = socket_directory.resolve(strict=True)
        if not socket_directory.is_dir() or socket_directory == root or not socket_directory.is_relative_to(root):
            raise ValueError("Expected a Unix socket directory inside the disposable environment")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", database):
            raise ValueError("Expected a disposable database name")
        self.cwd = root
        self.database = database
        self.socket = socket_directory
        self.bin = psql.resolve(strict=True).parent
        self.command = [
            str(psql.resolve(strict=True)), "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
            "-h", str(socket_directory), "-d", database,
        ]
        self.environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
        if self.query("-c", "SHOW listen_addresses") != "":
            raise ValueError("The disposable fixture database must use only its Unix socket")

    def query(self, *arguments: str) -> str:
        return self.psql(*arguments).stdout.strip()

    def psql(self, *arguments: str, timeout: float = 30):
        return subprocess.run(
            [*self.command, *arguments], cwd=self.cwd, env=self.environment,
            capture_output=True, check=True, text=True, encoding="utf-8", timeout=timeout,
        )

    def identity(self) -> dict:
        raw = self.query("-c", "SELECT jsonb_build_object('catalog', current_database(), 'catalogOid', "
                         "(SELECT oid::text FROM pg_database WHERE datname=current_database()), "
                         "'clusterIdentifier', (SELECT system_identifier::text FROM pg_control_system()), "
                         "'postmasterStartedAt', pg_postmaster_start_time(), "
                         "'tcpListenAddresses', current_setting('listen_addresses'))")
        return json.loads(raw)

    def seed(self, sample: Path, *, timeout: float = 30) -> None:
        source = Path(__file__).with_name("fixture_seed.sql")
        sample_hash = digest(sample).removeprefix("sha256:")
        self.psql("-v", f"sample_size={sample.stat().st_size}", "-v", f"sample_sha={sample_hash}", "-f", str(source),
                  timeout=timeout)

    def backup(self, archive: Path) -> dict:
        source = self.identity()
        with archive.open("xb") as stream:
            process = subprocess.run([str(self.bin / "pg_dump"), "--no-password", "--host", str(self.socket),
                            "--dbname", self.database, "--format=custom", "--no-owner", "--no-privileges"],
                           cwd=self.cwd, env=self.environment, stdout=stream, stderr=subprocess.PIPE,
                           text=True, encoding="utf-8", check=True, timeout=40)
        return {"source": source, "commandArgs": process.args, "exitCode": process.returncode,
                "stderr": process.stderr, "archiveSha256": digest(archive)}

    def restore(self, archive: Path) -> dict:
        before = self.identity()
        fresh = self.psql("-c", "SELECT to_regnamespace('storage') IS NULL")
        if fresh.stdout.strip() != "t":
            raise ValueError("The backup must be restored to the fresh disposable catalog")
        process = subprocess.run([str(self.bin / "pg_restore"), "--no-password", "--host", str(self.socket),
                        "--dbname", self.database, "--exit-on-error", "--single-transaction", "--no-owner",
                        "--no-privileges", str(archive)], cwd=self.cwd, env=self.environment, check=True, timeout=40,
                         capture_output=True, text=True, encoding="utf-8")
        after = self.identity()
        if before != after:
            raise ValueError("The restore must retain the same observed target catalog identity")
        return {"target": after, "commandArgs": process.args, "exitCode": process.returncode,
                "stdout": process.stdout, "stderr": process.stderr, "archiveSha256": digest(archive),
                "freshCheck": {"commandArgs": fresh.args, "exitCode": fresh.returncode, "stdout": fresh.stdout}}

    def snapshot(self, payloads: dict[str, tuple[str, Path]], context: dict) -> dict:
        state, _ = self.observe(payloads, context)
        return state

    def observe(self, payloads: dict[str, tuple[str, Path]], context: dict) -> tuple[dict, dict]:
        query = Path(__file__).with_name("state_projection.sql")
        process = self.psql("-f", str(query))
        result = json.loads(process.stdout)
        if result["identity"]["catalog"] != self.database or result["identity"]["tcpListenAddresses"] != "":
            raise ValueError("The captured state does not come from the expected socket-only catalog")
        return bind_payloads(result["projection"], payloads, context), {
            "commandArgs": process.args, "exitCode": process.returncode, "stdout": process.stdout,
            "stderr": process.stderr, "identity": result["identity"], "cacheHistory": result["cacheHistory"],
        }

    def begin_migration(self) -> None:
        source = Path(__file__).with_name("begin_migration.sql")
        self.query("-f", str(source))

    def finish_migration(self, installed: Path) -> None:
        source = Path(__file__).with_name("finish_migration.sql")
        sample_hash = digest(installed).removeprefix("sha256:")
        self.query("-v", f"readback_size={installed.stat().st_size}", "-v", f"readback_sha={sample_hash}",
                   "-f", str(source))

    def cache_revision(self) -> int:
        return int(self.query("-c", "SELECT revision FROM storage.cache_entry WHERE id = 'cache_poc004' "
                                  "AND state = 'COMPLETE_CACHE'"))

    def advance_cache_eviction(self, revision: int, state: str) -> int:
        if not isinstance(revision, int) or revision < 1 or state not in {"EVICTING", "EVICTED"}:
            raise ValueError("Expected a valid fixture cache transition")
        changed = self.query("-c", f"SELECT storage.advance_expired_cache('cache_poc004', {revision}, '{state}')")
        if changed != str(revision + 1):
            raise ValueError(f"The fixture cache did not transition to {state}")
        return revision + 1

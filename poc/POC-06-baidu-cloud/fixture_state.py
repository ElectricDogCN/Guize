"""Use Guize's PostgreSQL migrations for POC-006 state assertions in a fixture database."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit


SOURCE = "src_poc006"
OBJECT = "obj_poc006"
EVIDENCE_OBJECT = "poc006-sample-a"
ASSET = "ast_poc006"
VERSION = "ver_poc006"


class FixtureState:
    def __init__(self, psql: Path, socket_dir: Path, database: str, *, evidence_identity: bool = False):
        self.psql = psql.resolve(strict=True)
        self.socket_dir = socket_dir.resolve(strict=True)
        self.database = database
        self.evidence_identity = evidence_identity
        if (self.psql.name != "psql" or self.socket_dir.name != "socket"
                or not self.socket_dir.parent.name.startswith("guize-poc006-")
                or not (self.socket_dir / ".s.PGSQL.5432").is_socket()
                or not re.fullmatch(r"poc006_trial_[a-z0-9_]{1,32}", database)):
            raise ValueError("Use an isolated POC-006 PostgreSQL socket and test database")

    def _sql(self, statement: str, **variables: str | int) -> str:
        command = [
            str(self.psql), "-X", "--no-password", "--quiet", "--tuples-only", "--no-align",
            "--host", str(self.socket_dir), "--port", "5432", "--dbname", self.database,
            "--set", "ON_ERROR_STOP=1",
        ]
        for key, value in variables.items():
            command.extend(("--set", f"{key}={value}"))
        environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
        result = subprocess.run(command, input=statement, text=True, encoding="utf-8", env=environment,
                                capture_output=True, check=True, timeout=15)
        return result.stdout.strip()

    def seed(self, endpoint: str) -> None:
        url = urlsplit(endpoint)
        if (url.scheme, url.hostname) != ("http", "127.0.0.1") or url.username or url.password:
            raise ValueError("Seed the database with the local OpenList fixture endpoint")
        self._sql("""
BEGIN;
INSERT INTO source.data_source (id, name, kind, owner_id, status, endpoint, root_path)
VALUES ('src_poc006', 'Synthetic OpenList', 'WEBDAV', 'usr_poc006', 'ACTIVE', :'endpoint', 'fixture');
INSERT INTO source.sync_policy (data_source_id, revision, max_attempts, created_at)
VALUES ('src_poc006', 1, 3, clock_timestamp());
INSERT INTO task.task (id, type, owner_id, idempotency_scope, idempotency_key, status, priority, trace_id)
VALUES ('tsk_poc006', 'source.sync.v1', 'usr_poc006', 'poc006-local-sync', 'fixed-fixture-v1', 'RUNNING', 4, 'trace-poc006');
INSERT INTO source.sync_request (task_id, data_source_id, policy_revision, scope_key, mode)
VALUES ('tsk_poc006', 'src_poc006', 1, 'fixture', 'INCREMENTAL');
COMMIT;
""", endpoint=endpoint)

    def start_attempt(self, number: int) -> str:
        if type(number) is not int or not 1 <= number <= 3:
            raise ValueError("Expected a local attempt in the approved retry budget")
        job = f"job_poc006_{number}"
        self._sql("""
INSERT INTO source.sync_job (id, task_id, data_source_id, policy_revision, scope_key, mode, attempt_number, status, started_at)
VALUES (:'job', 'tsk_poc006', 'src_poc006', 1, 'fixture', 'INCREMENTAL', :'number'::integer, 'RUNNING', clock_timestamp());
""", job=job, number=number)
        return job

    def finish_attempt(self, job: str, outcome: str) -> None:
        if outcome not in {"SUCCEEDED", "PARTIAL_SUCCESS", "FAILED"}:
            raise ValueError("Expected a terminal source sync result")
        self._sql(r"""
UPDATE source.sync_job SET status = :'outcome', finished_at = clock_timestamp()
WHERE id = :'job' AND status = 'RUNNING'
RETURNING id AS finished_job \gset
""", job=job, outcome=outcome)

    def checkpoint(self, job: str, revision: int, cursor: str) -> None:
        self._sql("""
SELECT source.record_sync_checkpoint(:'job', :'revision'::bigint, :'cursor');
""", job=job, revision=revision, cursor=cursor)

    def store_verified_file(self, job: str, revision: int, cursor: str, name: str, data: bytes, digest: str) -> None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,63}", name) or sha256(data).hexdigest() != digest:
            raise ValueError("Read bytes differ from the approved immutable fixture")
        self._sql(r"""
BEGIN;
INSERT INTO asset.asset (id, canonical_title, asset_type, lifecycle_status)
VALUES ('ast_poc006', :'name', 'OTHER', 'ACTIVE') ON CONFLICT (id) DO NOTHING;
INSERT INTO source.object (
    id, data_source_id, asset_id, provider_object_id, current_path, current_filename, size_bytes, etag,
    provider_hash, last_seen_at, sync_status, availability_status
) VALUES (
    'obj_poc006', 'src_poc006', 'ast_poc006', :'provider_object', 'fixture/' || :'name', :'name',
    :'size'::bigint, :'digest', :'digest', clock_timestamp(), 'SYNCED', 'AVAILABLE'
) ON CONFLICT (data_source_id, provider_object_id) DO NOTHING;
INSERT INTO asset.version (
    id, asset_id, version_number, origin_source_object_id, content_length, mime_type, hash_status, created_reason
) VALUES (
    'ver_poc006', 'ast_poc006', 1, 'obj_poc006', :'size'::bigint, 'application/octet-stream', 'FULL_VERIFIED', 'LOCAL_FIXTURE'
) ON CONFLICT (id) DO NOTHING;
INSERT INTO asset.content_hash (asset_version_id, algorithm, hash_value, scope, verified_at, verified_by)
VALUES ('ver_poc006', 'SHA256', :'digest', 'FULL', clock_timestamp(), 'usr_poc006')
ON CONFLICT (asset_version_id, algorithm, hash_value, scope) DO NOTHING;
UPDATE asset.asset SET current_version_id = 'ver_poc006'
WHERE id = 'ast_poc006' AND current_version_id IS NULL;
SELECT source.record_sync_checkpoint(:'job', :'revision'::bigint, :'cursor') AS accepted_revision
FROM asset.asset a
JOIN asset.version v ON v.id = a.current_version_id AND v.asset_id = a.id
JOIN source.object o ON o.id = v.origin_source_object_id AND o.asset_id = a.id
JOIN asset.content_hash h ON h.asset_version_id = v.id
WHERE (a.id, v.id, o.id, o.data_source_id) = ('ast_poc006', 'ver_poc006', 'obj_poc006', 'src_poc006')
  AND o.current_filename = :'name' AND o.size_bytes = :'size'::bigint AND v.content_length = o.size_bytes
  AND o.provider_object_id = :'provider_object' AND o.provider_hash = :'digest'
  AND h.algorithm = 'SHA256' AND h.scope = 'FULL' AND h.hash_value = :'digest'
  AND o.availability_status = 'AVAILABLE'
\gset
COMMIT;
""", job=job, revision=revision, cursor=cursor, name=name, size=len(data), digest=digest,
                      provider_object=EVIDENCE_OBJECT if self.evidence_identity else "fixture-object-a")

    def mark_source_unavailable(self, job: str, revision: int, cursor: str) -> None:
        self._sql(r"""
BEGIN;
WITH unavailable AS (
    UPDATE source.object
    SET availability_status = 'UNAVAILABLE', revision = revision + 1
    WHERE id = 'obj_poc006' AND data_source_id = 'src_poc006' AND availability_status = 'AVAILABLE'
    RETURNING id, revision, current_path
)
INSERT INTO source.object_history (source_object_id, source_revision, operation, old_path)
SELECT id, revision, 'DELETE', current_path FROM unavailable;
SELECT source.record_sync_checkpoint(:'job', :'revision'::bigint, :'cursor') AS accepted_revision
FROM source.object o
JOIN asset.asset a ON a.id = o.asset_id
JOIN asset.version v ON v.id = a.current_version_id AND v.origin_source_object_id = o.id
WHERE (o.id, o.data_source_id, a.id, v.id) = ('obj_poc006', 'src_poc006', 'ast_poc006', 'ver_poc006')
  AND o.availability_status = 'UNAVAILABLE'
\gset
COMMIT;
""", job=job, revision=revision, cursor=cursor)

    def snapshot(self) -> dict:
        result = self._sql("""
SELECT jsonb_build_object(
    'assets', COALESCE((
        SELECT jsonb_agg(jsonb_build_object('assetId', id, 'versionId', current_version_id))
        FROM asset.asset WHERE id = 'ast_poc006'
    ), '[]'),
    'sourceObjects', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'sourceId', data_source_id,
            'objectId', CASE WHEN :'evidence_identity'::boolean THEN provider_object_id ELSE id END,
            'versionId', CASE WHEN :'evidence_identity'::boolean THEN 'sha256:' || provider_hash ELSE provider_hash END,
            'availability', CASE availability_status
                WHEN 'AVAILABLE' THEN 'available' WHEN 'UNAVAILABLE' THEN 'source_unavailable' ELSE 'unknown' END
        )) FROM source.object WHERE id = 'obj_poc006'
    ), '[]'),
    'links', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'sourceId', data_source_id,
            'objectId', CASE WHEN :'evidence_identity'::boolean THEN provider_object_id ELSE id END,
            'assetId', asset_id))
        FROM source.object WHERE id = 'obj_poc006'
    ), '[]'),
    'checkpoint', (
        SELECT jsonb_build_object('revision', revision, 'cursor', cursor_value, 'job', job_id)
        FROM source.sync_checkpoint WHERE (data_source_id, policy_revision, scope_key, mode) =
            ('src_poc006', 1, 'fixture', 'INCREMENTAL')
    )
);
""", evidence_identity=str(self.evidence_identity).lower())
        return json.loads(result)

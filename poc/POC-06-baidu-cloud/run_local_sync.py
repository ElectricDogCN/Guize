"""Run bounded OpenList reads against an isolated PostgreSQL reconciliation fixture."""

from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from fixture_state import FixtureState
from openlist_webdav import OpenListWebdav
from source_retry import retry_source


def read_fixture_request(path: Path, expected_digest: str, sample_id: str) -> tuple[dict, dict[str, int]]:
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected_digest:
        raise ValueError("The synthetic fixture manifest differs from its approved digest")
    inventory = json.loads(raw)
    if (inventory["taskId"], inventory["scope"]) != ("POC-006", "GENERIC_OPENLIST_SANDBOX"):
        raise ValueError("Expected the approved local synthetic fixture manifest")
    sample, = [item for item in inventory["fixtures"] if item["id"] == sample_id]
    if sample["classification"] != "synthetic" or sample["immutableId"] != "sha256:" + sample["sha256"]:
        raise ValueError("Expected an immutable synthetic sample")
    expected_files = {item["path"]: item["byteCount"] for item in inventory["fixtures"]}
    if len(expected_files) != len(inventory["fixtures"]) or len(expected_files) != 2:
        raise ValueError("Expected the two uniquely named synthetic listing fixtures")
    return sample, expected_files


def execute(client: OpenListWebdav, state: FixtureState, sample: dict, expected_files: dict[str, int],
            operation: str, attempt: int) -> dict:
    before = state.snapshot()
    revision = before["checkpoint"]["revision"] if before["checkpoint"] is not None else 0
    job = state.start_attempt(attempt)
    outcome = "FAILED"
    records = {}
    try:
        listing = retry_source(client.list_files, max_attempts=3, max_backoff=2)
        records["listing"] = [asdict(item) for item in listing.attempts]
        if listing.succeeded:
            observed = {entry.name: entry.size for entry in listing.value}
            expected = dict(expected_files)
            if operation == "reconcile":
                del expected[sample["path"]]
            if observed != expected:
                raise ValueError("The complete WebDAV listing differs from the approved fixture state")
            if operation == "reconcile":
                if not before["assets"]:
                    raise ValueError("Reconciliation requires a previously archived sample absent from a complete listing")
                state.mark_source_unavailable(job, revision, "fixture-unavailable")
                outcome = "SUCCEEDED"
            elif operation == "checkpoint":
                state.checkpoint(job, revision, "fixture-discovered")
                outcome = "PARTIAL_SUCCESS"
            else:
                read = retry_source(lambda: client.read_file(sample["path"]), max_attempts=3, max_backoff=2)
                records["read"] = [asdict(item) for item in read.attempts]
                if read.succeeded:
                    body = read.value.body
                    if len(body) != sample["byteCount"] or sha256(body).hexdigest() != sample["sha256"]:
                        raise ValueError("The observed OpenList bytes differ from the fixed sample")
                    records["received"] = {"byteCount": len(body), "sha256": sha256(body).hexdigest(),
                                           "httpStatus": read.value.status, "etag": read.value.etag}
                    state.store_verified_file(job, revision, "fixture-accepted", sample["path"], body, sample["sha256"])
                    outcome = "SUCCEEDED"
    finally:
        state.finish_attempt(job, outcome)
    return {"job": job, "attempt": attempt, "operation": operation, "outcome": outcome,
            "before": before, "after": state.snapshot(), "transport": records}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("checkpoint", "ingest", "reconcile"))
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--credentials", type=Path, required=True)
    parser.add_argument("--fixture-manifest", type=Path, required=True)
    parser.add_argument("--fixture-manifest-sha256", required=True)
    parser.add_argument("--sample", required=True)
    parser.add_argument("--psql", type=Path, required=True)
    parser.add_argument("--socket", type=Path, required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--seed", action="store_true")
    parser.add_argument("--evidence-identity", action="store_true",
                        help="Record the native provider object ID and a qualified content digest")
    args = parser.parse_args()
    if args.receipt.exists():
        parser.error("Use an unused receipt path for every observed action")
    repository = Path(__file__).resolve().parents[2]
    credentials_path = args.credentials.resolve(strict=True)
    if credentials_path.is_relative_to(repository):
        parser.error("Use the fixture principal from the private external sandbox directory")
    credentials = json.loads(credentials_path.read_bytes())
    client = OpenListWebdav(args.endpoint, credentials["username"], credentials["password"])
    state = FixtureState(args.psql, args.socket, args.database, evidence_identity=args.evidence_identity)
    sample, expected_files = read_fixture_request(args.fixture_manifest, args.fixture_manifest_sha256, args.sample)
    if args.seed:
        state.seed(client.endpoint)
    result = execute(client, state, sample, expected_files, args.operation, args.attempt)
    receipt = {"taskId": "POC-006", "scope": "GENERIC_OPENLIST_SANDBOX",
               "inputManifestSha256": args.fixture_manifest_sha256, "sampleId": sample["id"], **result}
    with args.receipt.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(receipt, stream, indent=2, default=lambda timestamp: timestamp.isoformat(), allow_nan=False)
        stream.write("\n")
    print(json.dumps({"taskId": "POC-006", "job": result["job"], "outcome": result["outcome"]}))
    return 0 if result["outcome"] != "FAILED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

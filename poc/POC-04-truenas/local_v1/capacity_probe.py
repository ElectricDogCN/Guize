"""Read kernel capacity and the fixture's current reservation ledger."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
import sys


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--volume", required=True)
    parser.add_argument("--sequence", type=int, required=True)
    args = parser.parse_args()
    if args.sequence < 1:
        parser.error("The observation sequence must be positive")
    context = json.loads(args.context.read_bytes())
    allowed = {"configurationRef", "acceptanceProfile", "subjectVersion", "inputSamples", "openlistBuild"}
    if set(context) != allowed:
        parser.error("Expected the fixed storage observation context")
    ledger = json.loads(args.ledger.read_bytes())
    if set(ledger) != {"reservations", "admissionEvent"}:
        parser.error("Expected an atomic reservation and admission snapshot")
    root = args.root.resolve(strict=True)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        observed = os.fstatvfs(fd)
        observed_at = datetime.now(timezone.utc).isoformat()
    finally:
        os.close(fd)
    with Path(__file__).open("rb") as source:
        build = "sha256:" + file_digest(source, "sha256").hexdigest()
    report = {
        "schemaVersion": 1,
        "kind": "native_storage_capacity_capture",
        "context": {key: value for key, value in context.items() if key != "openlistBuild"},
        "collectorBuild": build,
        "commandArgs": [sys.executable, "-B", *sys.argv],
        "processId": os.getpid(),
        "exitCode": 0,
        "sandboxRoot": str(root),
        "volumeId": args.volume,
        "openlistBuild": context["openlistBuild"],
        "sequence": args.sequence,
        "observedAt": observed_at,
        "disk": {
            "fragmentSize": observed.f_frsize,
            "totalBlocks": observed.f_blocks,
            "availableBlocks": observed.f_bavail,
        },
        "reservations": ledger["reservations"],
        "admissionEvent": ledger["admissionEvent"],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

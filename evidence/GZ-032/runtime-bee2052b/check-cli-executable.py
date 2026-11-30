"""Check genuine CLI process output and exit status on the current platform."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("expected_digest")
    parser.add_argument("source_commit")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    digest = hashlib.file_digest(binary.open("rb"), "sha256").hexdigest()
    if digest != args.expected_digest:
        raise SystemExit("CLI binary digest differs from the independently built artifact")

    records = []
    for flags, expected_code in (
        ([], 0),
        (["help"], 0),
        (["--help"], 0),
        (["-h"], 0),
        (["version"], 0),
        (["--version"], 0),
        (["unknown"], 2),
        (["help", "extra"], 2),
        (["version", "extra"], 2),
        (["--version", "--help"], 2),
    ):
        output = subprocess.run(
            [str(binary), *flags], capture_output=True, encoding="utf-8",
            check=False, timeout=10,
        )
        if expected_code:
            passed = not output.stdout and "Usage: guizectl" in output.stderr
        elif flags in (["version"], ["--version"]):
            passed = output.stdout == "guizectl 0.1.0-dev\n" and not output.stderr
        else:
            passed = (
                "Usage: guizectl" in output.stdout
                and "version" in output.stdout
                and "help" in output.stdout
                and not output.stderr
            )
        records.append({
            "arguments": flags,
            "expectedExitCode": expected_code,
            "actualExitCode": output.returncode,
            "stdout": output.stdout,
            "stderr": output.stderr,
            "passed": passed and output.returncode == expected_code,
        })

    print(json.dumps({
        "sourceCommit": args.source_commit,
        "runtime": sys.platform,
        "binarySha256": digest,
        "invocations": records,
    }, indent=2))
    return 0 if all(record["passed"] for record in records) else 1


if __name__ == "__main__":
    sys.exit(main())

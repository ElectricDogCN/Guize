"""Exercise an exact OPS-041 test Git blob against the failed POC-008 snapshot."""

from argparse import ArgumentParser
import ast
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType
import unittest


FAILED_WAIT = "17e81006623f4f6da6da9da326a891e965385827"
TEST_FILE = "tests/governance/test_check_schemas.py"
SCHEMA_SCRIPT = "scripts/check-schemas.py"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("implementation_checkout", type=Path)
    parser.add_argument("implementation_sha")
    parser.add_argument("waiting_checkout", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()

    def git(repo, *parts):
        return subprocess.check_output(["git", "-C", str(repo), *parts])

    if git(args.waiting_checkout, "rev-parse", "HEAD").decode().strip() != FAILED_WAIT:
        raise ValueError("Expected the preserved exact failed wait snapshot")
    if git(args.waiting_checkout, "status", "--porcelain"):
        raise ValueError("The preserved checkout must remain clean")
    original = git(args.waiting_checkout, "show", f"{FAILED_WAIT}:{TEST_FILE}")
    updated = git(args.implementation_checkout, "show", f"{args.implementation_sha}:{TEST_FILE}")
    if updated == original:
        raise ValueError("Expected the approved fixture test change")
    original_runtime = git(args.waiting_checkout, "show", f"{FAILED_WAIT}:{SCHEMA_SCRIPT}")
    current_runtime = git(args.implementation_checkout, "show", f"{args.implementation_sha}:{SCHEMA_SCRIPT}")
    if original_runtime != current_runtime:
        raise ValueError("The combined replay requires identical runtime checker bytes")

    module_name = "guize_wait_fixture_compatibility"
    test_file = str((args.waiting_checkout / TEST_FILE).resolve(strict=True))
    module = ModuleType(module_name)
    module.__file__ = test_file
    sys.modules[module_name] = module
    exec(compile(updated, test_file, "exec"), module.__dict__)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    if suite.countTestCases() != 14:
        raise ValueError("The original test file's 14 case identities must remain")
    tests = [test.id().removeprefix(module_name + ".") for group in suite for test in group]
    original_test_ids = {
        f"{test_class.name}.{method.name}"
        for test_class in ast.parse(original).body if isinstance(test_class, ast.ClassDef)
        for method in test_class.body
        if isinstance(method, ast.FunctionDef) and method.name.startswith("test_")
    }
    if set(tests) != original_test_ids:
        raise ValueError("The fixture implementation changed the original case identities")
    log = StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    if git(args.waiting_checkout, "status", "--porcelain"):
        raise ValueError("Test replay changed the preserved waiting checkout")

    args.output_dir.mkdir()
    raw = log.getvalue().encode("utf-8")
    (args.output_dir / "combined-replay.log").write_bytes(raw)
    report = {
        "incomingWaitingCommit": FAILED_WAIT,
        "fixtureImplementation": args.implementation_sha,
        "testBlobSha256": sha256(updated).hexdigest(),
        "runtimeCheckerSha256Both": sha256(current_runtime).hexdigest(),
        "methods": tests,
        "tested": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "combinedReplayLogSha256": sha256(raw).hexdigest(),
        "canonicalCheckoutUnchanged": True,
        "officialCiReplacement": False,
    }
    (args.output_dir / "receipt.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report))
    return 0 if result.wasSuccessful() and not result.skipped else 1


if __name__ == "__main__":
    sys.exit(main())

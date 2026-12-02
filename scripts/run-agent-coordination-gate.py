#!/usr/bin/env python3
"""Run the mandatory Agent Coordination mode for the current Task.

Implementation work is validated against its Active Work path claims. A
reservation, blocked-state update, cancellation, or Completion PR intentionally
changes canonical lifecycle metadata outside implementation output paths; those
narrow transitions are validated against the target branch by the mandatory
Program History/Transitions/Finalization checks. This dispatcher therefore
runs task-specific coordination only for implementation/review/integration and
runs global Registry validation for metadata-only lifecycle PRs.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any

import yaml

RECOVERY_SPEC = importlib.util.spec_from_file_location(
    "guize_coordination_dispatch_recovery", os.path.join(os.path.dirname(__file__), "check-program-lifecycle-guards.py")
)
RECOVERY = importlib.util.module_from_spec(RECOVERY_SPEC)
assert RECOVERY_SPEC and RECOVERY_SPEC.loader
RECOVERY_SPEC.loader.exec_module(RECOVERY)

IMPLEMENTATION_TASK_STATES = {"in_progress", "review", "integration"}
METADATA_TASK_STATES = {"reserved", "blocked", "cancelled", "completed"}
PROGRAM_PLAN = "specs/coordination/program-plan.yaml"
NONE_VALUES = {"", "NONE", "none", "null", "N/A", "n/a"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Dispatch the Agent Coordination gate")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--task", default="")
    parser.add_argument("--base-ref", default="")
    parser.add_argument("--head-ref", default="")
    parser.add_argument("--branch-name", default="")
    parser.add_argument(
        "--coordination-script",
        default="scripts/check-agent-coordination.py",
        help="Override only for isolated dispatcher tests",
    )
    parser.add_argument('--paired-scope-base')
    parser.add_argument('--paired-outcomes-file', type=Path)
    return parser.parse_args()


def find_task_file(root: str, task_id: str) -> str | None:
    directory = os.path.join(root, "specs", "tasks")
    exact = os.path.join(directory, f"{task_id}.md")
    if os.path.isfile(exact):
        return exact
    if not os.path.isdir(directory):
        return None
    matches = sorted(
        os.path.join(directory, name)
        for name in os.listdir(directory)
        if name.startswith(task_id + "-") and name.endswith(".md")
    )
    return matches[0] if len(matches) == 1 else None


def task_document(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        content = handle.read()
    if not content.startswith("---"):
        raise ValueError("Task Spec has no YAML front matter")
    parts = content.split("---", 2)
    if len(parts) < 3:
        raise ValueError("Task Spec front matter is not terminated")
    document: Any = yaml.safe_load(parts[1])
    if not isinstance(document, dict):
        raise ValueError("Task Spec front matter is not a mapping")
    return document


def task_status(path: str) -> str:
    return str(task_document(path).get("status") or "")


def as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    text = str(value or "").strip()
    if text in NONE_VALUES:
        return []
    return [part.strip() for part in text.strip("[]").split(",") if part.strip()]


def load_program_plan(root: str) -> tuple[dict[str, Any] | None, list[str]]:
    path = os.path.join(root, PROGRAM_PLAN)
    if not os.path.isfile(path):
        return None, []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            plan: Any = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        return None, [f"Cannot read canonical Program Plan lifecycle state: {exc}"]
    if not isinstance(plan, dict):
        return None, ["Canonical Program Plan is not a mapping"]
    return plan, []


def validate_completed_foundation_specs(root: str, plan: dict[str, Any]) -> list[str]:
    """Preserve schema-versioned Foundation completion; limit legacy exception."""
    errors: list[str] = []
    for foundation in plan.get("foundationTasks") or []:
        if not isinstance(foundation, dict) or foundation.get("status") != "completed":
            continue
        task_id = str(foundation.get("taskId") or "")
        spec = find_task_file(root, task_id)
        if not spec:
            errors.append(f"Completed Foundation task {task_id} has no unique Task Spec")
            continue
        try:
            document = task_document(spec)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"Completed Foundation task {task_id} Task Spec is unreadable: {exc}")
            continue
        schema_version = document.get("schemaVersion")
        status = document.get("status")
        if schema_version is None:
            if status not in {"approved", "completed"}:
                errors.append(
                    f"Legacy completed Foundation task {task_id} Task Spec has invalid status {status!r}"
                )
        elif status != "completed":
            errors.append(
                f"schemaVersion {schema_version} completed Foundation task {task_id} Task Spec "
                f"status must remain completed, got {status!r}"
            )
    return errors


def validate_completed_program_specs(root: str, plan: dict[str, Any]) -> list[str]:
    """Reject completed Program tasks whose Task Spec identity has drifted."""
    errors: list[str] = []
    scalar_pairs = {
        "title": "titleZh",
        "workPackage": "workPackage",
        "riskLevel": "riskLevel",
        "coordinationGroup": "coordinationGroup",
        "wave": "wave",
        "integrationOrder": "integrationOrder",
        "exitGate": "exitGate",
    }
    list_fields = (
        "dependsOn",
        "requirementIds",
        "moduleIds",
        "producesContracts",
        "consumesContracts",
    )

    for task in plan.get("tasks") or []:
        if not isinstance(task, dict) or task.get("status") != "completed":
            continue
        task_id = str(task.get("taskId") or "")
        spec = find_task_file(root, task_id)
        if not spec:
            errors.append(f"Completed Program task {task_id} has no unique Task Spec")
            continue
        try:
            document = task_document(spec)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"Completed Program task {task_id} Task Spec is unreadable: {exc}")
            continue

        if document.get("status") != "completed":
            errors.append(
                f"Completed Program task {task_id} Task Spec status must be exactly completed, "
                f"got {document.get('status')!r}"
            )
        if document.get("programPlan") != PROGRAM_PLAN:
            errors.append(
                f"Completed Program task {task_id} Task Spec programPlan must be {PROGRAM_PLAN}"
            )
        if document.get("programTaskId") != task_id or document.get("id") != task_id:
            errors.append(
                f"Completed Program task {task_id} Task Spec identity does not match its Program task"
            )
        if document.get("coordinationMode") != "registry":
            errors.append(
                f"Completed Program task {task_id} Task Spec coordinationMode must remain registry"
            )
        for plan_field, spec_field in scalar_pairs.items():
            if str(document.get(spec_field, "")) != str(task.get(plan_field, "")):
                errors.append(
                    f"Completed Program task {task_id} Task Spec {spec_field} does not match "
                    f"Program Plan {plan_field}"
                )
        if task.get("issue") is not None and str(document.get("issue", "")) != str(
            task.get("issue")
        ):
            errors.append(
                f"Completed Program task {task_id} Task Spec issue does not match Program Plan"
            )
        for field in list_fields:
            if as_list(document.get(field)) != [str(item) for item in task.get(field) or []]:
                errors.append(
                    f"Completed Program task {task_id} Task Spec {field} does not match Program Plan"
                )
    return errors


def run_coordination(args, executor=subprocess.run) -> int:
    root = os.path.abspath(args.repo_root)
    script = args.coordination_script
    if not os.path.isabs(script):
        script = os.path.join(root, script)
    if not os.path.isfile(script):
        print(f"FAIL: Coordination checker does not exist: {script}")
        return 2

    plan, lifecycle_errors = load_program_plan(root)
    if plan is not None:
        lifecycle_errors.extend(validate_completed_foundation_specs(root, plan))
        lifecycle_errors.extend(validate_completed_program_specs(root, plan))
    if lifecycle_errors:
        for error in lifecycle_errors:
            print(f"FAIL: {error}")
        return 2

    command = [sys.executable, script, "--repo-root", root]
    if args.task:
        path = find_task_file(root, args.task)
        if not path:
            print(f"FAIL: Task Spec not found for {args.task}")
            return 2
        try:
            status = task_status(path)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            print(f"FAIL: Cannot read Task Spec status for {args.task}: {exc}")
            return 2
        if status in IMPLEMENTATION_TASK_STATES:
            command += ["--task", args.task]
            if args.base_ref:
                command += ["--base-ref", args.base_ref]
            if args.head_ref:
                command += ["--head-ref", args.head_ref]
            if args.branch_name:
                command += ["--branch-name", args.branch_name]
        elif status in METADATA_TASK_STATES:
            label = {
                "reserved": "Reservation PR",
                "blocked": "Blocked-state metadata PR",
                "cancelled": "Cancellation PR",
                "completed": "Completion PR",
            }[status]
            if status == "completed" and args.base_ref and args.head_ref:
                before = RECOVERY.load_ref(root, args.base_ref, PROGRAM_PLAN)
                if isinstance(before, dict) and RECOVERY.completed_evidence_candidate(before, plan, args.task):
                    repair_errors: list[str] = []
                    RECOVERY.validate_evidence_repair(root, args.base_ref, args.head_ref, args.task, args.branch_name, repair_errors)
                    if repair_errors:
                        for error in repair_errors:
                            print(f"FAIL: {error}")
                        return 2
                    label = "Post-completion Evidence repair PR"
            print(
                f"INFO: {args.task} is a {label}; exact target-base lifecycle and file scope "
                "are validated by the mandatory Program History/Transitions/Finalization gates."
            )
        else:
            print(f"FAIL: Unsupported Task status for coordination dispatch: {status!r}")
            return 2

    result = executor(command, cwd=root, check=False)
    return result.returncode


def has_stable_history_lease_window(root):
    """Use native history when a live lease can change within this CI job."""
    now = datetime.now(timezone.utc)
    end = now + timedelta(minutes=30)
    try:
        registry = yaml.safe_load((Path(root) / "specs/coordination/active-work.yaml").read_bytes())
        tasks = registry["tasks"]
        if not isinstance(tasks, list):
            return False
        for entry in tasks:
            lease = entry["lease"]
            acquired = datetime.fromisoformat(str(lease["acquiredAt"]).replace("Z", "+00:00"))
            expires = datetime.fromisoformat(str(lease["expiresAt"]).replace("Z", "+00:00"))
            if not acquired <= now < end < expires:
                return False
    except (KeyError, OSError, TypeError, ValueError, yaml.YAMLError):
        return False
    return True


class ImmutableHistory:
    """Share only an exact successful history invocation in this gate pair."""

    def __init__(self):
        self.results = {}

    def state(self, root):
        status = subprocess.run(
            ["git", "-C", root, "status", "--porcelain", "--untracked-files=all"],
            capture_output=True, check=False,
        )
        if status.returncode or status.stdout:
            return None
        # A clean status may hide paths marked assume-unchanged or skip-worktree.
        index = subprocess.run(
            ["git", "-C", root, "ls-files", "-v", "-z"], capture_output=True, check=False,
        )
        entries = index.stdout.rstrip(b"\0").split(b"\0")
        if index.returncode or not index.stdout or any(not entry.startswith(b"H ") for entry in entries):
            return None
        view = RECOVERY.repair_module()._immutable_git_view(root)
        if view is None or not has_stable_history_lease_window(root):
            return None
        environment = json.dumps(sorted(os.environ.items()), separators=(",", ":")).encode()
        return view, sha256(environment).digest()

    def run(self, command, *, cwd, capture_output, text):
        state = self.state(cwd)
        key = (state, tuple(command))
        if state is not None and key in self.results:
            return self.results[key]
        result = subprocess.run(command, cwd=cwd, capture_output=capture_output, text=text)
        if state is not None and result.returncode == 0 and self.state(cwd) == state:
            self.results[key] = result
        return result


def load_sibling(filename):
    source = Path(__file__).resolve().with_name(filename)
    spec = importlib.util.spec_from_file_location("guize_paired_" + source.stem, source)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load native gate {filename}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def native_executor(filename, history):
    gate = load_sibling(filename)
    native = Path(gate.__file__).resolve()

    def execute(command, *, cwd, check):
        if Path(command[1]).resolve() != native:
            return subprocess.run(command, cwd=cwd, check=check)
        try:
            status = gate.main(command[2:], history_runner=history.run)
        except SystemExit as error:
            status = error.code
        return CompletedProcess(command, int(status or 0))

    return execute


def paired_checks(args):
    history = ImmutableHistory()
    coordination_status = scope_status = 1
    try:
        coordination_status = run_coordination(
            args, native_executor("check-agent-coordination.py", history)
        )
    finally:
        scope = load_sibling("run-task-scope-gate.py")
        print("Running native Task Scope in the same Git checkout", flush=True)
        scope_status = scope.main(
            ["--repo-root", args.repo_root, "--task", args.task, "--base", args.paired_scope_base],
            scope_executor=native_executor("check-task-scope.py", history),
        )
        if args.paired_outcomes_file:
            with args.paired_outcomes_file.open("a", encoding="utf-8") as stream:
                for key, value in (("native_coordination", coordination_status), ("native_scope", scope_status)):
                    stream.write(f"{key}={'success' if value == 0 else 'failure'}\n")
    return coordination_status or scope_status


def main() -> int:
    args = parse_args()
    if not args.paired_scope_base:
        return run_coordination(args)
    if not args.task or not args.base_ref or not args.head_ref or not args.branch_name:
        print("FAIL: Paired checks require the complete Task Git context")
        return 2
    return paired_checks(args)


if __name__ == "__main__":
    sys.exit(main())

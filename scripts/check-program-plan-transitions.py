#!/usr/bin/env python3
"""Validate Guize Program lifecycle transitions against the integration base.

The checker compares the exact target-base snapshot with the proposed HEAD. It
permits only the current task's declared lifecycle transition, the required POC
status mirror, and the canonical GZ-018 resolution of BRANCH-PROTECTION. All
other Program, Registry, ledger and file changes remain fail-closed.
"""

from __future__ import annotations

import argparse
import copy
import fnmatch
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

import yaml

RECOVERY_SPEC = importlib.util.spec_from_file_location(
    "guize_transition_recovery", os.path.join(os.path.dirname(__file__), "check-program-lifecycle-guards.py")
)
RECOVERY = importlib.util.module_from_spec(RECOVERY_SPEC)
assert RECOVERY_SPEC and RECOVERY_SPEC.loader
RECOVERY_SPEC.loader.exec_module(RECOVERY)

PLANNING_SPEC = importlib.util.spec_from_file_location(
    "guize_transition_planning", os.path.join(os.path.dirname(__file__), "program-planning-revision.py")
)
PLANNING = importlib.util.module_from_spec(PLANNING_SPEC)
assert PLANNING_SPEC and PLANNING_SPEC.loader
PLANNING_SPEC.loader.exec_module(PLANNING)

ACTORS_SPEC = importlib.util.spec_from_file_location(
    "guize_transition_actors", os.path.join(os.path.dirname(__file__), "reservation-role-amendment.py")
)
ACTORS = None
if os.path.isfile(os.path.join(os.path.dirname(__file__), "reservation-role-amendment.py")):
    assert ACTORS_SPEC and ACTORS_SPEC.loader
    ACTORS = importlib.util.module_from_spec(ACTORS_SPEC)
    ACTORS_SPEC.loader.exec_module(ACTORS)

# Optional only for older fixture snapshots; absence grants no branch exception.
MIGRATION = None
_migration_path = os.path.join(os.path.dirname(__file__), "work-branch-migration.py")
if os.path.isfile(_migration_path):
    _migration_spec = importlib.util.spec_from_file_location("guize_transition_work_branch", _migration_path)
    assert _migration_spec and _migration_spec.loader
    MIGRATION = importlib.util.module_from_spec(_migration_spec)
    _migration_spec.loader.exec_module(MIGRATION)

PLAN = "specs/coordination/program-plan.yaml"
ACTIVE = "specs/coordination/active-work.yaml"
LEDGER = "specs/coordination/task-completions.yaml"
TASK_DIR = "specs/tasks"
ACTIVE_STATES = {"reserved", "in_progress", "blocked", "review", "integration"}
FINISHED_WAVE_STATES = {"completed", "cancelled"}
ALLOWED_ACTIVE_TRANSITIONS = {
    ("planned", "reserved"),
    ("blocked", "reserved"),
    ("reserved", "in_progress"),
    ("in_progress", "review"),
    ("review", "integration"),
    ("blocked", "in_progress"),
    ("in_progress", "blocked"),
    ("review", "blocked"),
    ("integration", "blocked"),
}
BLOCKER_OWNER_TASKS = {"BRANCH-PROTECTION": "GZ-018"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Program Plan transitions")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--base-ref", default="origin/main")
    parser.add_argument("--head-ref", default="HEAD")
    parser.add_argument("--task", default="")
    parser.add_argument("--branch-name", default="")
    return parser.parse_args()


def emit(status: str, message: str, details: Any | None = None) -> None:
    payload: dict[str, Any] = {"status": status, "message": message}
    if details is not None:
        payload["details"] = details
    print(json.dumps(payload, ensure_ascii=False))


def git(root: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, text=True, check=False
    )


def ref_exists(root: str, ref: str) -> bool:
    return bool(ref) and git(root, "rev-parse", "--verify", f"{ref}^{{commit}}").returncode == 0


def resolve_ref(root: str, ref: str) -> str | None:
    result = git(root, "rev-parse", f"{ref}^{{commit}}")
    return result.stdout.strip() if result.returncode == 0 else None


def read_ref(root: str, ref: str, path: str) -> str | None:
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True, encoding="utf-8", check=False
    )
    return result.stdout if result.returncode == 0 else None


def load_yaml_text(text: str | None) -> Any | None:
    if text is None:
        return None
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError:
        return None


def load_ref(root: str, ref: str, path: str) -> Any | None:
    return load_yaml_text(read_ref(root, ref, path))


def load_current(root: str, path: str) -> Any:
    with open(os.path.join(root, path), "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def mapping(items: list[dict[str, Any]] | None, key: str = "taskId") -> dict[str, dict[str, Any]]:
    return {
        str(item.get(key)): item
        for item in (items or [])
        if isinstance(item, dict) and item.get(key)
    }


def find_task_path(root: str, task_id: str, ref: str | None = None) -> str | None:
    exact = f"{TASK_DIR}/{task_id}.md"
    if ref:
        if read_ref(root, ref, exact) is not None:
            return exact
        result = git(root, "ls-tree", "-r", "--name-only", ref, TASK_DIR)
        if result.returncode != 0:
            return None
        matches = sorted(
            path
            for path in result.stdout.splitlines()
            if path.startswith(f"{TASK_DIR}/{task_id}-") and path.endswith(".md")
        )
        return matches[0] if len(matches) == 1 else None
    if os.path.isfile(os.path.join(root, exact)):
        return exact
    directory = os.path.join(root, TASK_DIR)
    if not os.path.isdir(directory):
        return None
    matches = sorted(
        f"{TASK_DIR}/{name}"
        for name in os.listdir(directory)
        if name.startswith(task_id + "-") and name.endswith(".md")
    )
    return matches[0] if len(matches) == 1 else None


def parse_front_matter(text: str | None) -> tuple[dict[str, Any], str]:
    if not text or not text.startswith("---"):
        return {}, text or ""
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    try:
        document = yaml.safe_load(parts[1])
    except yaml.YAMLError:
        return {}, parts[2]
    return (document if isinstance(document, dict) else {}), parts[2]


def as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    text = str(value or "").strip()
    if not text or text.upper() == "NONE":
        return []
    return [part.strip() for part in text.strip("[]").split(",") if part.strip()]


def section_paths(body: str, titles: tuple[str, ...]) -> list[str] | None:
    lines = body.splitlines()
    start: int | None = None
    wanted = tuple(value.lower() for value in titles)
    for index, line in enumerate(lines):
        if not line.strip().startswith("## "):
            continue
        title = re.sub(r"^##\s+", "", line.strip()).lower()
        if any(item in title for item in wanted):
            start = index + 1
            break
    if start is None:
        return None
    paths: list[str] = []
    for line in lines[start:]:
        stripped = line.strip()
        if stripped.startswith("## "):
            break
        match = re.match(r"[-*]\s+(.+)$", stripped)
        if not match:
            continue
        value = match.group(1).strip()
        quoted = re.search(r"`([^`]+)`", value)
        if quoted:
            value = quoted.group(1).strip()
        if value in {"无", "无。", "NONE", "none"}:
            continue
        if quoted or "/" in value or "*" in value or value.startswith("."):
            value = value.replace("\\", "/")
            while value.startswith("./"):
                value = value[2:]
            paths.append(value.rstrip("/"))
    return paths


def changed_files(root: str, base_ref: str, head_ref: str) -> set[str] | None:
    """Compare exact endpoints and retain both sides of rename/copy records."""
    result = git(root, "diff", "--name-status", "-M", base_ref, head_ref)
    if result.returncode != 0:
        return None
    paths: set[str] = set()
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if parts[0].startswith(("R", "C")) and len(parts) >= 3:
            paths.update({parts[1].strip(), parts[2].strip()})
        elif len(parts) >= 2:
            paths.add(parts[-1].strip())
    return paths


def compare_set(
    task_id: str,
    registry: dict[str, Any],
    planned: dict[str, Any],
    registry_key: str,
    planned_key: str,
    errors: list[str],
) -> None:
    left = set(registry.get(registry_key) or [])
    right = set(planned.get(planned_key) or [])
    if left != right:
        errors.append(
            f"Active task {task_id} {registry_key}={sorted(left)} does not match "
            f"Program Plan {planned_key}={sorted(right)}"
        )


def validate_active_program_scope(
    plan: dict[str, Any], active: dict[str, Any], errors: list[str]
) -> None:
    planned = mapping(plan.get("tasks"))
    for entry in active.get("tasks") or []:
        if not isinstance(entry, dict):
            continue
        task_id = str(entry.get("taskId") or "")
        task = planned.get(task_id)
        if not task:
            continue
        scalar_pairs = {
            "title": "title",
            "status": "status",
            "riskLevel": "riskLevel",
            "workPackage": "workPackage",
            "coordinationGroup": "coordinationGroup",
            "integrationOrder": "integrationOrder",
            "programWave": "wave",
        }
        for registry_key, planned_key in scalar_pairs.items():
            if entry.get(registry_key) != task.get(planned_key):
                errors.append(
                    f"Active task {task_id} {registry_key}={entry.get(registry_key)!r} "
                    f"does not match Program Plan {planned_key}={task.get(planned_key)!r}"
                )
        if entry.get("programPlan") != PLAN:
            errors.append(f"Active task {task_id} programPlan must be {PLAN}")
        if entry.get("programTaskId") != task_id:
            errors.append(f"Active task {task_id} programTaskId must equal taskId")
        if task.get("issue") is not None and entry.get("issue") != task.get("issue"):
            errors.append(
                f"Active task {task_id} issue={entry.get('issue')!r} does not match "
                f"Program Plan issue={task.get('issue')!r}"
            )
        branch_pattern = str(task.get("branchPattern") or "")
        if not branch_pattern or not fnmatch.fnmatchcase(
            str(entry.get("branch") or ""), branch_pattern
        ):
            errors.append(
                f"Active task {task_id} branch {entry.get('branch')!r} does not match "
                f"Program Plan branchPattern {branch_pattern!r}"
            )
        for registry_key, planned_key in (
            ("dependsOn", "dependsOn"),
            ("requirementIds", "requirementIds"),
            ("moduleIds", "moduleIds"),
            ("producesContracts", "producesContracts"),
            ("consumesContracts", "consumesContracts"),
            ("exclusivePaths", "outputPaths"),
            ("sharedPaths", "sharedPaths"),
        ):
            compare_set(task_id, entry, task, registry_key, planned_key, errors)


def validate_wave_activation(plan: dict[str, Any], errors: list[str]) -> None:
    order_policy = plan.get("parallelPolicy", {}).get("activationOrder", "wave")
    if order_policy == "dependencies":
        # The integrity gate checks completed dependencies at the admitted
        # base, and readiness checks each consumed contract's producer.
        return
    if order_policy != "wave":
        errors.append("Unknown Program activationOrder policy")
        return
    wave_order = {
        str(item.get("id")): int(item.get("order"))
        for item in plan.get("waves") or []
        if isinstance(item, dict) and item.get("id") is not None
    }
    tasks = [item for item in plan.get("tasks") or [] if isinstance(item, dict)]
    try:
        task_scopes = {str(task.get("taskId") or ""): PLANNING.task_scope(plan, str(task.get("taskId") or "")) for task in tasks}
    except Exception as exc:
        errors.append(f"Program wave activation scope is invalid: {exc}")
        return
    for task in tasks:
        if task.get("status") not in ACTIVE_STATES:
            continue
        task_id = str(task.get("taskId") or "")
        order = wave_order.get(str(task.get("wave") or ""))
        if order is None:
            continue
        blockers = sorted(
            str(other.get("taskId") or "")
            for other in tasks
            if task_scopes[str(other.get("taskId") or "")] == task_scopes[task_id]
            and wave_order.get(str(other.get("wave") or ""), order) < order
            and other.get("status") not in FINISHED_WAVE_STATES
        )
        if blockers:
            errors.append(
                f"Program task {task_id} cannot activate in wave {task.get('wave')} while "
                f"earlier-wave tasks remain unfinished: {', '.join(blockers)}"
            )


def validate_poc_mirror(
    base: dict[str, Any],
    current: dict[str, Any],
    task_id: str,
    current_status: str,
) -> bool:
    base_pocs = mapping(base.get("pocs"))
    current_pocs = mapping(current.get("pocs"))
    if task_id not in base_pocs and task_id not in current_pocs:
        return base.get("pocs") == current.get("pocs")
    if set(base_pocs) != set(current_pocs) or task_id not in base_pocs:
        return False
    for other_id in base_pocs:
        if other_id != task_id and base_pocs[other_id] != current_pocs[other_id]:
            return False
    before = copy.deepcopy(base_pocs[task_id])
    after = copy.deepcopy(current_pocs[task_id])
    before.pop("status", None)
    after.pop("status", None)
    return before == after and current_pocs[task_id].get("status") == current_status


def validate_external_blocker_transition(
    base: dict[str, Any], current: dict[str, Any], task_id: str
) -> bool:
    before = mapping(base.get("externalBlockers"), key="id")
    after = mapping(current.get("externalBlockers"), key="id")
    if set(before) != set(after):
        return False
    for blocker_id in before:
        if before[blocker_id] == after[blocker_id]:
            continue
        if BLOCKER_OWNER_TASKS.get(blocker_id) != task_id:
            return False
        left = copy.deepcopy(before[blocker_id])
        right = copy.deepcopy(after[blocker_id])
        left_status = left.pop("status", None)
        right_status = right.pop("status", None)
        if left != right or (left_status, right_status) != ("open", "resolved"):
            return False
    return True


def only_lifecycle_target_changed(
    base: dict[str, Any],
    current: dict[str, Any],
    section: str,
    task_id: str,
    allowed_fields: set[str],
) -> bool:
    base_copy = copy.deepcopy(base)
    current_copy = copy.deepcopy(current)
    base_items = mapping(base_copy.get(section))
    current_items = mapping(current_copy.get(section))
    if set(base_items) != set(current_items) or task_id not in current_items:
        return False
    for other_id in base_items:
        if other_id != task_id and base_items[other_id] != current_items[other_id]:
            return False
    base_target = copy.deepcopy(base_items[task_id])
    current_target = copy.deepcopy(current_items[task_id])
    for field in allowed_fields:
        base_target.pop(field, None)
        current_target.pop(field, None)
    if base_target != current_target:
        return False
    current_status = str(current_items[task_id].get("status") or "")
    if section == "tasks" and not validate_poc_mirror(
        base_copy, current_copy, task_id, current_status
    ):
        return False
    if not validate_external_blocker_transition(base_copy, current_copy, task_id):
        return False
    base_copy[section] = []
    current_copy[section] = []
    base_copy["pocs"] = []
    current_copy["pocs"] = []
    base_copy["externalBlockers"] = []
    current_copy["externalBlockers"] = []
    return base_copy == current_copy


def registry_without_task(document: dict[str, Any], task_id: str) -> dict[str, Any]:
    result = copy.deepcopy(document)
    result["tasks"] = [
        item for item in result.get("tasks") or [] if item.get("taskId") != task_id
    ]
    return result


def entry_without_fields(entry: dict[str, Any], fields: set[str]) -> dict[str, Any]:
    result = copy.deepcopy(entry)
    for field in fields:
        result.pop(field, None)
    return result


def validate_active_transition(
    root: str,
    base_ref: str,
    head_ref: str,
    task_id: str,
    base_plan: dict[str, Any],
    current_plan: dict[str, Any],
    base_active: dict[str, Any],
    current_active: dict[str, Any],
    errors: list[str],
    actor_fields: frozenset[str] = frozenset(),
) -> None:
    base_tasks = mapping(base_plan.get("tasks"))
    current_tasks = mapping(current_plan.get("tasks"))
    base_foundations = mapping(base_plan.get("foundationTasks"))
    current_foundations = mapping(current_plan.get("foundationTasks"))
    section = "tasks" if task_id in current_tasks else "foundationTasks"
    current_map = current_tasks if section == "tasks" else current_foundations
    base_map = base_tasks if section == "tasks" else base_foundations
    current_task = current_map.get(task_id)
    if not current_task or current_task.get("status") not in ACTIVE_STATES:
        return
    base_task = base_map.get(task_id)
    if not base_task:
        if section == "foundationTasks" and current_task.get("status") == "reserved":
            validate_foundation_registration(root, base_ref, head_ref, task_id, base_plan, current_plan, base_active, current_active, errors)
            return
        errors.append(f"Active transition task {task_id} did not exist in {base_ref}")
        return
    base_status = str(base_task.get("status") or "")
    current_status = str(current_task.get("status") or "")
    transition = (base_status, current_status)
    if transition[0] != transition[1] and transition not in ALLOWED_ACTIVE_TRANSITIONS:
        errors.append(
            f"Program task {task_id} has invalid active transition {base_status} -> {current_status}"
        )
    base_for_lifecycle, current_for_lifecycle = copy.deepcopy(base_plan), copy.deepcopy(current_plan)
    if RECOVERY.recovery_owner(current_plan) == task_id and (
        base_plan.get("status"), current_plan.get("status")
    ) in {("active", "frozen"), ("frozen", "active")}:
        for document in (base_for_lifecycle, current_for_lifecycle):
            document.pop("status", None)
            document.pop("recovery", None)
    if not only_lifecycle_target_changed(
        base_for_lifecycle, current_for_lifecycle, section, task_id, {"status"}
    ):
        label = "Program task" if section == "tasks" else "Foundation task"
        errors.append(
            f"Active transition for {task_id} may only change that {label}'s status, "
            "its required POC mirror, or its owned live-verified blocker"
        )

    base_entries = [
        item for item in base_active.get("tasks") or [] if item.get("taskId") == task_id
    ]
    current_entries = [
        item for item in current_active.get("tasks") or [] if item.get("taskId") == task_id
    ]
    if registry_without_task(base_active, task_id) != registry_without_task(
        current_active, task_id
    ):
        errors.append(
            f"Active transition for {task_id} may not modify Registry policy or another task"
        )

    if (
        section == "tasks" and current_status == "blocked" and not current_entries
        and base_status in RECOVERY.WAIT_SOURCE_STATES
        and base_plan.get("status") == current_plan.get("status") == "active"
    ):
        if len(base_entries) != 1 or base_entries[0].get("status") != base_status:
            errors.append(f"Wait release {task_id} requires its matching prior Registry entry")
            return
        if base_plan.get("externalBlockers") != current_plan.get("externalBlockers"):
            errors.append(f"Wait release {task_id} must preserve external blockers")
        validate_wait_release(root, base_ref, head_ref, task_id, base_entries[0], errors)
        return

    if len(current_entries) != 1:
        errors.append(f"Active transition for {task_id} requires one current Registry entry")
        return

    ordinary_reservation = (
        section == "tasks"
        and current_status == "reserved"
        and base_status in {"planned", "blocked"}
    )
    if ordinary_reservation:
        if base_entries:
            errors.append(f"Reservation transition for {task_id} must introduce its Registry entry")
        task_path = find_task_path(root, task_id)
        files = changed_files(root, base_ref, head_ref)
        if not task_path or files is None:
            errors.append(f"Reservation transition for {task_id} cannot determine its file set")
            return
        allowed_exact = {PLAN, ACTIVE, task_path}
        invalid = sorted(
            path
            for path in files
            if path not in allowed_exact
            and path != f"evidence/{task_id}"
            and not path.startswith(f"evidence/{task_id}/")
        )
        if invalid:
            errors.append(
                f"Reservation transition for {task_id} contains implementation or unrelated files: {invalid}"
            )
        if base_status == "blocked" and not base_entries:
            validate_wait_resume(root, base_ref, head_ref, task_id, task_path, current_entries[0], errors)
    else:
        if len(base_entries) != 1:
            errors.append(
                f"Active transition for {task_id} requires one prior Registry entry in {base_ref}"
            )
            return
        allowed_entry_fields = {"status", "agentRole", "baseSha", "lease"}
        allowed_entry_fields.update(actor_fields)
        if section == "foundationTasks":
            allowed_entry_fields.update({"branch", "exclusivePaths", "sharedPaths"})
        if entry_without_fields(base_entries[0], allowed_entry_fields) != entry_without_fields(
            current_entries[0], allowed_entry_fields
        ):
            errors.append(
                f"Active transition for {task_id} changed stable Registry identity or scope"
            )


def validate_wait_release(
    root: str, base_ref: str, head_ref: str, task_id: str,
    entry: dict[str, Any], errors: list[str],
) -> None:
    task_path = find_task_path(root, task_id, head_ref)
    paths = changed_files(root, base_ref, head_ref)
    source = resolve_ref(root, base_ref)
    if not task_path or paths is None or not source or not RECOVERY.is_ancestor(root, source, head_ref):
        errors.append(f"Wait release {task_id} cannot resolve its Task, diff or exact base ancestry")
        return
    checkpoint = RECOVERY.wait_checkpoint_path(task_id, source)
    invalid = paths - {PLAN, ACTIVE, task_path, checkpoint}
    if invalid:
        errors.append(f"Wait release {task_id} changed files outside its metadata and checkpoint: {sorted(invalid)}")
    before, before_body = parse_front_matter(read_ref(root, source, task_path))
    after, after_body = parse_front_matter(read_ref(root, head_ref, task_path))
    expected = {**before, "status": "blocked"}
    if (
        before.get("status") != entry.get("status") or after != expected
        or before_body != after_body or before.get("coordinationMode") != "registry"
        or before.get("programTaskId") != task_id or before.get("programPlan") != PLAN
        or before.get("workBranch") != entry.get("branch")
        or before.get("baseSha") != entry.get("baseSha")
        or before.get("agentRole") != entry.get("agentRole")
    ):
        errors.append(f"Wait release {task_id} must retain the prior Task Spec identity and change only its status")
    stable_spec_matches(task_id, entry, before, before_body, errors)
    RECOVERY.validate_wait_checkpoint(root, source, head_ref, task_id, entry["status"], paths, errors)


def validate_wait_resume(
    root: str, base_ref: str, head_ref: str, task_id: str, task_path: str,
    entry: dict[str, Any], errors: list[str],
) -> None:
    checkpoints = git(root, "ls-tree", base_ref, "--", f"evidence/{task_id}/wait-checkpoints")
    if checkpoints.returncode:
        errors.append(f"Reservation transition for {task_id} could not read prior wait checkpoints")
        return
    if not checkpoints.stdout:
        return  # Preserve reservations from legacy blocked states.
    if not checkpoints.stdout.startswith("040000 tree "):
        errors.append(f"Wait resume {task_id} requires retained wait checkpoint files")
        return
    source = resolve_ref(root, base_ref)
    before, _ = parse_front_matter(read_ref(root, base_ref, task_path))
    after, body = parse_front_matter(read_ref(root, head_ref, task_path))
    refreshable = {"status", "baseSha", "workBranch", "agentRole", "leaseExpiresAt"}
    if (
        not source or not RECOVERY.is_ancestor(root, source, head_ref)
        or entry.get("baseSha") != source or after.get("baseSha") != source
        or before.get("status") != "blocked" or after.get("status") != "reserved"
        or after.get("workBranch") != entry.get("branch")
        or after.get("agentRole") != entry.get("agentRole") or entry.get("agentRole") != "coordinator"
        or entry_without_fields(before, refreshable) != entry_without_fields(after, refreshable)
    ):
        errors.append(f"Wait resume {task_id} must reserve from the current target base and retain the prior Task Spec identity")
    stable_spec_matches(task_id, entry, after, body, errors)
    try:
        acquired = PLANNING.utc(str(entry["lease"]["acquiredAt"]))
        expires = PLANNING.utc(str(entry["lease"]["expiresAt"]))
        if (
            acquired < PLANNING.commit_time(root, base_ref)
            or not acquired <= PLANNING.commit_time(root, head_ref) < expires
            or expires != PLANNING.utc(str(after.get("leaseExpiresAt")))
        ):
            raise ValueError("lease must be acquired on the new base and match the reserved Task Spec")
    except (KeyError, TypeError, ValueError) as exc:
        errors.append(f"Wait resume {task_id} has invalid refreshed lease: {exc}")


def validate_foundation_registration(
    root: str, base_ref: str, head_ref: str, task_id: str,
    base_plan: dict[str, Any], current_plan: dict[str, Any],
    base_active: dict[str, Any], current_active: dict[str, Any], errors: list[str],
) -> None:
    task = mapping(current_plan.get("foundationTasks"))[task_id]
    own = [x for x in current_active.get("tasks") or [] if x.get("taskId") == task_id]
    if len(own) != 1 or own[0].get("status") != "reserved":
        errors.append(f"Foundation registration {task_id} requires one new reserved lease")
        return
    entry = own[0]
    expected = copy.deepcopy(current_plan)
    expected["foundationTasks"] = [x for x in expected["foundationTasks"] if x["taskId"] != task_id]
    original = copy.deepcopy(base_plan)
    if RECOVERY.recovery_owner(current_plan) == task_id and base_plan.get("status") == "active" and current_plan.get("status") == "frozen":
        for document in (expected, original):
            document.pop("status", None)
            document.pop("recovery", None)
    if expected != original or registry_without_task(current_active, task_id) != base_active:
        errors.append(f"Foundation registration {task_id} changed another identity or policy")
    if any(x.get("taskId") == task_id for x in base_active.get("tasks") or []):
        errors.append(f"Foundation registration {task_id} must introduce its lease")
    issue = entry.get("issue")
    if type(issue) is not int or issue <= 0 or task.get("completionRef") != f"ISSUE-{issue}" or task.get("mergeCommit") is not None:
        errors.append(f"Foundation registration {task_id} cannot prefill completion provenance")
    if entry.get("moduleIds") != ["MOD-GOV"] or entry.get("riskLevel") not in {"high", "medium"} or entry.get("agentRole") != "coordinator":
        errors.append(f"Foundation registration {task_id} requires governance Foundation coordinator")
    identities = [str(entry.get(key) or "").strip() for key in ("owner", "coordinator", "implementer", "reviewer", "integrator")]
    if any(not x or x.lower() in {"none", "tbd", "pending", "unassigned"} for x in identities) or entry.get("implementer") == entry.get("reviewer"):
        errors.append(f"Foundation registration {task_id} requires assigned independent roles")
    if entry.get("baseSha") != resolve_ref(root, base_ref) or entry.get("programWave") != "FOUNDATION" or entry.get("programTaskId") != task_id or entry.get("programPlan") != PLAN:
        errors.append(f"Foundation registration {task_id} has invalid base or Program identity")
    try:
        acquired = datetime.fromisoformat(str(entry["lease"]["acquiredAt"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(entry["lease"]["expiresAt"]).replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        if acquired.tzinfo is None or expires.tzinfo is None or not acquired <= now < expires or not 0 < (expires - acquired).total_seconds() <= 168 * 3600:
            raise ValueError("invalid lease")
    except (ValueError, TypeError, KeyError):
        errors.append(f"Foundation registration {task_id} requires a live lease of at most 168h")
    ownership = load_current(root, "specs/designs/module-ownership.yaml")
    claims = list(entry.get("exclusivePaths") or []) + list(entry.get("sharedPaths") or [])
    repair_paths = RECOVERY.authenticated_repair_claims(root, task_id, entry, base_ref)
    if not claims or any(not RECOVERY.governance_claim_subset(str(p), ownership) and str(p) not in repair_paths for p in claims) or entry.get("sharedPaths"):
        errors.append(f"Foundation registration {task_id} claims must be exclusive governance subsets")
    task_path = find_task_path(root, task_id)
    paths = changed_files(root, base_ref, head_ref)
    if not task_path or paths is None:
        errors.append(f"Foundation registration {task_id} cannot resolve Task/diff")
        return
    implementation = {p for p in paths - {PLAN, ACTIVE, task_path} if not RECOVERY.safe_evidence_path(p, task_id)}
    if entry.get("riskLevel") == "medium":
        try:
            PLANNING.capacity(current_active, current_plan)
        except PLANNING.PlanningError as exc:
            errors.append(str(exc))
        RECOVERY.validate_governance_rule_registration(
            root, base_ref, head_ref, task_id, base_plan, current_plan, entry, implementation, errors,
        )
    elif implementation:
        errors.append(f"Foundation registration {task_id} must be metadata-only")
    if not RECOVERY.unchanged_bytes(root, base_ref, [LEDGER], head_ref):
        errors.append(f"Foundation registration {task_id} changed the immutable Ledger")
    front, body = parse_front_matter(read_ref(root, head_ref, task_path))
    stable_spec_matches(task_id, entry, front, body, errors)
    if front.get("status") != "reserved" or front.get("baseSha") != resolve_ref(root, base_ref) or front.get("workBranch") != entry.get("branch") or front.get("titleZh") != task.get("title") or entry.get("title") != task.get("title"):
        errors.append(f"Foundation registration {task_id} Task Spec does not match its reserved identity")


def stable_spec_matches(
    task_id: str,
    entry: dict[str, Any],
    front: dict[str, Any],
    body: str,
    errors: list[str],
) -> None:
    scalar_pairs = {
        "id": "taskId",
        "baseBranch": "baseBranch",
        "issue": "issue",
        "workPackage": "workPackage",
        "taskOwner": "owner",
        "coordinator": "coordinator",
        "implementer": "implementer",
        "reviewer": "reviewer",
        "integrator": "integrator",
        "riskLevel": "riskLevel",
        "coordinationGroup": "coordinationGroup",
        "handoffPath": "handoffPath",
        "integrationStrategy": "integrationStrategy",
        "integrationOrder": "integrationOrder",
    }
    for task_key, entry_key in scalar_pairs.items():
        if str(front.get(task_key, "")) != str(entry.get(entry_key, "")):
            errors.append(
                f"{task_id} Task Spec {task_key} does not match Active Work {entry_key}"
            )
    for task_key, entry_key in {
        "dependsOn": "dependsOn",
        "requirementIds": "requirementIds",
        "moduleIds": "moduleIds",
        "producesContracts": "producesContracts",
        "consumesContracts": "consumesContracts",
    }.items():
        if as_list(front.get(task_key)) != list(entry.get(entry_key) or []):
            errors.append(
                f"{task_id} Task Spec {task_key} does not match Active Work {entry_key}"
            )
    exclusive = section_paths(body, ("独占写范围", "exclusive write scope"))
    shared = section_paths(body, ("共享修改范围", "shared modification scope"))
    if set(exclusive or []) != set(entry.get("exclusivePaths") or []):
        errors.append(f"{task_id} Task Spec exclusive paths do not match Active Work")
    if set(shared or []) != set(entry.get("sharedPaths") or []):
        errors.append(f"{task_id} Task Spec shared paths do not match Active Work")


def validate_unapplied_planning_edit_cancellation(
    root: str, base: str, head: str, task_id: str, entry: dict[str, Any], path: str,
    base_plan: dict[str, Any], current_plan: dict[str, Any],
) -> None:
    require = PLANNING.require
    raw = PLANNING.blob(root, base, path)
    manifest = json.loads(raw)
    parent = manifest["reservationParent"]
    require(manifest["schemaVersion"] == 1 and manifest["taskId"] == task_id
            and isinstance(parent, str) and re.fullmatch(r"[0-9a-f]{40}", parent),
            "Planning edit declaration does not bind its original registration")

    task_path = find_task_path(root, task_id, base)
    cancellation = f"evidence/{task_id}/cancellation.md"
    metadata = {PLAN, ACTIVE, task_path}
    allowed = metadata | {cancellation}
    history = (PLANNING.git(root, "rev-list", "--first-parent", "--reverse", f"{parent}..{base}") or "").splitlines()
    require(history and resolve_ref(root, f"{history[0]}^1") == parent,
            "Planning edit declaration has no first-parent registration")
    entries = [mapping(PLANNING.document(root, node, ACTIVE).get("tasks")).get(task_id) for node in history]
    authority = base
    missing = [index for index, row in enumerate(entries) if row is None]
    if missing:
        # Exact metadata rollbacks restore the same lease without a new
        # registration. Authenticate the original history before the first pair.
        require(missing[0] > 0, "Planning edit cancellation requires its original registration")
        authority = history[missing[0] - 1]
        require(all(PLANNING.same_json(row, entries[missing[0] - 1])
                    for row in entries[missing[0] + 1:] if row is not None),
                "Planning edit cancellation requires its original lease after a rollback")
        for index in missing:
            require(0 < index < len(history) - 1 and entries[index - 1] is not None
                    and entries[index + 1] is not None,
                    "Planning edit cancellation requires an exact rollback of the earlier metadata cancellation")
            prior, attempt, restored = history[index - 1:index + 2]
            attempt_paths = changed_files(root, prior, attempt)
            attempted_plan = copy.deepcopy(PLANNING.document(root, prior, PLAN))
            mapping(attempted_plan.get("foundationTasks"))[task_id]["status"] = "cancelled"
            require(
                not resolve_ref(root, f"{attempt}^2") and not resolve_ref(root, f"{restored}^2")
                and attempt_paths is not None and metadata <= attempt_paths <= allowed
                and PLANNING.same_json(attempted_plan, PLANNING.document(root, attempt, PLAN))
                and PLANNING.same_json(registry_without_task(PLANNING.document(root, prior, ACTIVE), task_id),
                                      PLANNING.document(root, attempt, ACTIVE))
                and git(root, "diff", "--quiet", "--no-ext-diff", prior, restored, "--").returncode == 0,
                "Planning edit cancellation requires an exact rollback of the earlier metadata cancellation",
            )
    registration, registered_parent, original = PLANNING.original_registration(root, authority, task_id)
    require(registration == history[0] and registered_parent == parent,
            "Planning edit declaration does not bind its original registration")
    require(PLANNING.immutable_manifest(root, registration, head, task_id) == (path, raw),
            "Original registered planning manifest changed in history")
    authorized = PLANNING.registered_scope(root, authority, task_id, registration, original)
    mutable = {"status", "agentRole", "baseSha", "lease"}
    require(entry_without_fields(entry, mutable) == entry_without_fields(authorized, mutable),
            "Foundation planning cancellation requires its own stable registered authority")

    targets = manifest["targets"]
    require(isinstance(targets, list) and targets and all(
        target["kind"] == "edit-planned-task" and target["before"]["taskId"] == target["id"]
        and target["before"]["status"] == "planned" for target in targets
    ) and len({target["id"] for target in targets}) == len(targets),
            "Planning edit cancellation requires original planned-task definitions")
    for node in [parent, *history, head]:
        if node != parent:
            require(PLANNING.blob(root, node, path) == raw,
                    "Original registered planning manifest changed in intermediate history")
        tasks_at_node = PLANNING.tasks(PLANNING.document(root, node, PLAN))
        require(all(PLANNING.same_json(tasks_at_node.get(target["id"]), target["before"]) for target in targets),
                "Planning edit cancellation requires every target to retain its original before definition")

    expected = copy.deepcopy(base_plan)
    mapping(expected.get("foundationTasks"))[task_id]["status"] = "cancelled"
    require(PLANNING.same_json(expected, current_plan),
            "Planning edit cancellation may only change its Program status")
    paths = changed_files(root, base, head)
    require(paths is not None and LEDGER not in paths, "Planning edit cancellation must not modify the completion ledger")
    require(paths == allowed and PLANNING.blob(root, base, cancellation) is None,
            "Planning edit cancellation must retain all existing Evidence and only add its cancellation record")
    prior_front, prior_body = parse_front_matter(read_ref(root, base, task_path))
    front, body = parse_front_matter(read_ref(root, head, task_path))
    lifecycle = {"status", "baseSha", "workBranch"}
    require(body == prior_body
            and yaml.safe_dump(entry_without_fields(front, lifecycle))
            == yaml.safe_dump(entry_without_fields(prior_front, lifecycle)),
            "Planning edit cancellation must retain the Task Spec except for cancellation metadata")


def validate_unapplied_foundation_cancellation(
    root: str, base: str, head: str, task_id: str, base_plan: dict[str, Any],
    current_plan: dict[str, Any], entry: dict[str, Any],
) -> None:
    """Verify retirement of an unused, already registered planning declaration."""
    require = PLANNING.require
    require(base_plan.get("status") == current_plan.get("status") == "active",
            "Foundation planning cancellation requires an active Program")
    head = resolve_ref(root, head)
    require(head is not None and RECOVERY.is_ancestor(root, base, head),
            "Foundation planning cancellation must descend from its target base")
    introduced = git(root, "rev-list", "--parents", "--max-count=3", f"{base}..{head}")
    require(introduced.returncode == 0, "Cannot inspect Foundation planning cancellation history")
    commits = {commit: parents for commit, *parents in (line.split() for line in introduced.stdout.splitlines())}
    parents = commits.get(head, [])
    direct = commits == {head: [base]}
    ordinary_merge = (
        len(commits) == 2 and len(parents) == 2 and parents[0] == base
        and commits.get(parents[1]) == [base]
        and git(root, "diff", "--quiet", "--no-ext-diff", parents[1], head, "--").returncode == 0
    )
    require(direct or ordinary_merge, "Foundation planning cancellation requires one metadata commit on the exact target base")
    revision = f"evidence/{task_id}/planning-revision.json"
    if PLANNING.registered_manifest_path(root, base, task_id) == revision:
        validate_unapplied_planning_edit_cancellation(root, base, head, task_id, entry, revision, base_plan, current_plan)
        require(all(task_id not in row.get("dependsOn", []) for row in PLANNING.tasks(current_plan).values()),
                "Foundation planning cancellation would leave other tasks relying on the cancelled planner")
        return
    reservation, reservation_parent, original = PLANNING.original_registration(root, base, task_id)
    path, raw = PLANNING.immutable_manifest(root, reservation, head, task_id)
    require(path == f"evidence/{task_id}/{PLANNING.SPLIT_MANIFEST}",
            "Foundation planning cancellation requires the original typed V1 split")
    authorized = PLANNING.registered_scope(root, base, task_id, reservation, original)
    mutable = {"status", "agentRole", "baseSha", "lease"}
    require(entry_without_fields(entry, mutable) == entry_without_fields(authorized, mutable),
            "Foundation planning cancellation requires its own stable registered authority")
    manifest = json.loads(raw)
    require((manifest["schemaVersion"], manifest["kind"], manifest["taskId"], manifest["issue"],
             manifest["reservationParent"]) == (2, "v1-implementation-split", task_id,
                                                original["issue"], reservation_parent),
            "Foundation planning declaration does not bind its original registration")
    child = manifest["child"]["taskId"]
    require(child not in PLANNING.tasks(base_plan) and child not in PLANNING.tasks(current_plan),
            "An already applied implementation split requires its normal lifecycle")
    require(all(task_id not in row.get("dependsOn", []) for row in PLANNING.tasks(current_plan).values()),
            "Foundation planning cancellation would leave other tasks relying on the cancelled planner")


def validate_cancel_transition(
    root: str,
    base_ref: str,
    head_ref: str,
    branch_name: str,
    task_id: str,
    base_plan: dict[str, Any],
    current_plan: dict[str, Any],
    base_active: dict[str, Any],
    current_active: dict[str, Any],
    base_ledger: dict[str, Any],
    current_ledger: dict[str, Any],
    errors: list[str],
) -> None:
    foundation = task_id in mapping(base_plan.get("foundationTasks"))
    section = "foundationTasks" if foundation else "tasks"
    base_tasks = mapping(base_plan.get(section))
    current_tasks = mapping(current_plan.get(section))
    before = base_tasks.get(task_id)
    after = current_tasks.get(task_id)
    if not before or not after or before.get("status") not in ACTIVE_STATES or after.get("status") != "cancelled":
        errors.append(f"Cancellation task {task_id} has an invalid Program status transition")
        return
    if not only_lifecycle_target_changed(
        base_plan, current_plan, section, task_id, {"status"}
    ):
        errors.append(
            f"Cancellation task {task_id} may only change its Program status and matching POC mirror"
        )
    prior_entries = [
        item for item in base_active.get("tasks") or [] if item.get("taskId") == task_id
    ]
    parked = (
        not foundation and not prior_entries and before.get("status") == "blocked"
        and RECOVERY.has_wait_checkpoint(root, task_id, base_ref)
    )
    if len(prior_entries) != 1 and not parked:
        errors.append(f"Cancellation task {task_id} requires one prior Active Work entry or a retained wait checkpoint")
        return
    if registry_without_task(base_active, task_id) != current_active:
        errors.append(f"Cancellation task {task_id} may only remove its own Active Work entry")
    if current_ledger != base_ledger:
        errors.append(f"Cancellation task {task_id} must not modify the completion ledger")
    task_path = find_task_path(root, task_id, head_ref)
    if not task_path:
        errors.append(f"Cancellation task {task_id} has no Task Spec")
        return
    front, body = parse_front_matter(read_ref(root, head_ref, task_path))
    if front.get("status") != "cancelled":
        errors.append(f"Cancellation task {task_id} Task Spec is not cancelled")
    resolved_base = resolve_ref(root, base_ref)
    if resolved_base and str(front.get("baseSha") or "") != resolved_base:
        errors.append(f"Cancellation task {task_id} Task Spec baseSha must equal target base")
    if branch_name and str(front.get("workBranch") or "") != branch_name:
        errors.append(f"Cancellation task {task_id} Task Spec branch does not match PR branch")
    if foundation:
        if task_path != find_task_path(root, task_id, base_ref):
            errors.append(f"Foundation planning cancellation {task_id} must preserve the Task Spec path")
        if not resolved_base or prior_entries[0].get("status") != before.get("status"):
            errors.append(f"Foundation planning cancellation {task_id} requires its matching active registration")
        else:
            try:
                validate_unapplied_foundation_cancellation(
                    root, resolved_base, head_ref, task_id, base_plan, current_plan, prior_entries[0],
                )
            except (PLANNING.PlanningError, OSError, KeyError, ValueError, TypeError) as error:
                errors.append(f"Foundation planning cancellation {task_id} rejected: {error}")
    if parked:
        prior_path = find_task_path(root, task_id, base_ref)
        prior_front, prior_body = parse_front_matter(read_ref(root, base_ref, prior_path or ""))
        lifecycle_fields = {"status", "baseSha", "workBranch"}
        if not resolved_base or not RECOVERY.is_ancestor(root, resolved_base, head_ref):
            errors.append(f"Cancellation task {task_id} must descend from the exact parked target base")
        if base_plan.get("externalBlockers") != current_plan.get("externalBlockers"):
            errors.append(f"Cancellation task {task_id} must preserve external blockers")
        if (
            task_path != prior_path or body != prior_body
            or entry_without_fields(front, lifecycle_fields) != entry_without_fields(prior_front, lifecycle_fields)
        ):
            errors.append(f"Cancellation task {task_id} must retain the parked Task Spec identity")
    else:
        stable_spec_matches(task_id, prior_entries[0], front, body, errors)
    files = changed_files(root, base_ref, head_ref)
    if files is None:
        errors.append(f"Cancellation task {task_id} cannot determine changed files")
        return
    allowed_exact = {PLAN, ACTIVE, task_path}
    invalid = sorted(
        path
        for path in files
        if path not in allowed_exact
        and path != f"evidence/{task_id}"
        and not path.startswith(f"evidence/{task_id}/")
    )
    if invalid:
        errors.append(f"Cancellation task {task_id} changed unrelated files: {invalid}")


def validate_recorded_reservation_commit(
    root: str, record: dict[str, Any], errors: list[str]
) -> None:
    task_id = str(record.get("taskId") or "")
    commit = str(record.get("reservationCommit") or "")
    task_path = str(record.get("taskSpec") or "")
    if not commit or not task_path or not ref_exists(root, commit):
        return
    parent_result = git(root, "rev-parse", f"{commit}^1")
    if parent_result.returncode != 0:
        errors.append(f"Reservation commit for {task_id} has no first parent")
        return
    parent = parent_result.stdout.strip()
    files = changed_files(root, parent, commit)
    if files is None:
        errors.append(f"Reservation commit for {task_id} changed-file set cannot be read")
        return
    allowed_exact = {PLAN, ACTIVE, task_path}
    invalid = sorted(
        path
        for path in files
        if path not in allowed_exact
        and path != f"evidence/{task_id}"
        and not path.startswith(f"evidence/{task_id}/")
    )
    if invalid:
        errors.append(
            f"Reservation commit for {task_id} contains implementation or unrelated files: {invalid}"
        )
    parent_plan = load_ref(root, parent, PLAN)
    commit_plan = load_ref(root, commit, PLAN)
    parent_active = load_ref(root, parent, ACTIVE)
    commit_active = load_ref(root, commit, ACTIVE)
    if not all(
        isinstance(item, dict)
        for item in (parent_plan, commit_plan, parent_active, commit_active)
    ):
        errors.append(f"Reservation commit for {task_id} lacks readable Program/Registry metadata")
        return
    parent_tasks = mapping(parent_plan.get("tasks"))
    commit_tasks = mapping(commit_plan.get("tasks"))
    if (
        task_id not in parent_tasks
        or parent_tasks[task_id].get("status") not in {"planned", "blocked"}
        or commit_tasks.get(task_id, {}).get("status") != "reserved"
        or not only_lifecycle_target_changed(
            parent_plan, commit_plan, "tasks", task_id, {"status"}
        )
    ):
        errors.append(
            f"Reservation commit for {task_id} must only transition that Program task and POC mirror to reserved"
        )
    parent_entries = [
        item for item in parent_active.get("tasks") or [] if item.get("taskId") == task_id
    ]
    commit_entries = [
        item for item in commit_active.get("tasks") or [] if item.get("taskId") == task_id
    ]
    if parent_entries or len(commit_entries) != 1 or commit_entries[0].get("status") != "reserved":
        errors.append(f"Reservation commit for {task_id} did not introduce one reserved lease")
    if registry_without_task(parent_active, task_id) != registry_without_task(
        commit_active, task_id
    ):
        errors.append(
            f"Reservation commit for {task_id} changed Registry policy or another task"
        )



def check_work_branch_range(root: str, before: str, after: str, errors: list[str]) -> dict:
    if MIGRATION is not None:
        return MIGRATION.checked_range(root, before, after, errors)
    # No module means no permission; existing stable Registry checks stay strict.
    return {}


def check_actor_range(root: str, before: str, after: str, errors: list[str]) -> dict:
    if ACTORS is not None:
        return ACTORS.checked_range(root, before, after, errors)
    # Older fixture/adoption snapshots can omit the new proof module. They
    # gain no exception, and restored tips cannot conceal an actor edit.
    introduced = git(root, "rev-list", "--reverse", f"{before}..{after}")
    if introduced.returncode:
        errors.append("Cannot inspect actor amendment history")
        return {}
    for node in introduced.stdout.split():
        parent = resolve_ref(root, node+"^1")
        left = load_ref(root, parent, ACTIVE) if parent else None
        right = load_ref(root, node, ACTIVE)
        if not isinstance(left, dict) or not isinstance(right, dict):
            continue
        a, b = mapping(left.get("tasks")), mapping(right.get("tasks"))
        if any(any(a[t].get(k) != b[t].get(k) for k in ("implementer", "reviewer")) for t in a.keys() & b.keys()):
            errors.append("Actor edit has no prospective amendment proof module at "+node)
    return {}


def main() -> int:
    args = parse_args()
    root = os.path.abspath(args.repo_root)
    errors: list[str] = []
    if not ref_exists(root, args.base_ref) or not ref_exists(root, args.head_ref):
        emit("FAIL", "Program transition refs are missing")
        return 1
    try:
        base_plan = load_ref(root, args.base_ref, PLAN)
        current_plan = load_current(root, PLAN)
        base_active = load_ref(root, args.base_ref, ACTIVE)
        current_active = load_current(root, ACTIVE)
        base_ledger = load_ref(root, args.base_ref, LEDGER)
        current_ledger = load_current(root, LEDGER)
    except Exception as exc:
        emit("FAIL", f"Cannot load Program transition documents: {exc}")
        return 1
    if base_ledger is None and isinstance(current_ledger, dict) and not (current_ledger.get("records") or []):
        base_ledger = {"records": []}
    if not all(
        isinstance(item, dict)
        for item in (
            base_plan,
            current_plan,
            base_active,
            current_active,
            base_ledger,
            current_ledger,
        )
    ):
        emit("FAIL", "Program transition documents are missing or invalid")
        return 1

    actor_amendments = check_actor_range(root, args.base_ref, args.head_ref, errors)
    for target, fields in check_work_branch_range(root, args.base_ref, args.head_ref, errors).items():
        actor_amendments[target] = actor_amendments.get(target, frozenset()) | fields
    validate_active_program_scope(current_plan, current_active, errors)
    validate_wave_activation(current_plan, errors)
    RECOVERY.validate_frozen_changes(root, args.base_ref, args.head_ref, errors)
    recovery_task = RECOVERY.validate_recovery_transition(root, args.base_ref, args.head_ref, errors)
    planning = PLANNING.classifier(
        root, args.base_ref, args.head_ref, base_plan, current_plan, errors,
        owner_hint=args.task,
    )
    for record in current_ledger.get("records") or []:
        if isinstance(record, dict):
            validate_recorded_reservation_commit(root, record, errors)
    transition_tasks = {args.task} if args.task else set()
    transition_tasks.update(RECOVERY.task_ids_from_diff(
        base_plan, current_plan, base_active, current_active, base_ledger, current_ledger,
        changed_files(root, args.base_ref, args.head_ref) or set(),
    ))
    transition_tasks.update(RECOVERY.frozen_repair_task_ids(root, args.base_ref, args.head_ref))
    if recovery_task:
        transition_tasks.add(recovery_task)
    # Main/push checks must also prove newly introduced Foundation reservations.
    transition_tasks.update(set(mapping(current_plan.get("foundationTasks"))) - set(mapping(base_plan.get("foundationTasks"))))
    if planning:
        transition_tasks.difference_update(planning["targetTaskIds"])
        transition_tasks.add(planning["owner"])
    PLANNING.enforce_consumers(
        root, args.base_ref, args.head_ref, base_plan, current_plan,
        transition_tasks, changed_files(root, args.base_ref, args.head_ref) or set(), errors,
    )
    for transition_task in sorted(transition_tasks):
        task_path = find_task_path(root, transition_task, args.head_ref)
        front, _ = parse_front_matter(read_ref(root, args.head_ref, task_path or ""))
        destination = mapping(current_plan.get("tasks")).get(transition_task, {})
        if destination.get("status") == "cancelled" or front.get("status") == "cancelled":
            validate_cancel_transition(
                root,
                args.base_ref,
                args.head_ref,
                args.branch_name,
                transition_task,
                base_plan,
                current_plan,
                base_active,
                current_active,
                base_ledger,
                current_ledger,
                errors,
            )
        else:
            validate_active_transition(
                root,
                args.base_ref,
                args.head_ref,
                transition_task,
                base_plan,
                planning["projectedPlan"] if planning and transition_task == planning["owner"] else current_plan,
                base_active,
                current_active,
                errors,
                actor_amendments.get(transition_task, frozenset()),
            )

    if errors:
        for error in errors:
            emit("FAIL", error)
        return 1
    emit(
        "PASS",
        "Program reservation scope, wave and lifecycle transitions passed",
        {
            "task": args.task or None,
            "activeTasks": len(current_active.get("tasks") or []),
            "completionRecords": len(current_ledger.get("records") or []),
        },
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Validate Program Plan transitions against the integration base.

This checker is deliberately history-aware. It proves that reservations were
real repository states, completed provenance is immutable, and Completion PRs
modify only the completing task's canonical metadata.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import locale
import marshal
import math
import os
import re
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from contextvars import ContextVar
from collections import OrderedDict
from functools import lru_cache
from typing import Any, Callable
from types import SimpleNamespace

import yaml
import jsonschema

RECOVERY_SPEC = importlib.util.spec_from_file_location(
    "guize_history_recovery", os.path.join(os.path.dirname(__file__), "check-program-lifecycle-guards.py")
)
RECOVERY = importlib.util.module_from_spec(RECOVERY_SPEC)
assert RECOVERY_SPEC and RECOVERY_SPEC.loader
RECOVERY_SPEC.loader.exec_module(RECOVERY)

TASK_LINK_SPEC = importlib.util.spec_from_file_location(
    "guize_history_task_link", os.path.join(os.path.dirname(__file__), "check-schemas.py")
)
TASK_LINK = importlib.util.module_from_spec(TASK_LINK_SPEC)
assert TASK_LINK_SPEC and TASK_LINK_SPEC.loader
TASK_LINK_SPEC.loader.exec_module(TASK_LINK)

TRANSITIONS_SPEC = importlib.util.spec_from_file_location(
    "guize_history_transitions", os.path.join(os.path.dirname(__file__), "check-program-plan-transitions.py")
)
TRANSITIONS = importlib.util.module_from_spec(TRANSITIONS_SPEC)
assert TRANSITIONS_SPEC and TRANSITIONS_SPEC.loader
TRANSITIONS_SPEC.loader.exec_module(TRANSITIONS)

PLANNING_SPEC = importlib.util.spec_from_file_location(
    "guize_history_planning", os.path.join(os.path.dirname(__file__), "program-planning-revision.py")
)
PLANNING = importlib.util.module_from_spec(PLANNING_SPEC)
assert PLANNING_SPEC and PLANNING_SPEC.loader
PLANNING_SPEC.loader.exec_module(PLANNING)

ACTORS = TRANSITIONS.ACTORS
MIGRATION = TRANSITIONS.MIGRATION

PLAN = "specs/coordination/program-plan.yaml"
ACTIVE = "specs/coordination/active-work.yaml"
LEDGER = "specs/coordination/task-completions.yaml"
TASK_DIR = "specs/tasks"
ACTIVE_STATES = {"reserved", "in_progress", "blocked", "review", "integration"}
REGISTRY_SCHEMA = "specs/coordination/active-work.schema.yaml"
PROGRAM_SCHEMA = "specs/coordination/program-plan.schema.yaml"
AUDITED_OWNER_CAPACITY_FAILURES: dict[str, dict[str, Any]] = {}
VALIDATED_TASK_SNAPSHOTS: set[tuple[str, str, str, str]] = set()
PR_REF_RE = re.compile(r"^PR-([0-9]+)$")
_HISTORY_BLOB_READER: ContextVar[Any] = ContextVar("guize_history_blob_reader", default=None)
_PROGRAM_SCHEMA_TEXT_SHA256 = "d427ada11f64427dcb4d219b585960b3ce25dd1a32254e9229496c599c2f71be"
_LEGACY_PROGRAM_SCHEMA_TEXT_SHA256 = {
    "dab4ab80bfed3caf5ab87629880ba54831d90271fad1c274a45b0e649b7d0c72",
    "82255c831c74aa51b98ebc5209c4430d75144d9b5ca97737c9dd7eb9710fe26f",
    "06778d02cf0be4abb4edd2aa382df3056c863e7be31b0589573ddc9792116c6f",
}
_PROGRAM_STRUCTURE_LIMIT = 64
_PROGRAM_STRUCTURE_SUCCESSES: OrderedDict[tuple[str, str], None] = OrderedDict()
_PROGRAM_VALIDATOR = jsonschema.Draft202012Validator
_PROGRAM_VALIDATORS = dict(_PROGRAM_VALIDATOR.VALIDATORS)
_PROGRAM_TYPE_CHECKER = _PROGRAM_VALIDATOR.TYPE_CHECKER
_PROGRAM_ITER_ERRORS = _PROGRAM_VALIDATOR.iter_errors
_PROGRAM_EVOLVE = _PROGRAM_VALIDATOR.evolve


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Program Plan history transitions")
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


class _HistoryBlobReader:
    """Own one live transport at a time; never retain a Git result or judgment."""

    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        self.environment = self.git_environment()
        self.common: str | None = None
        self.location: tuple[Any, ...] | None = None
        self.config_paths: tuple[str, ...] | None = None
        self.config_bytes: tuple[bytes | None, ...] | None = None
        self.process: subprocess.Popen[bytes] | None = None
        self.stderr: Any = None
        self.disabled = False

    @staticmethod
    def git_environment() -> tuple[tuple[str, str], ...]:
        # PATH, HOME, XDG and locale can change the next fresh Git invocation.
        # Keep this context only in memory; never persist environment values.
        return tuple(sorted(os.environ.items()))

    def read_config_files(self) -> tuple[bytes | None, ...]:
        values = []
        for path in self.config_paths:
            try:
                with open(path, "rb") as config:
                    values.append(config.read())
            except FileNotFoundError:
                values.append(None)
        return tuple(values)

    def unchanged_config(self) -> bool:
        if self.config_paths is None:
            paths = [os.path.join(self.common, "config")]
            for variable in ("GIT_CONFIG_SYSTEM", "GIT_CONFIG_GLOBAL"):
                result = subprocess.run(["git", "var", variable], cwd=self.root,
                                        capture_output=True, text=True, check=False)
                if result.returncode or result.stderr:
                    return False
                paths.extend(os.path.abspath(os.path.join(self.root, path))
                             for path in result.stdout.splitlines() if path)
            result = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=self.root,
                                    capture_output=True, text=True, check=False)
            if result.returncode or result.stderr or len(result.stdout.splitlines()) != 1:
                return False
            paths.append(os.path.join(result.stdout.strip(), "config.worktree"))
            self.config_paths = tuple(sorted(set(paths)))
            before = self.read_config_files()
            result = subprocess.run(["git", "config", "--null", "--list", "--includes"], cwd=self.root,
                                    capture_output=True, text=True, check=False)
            if result.returncode or result.stderr or before != self.read_config_files():
                return False
            # Includes can become active or appear later. Leave all include
            # resolution to a fresh Git process instead of caching that graph.
            keys = [entry.split("\n", 1)[0].lower() for entry in result.stdout.split("\0")]
            if any(key == "include.path" or key.startswith("includeif.") for key in keys):
                return False
            self.config_bytes = before
        return self.read_config_files() == self.config_bytes

    def git_location(self) -> tuple[Any, ...]:
        root = os.stat(self.root)
        common = os.stat(self.common)
        entry = os.path.join(self.root, ".git")
        info = os.lstat(entry)
        if os.path.islink(entry):
            pointer = os.readlink(entry)
        elif os.path.isdir(entry):
            pointer = None
        else:
            with open(entry, "rb") as gitfile:
                pointer = gitfile.read()
        return (root.st_dev, root.st_ino, common.st_dev, common.st_ino,
                info.st_dev, info.st_ino, info.st_mode, pointer)

    def original_object_semantics(self) -> bool:
        if self.git_environment() != self.environment or os.environ.get("GIT_NAMESPACE"):
            return False
        if os.environ.get("GIT_REPLACE_REF_BASE", "refs/replace/") not in {"refs/replace", "refs/replace/"}:
            return False
        if self.common is None:
            if not os.path.exists(os.path.join(self.root, ".git")):
                return False
            info = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=self.root,
                                  capture_output=True, text=True, check=False)
            if info.returncode or info.stderr or not info.stdout.strip() or len(info.stdout.splitlines()) != 1:
                return False
            self.common = os.path.abspath(os.path.join(self.root, info.stdout.strip()))
        try:
            location = self.git_location()
            if self.location is None:
                self.location = location
            elif location != self.location:
                return False
            if not self.unchanged_config():
                return False
            if any(os.path.exists(os.path.join(self.common, path)) for path in ("info/grafts", "reftable")):
                return False
            try:
                with os.scandir(os.path.join(self.common, "refs/replace")) as entries:
                    if next(entries, None) is not None:
                        return False
            except FileNotFoundError:
                pass
            try:
                with open(os.path.join(self.common, "packed-refs"), "rb") as packed:
                    if b" refs/replace/" in packed.read():
                        return False
            except FileNotFoundError:
                pass
        except OSError:
            return False
        return True

    def close(self) -> None:
        if self.process is not None:
            try:
                self.process.stdin.close()
            except (OSError, ValueError):
                pass
            try:
                self.process.stdout.close()
            except (OSError, ValueError):
                pass
            self.process.wait()
            self.process = None
        if self.stderr is not None:
            self.stderr.close()
            self.stderr = None

    def show(self, root: str, arguments: tuple[str, ...]) -> subprocess.CompletedProcess[str] | None:
        if self.disabled or os.path.abspath(root) != self.root or len(arguments) != 2 or arguments[0] != "show":
            return None
        expression = arguments[1]
        if not isinstance(expression, str) or not re.fullmatch(r"[0-9a-f]{40}:[A-Za-z0-9_./-]+", expression):
            return None
        try:
            # A long-lived Git process can cache replacement mappings. Never
            # use that mapping if any mutable replacement/graft state exists.
            if not self.original_object_semantics():
                self.close()
                self.disabled = True
                return None
            if self.process is None:
                self.stderr = tempfile.TemporaryFile()
                try:
                    self.process = subprocess.Popen(["git", "cat-file", "--batch"], cwd=self.root,
                                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr)
                except (OSError, ValueError):
                    self.stderr.close()
                    self.stderr = None
                    raise
            process = self.process
            process.stdin.write(expression.encode("ascii") + b"\n")
            process.stdin.flush()
            parts = process.stdout.readline().rstrip(b"\n").split()
            if len(parts) == 2 and parts[-1] in {b"missing", b"ambiguous"}:
                self.close()
                return None
            if len(parts) != 3 or not re.fullmatch(rb"[0-9a-f]{40}", parts[0]) or not parts[2].isdigit():
                raise ValueError("Invalid Git batch header")
            size = int(parts[2])
            data = process.stdout.read(size)
            if len(data) != size or process.stdout.read(1) != b"\n":
                raise ValueError("Incomplete Git batch object")
            if parts[1] != b"blob":
                self.close()
                return None
            if os.fstat(self.stderr.fileno()).st_size or not self.original_object_semantics():
                self.close()
                self.disabled = True
                return None
            text = data.decode(locale.getpreferredencoding(False)).replace("\r\n", "\n").replace("\r", "\n")
            return subprocess.CompletedProcess(["git", *arguments], 0, text, "")
        except (OSError, ValueError):
            self.close()
            self.disabled = True
            return None


@contextlib.contextmanager
def _history_blob_session(root: str):
    reader = _HistoryBlobReader(root)
    token = _HISTORY_BLOB_READER.set(reader)
    try:
        yield reader
    finally:
        _HISTORY_BLOB_READER.reset(token)
        reader.close()


def git(root: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    reader = _HISTORY_BLOB_READER.get()
    if reader is not None:
        result = reader.show(root, arguments)
        if result is not None:
            return result
    return subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, text=True, check=False
    )


def ref_exists(root: str, ref: str) -> bool:
    return bool(ref) and git(root, "rev-parse", "--verify", f"{ref}^{{commit}}").returncode == 0


def resolve_ref(root: str, ref: str) -> str | None:
    result = git(root, "rev-parse", f"{ref}^{{commit}}")
    return result.stdout.strip() if result.returncode == 0 else None


def is_ancestor(root: str, ancestor: str, descendant: str) -> bool:
    return git(root, "merge-base", "--is-ancestor", ancestor, descendant).returncode == 0


def read_ref(root: str, ref: str, path: str) -> str | None:
    if not path:
        return None
    result = git(root, "show", f"{ref}:{path}")
    return result.stdout if result.returncode == 0 else None


@lru_cache(maxsize=64)
def _parsed_yaml_text(text: str) -> Any:
    """Reuse parsed data only; malformed YAML exceptions are never cached."""
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def load_yaml_text(text: str | None) -> Any | None:
    if text is None:
        return None
    try:
        # Validation and fresh Git reads stay outside this data-only cache.
        # Each caller owns its complete mutable value, including YAML aliases.
        return copy.deepcopy(_parsed_yaml_text(text))
    except yaml.YAMLError:
        return None


def load_current(root: str, path: str) -> Any:
    with open(os.path.join(root, path), "r", encoding="utf-8") as handle:
        return yaml.load(handle, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def load_ref(root: str, ref: str, path: str) -> Any | None:
    return load_yaml_text(read_ref(root, ref, path))


@lru_cache(maxsize=64)
def checked_schema_text(text: str, validator: type) -> None:
    """Share only successful meta-schema checks of the same text and dialect."""
    validator.check_schema(load_yaml_text(text))


def snapshot_validator(root: str, ref: str, path: str, missing: str, *, with_source_text: bool = False) -> Any:
    # Read once: even a moving ref must bind parsing and the cache key to the
    # same actual Schema. Always construct a fresh validator and resolver.
    text = read_ref(root, ref, path)
    schema = load_yaml_text(text)
    if not isinstance(schema, dict):
        raise ValueError(missing)
    validator = jsonschema.validators.validator_for(schema)
    checked_schema_text(text, validator)
    # Keep a fresh validator and FormatChecker for every historical document.
    value = validator(schema, format_checker=jsonschema.FormatChecker())
    return (value, text) if with_source_text else value


def _program_json_key(document: Any) -> str | None:
    """Expand plain shared values without mutation; bound expansion and reject cycles."""
    pending = [(document, False)]
    active: set[int] = set()
    nodes = characters = 0
    while pending:
        value, leaving = pending.pop()
        if leaving:
            active.remove(id(value))
            continue
        nodes += 1
        if nodes > 20000:
            return None
        kind = type(value)
        if kind in (dict, list):
            if len(value) > 20000 - nodes:
                return None
            identity = id(value)
            if identity in active:
                return None
            active.add(identity)
            pending.append((value, True))
            if kind is dict:
                if any(type(key) is not str for key in value):
                    return None
                characters += sum(len(key) for key in value)
                pending.extend((item, False) for item in value.values())
            else:
                pending.extend((item, False) for item in value)
        elif kind is str:
            characters += len(value)
        elif kind is float:
            if not math.isfinite(value):
                return None
        elif kind not in (int, bool, type(None)):
            return None
        if characters > 262144:
            return None
    try:
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False)
        return encoded if len(encoded.encode("utf-8")) <= 262144 else None
    except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
        return None


def _program_schema_matches_text(schema: Any, source_text: str) -> bool:
    # Python equality merges True/1 and False/0. Keep JSON's type identities.
    expected = _program_json_key(_parsed_yaml_text(source_text))
    return expected is not None and _program_json_key(schema) == expected


def program_schema_failures(validator: Any, source_text: str, program: Any) -> list[Any]:
    """Reuse exact successful structure only, never formats or admission decisions.

    This one known schema has one format at recovery.frozenAt. A hit still runs
    that real subschema with this call's fresh FormatChecker. Unknown schemas,
    validators and documents retain the original complete validation path.
    """
    eligible = (
        type(validator) is _PROGRAM_VALIDATOR
        and _PROGRAM_VALIDATOR.VALIDATORS == _PROGRAM_VALIDATORS
        and _PROGRAM_VALIDATOR.TYPE_CHECKER is _PROGRAM_TYPE_CHECKER
        and _PROGRAM_VALIDATOR.iter_errors is _PROGRAM_ITER_ERRORS
        and _PROGRAM_VALIDATOR.evolve is _PROGRAM_EVOLVE
        and type(validator.format_checker) is jsonschema.FormatChecker
        and type(source_text) is str
        and hashlib.sha256(source_text.encode("utf-8", errors="surrogatepass")).hexdigest()
        in {_PROGRAM_SCHEMA_TEXT_SHA256, *_LEGACY_PROGRAM_SCHEMA_TEXT_SHA256}
        and _program_schema_matches_text(validator.schema, source_text)
        and type(program) is dict and program.get("status") == "active"
    )
    encoded = _program_json_key(program) if eligible else None
    if encoded is None:
        return list(validator.iter_errors(program))
    key = (source_text, encoded)
    if key in _PROGRAM_STRUCTURE_SUCCESSES:
        failures = []
        if "recovery" in program:
            schema = validator.schema["properties"]["recovery"]["properties"]["frozenAt"]
            failures = list(validator.evolve(schema=schema).iter_errors(program["recovery"]["frozenAt"]))
        if failures:
            _PROGRAM_STRUCTURE_SUCCESSES.pop(key, None)
        else:
            _PROGRAM_STRUCTURE_SUCCESSES.move_to_end(key)
        return failures
    failures = list(validator.iter_errors(program))
    if not failures:
        _PROGRAM_STRUCTURE_SUCCESSES[key] = None
        while len(_PROGRAM_STRUCTURE_SUCCESSES) > _PROGRAM_STRUCTURE_LIMIT:
            _PROGRAM_STRUCTURE_SUCCESSES.popitem(last=False)
    return failures


def parse_front_matter(text: str | None) -> tuple[dict[str, Any], str]:
    if not text or not text.startswith("---"):
        return {}, text or ""
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    try:
        document = yaml.load(parts[1], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    except yaml.YAMLError:
        return {}, parts[2]
    return (document if isinstance(document, dict) else {}), parts[2]


def find_task_path(root: str, task_id: str, ref: str = "HEAD") -> str | None:
    exact = f"{TASK_DIR}/{task_id}.md"
    if read_ref(root, ref, exact) is not None:
        return exact
    tree = git(root, "ls-tree", "-r", "--name-only", ref, TASK_DIR)
    if tree.returncode != 0:
        return None
    matches = sorted(
        path
        for path in tree.stdout.splitlines()
        if path.startswith(f"{TASK_DIR}/{task_id}-") and path.endswith(".md")
    )
    return matches[0] if len(matches) == 1 else None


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


def mapping(items: list[dict[str, Any]] | None) -> dict[str, dict[str, Any]]:
    return {str(item.get("taskId")): item for item in (items or []) if isinstance(item, dict)}


def exact_token(message: str, token: str) -> bool:
    return re.search(rf"(?<![A-Z0-9]){re.escape(token)}(?![A-Z0-9])", message) is not None


def exact_pr(message: str, reference: str) -> bool:
    match = PR_REF_RE.fullmatch(reference)
    return bool(match and re.search(rf"(?<!\d)#{match.group(1)}(?!\d)", message))


def validate_commit(
    root: str, sha: str, task_id: str, reference: str, label: str, errors: list[str]
) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        errors.append(f"{label} has invalid SHA: {sha!r}")
        return
    if git(root, "cat-file", "-e", f"{sha}^{{commit}}").returncode != 0:
        errors.append(f"{label} commit does not exist: {sha}")
        return
    message = git(root, "show", "-s", "--format=%B", sha).stdout
    if not exact_token(message, task_id):
        errors.append(f"{label} commit {sha} does not identify {task_id}")
    if not exact_pr(message, reference):
        errors.append(f"{label} commit {sha} does not identify {reference}")
    if not is_ancestor(root, sha, "HEAD"):
        errors.append(f"{label} commit {sha} is not reachable from HEAD")


def stable_spec_matches(
    task_id: str,
    entry: dict[str, Any],
    front: dict[str, Any],
    body: str,
    errors: list[str],
    reservation: bool,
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
    if reservation:
        scalar_pairs.update(
            {"status": "status", "workBranch": "branch", "baseSha": "baseSha"}
        )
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


def changed_files(root: str, base_ref: str, head_ref: str, errors: list[str]) -> set[str]:
    result = git(root, "diff", "--name-only", f"{base_ref}...{head_ref}")
    if result.returncode != 0:
        errors.append(f"Cannot read changed files for {base_ref}...{head_ref}")
        return set()
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def validate_completion_scope(
    task_id: str,
    task_path: str,
    files: set[str],
    foundation: bool,
    errors: list[str],
) -> None:
    required = {PLAN, ACTIVE, task_path}
    if not foundation:
        required.add(LEDGER)
    missing = sorted(required - files)
    if missing:
        errors.append(f"Completion task {task_id} is missing canonical files: {missing}")
    invalid = sorted(
        path
        for path in files
        if path not in required
        and path != f"evidence/{task_id}"
        and not path.startswith(f"evidence/{task_id}/")
    )
    if invalid:
        errors.append(f"Completion task {task_id} changed unrelated files: {invalid}")
    if foundation and LEDGER in files:
        errors.append(f"Foundation {task_id} completion must not change {LEDGER}")


def only_task_removed(
    base_active: dict[str, Any], current_active: dict[str, Any], task_id: str
) -> bool:
    expected = copy.deepcopy(base_active)
    expected["tasks"] = [
        item for item in base_active.get("tasks") or [] if item.get("taskId") != task_id
    ]
    return current_active == expected


def only_plan_target_changed(
    base_plan: dict[str, Any],
    current_plan: dict[str, Any],
    section: str,
    task_id: str,
    fields: set[str],
) -> bool:
    base_copy = copy.deepcopy(base_plan)
    current_copy = copy.deepcopy(current_plan)
    base_items = mapping(base_copy.get(section))
    current_items = mapping(current_copy.get(section))
    if set(base_items) != set(current_items) or task_id not in current_items:
        return False
    for other_id in base_items:
        if other_id != task_id and base_items[other_id] != current_items[other_id]:
            return False
    base_target = copy.deepcopy(base_items[task_id])
    current_target = copy.deepcopy(current_items[task_id])
    for field in fields:
        base_target.pop(field, None)
        current_target.pop(field, None)
    if base_target != current_target:
        return False
    base_copy[section] = []
    current_copy[section] = []
    return base_copy == current_copy


def only_regular_completion_status_changed(
    base_plan: dict[str, Any], current_plan: dict[str, Any], task_id: str
) -> bool:
    """Admit the required Own POC mirror without widening other Plan changes."""
    if not TRANSITIONS.validate_poc_mirror(
        base_plan, current_plan, task_id, "completed"
    ):
        return False
    comparison = copy.deepcopy(current_plan)
    own_poc = mapping(comparison.get("pocs")).get(task_id)
    if own_poc is not None:
        # Normalize only the already-validated mirror in the comparison copy.
        # Keep the original lists and all other root fields for the strict check.
        own_poc["status"] = mapping(base_plan.get("pocs"))[task_id].get("status")
    return only_plan_target_changed(
        base_plan, comparison, "tasks", task_id, {"status"}
    )


def validate_reservation_snapshot(
    root: str, record: dict[str, Any], errors: list[str]
) -> None:
    task_id = str(record.get("taskId") or "")
    commit = str(record.get("reservationCommit") or "")
    active = load_ref(root, commit, ACTIVE)
    if not isinstance(active, dict):
        errors.append(f"Completion record {task_id} reservation commit has no readable {ACTIVE}")
        return
    entries = [item for item in active.get("tasks") or [] if isinstance(item, dict) and item.get("taskId") == task_id]
    if len(entries) != 1 or entries[0].get("status") != "reserved":
        errors.append(
            f"Completion record {task_id} reservation commit must contain one reserved Active Work entry"
        )
        return
    parent = resolve_ref(root, f"{commit}^1")
    if not parent:
        errors.append(f"Completion record {task_id} reservation commit has no first parent")
    else:
        previous = load_ref(root, parent, ACTIVE)
        if isinstance(previous, dict) and any(
            item.get("taskId") == task_id for item in previous.get("tasks") or []
        ):
            errors.append(
                f"Completion record {task_id} reservation commit did not introduce the reservation"
            )
    task_path = str(record.get("taskSpec") or "")
    front, body = parse_front_matter(read_ref(root, commit, task_path))
    if not front:
        errors.append(f"Completion record {task_id} reservation Task Spec is unreadable")
    else:
        stable_spec_matches(task_id, entries[0], front, body, errors, reservation=True)
    base_sha = str(entries[0].get("baseSha") or "")
    if (
        not re.fullmatch(r"[0-9a-f]{40}", base_sha)
        or base_sha == commit
        or not is_ancestor(root, base_sha, commit)
    ):
        errors.append(
            f"Completion record {task_id} reservation baseSha must be a strict ancestor of reservation commit"
        )


def validate_regular_completion(
    root: str,
    task_id: str,
    base_plan: dict[str, Any],
    current_plan: dict[str, Any],
    base_active: dict[str, Any],
    current_active: dict[str, Any],
    base_ledger: dict[str, Any],
    current_ledger: dict[str, Any],
    base_ref: str,
    head_ref: str,
    branch_name: str,
    errors: list[str],
) -> None:
    before = mapping(base_plan.get("tasks")).get(task_id)
    after = mapping(current_plan.get("tasks")).get(task_id)
    if not before or not after or before.get("status") not in ACTIVE_STATES or after.get("status") != "completed":
        errors.append(f"Completion task {task_id} has an invalid Program status transition")
        return
    if not only_regular_completion_status_changed(
        base_plan, current_plan, task_id
    ):
        errors.append(f"Completion task {task_id} may only change its Program status")
    prior_entries = [
        item for item in base_active.get("tasks") or [] if item.get("taskId") == task_id
    ]
    if len(prior_entries) != 1:
        errors.append(f"Completion task {task_id} requires one prior Active Work entry")
        return
    if not only_task_removed(base_active, current_active, task_id):
        errors.append(f"Completion task {task_id} may only remove its own Active Work entry")
    base_records = base_ledger.get("records") or []
    current_records = current_ledger.get("records") or []
    if (
        len(current_records) != len(base_records) + 1
        or current_records[: len(base_records)] != base_records
        or current_records[-1].get("taskId") != task_id
    ):
        errors.append(
            f"Completion task {task_id} must append exactly one immutable task-bound ledger record"
        )
    task_path = find_task_path(root, task_id, head_ref)
    if not task_path:
        errors.append(f"Completion task {task_id} has no Task Spec")
        return
    front, body = parse_front_matter(read_ref(root, head_ref, task_path))
    if front.get("status") != "completed":
        errors.append(f"Completion task {task_id} Task Spec is not completed")
    resolved_base = resolve_ref(root, base_ref)
    if resolved_base and str(front.get("baseSha") or "") != resolved_base:
        errors.append(f"Completion task {task_id} Task Spec baseSha must equal target base")
    if branch_name and str(front.get("workBranch") or "") != branch_name:
        errors.append(f"Completion task {task_id} Task Spec branch does not match PR branch")
    stable_spec_matches(task_id, prior_entries[0], front, body, errors, reservation=False)
    validate_completion_scope(
        task_id,
        task_path,
        changed_files(root, base_ref, head_ref, errors),
        False,
        errors,
    )


def historical_time(value: Any) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Historical timestamps require an explicit timezone")
    return parsed.astimezone(timezone.utc)


def historical_lease(root: str, commit: str, entry: dict[str, Any], policy: dict[str, Any], label: str, errors: list[str]) -> datetime | None:
    try:
        observed = datetime.fromtimestamp(int(git(root, "show", "-s", "--format=%ct", commit).stdout.strip()), timezone.utc)
        acquired = historical_time(entry["lease"]["acquiredAt"])
        expires = historical_time(entry["lease"]["expiresAt"])
        maximum = min(168, int(policy["leaseMaxHours"]))
        # Git observes whole seconds, whereas lease timestamps may be precise.
        if not acquired < observed + timedelta(seconds=1) or not observed < expires or not 0 < (expires - acquired).total_seconds() <= maximum * 3600:
            raise ValueError("Lease is invalid at its integration commit time")
        return observed
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        errors.append(f"{label} lease is invalid: {exc}")
        return None


def historical_registry_schema(root: str, ref: str, registry: dict[str, Any], label: str, errors: list[str]) -> None:
    try:
        validator = snapshot_validator(root, ref, REGISTRY_SCHEMA, "Applicable Registry schema is missing")
        failures = list(validator.iter_errors(registry))
        for failure in failures:
            errors.append(f"{label} Registry schema violation: {failure.message}")
    except Exception as exc:
        errors.append(f"{label} cannot validate Registry schema: {exc}")


def historical_conflicts(task_id: str, entry: dict[str, Any], registry: dict[str, Any], label: str, errors: list[str]) -> None:
    for other in registry.get("tasks", []):
        if not isinstance(other, dict):
            continue  # The applicable Registry schema already rejects this.
        if other.get("taskId") == task_id or other.get("status") not in ACTIVE_STATES:
            continue
        if any(RECOVERY.paths_overlap(str(own), str(foreign)) for own in entry.get("exclusivePaths") or [] for foreign in list(other.get("exclusivePaths") or []) + list(other.get("sharedPaths") or [])):
            errors.append(f"{label} claims conflict with active task {other.get('taskId')}")


def historical_registration_context(root: str, snapshot: str, observation: str, task_id: str, registry: dict[str, Any], reservation: str, policy: dict[str, Any], label: str, errors: list[str], *, approved_base: str = "") -> dict[str, Any] | None:
    """Validate metadata snapshots too; restoring them cannot erase violations."""
    historical_registry_schema(root, snapshot, registry, label, errors)
    if not isinstance(registry, dict):
        return None
    if registry.get("policy") != policy:
        errors.append(f"{label} changed the original registered capacity policy")
    entries = [item for item in registry.get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    if len(entries) != 1:
        errors.append(f"{label} requires exactly one registered task")
        return None
    entry = entries[0]
    parent = resolve_ref(root, f"{snapshot}^1")
    registered_base = str(entry.get("baseSha") or "")
    valid_base = bool(parent and ref_exists(root, registered_base) and is_ancestor(root, registered_base, parent))
    if not valid_base and parent and approved_base and ref_exists(root, registered_base) and is_ancestor(root, registered_base, snapshot):
        for incoming in approved_synchronization_parents(root, snapshot, approved_base):
            incoming_registry = load_ref(root, incoming, ACTIVE)
            incoming_entries = [item for item in (incoming_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
            if incoming_entries == [entry] and is_ancestor(root, registered_base, incoming):
                valid_base = True
                break
    if not valid_base:
        errors.append(f"{label} baseSha must identify a real ancestor of its historical parent")
    previous_registry = load_ref(root, parent, ACTIVE) if parent else None
    previous_entries = [item for item in (previous_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    if len(previous_entries) == 1:
        transition = (previous_entries[0].get("status"), entry.get("status"))
        if transition[0] != transition[1] and transition not in TRANSITIONS.ALLOWED_ACTIVE_TRANSITIONS:
            errors.append(f"{label} has forbidden historical lifecycle transition {transition[0]} -> {transition[1]}")
    program = load_ref(root, snapshot, PLAN)
    try:
        validator, schema_text = snapshot_validator(root, snapshot, PROGRAM_SCHEMA, "Applicable Program schema is missing",
                                                   with_source_text=True)
        failures = program_schema_failures(validator, schema_text, program)
        for failure in failures:
            errors.append(f"{label} Program schema violation: {failure.message}")
        if not isinstance(program, dict) or failures:
            return entry
        rows = program["foundationTasks"] + program["tasks"]
        identities = [item["taskId"] for item in rows]
        if len(identities) != len(set(identities)):
            errors.append(f"{label} Program task identities must be unique")
        own = [item for item in program["foundationTasks"] if item["taskId"] == task_id]
        if len(own) != 1 or own[0]["completionRef"] != f"ISSUE-{entry['issue']}" or own[0]["mergeCommit"] is not None:
            errors.append(f"{label} active Foundation must retain one ISSUE registration and no completion merge")
        for key in ("maxActiveTasks", "maxHighRiskTasks"):
            if program["parallelPolicy"][key] != registry["policy"][key]:
                errors.append(f"{label} Program capacity policy {key} does not match Registry")
    except (KeyError, TypeError, ValueError, jsonschema.SchemaError) as exc:
        errors.append(f"{label} cannot validate Program context: {exc}")
    if entry.get("status") not in ACTIVE_STATES:
        errors.append(f"{label} must retain an active registered lifecycle state")
    historical_lease(root, observation, entry, policy, label, errors)
    historical_capacity(root, task_id, registry, policy, reservation, observation, label, errors)
    historical_conflicts(task_id, entry, registry, label, errors)
    ownership = load_ref(root, snapshot, RECOVERY.OWNERSHIP)
    legacy = RECOVERY.FOUNDATION_SCOPE_EXCEPTIONS.get(task_id, ())
    claims = entry.get("exclusivePaths") or []
    if not RECOVERY.foundation_claims_valid(root, task_id, entry, ownership, snapshot, observed_ref=observation):
        errors.append(f"{label} has invalid historical governance claims")
    historical_lifecycle_binding(root, snapshot, task_id, entry, errors, working=False)
    return entry


def approved_synchronization_parents(root: str, node: str, base: str) -> list[str]:
    parents = git(root, "show", "-s", "--format=%P", node)
    return [parent for parent in parents.stdout.split()[1:] if is_ancestor(root, parent, base)] if parents.returncode == 0 else []


def clean_synchronization_paths(root: str, node: str, paths: set[str], incoming: list[str]) -> set[str]:
    """Reproduce the automatic merge without writing the audited repository.

    Selecting an incoming blob while resolving a conflict is task work. Only
    clean index entries that exactly import an audited incoming parent qualify.
    """
    parents = git(root, "show", "-s", "--format=%P", node).stdout.split()
    if not incoming or len(parents) < 2:
        return set()
    try:
        with tempfile.TemporaryDirectory(prefix="guize-history-sync-") as temporary:
            snapshot = os.path.join(temporary, "snapshot")
            if git(root, "clone", "--shared", "--no-checkout", "--quiet", "--", root, snapshot).returncode:
                return set()
            for key, value in (("core.autocrlf", "false"), ("user.name", "History audit"), ("user.email", "history@example.invalid")):
                if git(snapshot, "config", key, value).returncode:
                    return set()
            if git(snapshot, "checkout", "--detach", "--quiet", parents[0]).returncode:
                return set()
            merged = git(snapshot, "merge", "--no-commit", "--no-ff", *parents[1:])
            staged = git(snapshot, "ls-files", "--stage", "-z")
            if merged.returncode not in {0, 1} or staged.returncode:
                return set()
            entries: dict[str, tuple[str, str]] = {}
            conflicts = set()
            for record in staged.stdout.split("\0"):
                if not record:
                    continue
                metadata, path = record.split("\t", 1)
                mode, blob, stage = metadata.split()
                if stage != "0":
                    conflicts.add(path)
                else:
                    entries[path] = (mode, blob)
            if merged.returncode and not conflicts:
                return set()  # An aborted octopus merge has no usable result.
            def tree_entry(ref: str, path: str) -> tuple[str, str] | None:
                result = git(root, "ls-tree", "-z", ref, "--", path)
                if result.returncode:
                    raise ValueError("Cannot read synchronization tree")
                if not result.stdout:
                    return None
                mode, _, blob = result.stdout.split("\t", 1)[0].split()
                return mode, blob
            clean = set()
            for path in paths - conflicts:
                actual = tree_entry(node, path)
                if actual == entries.get(path) and any(actual == tree_entry(parent, path) for parent in incoming):
                    clean.add(path)
            return clean
    except (OSError, ValueError):
        return set()


def canonical_planning_sync_parent(root: str, previous: str, node: str, admitted_base: str,
                                   paths: set[str]) -> str | None:
    """Use a second parent only for an exact import of integrated planning."""
    if PLAN not in paths and not any(
        path.startswith("evidence/") and path in PLANNING.planning_manifest_paths(path.split("/", 2)[1])
        for path in paths
    ):
        return None
    return canonical_history_sync_parent(root, previous, node, admitted_base)


def canonical_history_sync_parent(root: str, previous: str, node: str, admitted_base: str) -> str | None:
    """Recognize a conflict-free merge of already admitted first-parent history."""
    parents = git(root, "show", "-s", "--format=%P", node)
    if parents.returncode:
        return None
    pair = parents.stdout.split()
    if len(pair) != 2 or pair[0] != previous:
        return None
    incoming = pair[1]
    canonical = resolve_ref(root, "origin/main") or resolve_ref(root, "main")
    base = resolve_ref(root, admitted_base)
    if not canonical or not base:
        return None
    first_parent = git(root, "rev-list", "--first-parent", canonical)
    if first_parent.returncode:
        return None
    chain = first_parent.stdout.split()
    if base not in chain or incoming not in chain[chain.index(base):]:
        return None
    return incoming if clean_merge_replay(root, node) else None


def clean_merge_replay(root: str, node: str) -> bool:
    # An exact automatic merge adds no local edits beyond the parents.
    replay = git(root, "--no-replace-objects", "show", "--format=", "--remerge-diff", "--raw",
                 "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color", node)
    return replay.returncode == 0 and not replay.stdout and not replay.stderr


def validate_wait_history_edge(
    root: str, previous: str, node: str, admitted_base: str,
    before_plan: dict[str, Any], after_plan: dict[str, Any],
    before_registry: dict[str, Any], after_registry: dict[str, Any],
    errors: list[str],
) -> None:
    incoming = canonical_history_sync_parent(root, previous, node, admitted_base)
    if incoming:
        previous = incoming
        before_plan = load_ref(root, previous, PLAN)
        before_registry = load_ref(root, previous, ACTIVE)
        if not isinstance(before_plan, dict) or not isinstance(before_registry, dict):
            errors.append(f"Cannot read admitted wait lifecycle state at {previous}")
            return
    result = git(
        root, "diff", "--no-renames", "--name-only", "-z", previous, node,
        "--", *RECOVERY.WAIT_CHECKPOINT_PATHSPECS,
    )
    if result.returncode:
        errors.append(f"Cannot inspect wait checkpoints at {node}")
        return
    checkpoint_changes = {
        path for path in result.stdout.split("\0") if RECOVERY.WAIT_CHECKPOINT_PATH.match(path)
    }
    releases = RECOVERY.wait_release_targets(before_plan, after_plan, before_registry, after_registry)
    RECOVERY.validate_wait_checkpoint_changes(checkpoint_changes, releases, previous, errors)
    for task_id in sorted(releases):
        TRANSITIONS.validate_active_transition(
            root, previous, node, task_id, before_plan, after_plan, before_registry, after_registry, errors,
        )


def historical_foreign_metadata(root: str, previous: str, node: str, incoming: list[str], task_id: str, errors: list[str], clean_imports: set[str], *, admitted_base: str = "") -> None:
    planning = None
    before, after = load_ref(root, previous, PLAN), load_ref(root, node, PLAN)
    if isinstance(before, dict) and isinstance(after, dict):
        activation_changed = PLANNING.activation_order(before) != PLANNING.activation_order(after)
        if activation_changed or PLANNING.registered_manifest_path(root, node, task_id) is not None:
            planning = PLANNING.classifier(
                root, previous, node, before, after, errors,
                owner_hint=task_id, observed_at=PLANNING.commit_time(root, node),
                admitted_base_ref=previous if activation_changed else admitted_base or previous,
            )
    for path, collections in ((ACTIVE, ("tasks",)), (PLAN, ("tasks", "foundationTasks"))):
        def foreign_document(ref: str) -> dict[str, Any] | None:
            if path == PLAN and ref in (previous, node):
                document = before if ref == previous else after
            else:
                document = load_ref(root, ref, path)
            if not isinstance(document, dict):
                return None
            document = copy.deepcopy(document)
            if path == PLAN and ref == node and planning:
                document = copy.deepcopy(planning["projectedPlan"])
            for collection in collections:
                document[collection] = [item for item in document.get(collection, []) if isinstance(item, dict) and item.get("taskId") != task_id]
            return document
        actual = foreign_document(node)
        candidates = [foreign_document(ref) for ref in [previous, *(incoming if path in clean_imports else [])]]
        if path not in clean_imports and len(git(root, "show", "-s", "--format=%P", node).stdout.split()) == 2:
            # Own lifecycle fields can conflict while the foreign document has
            # only an incoming change. Prove that independently of the full
            # YAML blob; foreign conflicts still require scoped task work.
            prior = candidates[0]
            for parent in incoming:
                bases = git(root, "merge-base", "--all", previous, parent)
                common = bases.stdout.split() if bases.returncode == 0 else []
                if prior is not None and common and all(foreign_document(base) == prior for base in common):
                    candidates.append(foreign_document(parent))
        if path == PLAN and actual is not None and not any(candidate is not None and actual == candidate for candidate in candidates):
            # Preserve the established metadata-only freeze/thaw protocol.
            # Its owner and complete source-bound proof must validate before
            # root recovery fields can be removed from this comparison.
            if isinstance(before, dict) and isinstance(after, dict) and before.get("status") != after.get("status") and task_id in {RECOVERY.recovery_owner(before), RECOVERY.recovery_owner(after)}:
                recovery_errors: list[str] = []
                try:
                    with tempfile.TemporaryDirectory(prefix="guize-history-recovery-") as temporary:
                        snapshot = os.path.join(temporary, "snapshot")
                        clone = git(root, "clone", "--shared", "--no-checkout", "--quiet", "--", root, snapshot)
                        checkout = git(snapshot, "checkout", "--detach", "--quiet", node) if clone.returncode == 0 else None
                        if not checkout or checkout.returncode != 0 or resolve_ref(snapshot, "HEAD") != node:
                            recovery_errors.append("Cannot reconstruct recovery transition snapshot")
                        elif RECOVERY.validate_recovery_transition(snapshot, previous, node, recovery_errors) != task_id:
                            recovery_errors.append("Recovery transition owner does not match registered task")
                    if after.get("status") == "frozen":
                        observed = datetime.fromtimestamp(int(git(root, "show", "-s", "--format=%ct", node).stdout.strip()), timezone.utc)
                        if historical_time(after["recovery"]["frozenAt"]) >= observed + timedelta(seconds=1):
                            recovery_errors.append("Freeze occurred after its integration commit")
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    recovery_errors.append(str(exc))
                if recovery_errors:
                    errors.extend(f"Foundation {task_id} historical recovery rejected: {error}" for error in recovery_errors)
                else:
                    for document in [actual, *candidates]:
                        if isinstance(document, dict):
                            document.pop("status", None)
                            document.pop("recovery", None)
        if actual is None or not any(candidate is not None and actual == candidate for candidate in candidates):
            errors.append(f"Foundation {task_id} implementation node at {node} changed another identity or policy in {path}")


def historical_capacity(root: str, task_id: str, registry: dict[str, Any], policy: dict[str, Any], reservation: str, observation: str, label: str, errors: list[str]) -> None:
    active = [item for item in registry.get("tasks", []) if isinstance(item, dict) and item.get("status") in ACTIVE_STATES]
    high = sum(item.get("riskLevel") in {"high", "critical"} for item in active)
    try:
        excess = len(active) > int(policy["maxActiveTasks"]) or high > int(policy["maxHighRiskTasks"])
    except (KeyError, TypeError, ValueError):
        errors.append(f"{label} has unreadable capacity policy")
        return
    if not excess:
        return
    # This immutable source was admitted by the already-recorded Owner event,
    # with capacity FAIL. Recognizing that historical decision never changes
    # the live counter or grants a different task an exception.
    original = "d0e9e256552f9d1d47fb24d2e5a4530476b19a5f"
    original_parent = "413a6a4dd91b5d79a3d2b7d1e5f03f8121848170"
    decision = "evidence/OPS-004/owner-decision.md"
    baseline = load_ref(root, original_parent, ACTIVE) if task_id == "OPS-004" and reservation == original else None
    observed = git(root, "show", "-s", "--format=%ct", observation)
    owner_blob = git(root, "rev-parse", f"{observation}:{decision}")
    plan = load_ref(root, observation, PLAN)
    if (
        isinstance(baseline, dict) and resolve_ref(root, f"{original}^1") == original_parent
        and is_ancestor(root, original, observation)
        and observed.returncode == owner_blob.returncode == 0
        and owner_blob.stdout.strip() == "e25670a161ff6c33104b24d3bb8f22ce4fb06eac"
        and historical_time("2026-10-09T13:09:31Z").timestamp() <= int(observed.stdout.strip()) < historical_time("2026-10-10T01:09:31Z").timestamp()
        and isinstance(plan, dict) and plan.get("status") == "active"
        and policy == baseline.get("policy") and registry.get("policy") == policy
        and len(registry.get("tasks", [])) == len(active) == high == 2
        and {item.get("taskId") for item in active} == {"GZ-005", "OPS-004"}
        and mapping(active).get("GZ-005") == mapping(baseline.get("tasks")).get("GZ-005")
        and len(active) <= int(policy["maxActiveTasks"])
    ):
        AUDITED_OWNER_CAPACITY_FAILURES[label] = {"event": "OPS-004-LIFECYCLE-ADMISSION-20261009", "observationCommit": observation, "capacityResult": "FAIL", "activeCount": len(active), "highCount": high, "maxHighRiskTasks": policy["maxHighRiskTasks"]}
        return
    # A separate fixed Owner event after the original deadline; original
    # decision and capacity FAIL remain intact. No general exception exists.
    followup_anchor = "1dd347521445a712e0873dc762692b445373e88a"
    followup_blob = git(root, "rev-parse", f"{observation}:evidence/OPS-004/followup-owner-decision.md")
    followup_registry = load_ref(root, followup_anchor, ACTIVE)
    own = mapping(active).get("OPS-004")
    anchor_own = mapping(followup_registry.get("tasks")).get("OPS-004") if isinstance(followup_registry, dict) else None
    stable_own = copy.deepcopy(own)
    stable_anchor_own = copy.deepcopy(anchor_own)
    for item in (stable_own, stable_anchor_own):
        if isinstance(item, dict):
            for field in ("status", "branch", "baseSha", "agentRole"):
                item.pop(field, None)
    if (
        isinstance(baseline, dict) and resolve_ref(root, f"{original}^1") == original_parent
        and is_ancestor(root, original, followup_anchor)
        and observation != followup_anchor and is_ancestor(root, followup_anchor, observation)
        and observed.returncode == owner_blob.returncode == followup_blob.returncode == 0
        and owner_blob.stdout.strip() == "e25670a161ff6c33104b24d3bb8f22ce4fb06eac"
        and followup_blob.stdout.strip() == "784e0787701fa0b77cb4a4a5e59686a5e0908413"
        and historical_time("2026-10-10T01:09:53Z").timestamp() <= int(observed.stdout.strip()) < historical_time("2026-10-10T03:09:53Z").timestamp()
        and isinstance(plan, dict) and plan.get("status") == "active"
        and isinstance(followup_registry, dict)
        and policy == baseline.get("policy") == followup_registry.get("policy")
        and registry.get("policy") == policy
        and len(registry.get("tasks", [])) == len(active) == high == 2
        and {item.get("taskId") for item in active} == {"GZ-005", "OPS-004"}
        and mapping(active).get("GZ-005") == mapping(baseline.get("tasks")).get("GZ-005")
        and isinstance(own, dict) and isinstance(anchor_own, dict)
        and own.get("status") in {"in_progress", "review", "integration"}
        and stable_own == stable_anchor_own
        and len(active) <= int(policy["maxActiveTasks"])
    ):
        AUDITED_OWNER_CAPACITY_FAILURES[label] = {"event": "OPS-004-FOLLOWUP-RECOVERY-20261010", "observationCommit": observation, "capacityResult": "FAIL", "activeCount": len(active), "highCount": high, "maxHighRiskTasks": policy["maxHighRiskTasks"]}
        return
    errors.append(f"{label} exceeds historical active/high capacity limits")


def checkout_task_snapshot(snapshot: str, commit: str, task_id: str) -> subprocess.CompletedProcess[str]:
    """Materialize audited Foundation metadata inputs, with full Git history.

    The two real validators consume the canonical Task, Program, Registry and
    handoff. Prove those four ordinary, unfiltered inputs before narrowing the
    worktree. Unproved OPS-019 keeps its original bounded path; unproved other
    tasks keep their original dense path. Git history, validation and real LFS
    requirements outside these metadata snapshots remain unchanged.
    """
    if task_id not in {"OPS-019", "OPS-020", "OPS-021", "OPS-022"}:
        return git(snapshot, "checkout", "--detach", "--quiet", commit)
    task_path = f"{TASK_DIR}/{task_id}.md"
    evidence = f"evidence/{task_id}"
    inputs = {task_path, PLAN, ACTIVE, f"{evidence}/handoff.md"}
    try:
        front, _ = parse_front_matter(read_ref(snapshot, commit, task_path))
        plan = load_ref(snapshot, commit, PLAN)
        foundations = plan.get("foundationTasks") if isinstance(plan, dict) else None
        canonical = (
            front.get("id") == task_id and front.get("schemaVersion") == 2
            and front.get("wave") == "FOUNDATION"
            and front.get("evidencePath") == evidence
            and front.get("handoffPath") == f"{evidence}/handoff.md"
            and isinstance(foundations, list)
            and sum(isinstance(row, dict) and row.get("taskId") == task_id
                    for row in foundations) == 1
        )
        modes = git(snapshot, "ls-tree", commit, "--", *sorted(inputs))
        expected_modes = {
            line.split("\t", 1)[1]: line.split()[0]
            for line in modes.stdout.splitlines() if "\t" in line
        }
        attributes = git(snapshot, "check-attr", "--source=" + commit,
                         "filter", "--", *sorted(inputs))
        canonical = (
            canonical and modes.returncode == 0
            and expected_modes == {path: "100644" for path in inputs}
            and attributes.returncode == 0
            and set(attributes.stdout.splitlines())
            == {f"{path}: filter: unspecified" for path in inputs}
        )
    except (OSError, UnicodeError):
        canonical = False
    if not canonical and task_id != "OPS-019":
        return git(snapshot, "checkout", "--detach", "--quiet", commit)
    environment = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1")
    def metadata_git(*arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *arguments], cwd=snapshot, env=environment,
                              capture_output=True, text=True, check=False)
    patterns = ["/" + path for path in sorted(inputs)] if canonical else [
        "/scripts/", "/specs/", "/rules/", "/.github/", "/docs/", "/tests/",
        f"/evidence/{task_id}/", "/AGENTS.md", "/.gitattributes", "/.gitignore",
        "/README.md", "/requirements-governance.txt", "/Makefile",
    ]
    prepared = metadata_git("sparse-checkout", "set", "--no-cone", *patterns)
    if prepared.returncode != 0:
        return prepared
    return metadata_git("checkout", "--detach", "--quiet", commit)


_TASK_FILE_CODE_SHA256 = "2515f2d2208e5c33636ef1990f6fc6ebcc63c46e4c618cd395ed2064703f137c"
_TASK_FILE_PLANNING_SHA256 = {
    "eb75eb95e29f07a30a8e8ebdcec91b2e7609ffbc688d2b34de80f9676c9009b8",
    "ed2421fcee9b06c67fa7bff09fd63aa4034d40af21966b3cdbff1c7a6ddbcb2f",
    "d20645a0bc37a52620ec6ace66c1913741988b7f469ecb76eb6004836ac89a40",
}


@lru_cache(maxsize=2)
def _compile_known_task_file(source: bytes, path: str):
    return compile(source, path, "exec", dont_inherit=True)


def _ordinary_task_file_context(script_dir: str) -> bool:
    """Use the fast path only in the same ordinary interpreter context as the child."""
    return __name__ == "__main__" and _ordinary_script_context(script_dir, __file__)


def _ordinary_script_context(script_dir: str, entry_script: str) -> bool:
    return (
        bool(sys.argv) and os.path.abspath(sys.argv[0]) == os.path.abspath(entry_script)
        and bool(sys.path) and os.path.abspath(sys.path[0]) == script_dir
        and not any(key in os.environ for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONSAFEPATH", "PYTHONIOENCODING"))
        and not any(name in sys.modules for name in ("sitecustomize", "usercustomize"))
        and not any(getattr(sys.flags, flag, False) for flag in
                    ("isolated", "no_site", "no_user_site", "ignore_environment", "safe_path", "optimize"))
    )


def _known_task_file_output(path: str, snapshot: str, task_id: str) -> str | None:
    with open(path, "rb") as handle:
        source = handle.read()
    planning = os.path.join(os.path.dirname(path), "program-planning-revision.py")
    with open(planning, "rb") as handle:
        planning_source = handle.read()
    if (hashlib.sha256(source).hexdigest() != _TASK_FILE_CODE_SHA256
            or hashlib.sha256(planning_source).hexdigest() not in _TASK_FILE_PLANNING_SHA256):
        return None

    # The original script imports this dependency via the standard source
    # loader, which may prefer an existing .pyc. Verify that effective code
    # as well, then execute only the code compiled from the pinned read.
    name = "task_file_planning"
    original_spec = importlib.util.spec_from_file_location(name, planning)
    if original_spec is None or original_spec.loader is None:
        return None
    loaded_code = original_spec.loader.get_code(name)
    pinned_code = _compile_known_task_file(planning_source, planning)
    if loaded_code is None or marshal.dumps(loaded_code, 2) != marshal.dumps(pinned_code, 2):
        return None

    class PinnedPlanningLoader:
        def create_module(self, spec):
            return None  # Standard new module object for each Task invocation.

        def exec_module(self, module):
            exec(pinned_code, vars(module))

    def local_planning_spec(module_name, filename):
        if module_name != name or os.path.abspath(filename) != planning:
            raise ImportError("Unexpected Task validator dependency")
        return importlib.util.spec_from_file_location(name, planning, loader=PinnedPlanningLoader())

    buffer = io.StringIO()
    namespace = {"__file__": path, "__name__": "guize_historical_task_file",
                 "print": lambda *values, **kwargs: print(*values, file=buffer, **kwargs)}
    exec(_compile_known_task_file(source, path), namespace)
    namespace["importlib"] = SimpleNamespace(util=SimpleNamespace(
        spec_from_file_location=local_planning_spec, module_from_spec=importlib.util.module_from_spec))
    namespace["parse_args"] = lambda: argparse.Namespace(task=task_id, spec_dir="specs/tasks", repo_root=snapshot)
    try:
        namespace["main"]()
    except SystemExit as exc:
        output = buffer.getvalue()
        if type(exc.code) is int and exc.code == 0 and output and output.isascii() and json.loads(output.splitlines()[-1]).get("status") == "PASS":
            return output
    return None


def _run_historical_task_file(snapshot: str, task_id: str) -> subprocess.CompletedProcess[str]:
    path = os.path.abspath(os.path.join(os.path.dirname(__file__), "check-task-file.py"))
    argv = [sys.executable, path, "--repo-root", snapshot, "--task", task_id]
    if task_id == "GZ-014" and os.path.isabs(snapshot) and _ordinary_task_file_context(os.path.dirname(path)):
        try:
            output = _known_task_file_output(path, snapshot, task_id)
            if output is not None:
                return subprocess.CompletedProcess(argv, 0, output, "")
        except Exception:
            pass  # Run the ordinary process for its exact failure and diagnostics.
    return subprocess.run(argv, cwd=snapshot, capture_output=True, text=True, check=False)


# These six commits were compared against the original dense checkout. Their
# trees bind the four ordinary inputs; a different commit with the same tree
# has not been admitted to this path.
_OPS023_SNAPSHOT_TREES = {
    "0d540a3241f6ba9681081d03b6206158444dce67": "8d98d80f94e63469ef4e9b9807397eea6124a0f3",
    "62a5a35581429ca56dc4d4dbbb7eabb9bc12d46c": "f7a3a76f5ea044b23376386a5ca572e75fa1b341",
    "fb4c786571508f7a43474ebf52c32a162c809023": "f43d927bd7321b29cb479194e33d649c264ac409",
    "0c3d7ed4e65bcb8a1f341eaa68fe415f2cb0037b": "f43d927bd7321b29cb479194e33d649c264ac409",
    "46eccb0011723433156918f37e3b1bb15dab2b26": "517c0efcec473e0e187f2c8c86717f1802d6fbe4",
    "5287eb17cf423fd6abaa483949aba86d559449fc": "517c0efcec473e0e187f2c8c86717f1802d6fbe4",
}
_OPS023_SNAPSHOT_INPUTS = (ACTIVE, PLAN, f"{TASK_DIR}/OPS-023.md", "evidence/OPS-023/handoff.md")

# Exact sources verified by the independent checkout benchmark in #254/#256.
_OPS026_SNAPSHOT_TREES = {
    "13e73a99d4a60c2d573179dd1631fb94b095d056": "5088881965343c6ad7eb648ecc41710cf9f4bd69",
    "c7f557366e67f16e2855b87b9fbf4e7078cbb3e0": "519563272c31302a9905d9e1549a8851c2ab554a",
}
_OPS026_SNAPSHOT_INPUTS = (ACTIVE, PLAN, f"{TASK_DIR}/OPS-026.md", "evidence/OPS-026/handoff.md")

# Compared with dense checkouts for these fixed source and actual-main snapshots.
# Use the same validator and ordinary Git view guard as the OPS-026 snapshots.
_SOURCE_REPAIR_SNAPSHOT_TREES = {
    ("OPS-035", "1d4daa8b33f12b771946c9cafa6e13777314f696"): "a868949507598691d84e33f76420360bb4da1a82",
    ("OPS-036", "fe31506fd3a992bd16353ad0bc88adf5eeac99b9"): "1c33310a2f1a67420c2bb80f0d26e931cc7f3ac3",
    ("OPS-037", "15b65195f5d6e8bda452cad40c4eb73881d03131"): "b3f77a4ab20b3d43334aa9e9ce906b950bda28ce",
    ("OPS-037", "9b54271076b69365f17bb9dd7ec0ae8e83bfdc48"): "9e59ea2345418a460920312aec9ccab64f395e3f",
    ("OPS-039", "d5619fc661991ccc8431d9841f3126962c914d32"): "c9a8619d48d67d49217b094ce06041d60a304e5e",
    ("OPS-040", "f74f9ce38c1259d2508778f220d3d55f67ffd0d2"): "c5f5f779202fdb5c01818de5b474993a67a8c949",
}


def _ops023_snapshot_validators_match() -> bool:
    scripts = os.path.dirname(os.path.abspath(__file__))
    return _ordinary_task_file_context(scripts) and _pinned_snapshot_validators_match(scripts)


_LIFECYCLE_DELEGATION_PINS = {
    "run-program-lifecycle-gate.py": "459e8e22b06e2e9478100afc07980e63b8b819568b28f36983c14f797bf8ec2e",
    "check-program-lifecycle-guards.py": "2f81fc8a7d4c663da7d833e078e4a6cc910854b9d593cbe98a3673ad71761a63",
}


def _pinned_lifecycle_delegation_matches(scripts: str, entry: str) -> bool:
    """Recognize the fixed lifecycle runner after it delegates to the guard."""
    wrapper = os.path.join(scripts, "run-program-lifecycle-gate.py")
    guard = os.path.join(scripts, "check-program-lifecycle-guards.py")
    if os.path.abspath(entry) != wrapper or not _ordinary_script_context(scripts, guard):
        return False
    active_main_code = set()
    getframe = getattr(sys, "_getframe", None)
    frame = getframe() if getframe else None
    while frame is not None:
        if frame.f_code.co_name == "main":
            active_main_code.add(marshal.dumps(frame.f_code, 2))
        frame = frame.f_back
    for path in (wrapper, guard):
        with open(path, "rb") as handle:
            source = handle.read()
        if hashlib.sha256(source).hexdigest() != _LIFECYCLE_DELEGATION_PINS[os.path.basename(path)]:
            return False
        compiled = compile(source, path, "exec", dont_inherit=True)
        if not any(getattr(code, "co_name", None) == "main"
                   and marshal.dumps(code, 2) in active_main_code for code in compiled.co_consts):
            return False
    return True


def _ops026_snapshot_validators_match() -> bool:
    scripts = os.path.dirname(os.path.abspath(__file__))
    if _ordinary_task_file_context(scripts):
        return _pinned_snapshot_validators_match(scripts)
    # The POC audit can run under a direct governance command or under the
    # lifecycle runner, which retains __main__ but delegates argv to the guard.
    entry = getattr(sys.modules.get("__main__"), "__file__", None)
    known_entries = {os.path.join(scripts, name) for name in (
        "check-program-plan-history.py", "check-program-lifecycle-guards.py",
    )}
    return (
        __name__ == "guize_poc_admission_history" and isinstance(entry, str)
        and ((os.path.abspath(entry) in known_entries and _ordinary_script_context(scripts, entry))
             or _pinned_lifecycle_delegation_matches(scripts, entry))
        and _pinned_snapshot_validators_match(scripts)
    )


def _pinned_snapshot_validators_match(scripts: str) -> bool:
    pins = {
        "check-task-file.py": {_TASK_FILE_CODE_SHA256},
        "program-planning-revision.py": _TASK_FILE_PLANNING_SHA256,
        "check-schemas.py": {
            "a8009c1ddd7f0b4e0a34d62615665ec0df8b3118ff903487910701ca04255d94",
            "623cd20165bd83c4fba0b8f20b598ba2093c9a5b0580b28560826591e28014a1",
        },
    }
    for name, expected in pins.items():
        path = os.path.join(scripts, name)
        with open(path, "rb") as handle:
            source = handle.read()
        if hashlib.sha256(source).hexdigest() not in expected:
            return False
        if name == "check-task-file.py":
            continue  # This script executes directly in the original child.
        spec = importlib.util.spec_from_file_location("snapshot_validator_probe", path)
        effective = spec.loader.get_code(spec.name) if spec and spec.loader else None
        compiled = compile(source, path, "exec", dont_inherit=True)
        if effective is None or marshal.dumps(effective, 2) != marshal.dumps(compiled, 2):
            return False
        if name == "check-schemas.py":
            registry_code = next(code for code in compiled.co_consts
                                 if getattr(code, "co_name", None) == "validate_task_registry")
            if marshal.dumps(TASK_LINK.validate_task_registry.__code__, 2) != marshal.dumps(registry_code, 2):
                return False
    return True


def _try_ops023_snapshot(root: str, temporary: str, commit: str) -> tuple[str, subprocess.CompletedProcess[str]] | None:
    return _try_pinned_task_snapshot(
        root, temporary, commit, _OPS023_SNAPSHOT_TREES[commit], _OPS023_SNAPSHOT_INPUTS,
        _ops023_snapshot_validators_match,
    )


def _try_pinned_task_snapshot(
    root: str, temporary: str, commit: str, tree: str,
    paths: tuple[str, ...], validators_match: Callable[[], bool],
) -> tuple[str, subprocess.CompletedProcess[str]] | None:
    overrides = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_NAMESPACE",
                 "GIT_REPLACE_REF_BASE", "GIT_GRAFT_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_TEMPLATE_DIR"}
    if overrides.intersection(os.environ) or any(key.startswith("GIT_CONFIG") for key in os.environ):
        return None
    if not validators_match():
        return None

    def read_git(directory, *args, env=None):
        return subprocess.run(["git", *args], cwd=directory, env=env, capture_output=True, check=True).stdout

    revision = commit + "^{tree}"

    def ordinary_git_view(directory):
        grafts = read_git(directory, "rev-parse", "--path-format=absolute", "--git-path", "info/grafts").strip()
        return (read_git(directory, "rev-parse", "--is-shallow-repository").strip() == b"false"
                and not read_git(directory, "for-each-ref", "--format=%(refname)", "refs/replace/").strip()
                and not os.path.lexists(os.fsdecode(grafts))
                and read_git(directory, "rev-parse", revision).strip() == tree.encode()
                and read_git(directory, "--no-replace-objects", "rev-parse", revision).strip() == tree.encode())

    if not ordinary_git_view(root) or git(root, "config", "--get", "init.templateDir").returncode != 1:
        return None

    trial = os.path.join(temporary, "pinned-snapshot")
    read_git(root, "clone", "--shared", "--no-checkout", "--quiet", "--", root, trial)
    if (not ordinary_git_view(trial)
            or any(git(trial, "config", "--get", key).returncode != 1
                   for key in ("init.templateDir", "core.hooksPath", "core.fsmonitor"))
            or any(os.path.lexists(os.path.join(trial, ".git", "hooks", hook))
                   for hook in ("post-checkout", "post-index-change"))):
        return None
    modes = read_git(trial, "ls-tree", commit, "--", *paths).decode().splitlines()
    if {line.split("\t", 1)[1]: line.split()[0] for line in modes} != {path: "100644" for path in paths}:
        return None
    attrs = read_git(trial, "check-attr", "--source=" + commit, "filter", "--", *paths).decode().splitlines()
    if set(attrs) != {f"{path}: filter: unspecified" for path in paths}:
        return None
    blobs = {path: read_git(trial, "--no-replace-objects", "show", commit + ":" + path) for path in paths}
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1")
    read_git(trial, "sparse-checkout", "set", "--no-cone", *("/" + path for path in paths), env=env)
    checkout = subprocess.run(["git", "checkout", "--detach", "--quiet", commit], cwd=trial,
                              env=env, capture_output=True, text=True, check=False)
    if checkout.returncode or read_git(trial, "rev-parse", "HEAD").strip() != commit.encode():
        return None
    for path, blob in blobs.items():
        materialized = os.path.join(trial, path)
        if not stat.S_ISREG(os.lstat(materialized).st_mode):
            return None
        with open(materialized, "rb") as handle:
            if handle.read() != blob:
                return None
    return trial, checkout


def _checkout_task_workspace(root: str, temporary: str, commit: str,
                             task_id: str) -> tuple[str, subprocess.CompletedProcess[str] | None]:
    pinned_ops023 = task_id == "OPS-023" and commit in _OPS023_SNAPSHOT_TREES
    pinned_ops026 = task_id == "OPS-026" and commit in _OPS026_SNAPSHOT_TREES
    source_repair_tree = _SOURCE_REPAIR_SNAPSHOT_TREES.get((task_id, commit))
    if pinned_ops023 or pinned_ops026 or source_repair_tree:
        try:
            if source_repair_tree:
                paths = (ACTIVE, PLAN, f"{TASK_DIR}/{task_id}.md", f"evidence/{task_id}/handoff.md")
                trial = _try_pinned_task_snapshot(
                    root, temporary, commit, source_repair_tree, paths, _ops026_snapshot_validators_match,
                )
            elif pinned_ops023:
                trial = _try_ops023_snapshot(root, temporary, commit)
            else:
                trial = _try_pinned_task_snapshot(
                    root, temporary, commit, _OPS026_SNAPSHOT_TREES[commit], _OPS026_SNAPSHOT_INPUTS,
                    _ops026_snapshot_validators_match,
                )
            if trial is not None:
                return trial
        except (OSError, ValueError, IndexError, StopIteration, subprocess.CalledProcessError):
            pass
        # The failed trial owns a different clone. The original checkout keeps
        # its original config, index, filters, arguments and error reporting.
    snapshot = os.path.join(temporary, "snapshot")
    clone = git(root, "clone", "--shared", "--no-checkout", "--quiet", "--", root, snapshot)
    return snapshot, checkout_task_snapshot(snapshot, commit, task_id) if clone.returncode == 0 else None


def historical_task_snapshot(root: str, commit: str, task_id: str, entry: dict[str, Any], label: str, errors: list[str]) -> None:
    key = (root, commit, task_id, json.dumps(entry, sort_keys=True))
    if key in VALIDATED_TASK_SNAPSHOTS:
        return
    initial_errors = len(errors)
    try:
        with tempfile.TemporaryDirectory(prefix="guize-foundation-task-") as temporary:
            snapshot, checkout = _checkout_task_workspace(root, temporary, commit, task_id)
            if not checkout or checkout.returncode != 0 or resolve_ref(snapshot, "HEAD") != commit:
                errors.append(f"{label} cannot reconstruct Task Spec snapshot")
                return
            validation = _run_historical_task_file(snapshot, task_id)
            if validation.returncode != 0:
                errors.append(f"{label} Task file validation failed: {validation.stdout.strip()}{validation.stderr.strip()}")
            linked_errors: list[str] = []
            with contextlib.redirect_stdout(io.StringIO()):
                TASK_LINK.validate_task_registry(snapshot, task_id, entry, linked_errors)
            errors.extend(f"{label} Task Registry binding: {error}" for error in linked_errors)
    except OSError as exc:
        errors.append(f"{label} cannot reconstruct Task Spec: {exc}")
    if len(errors) == initial_errors:
        VALIDATED_TASK_SNAPSHOTS.add(key)


def foundation_reservation(
    root: str,
    task_id: str,
    base_ref: str,
    current_entry: dict[str, Any],
    errors: list[str],
) -> tuple[str, dict[str, Any], set[str]] | None:
    """Prove the original reservation on the audited integration history.

    Active Work baseSha changes when a Foundation enters Review or is rebased.
    It cannot stand in for the original reservation's immutable Git snapshot.
    Walk only the target base's first-parent chain, without path simplification:
    a candidate or an archived side parent cannot manufacture that history.
    """
    history = git(root, "rev-list", "--first-parent", "--reverse", base_ref)
    if history.returncode != 0:
        errors.append(f"Foundation {task_id} cannot read audited reservation history")
        return None
    commits = history.stdout.splitlines()
    introductions: list[tuple[str, dict[str, Any]]] = []
    snapshots: list[tuple[str, dict[str, Any]]] = []
    present = False
    for commit in commits:
        text = read_ref(root, commit, ACTIVE)
        active = load_yaml_text(text)
        if text is not None and (
            not isinstance(active, dict) or not isinstance(active.get("tasks"), list)
        ):
            errors.append(f"Foundation {task_id} has unreadable historical Registry at {commit}")
            return None
        entries = [
            item for item in (active or {}).get("tasks", [])
            if isinstance(item, dict) and item.get("taskId") == task_id
        ]
        if len(entries) > 1:
            errors.append(f"Foundation {task_id} has duplicate historical Registry entries")
            return None
        if entries and not present:
            introductions.append((commit, entries[0]))
        if entries:
            snapshots.append((commit, entries[0]))
        present = bool(entries)
    if len(introductions) != 1 or not present:
        errors.append(f"Foundation {task_id} requires exactly one original reservation on audited first-parent history")
        return None
    commit, entry = introductions[0]
    parent = resolve_ref(root, f"{commit}^1")
    plan = load_ref(root, commit, PLAN)
    previous_plan = load_ref(root, parent, PLAN) if parent else None
    previous_active = load_ref(root, parent, ACTIVE) if parent else None
    if not parent or not isinstance(plan, dict) or not isinstance(previous_plan, dict) or not isinstance(previous_active, dict):
        errors.append(f"Foundation {task_id} reservation has no readable integration parent")
        return None
    observed = historical_lease(root, commit, entry, previous_active.get("policy", {}), f"Foundation {task_id} original reservation", errors)
    original_registry = load_ref(root, commit, ACTIVE)
    historical_registry_schema(root, commit, original_registry, f"Foundation {task_id} original reservation", errors)
    historical_capacity(root, task_id, original_registry, previous_active.get("policy", {}), commit, commit, f"Foundation {task_id} original reservation", errors)
    ownership = load_ref(root, commit, RECOVERY.OWNERSHIP)
    if not isinstance(ownership, dict):
        errors.append(f"Foundation {task_id} original reservation ownership snapshot is unreadable")
    else:
        RECOVERY.validate_foundation_claims(task_id, entry, ownership, parent, errors, root=root, observed_ref=commit)
        audited_legacy = RECOVERY.FOUNDATION_SCOPE_EXCEPTIONS.get(task_id, ())
        if not RECOVERY.foundation_claims_valid(root, task_id, entry, ownership, parent, observed_ref=commit):
            errors.append(f"Foundation {task_id} original reservation claims are outside governance ownership subsets")
    if entry.get("sharedPaths") or not entry.get("exclusivePaths"):
        errors.append(f"Foundation {task_id} original reservation requires exclusive governance claims")
    historical_conflicts(task_id, entry, previous_active, f"Foundation {task_id} original reservation", errors)
    original_tasks = {**mapping(previous_plan.get("foundationTasks")), **mapping(previous_plan.get("tasks"))}
    previous_ledger = load_ref(root, parent, LEDGER)
    for dependency in entry.get("dependsOn") or []:
        if original_tasks.get(dependency, {}).get("status") != "completed":
            errors.append(f"Foundation {task_id} original reservation has incomplete dependency {dependency}")
            continue
        dependency_merge = RECOVERY.completion_merge_sha(dependency, previous_plan, previous_ledger or {})
        if not re.fullmatch(r"[0-9a-f]{40}", str(dependency_merge or "")) or not is_ancestor(root, dependency_merge, parent):
            errors.append(f"Foundation {task_id} original reservation dependency {dependency} lacks an integrated completion identity")
    if any(str(path).strip() in {"", "*", "**"} for path in list(entry.get("exclusivePaths") or []) + list(entry.get("sharedPaths") or [])):
        errors.append(f"Foundation {task_id} original reservation may not claim the entire repository")
    foundations = [item for item in plan.get("foundationTasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    identities = [str(entry.get(key) or "").strip() for key in ("owner", "coordinator", "implementer", "reviewer", "integrator")]
    if any(not value or value.lower() in {"none", "tbd", "pending", "unassigned"} for value in identities):
        errors.append(f"Foundation {task_id} original reservation requires assigned roles")
    if (
        len(foundations) != 1 or foundations[0].get("status") != "reserved"
        or foundations[0].get("title") != entry.get("title")
        or foundations[0].get("completionRef") != f"ISSUE-{entry.get('issue')}"
        or foundations[0].get("mergeCommit") is not None
        or entry.get("status") != "reserved"
        or entry.get("agentRole") != "coordinator"
        or entry.get("riskLevel") not in {"high", "medium"}
        or entry.get("moduleIds") != ["MOD-GOV"]
        or entry.get("programWave") != "FOUNDATION"
        or entry.get("programTaskId") != task_id
        or entry.get("programPlan") != PLAN
        or not entry.get("implementer") or not entry.get("reviewer")
        or entry.get("implementer") == entry.get("reviewer")
    ):
        errors.append(f"Foundation {task_id} original reservation identity is invalid")
        return None
    without_target = copy.deepcopy(plan)
    without_target["foundationTasks"] = [item for item in plan.get("foundationTasks", []) if item.get("taskId") != task_id]
    registry = load_ref(root, commit, ACTIVE)
    without_entry = copy.deepcopy(registry)
    without_entry["tasks"] = [item for item in registry.get("tasks", []) if item.get("taskId") != task_id]
    if (
        previous_plan.get("status") == "active" and plan.get("status") == "frozen"
        and RECOVERY.recovery_owner(plan) == task_id
    ):
        # The existing recovery validator reads current files and the Ledger.
        # Give it the real historical checkout, never the later Completion tree.
        freeze_errors: list[str] = []
        try:
            if observed is None or historical_time(plan["recovery"]["frozenAt"]) >= observed + timedelta(seconds=1):
                raise ValueError("Original freeze occurred after its integration commit")
        except (KeyError, TypeError, ValueError) as exc:
            freeze_errors.append(str(exc))
        try:
            with tempfile.TemporaryDirectory(prefix="guize-foundation-reservation-") as temporary:
                snapshot = os.path.join(temporary, "snapshot")
                clone = git(root, "clone", "--shared", "--no-checkout", "--quiet", "--", root, snapshot)
                checkout = git(snapshot, "checkout", "--detach", "--quiet", commit) if clone.returncode == 0 else None
                if not checkout or checkout.returncode != 0 or resolve_ref(snapshot, "HEAD") != commit:
                    freeze_errors.append("Cannot reconstruct original freeze snapshot")
                elif RECOVERY.validate_recovery_transition(snapshot, parent, commit, freeze_errors) != task_id:
                    freeze_errors.append("Original freeze owner does not match reservation")
        except OSError as exc:
            freeze_errors.append(f"Cannot verify original freeze snapshot: {exc}")
        if freeze_errors:
            errors.extend(f"Foundation {task_id} original atomic freeze rejected: {error}" for error in freeze_errors)
        else:
            previous_plan = copy.deepcopy(previous_plan)
            for document in (without_target, previous_plan):
                document.pop("status", None)
                document.pop("recovery", None)
    if without_target != previous_plan or without_entry != previous_active:
        errors.append(f"Foundation {task_id} original reservation changed another identity or policy")
    mutable = {"status", "agentRole", "baseSha", "branch", "exclusivePaths", "sharedPaths", "lease"}
    stable = {k: v for k, v in entry.items() if k not in mutable}
    for snapshot_commit, snapshot_entry in snapshots:
        snapshot_registry = load_ref(root, snapshot_commit, ACTIVE)
        historical_registration_context(root, snapshot_commit, snapshot_commit, task_id, snapshot_registry, commit, previous_active.get("policy", {}), f"Foundation {task_id} audited history at {snapshot_commit}", errors)
        if {k: v for k, v in snapshot_entry.items() if k not in mutable} != stable:
            errors.append(f"Foundation {task_id} changed stable identity in audited history at {snapshot_commit}")
        if not snapshot_entry.get("implementer") or snapshot_entry.get("implementer") == snapshot_entry.get("reviewer"):
            errors.append(f"Foundation {task_id} lost independent roles in audited history at {snapshot_commit}")
    if {k: v for k, v in entry.items() if k not in mutable} != {k: v for k, v in current_entry.items() if k not in mutable}:
        errors.append(f"Foundation {task_id} original reservation does not match current stable identity")
    task_path = find_task_path(root, task_id, commit)
    front, body = parse_front_matter(read_ref(root, commit, task_path or ""))
    if (
        front.get("schemaVersion") != 2 or front.get("status") != "reserved"
        or front.get("wave") != "FOUNDATION" or front.get("agentRole") != "coordinator"
        or front.get("titleZh") != entry.get("title")
    ):
        errors.append(f"Foundation {task_id} original reservation Task Spec is invalid")
    else:
        stable_spec_matches(task_id, entry, front, body, errors, reservation=True)
    if (
        front.get("coordinationMode") != "registry" or front.get("programPlan") != PLAN
        or front.get("programTaskId") != task_id
        or front.get("evidencePath") != f"evidence/{task_id}"
        or front.get("handoffPath") != f"evidence/{task_id}/handoff.md"
    ):
        errors.append(f"Foundation {task_id} original reservation Task Spec canonical binding is invalid")
    try:
        if historical_time(front.get("leaseExpiresAt")) != historical_time(entry["lease"]["expiresAt"]):
            raise ValueError("Task Spec leaseExpiresAt does not match original Registry")
    except (KeyError, TypeError, ValueError) as exc:
        errors.append(f"Foundation {task_id} original reservation Task Spec lease is invalid: {exc}")
    try:
        with tempfile.TemporaryDirectory(prefix="guize-foundation-task-") as temporary:
            snapshot, checkout = _checkout_task_workspace(root, temporary, commit, task_id)
            if not checkout or checkout.returncode != 0 or resolve_ref(snapshot, "HEAD") != commit:
                errors.append(f"Foundation {task_id} cannot reconstruct original Task Spec snapshot")
            else:
                task_errors: list[str] = []
                validation = subprocess.run(
                    [sys.executable, os.path.join(os.path.dirname(__file__), "check-task-file.py"), "--repo-root", snapshot, "--task", task_id],
                    cwd=snapshot, capture_output=True, text=True, check=False,
                )
                if validation.returncode != 0:
                    task_errors.append("Historical Task file validation failed: " + validation.stdout.strip() + validation.stderr.strip())
                evidence = str(front.get("evidencePath") or "")
                if not os.path.isdir(os.path.join(snapshot, evidence)) or read_ref(root, commit, f"evidence/{task_id}/handoff.md") is None:
                    task_errors.append("Original reservation Evidence/handoff does not exist")
                errors.extend(f"Foundation {task_id} original reservation Task Spec: {error}" for error in task_errors)
    except OSError as exc:
        errors.append(f"Foundation {task_id} cannot validate original Task Spec: {exc}")
    base_sha = str(entry.get("baseSha") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", base_sha) or base_sha == commit or not is_ancestor(root, base_sha, commit):
        errors.append(f"Foundation {task_id} original reservation baseSha must be a strict ancestor")
    if base_sha != parent:
        errors.append(f"Foundation {task_id} original reservation baseSha must equal integration parent")
    files = RECOVERY.changed_paths(root, parent, commit)
    if files is None:
        errors.append(f"Foundation {task_id} cannot read exact original reservation paths")
        files = set()
    allowed = {PLAN, ACTIVE, task_path}
    implementation = {path for path in files - allowed if not RECOVERY.safe_evidence_path(path, task_id)}
    if not allowed.issubset(files):
        errors.append(f"Foundation {task_id} original reservation must introduce Program, Registry and Task Spec metadata")
    if entry.get("riskLevel") == "medium":
        RECOVERY.validate_governance_rule_registration(
            root, parent, commit, task_id, previous_plan, plan, entry, implementation, errors,
        )
    elif implementation:
        errors.append(f"Foundation {task_id} original reservation must be metadata-only")
    return commit, entry, set(commits)


def historical_lifecycle_binding(root: str, commit: str, task_id: str, entry: dict[str, Any], errors: list[str], *, working: bool = True) -> None:
    plan = load_ref(root, commit, PLAN)
    front, body = parse_front_matter(read_ref(root, commit, find_task_path(root, task_id, commit) or ""))
    foundation = mapping((plan or {}).get("foundationTasks")).get(task_id, {})
    allowed_states = RECOVERY.IMPLEMENTATION_STATES if working else ACTIVE_STATES
    if entry.get("status") not in allowed_states or front.get("status") != entry.get("status") or foundation.get("status") != entry.get("status") or front.get("agentRole") != entry.get("agentRole") or foundation.get("title") != entry.get("title"):
        errors.append(f"Foundation {task_id} working lifecycle documents must match the active Registry status and role")
    stable_spec_matches(task_id, entry, front, body, errors, reservation=True)
    if (
        front.get("schemaVersion") != 2 or front.get("coordinationMode") != "registry"
        or front.get("evidencePath") != f"evidence/{task_id}"
        or front.get("handoffPath") != f"evidence/{task_id}/handoff.md"
    ):
        errors.append(f"Foundation {task_id} working Task Spec canonical binding is invalid")
    historical_task_snapshot(root, commit, task_id, entry, f"Foundation {task_id} working node at {commit}", errors)


def historical_own_metadata_changed(root: str, previous: str, node: str, task_id: str) -> bool:
    for path, collections in ((ACTIVE, ("tasks",)), (PLAN, ("tasks", "foundationTasks"))):
        before, after = load_ref(root, previous, path), load_ref(root, node, path)
        for collection in collections:
            left = [item for item in (before or {}).get(collection, []) if isinstance(item, dict) and item.get("taskId") == task_id]
            right = [item for item in (after or {}).get(collection, []) if isinstance(item, dict) and item.get("taskId") == task_id]
            if left != right:
                return True
        if path == PLAN and task_id in {RECOVERY.recovery_owner(before or {}), RECOVERY.recovery_owner(after or {})} and ((before or {}).get("status"), (before or {}).get("recovery")) != ((after or {}).get("status"), (after or {}).get("recovery")):
            return True
    paths = {find_task_path(root, task_id, ref) for ref in (previous, node)} - {None}
    return any(read_ref(root, previous, path) != read_ref(root, node, path) for path in paths)


def historical_peer_path(root: str, snapshot: str, task_id: str, path: str) -> bool:
    # Classification does not certify a peer's Admission or complete Gate.
    registry = load_ref(root, snapshot, ACTIVE)
    for peer in (registry or {}).get("tasks", []):
        if not isinstance(peer, dict):
            continue  # Classification cannot turn a schema error into approval.
        identity = peer.get("taskId")
        if identity == task_id:
            continue
        if path == find_task_path(root, identity, snapshot) or path.startswith(f"evidence/{identity}/") or any(RECOVERY.matches_path(path, str(claim)) for claim in (peer.get("exclusivePaths") or []) + (peer.get("sharedPaths") or [])):
            return True
    program = load_ref(root, snapshot, PLAN)
    return any(item.get("taskId") != task_id and item.get("status") == "completed" and path.startswith(f"evidence/{item.get('taskId')}/") for item in (program or {}).get("tasks", []) + (program or {}).get("foundationTasks", []))


def historical_peer_metadata_path(root: str, snapshot: str, task_id: str, path: str) -> bool:
    # Newly admitted peers supply identity for their canonical metadata only.
    # Their newly declared code claims cannot authorize same-node work.
    registry = load_ref(root, snapshot, ACTIVE)
    return any(isinstance(peer, dict) and peer.get("taskId") != task_id and (path == find_task_path(root, peer.get("taskId"), snapshot) or path.startswith(f"evidence/{peer.get('taskId')}/")) for peer in (registry or {}).get("tasks", []))


def task_branch_matches(branch: str, task_id: str) -> bool:
    return bool(re.search(rf"(?:^|/){re.escape(task_id)}(?:-|/|$)", branch))


def task_commit_marker(task_id: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(task_id)}(?![A-Za-z0-9])")


def metadata_only(paths: set[str]) -> bool:
    # Evidence stores source snapshots as artifacts. Executable contract
    # checks under specs are live inputs to the governance gates.
    return all(
        path == "AGENTS.md" or path.startswith("evidence/") or (
            path.startswith("specs/") and not path.lower().endswith((".py", ".sql", ".sh", ".ps1", ".js", ".ts"))
        )
        for path in paths
    )


def foundation_implementation(root: str, task_id: str, commit: str, reservation: str, errors: list[str]) -> None:
    """Bind completion identity to a registered implementation diff.

    Activation, Review and Evidence-only commits identify the task and a PR,
    but those identifiers alone do not make them the implemented repair.
    """
    parent = resolve_ref(root, f"{commit}^1")
    registry = load_ref(root, commit, ACTIVE)
    entries = [item for item in (registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    if len(entries) != 1 or entries[0].get("status") not in RECOVERY.IMPLEMENTATION_STATES or not parent:
        errors.append(f"Foundation {task_id} claimed implementation requires an active registered implementation state and exact diff")
        return
    tip_entry = entries[0]
    historical_lifecycle_binding(root, commit, task_id, tip_entry, errors)
    task_path = find_task_path(root, task_id, commit)
    tip_paths = RECOVERY.changed_paths(root, parent, commit)
    lifecycle_paths = {PLAN, ACTIVE, task_path}
    evidence_prefix = f"evidence/{task_id}/"
    tip_code = any(path not in lifecycle_paths and not path.startswith(evidence_prefix) for path in tip_paths or ())
    planning_work = False
    if (
        not tip_code and tip_paths and PLAN in tip_paths
        and PLANNING.registered_manifest_path(root, parent, task_id) is not None
    ):
        before, after = load_ref(root, parent, PLAN), load_ref(root, commit, PLAN)
        if isinstance(before, dict) and isinstance(after, dict):
            # An admitted planning transaction can implement work in Program
            # Plan itself. Lifecycle changes alone produce no projection.
            planning = PLANNING.classifier(
                root, parent, commit, before, after, errors,
                owner_hint=task_id, observed_at=PLANNING.commit_time(root, commit),
                admitted_base_ref=parent,
            )
            planning_work = planning is not None and planning["owner"] == task_id
    if (
        tip_entry.get("integrationStrategy") != "rebase" and tip_paths is not None
        and not (tip_code or planning_work)
    ):
        errors.append(f"Foundation {task_id} claimed implementation contains only lifecycle metadata or Evidence")
        return
    # A real multi-parent merge introduces all side history against its main
    # parent. A single-parent merge tip must include the registered range.
    parents = git(root, "show", "-s", "--format=%P", commit).stdout.split()
    base = str(tip_entry.get("baseSha") or "") if tip_entry.get("integrationStrategy") == "rebase" or len(parents) == 1 else parent
    if tip_entry.get("integrationStrategy") != "rebase" and len(parents) == 1:
        previous_registry = load_ref(root, parent, ACTIVE)
        previous_entries = [item for item in (previous_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        if len(previous_entries) == 1:
            # Refreshing the tip's target may not erase the prior work range.
            base = str(previous_entries[0].get("baseSha") or "")
    if tip_entry.get("integrationStrategy") == "rebase":
        previous_registry = load_ref(root, parent, ACTIVE)
        previous_entries = [item for item in (previous_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        tip_front, _ = parse_front_matter(read_ref(root, commit, find_task_path(root, task_id, commit) or ""))
        if len(previous_entries) != 1 or previous_entries[0].get("baseSha") != base or tip_front.get("baseSha") != base:
            errors.append(f"Foundation {task_id} rebase integration base must match its prior registered entry and Task Spec")
            return
    lineage = git(root, "rev-list", "--first-parent", commit)
    if lineage.returncode != 0 or base not in lineage.stdout.split() or base == commit or not is_ancestor(root, reservation, base):
        errors.append(f"Foundation {task_id} claimed implementation has no audited registered integration base")
        return
    base_registry = load_ref(root, base, ACTIVE)
    prior_entries = [item for item in (base_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    paths = RECOVERY.changed_paths(root, base, commit)
    if len(prior_entries) != 1 or paths is None:
        errors.append(f"Foundation {task_id} claimed implementation has no pre-change registered scope or exact diff")
        return
    entry = prior_entries[0]
    reservation_parent = resolve_ref(root, f"{reservation}^1")
    original_registry = load_ref(root, reservation_parent, ACTIVE)
    policy = (original_registry or {}).get("policy", {})
    mutable = {"status", "agentRole", "baseSha", "branch", "exclusivePaths", "sharedPaths", "lease"}
    stable = {key: value for key, value in entry.items() if key not in mutable}
    if LEDGER in paths:
        errors.append(f"Foundation {task_id} claimed implementation must not modify the ordinary ledger")
    implementation_paths = {path for path in paths if path not in lifecycle_paths and not path.startswith(evidence_prefix)}
    if planning_work and PLAN in paths:
        implementation_paths.add(PLAN)
    if not implementation_paths:
        errors.append(f"Foundation {task_id} claimed implementation contains only lifecycle metadata or Evidence")
        return
    ownership = load_ref(root, base, RECOVERY.OWNERSHIP)
    claims = list(entry.get("exclusivePaths") or [])
    legacy = RECOVERY.FOUNDATION_SCOPE_EXCEPTIONS.get(task_id, ())
    registered_parent = RECOVERY.repair_module().registered_merge_parent(root, task_id, commit)
    if not RECOVERY.foundation_claims_valid(root, task_id, entry, ownership, base, observed_ref=registered_parent or commit):
        errors.append(f"Foundation {task_id} claimed implementation has invalid historical governance claims")
        return
    historical_claims = set(claims)
    for implementation_parent in parents:
        historical_claims.update(registered_claim_history(root, task_id, reservation, implementation_parent))
    if any(not any(RECOVERY.matches_path(path, str(claim)) for claim in historical_claims) for path in implementation_paths):
        errors.append(f"Foundation {task_id} claimed implementation changed paths outside its historical registered scope")
    # Exclude all history already integrated at the real base, but inspect
    # actual work introduced through every side parent. A side tip can contain
    # the reservation even when its earlier work predates that reservation.
    nodes = git(root, "rev-list", "--reverse", f"{base}..{commit}")
    if nodes.returncode != 0:
        errors.append(f"Foundation {task_id} cannot read registered implementation range")
        return
    early_nodes: list[str] = []
    if len(parents) == 1 and tip_entry.get("integrationStrategy") != "rebase":
        earlier = git(root, "rev-list", "--first-parent", "--reverse", f"{reservation}..{base}")
        if earlier.returncode:
            errors.append(f"Foundation {task_id} cannot read working history before refreshed baseline")
            return
        early_nodes = earlier.stdout.split()
    audited_nodes: set[str] = set()
    for node in [*early_nodes, *nodes.stdout.split()]:
        node_error_start = len(errors)
        previous = resolve_ref(root, f"{node}^1")
        node_paths = RECOVERY.changed_paths(root, previous, node) if previous else None
        if node_paths is None:
            errors.append(f"Foundation {task_id} cannot read implementation node diff")
            continue
        RECOVERY.validate_bound_repair_changes(root, previous, node, task_id, node_paths, errors)
        incoming = approved_synchronization_parents(root, node, base)
        clean_imports = clean_synchronization_paths(root, node, node_paths, incoming)
        node_paths -= clean_imports
        if node in early_nodes:
            if LEDGER in node_paths:
                historical_frozen_definitions(root, previous, node, {LEDGER}, errors)
            # Inspect early work, not integrated metadata-only failures or
            # independent peer inputs from the approved main base.
            node_paths = {path for path in node_paths if not historical_peer_path(root, previous, task_id, path) and not historical_peer_metadata_path(root, node, task_id, path)}
            if not any(path not in {PLAN, ACTIVE, LEDGER, task_path} and not path.startswith(f"evidence/{task_id}/") for path in node_paths):
                continue
        if LEDGER in node_paths:
            errors.append(f"Foundation {task_id} claimed implementation must not modify the ordinary ledger")
        working = any(path not in {PLAN, ACTIVE, task_path} and not path.startswith(f"evidence/{task_id}/") for path in node_paths)
        if not is_ancestor(root, reservation, node):
            if working:
                errors.append(f"Foundation {task_id} working node predates its original reservation")
            continue
        if node not in early_nodes:
            historical_foreign_metadata(root, previous, node, incoming, task_id, errors, clean_imports, admitted_base=base)
        before_registry = load_ref(root, previous, ACTIVE)
        before_entries = [item for item in (before_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        node_registry = load_ref(root, node, ACTIVE)
        node_entries = [item for item in (node_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        historical_registration_context(root, node, node, task_id, node_registry, reservation, policy, f"Foundation {task_id} implementation history at {node}", errors, approved_base=base)
        for node_entry in node_entries:
            if {key: value for key, value in node_entry.items() if key not in mutable} != stable:
                errors.append(f"Foundation {task_id} changed stable identity in implementation history at {node}")
        if not working:
            if len(errors) == node_error_start:
                audited_nodes.add(node)
            continue
        prior_observation = registered_parent if node == commit and registered_parent else node
        historical_registration_context(root, previous, prior_observation, task_id, before_registry, reservation, policy, f"Foundation {task_id} working node prior registration at {node}", errors)
        if len(before_entries) != 1:
            errors.append(f"Foundation {task_id} working node has no prior registered lease")
        else:
            node_claims = list(before_entries[0].get("exclusivePaths") or [])
            node_ownership = load_ref(root, previous, RECOVERY.OWNERSHIP)
            node_implementation = {path for path in node_paths if path not in {PLAN, ACTIVE, task_path} and not path.startswith(f"evidence/{task_id}/")}
            if not RECOVERY.foundation_claims_valid(root, task_id, before_entries[0], node_ownership, previous, observed_ref=prior_observation):
                errors.append(f"Foundation {task_id} working node has invalid prior governance claims")
            else:
                unexpected = {path for path in node_implementation if not any(RECOVERY.matches_path(path, str(claim)) for claim in node_claims)}
                if unexpected and node == commit and not errors:
                    # Source nodes still prove each contemporaneous prior
                    # registration above. Only the final implementation merge
                    # may import their already-audited automatic stage-0 result.
                    # Historical claim unions never authorize source work;
                    # conflicts and new merge bytes/modes remain task work.
                    audited_incoming = [side for side in parents[1:] if side in audited_nodes]
                    unexpected -= clean_synchronization_paths(root, node, unexpected, audited_incoming)
                if unexpected and not metadata_only(node_paths):
                    errors.append(f"Foundation {task_id} working node changed paths outside its prior registered scope")
        if len(node_entries) != 1:
            errors.append(f"Foundation {task_id} working node has no registered lifecycle documents")
            continue
        node_entry = node_entries[0]
        historical_conflicts(task_id, node_entry, node_registry, f"Foundation {task_id} working node at {node}", errors)
        if node != commit:
            historical_lifecycle_binding(root, node, task_id, node_entry, errors)
        if node_entry.get("agentRole") not in {"implementer", "integrator"}:
            errors.append(f"Foundation {task_id} working node requires implementer or integrator role")
        if len(errors) == node_error_start:
            audited_nodes.add(node)


def foundation_review_targets(root: str, task_id: str, implementation: str, base_ref: str, valid_implementation: bool, errors: list[str]) -> None:
    history = git(root, "rev-list", "--first-parent", "--reverse", base_ref)
    if history.returncode:
        errors.append(f"Foundation {task_id} cannot read main Review targets")
        return
    for node in history.stdout.split():
        parent = resolve_ref(root, f"{node}^1")
        registry = load_ref(root, node, ACTIVE)
        previous_registry = load_ref(root, parent, ACTIVE) if parent else None
        entries = [item for item in (registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        previous = [item for item in (previous_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        if len(entries) != 1 or len(previous) != 1 or entries[0].get("status") != "review":
            continue
        entry, prior = entries[0], previous[0]
        if prior.get("status") == "review" and prior.get("baseSha") == entry.get("baseSha"):
            continue
        # A registered rebase can finish with a metadata-only Reviewer tip.
        # Its entire original integration range must already have passed the
        # implementation audit, including unchanged prior Task/Registry base.
        registered_rebase = node == implementation and valid_implementation and entry.get("integrationStrategy") == "rebase" and entry.get("baseSha") == prior.get("baseSha")
        if entry.get("baseSha") != parent and not registered_rebase:
            errors.append(f"Foundation {task_id} audited main Review baseSha must equal its actual integration parent at {node}")


def historical_frozen_definitions(root: str, previous: str, node: str, paths: set[str], errors: list[str], *, audit_ordinary_definitions: bool = True, project_planning: bool = True) -> None:
    """Keep frozen definitions/provenance while peers advance their lifecycle."""
    if PLAN in paths:
        before, after = load_ref(root, previous, PLAN), load_ref(root, node, PLAN)
        if isinstance(before, dict) and isinstance(after, dict):
            active = (load_ref(root, previous, ACTIVE) or {}) if audit_ordinary_definitions and project_planning else {}
            if any(PLANNING.registered_manifest_path(root, previous, entry.get("taskId")) is not None for entry in active.get("tasks", [])):
                planning = PLANNING.classifier(
                    root, previous, node, before, after, errors,
                    observed_at=PLANNING.commit_time(root, node),
                )
                if planning:
                    after = planning["projectedPlan"]
            current = mapping(after.get("tasks"))
            for prior in before.get("tasks") or []:
                if not isinstance(prior, dict):
                    continue
                item = current.get(prior.get("taskId"), {})
                fields = {"status"}
                if prior.get("status") in {"planned", "blocked"} and item.get("status") == "reserved":
                    fields.add("issue")
                if (audit_ordinary_definitions or prior.get("status") in {"completed", "cancelled"}) and {key: value for key, value in prior.items() if key not in fields} != {key: value for key, value in item.items() if key not in fields}:
                    errors.append(f"Post-implementation history at {node} changed frozen ordinary Task definition {prior.get('taskId')}")
                if prior.get("status") in {"completed", "cancelled"} and prior.get("status") != item.get("status"):
                    errors.append(f"Post-implementation history at {node} changed finished Task status {prior.get('taskId')}")
            current_foundations = mapping(after.get("foundationTasks"))
            for prior in before.get("foundationTasks") or []:
                if isinstance(prior, dict) and prior.get("status") == "completed" and current_foundations.get(prior.get("taskId")) != prior:
                    errors.append(f"Post-implementation history at {node} changed immutable completed Foundation {prior.get('taskId')}")
    if LEDGER in paths:
        before, after = load_ref(root, previous, LEDGER), load_ref(root, node, LEDGER)
        if isinstance(before, dict) and isinstance(after, dict):
            current = mapping(after.get("records"))
            for prior in before.get("records") or []:
                if isinstance(prior, dict) and current.get(prior.get("taskId")) != prior:
                    errors.append(f"Post-implementation history at {node} changed immutable Ledger record {prior.get('taskId')}")


def historical_foreign_task_specs(root: str, previous: str, node: str, task_id: str, paths: set[str], errors: list[str], *, admitted_base: str = "") -> None:
    for path in sorted(paths):
        if not path.startswith(f"{TASK_DIR}/") or not path.endswith(".md"):
            continue
        before, body = parse_front_matter(read_ref(root, previous, path))
        peer = before.get("id")
        if not peer or peer == task_id:
            continue
        after, new_body = parse_front_matter(read_ref(root, node, path))
        mutable = {"status", "baseSha", "workBranch", "agentRole"}
        actors = {"implementer", "reviewer"}
        if ACTORS is not None and any(before.get(key) != after.get(key) for key in actors):
            mutable.update(ACTORS.checked_edge(root, previous, node, peer, errors, admitted=admitted_base or previous))
        if body != new_body or {k: v for k, v in before.items() if k not in mutable} != {k: v for k, v in after.items() if k not in mutable}:
            errors.append(f"Post-implementation history at {node} changed foreign Task Spec definition {peer}")


def historical_post_metadata(root: str, previous: str, node: str, task_id: str, paths: set[str], errors: list[str], implementation: str, validated_nodes: set[str], *, admitted_base: str = "", audit_ordinary_definitions: bool = True, project_planning: bool = True) -> None:
    historical_frozen_definitions(root, previous, node, paths, errors, audit_ordinary_definitions=audit_ordinary_definitions, project_planning=project_planning)
    if audit_ordinary_definitions:
        historical_foreign_task_specs(root, previous, node, task_id, paths, errors, admitted_base=admitted_base)
    before, after = load_ref(root, previous, PLAN), load_ref(root, node, PLAN)
    if ACTIVE in paths:
        prior_registry, registry = load_ref(root, previous, ACTIVE), load_ref(root, node, ACTIVE)
        if isinstance(prior_registry, dict) and isinstance(registry, dict):
            current = mapping(registry.get("tasks"))
            foundations = mapping((before or {}).get("foundationTasks"))
            for entry in prior_registry.get("tasks") or []:
                peer = entry.get("taskId") if isinstance(entry, dict) else None
                if peer == task_id or peer not in current:
                    continue
                # Reuse existing active-transition identity fields. Peer
                # admissions, releases and legal lifecycle updates remain free.
                mutable = {"status", "agentRole", "baseSha", "lease"}
                if any(entry.get(key) != current[peer].get(key) for key in ("implementer", "reviewer")):
                    if ACTORS is None:
                        errors.append("Foreign actor edit has no prospective amendment proof module")
                    else:
                        mutable.update(ACTORS.checked_edge(root, previous, node, peer, errors, admitted=admitted_base or previous))
                if peer not in foundations and entry.get("branch") != current[peer].get("branch") and MIGRATION is not None:
                    mutable.update(MIGRATION.checked_edge(root, previous, node, peer, errors, admitted=admitted_base or previous))
                if peer in foundations:
                    mutable.update({"branch", "exclusivePaths", "sharedPaths"})
                if {key: value for key, value in entry.items() if key not in mutable} != {key: value for key, value in current[peer].items() if key not in mutable}:
                    errors.append(f"Post-implementation history at {node} changed stable Registry identity or scope for {peer}")
    if PLAN not in paths or not isinstance(before, dict) or not isinstance(after, dict) or (before.get("status"), before.get("recovery")) == (after.get("status"), after.get("recovery")):
        return
    # Validate real transition nodes at their own parents. A merge may
    # import their already-validated root metadata without creating a second
    # freeze event against a different first parent.
    parents = git(root, "show", "-s", "--format=%P", node).stdout.split()
    incoming = [parent for parent in parents[1:] if parent in validated_nodes or is_ancestor(root, parent, implementation)]
    clean_imports = clean_synchronization_paths(root, node, paths, incoming) if incoming else set()
    def foreign_plan(ref: str) -> dict[str, Any] | None:
        document = load_ref(root, ref, PLAN)
        if not isinstance(document, dict):
            return None
        document = copy.deepcopy(document)
        for collection in ("tasks", "foundationTasks"):
            document[collection] = [item for item in document.get(collection, []) if isinstance(item, dict) and item.get("taskId") != task_id]
        return document
    actual, prior = foreign_plan(node), foreign_plan(previous)
    for parent in incoming:
        if PLAN in clean_imports and git(root, "rev-parse", f"{node}:{PLAN}").stdout == git(root, "rev-parse", f"{parent}:{PLAN}").stdout:
            return
        if len(parents) == 2 and actual is not None and actual == foreign_plan(parent):
            bases = git(root, "merge-base", "--all", previous, parent)
            common = bases.stdout.split() if bases.returncode == 0 else []
            if prior is not None and common and all(foreign_plan(base) == prior for base in common):
                return
    owner = RECOVERY.recovery_owner(after)
    recovery_errors: list[str] = []
    try:
        with tempfile.TemporaryDirectory(prefix="guize-post-history-recovery-") as temporary:
            snapshot = os.path.join(temporary, "snapshot")
            clone = git(root, "clone", "--shared", "--no-checkout", "--quiet", "--", root, snapshot)
            checkout = git(snapshot, "checkout", "--detach", "--quiet", node) if clone.returncode == 0 else None
            if not checkout or checkout.returncode != 0 or resolve_ref(snapshot, "HEAD") != node:
                recovery_errors.append("Cannot reconstruct recovery transition snapshot")
            elif RECOVERY.validate_recovery_transition(snapshot, previous, node, recovery_errors) != owner or not owner:
                recovery_errors.append("Recovery transition owner does not match historical recovery")
        if after.get("status") == "frozen":
            observed = datetime.fromtimestamp(int(git(root, "show", "-s", "--format=%ct", node).stdout.strip()), timezone.utc)
            if historical_time(after["recovery"]["frozenAt"]) >= observed + timedelta(seconds=1):
                recovery_errors.append("Freeze occurred after its integration commit")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        recovery_errors.append(str(exc))
    errors.extend(f"Post-implementation history at {node} historical recovery rejected: {error}" for error in recovery_errors)


def registered_claim_history(root: str, task_id: str, reservation: str, descendant: str) -> set[str]:
    """Identify this task's files from real ancestor registrations.

    These claims classify work; they never authorize a working node, whose
    scope and lease must still come from its contemporaneous registration.
    """
    claims: set[str] = set()
    history = git(root, "rev-list", f"{reservation}..{descendant}")
    if history.returncode:
        return claims
    for snapshot in [reservation, *history.stdout.split()]:
        if not is_ancestor(root, reservation, snapshot):
            continue
        registry = load_ref(root, snapshot, ACTIVE)
        entries = [item for item in (registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
        if len(entries) == 1:
            claims.update(str(path) for path in entries[0].get("exclusivePaths") or [])
    return claims


def integrated_task_branches(root: str, revision_range: str, task_id: str, errors: list[str]) -> tuple[set[str], set[str]]:
    """Find the commits each branch introduced at its first-parent integration."""
    merges = git(root, "log", "--first-parent", "--merges", "--format=%H%x09%P%x09%s", revision_range)
    if merges.returncode:
        errors.append(f"Foundation {task_id} cannot read integrated branch history")
        return set(), set()
    refs = git(root, "for-each-ref", "--format=%(objectname)%09%(refname:short)", "refs/heads", "refs/remotes")
    if refs.returncode:
        errors.append(f"Foundation {task_id} cannot read task branch refs")
        return set(), set()
    task_tips = {oid for oid, branch in (line.split("\t", 1) for line in refs.stdout.splitlines())
                 if task_branch_matches(branch, task_id)}
    owned, peers, merge_nodes = set(), set(), set()
    for line in merges.stdout.splitlines():
        node, parents, subject = line.split("\t", 2)
        first, *side = parents.split()
        merge_nodes.add(node)
        branch = re.fullmatch(r"Merge pull request #\d+ from [^/\s]+/(\S+)", subject)
        branch = branch or re.match(r"Merge branch '([^']+)'", subject)
        owned_branch = task_branch_matches(branch.group(1), task_id) if branch else bool(task_tips.intersection(side))
        if not branch and not owned_branch:
            continue
        introduced = git(root, "rev-list", f"{first}..{node}")
        if introduced.returncode:
            errors.append(f"Foundation {task_id} cannot read integrated task branch at {node}")
            continue
        target = owned if owned_branch else peers
        target.update(introduced.stdout.split())
    if task_tips:
        linear = git(root, "rev-list", "--first-parent", revision_range)
        if linear.returncode:
            errors.append(f"Foundation {task_id} cannot read first-parent task branch history")
            return owned, peers
        # A retained task ref can also identify fast-forwarded work. Stop
        # its linear segment at integration boundaries already handled above.
        on_task_branch = False
        for node in linear.stdout.split():
            if node in merge_nodes:
                on_task_branch = False
                continue
            on_task_branch = on_task_branch or node in task_tips
            if on_task_branch:
                owned.add(node)
    return owned, peers


def foundation_completion_plan_history(root: str, base: str, head: str, task_id: str, errors: list[str]) -> None:
    # Every newly introduced edge belongs to the Completion submission, even
    # when its final tree contains only the legal lifecycle changes.
    history = git(root, "rev-list", "--full-history", f"{base}..{head}", "--", PLAN, TASK_DIR)
    if history.returncode:
        errors.append("Cannot read Foundation Completion Task definition history")
        return
    for node in history.stdout.split():
        previous = resolve_ref(root, f"{node}^1")
        if not previous:
            errors.append(f"Cannot read Foundation Completion parent at {node}")
            continue
        parent = canonical_history_sync_parent(root, previous, node, base) or previous
        paths = RECOVERY.changed_paths(root, parent, node)
        if paths is None:
            errors.append(f"Cannot read Foundation Completion diff at {node}")
            continue
        historical_frozen_definitions(root, parent, node, paths & {PLAN}, errors, project_planning=False)
        historical_foreign_task_specs(root, parent, node, task_id, paths, errors, admitted_base=base)


def foundation_post_implementation(root: str, task_id: str, implementation: str, reservation: str, base_ref: str, errors: list[str], *, admitted_base: str | None = None, allow_registered_work: bool = False) -> None:
    """Completion must name the last integrated version of its own code.

    Inspect introduced side history too: a later revert must not erase work.
    The integrated branch and commit messages attribute work to the task.
    Scope is checked against the registration in force at each owned commit.
    Active Review/integration also audit their introduced range, allowing only
    registered working actors. Their proposed head is not an admitted base.
    """
    trusted_base = admitted_base if admitted_base is not None else base_ref
    admitted_registry = load_ref(root, trusted_base, ACTIVE) if allow_registered_work else None
    admitted_entries = [item for item in (admitted_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    admitted_claims = (admitted_entries[0].get("exclusivePaths") or []) if len(admitted_entries) == 1 else []
    nodes = git(root, "rev-list", "--topo-order", "--reverse", f"{implementation}..{base_ref}")
    if nodes.returncode:
        errors.append(f"Foundation {task_id} cannot audit history after its claimed implementation")
        return
    original_registry = load_ref(root, resolve_ref(root, f"{reservation}^1"), ACTIVE)
    policy = (original_registry or {}).get("policy", {})
    registration = load_ref(root, reservation, ACTIVE)
    entries = [item for item in (registration or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
    mutable = {"status", "agentRole", "baseSha", "branch", "exclusivePaths", "sharedPaths", "lease"}
    stable = {key: value for key, value in entries[0].items() if key not in mutable} if len(entries) == 1 else None
    main_history = git(root, "rev-list", "--first-parent", f"{implementation}..{base_ref}")
    if main_history.returncode:
        errors.append(f"Foundation {task_id} cannot read authoritative post-implementation history")
        return
    main_nodes = set(main_history.stdout.split())
    task_branch_nodes, peer_nodes = (set(), set()) if allow_registered_work else integrated_task_branches(root, f"{implementation}..{base_ref}", task_id, errors)
    task_marker = task_commit_marker(task_id)
    validated_nodes: set[str] = set()
    repair_admission = RECOVERY.repair_module()
    repair_paths: set[str] = set()
    if task_id in repair_admission.BOUND_SOURCE_REPAIRS:
        repair = repair_admission.contract(task_id)
        repair_paths.update(repair.paths | repair.claims | {repair.intent})
        if task_id == repair_admission.SOURCE_DEPENDENCY.successor:
            repair_paths.update(repair_admission.SOURCE_DEPENDENCY_PINS)
    binding_nodes, binding_paths = (set(), set())
    if allow_registered_work and task_id == repair_admission.PERFORMANCE.successor:
        try:
            binding_nodes, binding_paths = repair_admission.audit_completion_binding(root, base_ref)
        except (repair_admission.AdmissionError, OSError, TypeError, ValueError, KeyError, yaml.YAMLError) as exc:
            errors.append(f"Foundation {task_id} completion binding rejected: {exc}")
    for node in nodes.stdout.split():
        attributed = allow_registered_work or node in task_branch_nodes
        if not attributed:
            message = git(root, "show", "-s", "--format=%B", node)
            if message.returncode:
                errors.append(f"Foundation {task_id} cannot read post-implementation attribution at {node}")
                continue
            attributed = bool(task_marker.search(message.stdout))
        parent = resolve_ref(root, f"{node}^1")
        imported_parent = None
        if parent and not allow_registered_work and node not in main_nodes:
            # The branch's earlier edits still appear in the raw traversal.
            # At a clean sync, compare only what the branch actually adds to
            # the trusted incoming tree. Do not count the imported main edits again.
            imported_parent = canonical_history_sync_parent(root, parent, node, trusted_base)
            parent = imported_parent or parent
        paths = RECOVERY.changed_paths(root, parent, node) if parent else None
        if paths is None:
            errors.append(f"Foundation {task_id} cannot read post-implementation node diff at {node}")
            continue
        if attributed and not allow_registered_work and node in peer_nodes and node in main_nodes and node not in task_branch_nodes:
            merge_parents = git(root, "show", "-s", "--format=%P", node).stdout.split()
            if len(merge_parents) == 2 and clean_merge_replay(root, node):
                # The merge description can mention this task. Audit the
                # attributed source commits, not their automatic import again.
                attributed = False
        if not attributed:
            if paths & repair_paths:
                RECOVERY.validate_bound_repair_changes(root, parent, node, task_id, paths, errors)
            if node in peer_nodes:
                continue
            # Keep the global invariants for direct history, without treating
            # an unlabelled commit as work on this particular task.
            if paths & {PLAN, ACTIVE, LEDGER}:
                before_metadata_errors = len(errors)
                historical_post_metadata(
                    root, parent, node, task_id, paths, errors, implementation, validated_nodes,
                    admitted_base=trusted_base, audit_ordinary_definitions=False, project_planning=False,
                )
                if len(errors) == before_metadata_errors:
                    validated_nodes.add(node)
            continue
        imports: set[str] = set()
        prior_registry = load_ref(root, parent, ACTIVE)
        if allow_registered_work:
            incoming = approved_synchronization_parents(root, node, trusted_base)
            imports = clean_synchronization_paths(root, node, paths, incoming)
            # A proposed Foundation PR cannot manufacture peer admissions or
            # releases. Only metadata proven from the admitted target imports.
            historical_foreign_metadata(root, parent, node, incoming, task_id, errors, imports, admitted_base=trusted_base)
            if LEDGER in paths and LEDGER not in imports:
                errors.append(f"Foundation {task_id} preflight cannot change ordinary Ledger at {node}")
        claims = []
        registered_node = is_ancestor(root, reservation, node)
        task_paths = {find_task_path(root, task_id, snapshot) for snapshot in (parent, node) if snapshot}
        if registered_node:
            claims.extend(registered_claim_history(root, task_id, reservation, node))
        own_work = {path for path in paths if path not in {PLAN, ACTIVE, *task_paths} and not path.startswith(f"evidence/{task_id}/") and any(RECOVERY.matches_path(path, str(claim)) for claim in claims)}
        own_delta = historical_own_metadata_changed(root, parent, node, task_id)
        parents = git(root, "show", "-s", "--format=%P", node).stdout.split()
        authoritative = node in main_nodes or (len(parents) > 1 and imported_parent is None)
        related = own_delta or bool(own_work) or any(path.startswith(f"evidence/{task_id}/") for path in paths)
        RECOVERY.validate_bound_repair_changes(root, parent, node, task_id, paths, errors)
        if (registered_node and (authoritative or related)) or (allow_registered_work and related):
            if allow_registered_work and not registered_node:
                errors.append(f"Foundation {task_id} preflight related node must descend from original reservation at {node}")
            node_registry = load_ref(root, node, ACTIVE)
            historical_registration_context(root, node, node, task_id, node_registry, reservation, policy, f"Foundation {task_id} post-implementation history at {node}", errors, approved_base=trusted_base)
            node_entries = [item for item in (node_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
            if len(node_entries) == 1 and {key: value for key, value in node_entries[0].items() if key not in mutable} != stable:
                errors.append(f"Foundation {task_id} changed stable identity in post-implementation history at {node}")
        before_metadata_errors = len(errors)
        historical_post_metadata(
            root, parent, node, task_id, paths, errors, implementation, validated_nodes,
            admitted_base=trusted_base, project_planning=allow_registered_work,
        )
        if len(errors) == before_metadata_errors:
            validated_nodes.add(node)
        for snapshot in (parent, node):
            registry = load_ref(root, snapshot, ACTIVE) if snapshot else None
            entries = [item for item in (registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
            if len(entries) == 1:
                claims.extend(entries[0].get("exclusivePaths") or [])
        # Narrowing or removing the adjacent registration must not erase
        # earlier ownership. Only this node's real ancestors contribute.
        if registered_node:
            claims.extend(registered_claim_history(root, task_id, reservation, node))
        task_paths = {find_task_path(root, task_id, snapshot) for snapshot in (parent, node) if snapshot}
        own_work = {path for path in paths if path not in {PLAN, ACTIVE, *task_paths} and not path.startswith(f"evidence/{task_id}/") and any(RECOVERY.matches_path(path, str(claim)) for claim in claims)}
        if metadata_only(paths):
            # Ledger immutability and working roles remain independently checked.
            own_work &= {LEDGER}
            code_paths = set()
        else:
            code_paths = {path for path in paths if path not in {PLAN, ACTIVE, LEDGER, *task_paths} and not path.startswith(f"evidence/{task_id}/")}
        if code_paths:
            if not allow_registered_work:
                incoming = approved_synchronization_parents(root, node, trusted_base)
                imports = clean_synchronization_paths(root, node, paths, incoming)
            prior = [item for item in (prior_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
            prior_claims = (prior[0].get("exclusivePaths") or []) if len(prior) == 1 else []
            if allow_registered_work:
                # This PR may introduce own work only under both the admitted
                # claim and the node's prior registration. Foreign work needs
                # a proven synchronization, not merely another task's claim.
                # The certified source registration is the only scope addition
                # allowed to override the admitted-base claims. The real or
                # preview integration separately proves its exact merge tree.
                working_claims = binding_paths if node in binding_nodes else admitted_claims
                previous_claims = prior_claims
                if node in binding_nodes and repair_admission.registered_merge_parent(
                    root, task_id, node, candidate_base=trusted_base
                ):
                    previous_claims = binding_paths
                unexpected = {path for path in code_paths - imports if not all(any(RECOVERY.matches_path(path, str(claim)) for claim in claims_at_ref) for claims_at_ref in (previous_claims, working_claims))}
            else:
                unexpected = {path for path in code_paths - imports if not any(RECOVERY.matches_path(path, str(claim)) for claim in prior_claims)}
            if unexpected:
                errors.append(f"Foundation {task_id} post-implementation working node changed paths outside its prior registered scope at {node}: {', '.join(sorted(unexpected))}")
        if own_work:
            if not allow_registered_work:
                errors.append(f"Foundation {task_id} has own code changes after claimed implementation at {node}: {', '.join(sorted(own_work))}; Completion must identify the latest reviewed implementation")
            elif own_work - imports:
                if not registered_node or not is_ancestor(root, reservation, parent):
                    errors.append(f"Foundation {task_id} preflight working node must descend from original reservation at {node}")
                prior_observation = repair_admission.registered_merge_parent(
                    root, task_id, node, candidate_base=trusted_base
                ) or node
                historical_registration_context(root, parent, prior_observation, task_id, prior_registry, reservation, policy, f"Foundation {task_id} preflight prior registration at {node}", errors, approved_base=trusted_base)
                node_registry = load_ref(root, node, ACTIVE)
                node_entries = [item for item in (node_registry or {}).get("tasks", []) if isinstance(item, dict) and item.get("taskId") == task_id]
                if len(node_entries) == 1:
                    historical_lifecycle_binding(root, node, task_id, node_entries[0], errors)
                    if node_entries[0].get("agentRole") not in {"implementer", "integrator"}:
                        errors.append(f"Foundation {task_id} preflight working code requires implementer or integrator at {node}")


def foundation_local_metadata_changed(root: str, previous: str, node: str, task_id: str,
                                      paths: set[str], task_paths: set[str], imports: set[str],
                                      incoming: list[str]) -> bool:
    """Exclude only complete, proven clean imports of this Foundation's metadata.

    Whole Task blobs (including mode/line endings) need a clean index entry.
    A shared YAML file may conflict on the peer's fields; its Foundation rows
    and owned root recovery must independently be an unchanged three-way import.
    """
    if (paths & task_paths) - imports:
        return True
    parents = git(root, "show", "-s", "--format=%P", node).stdout.split()
    common_refs: dict[str, list[str]] = {}
    for path, collections in ((ACTIVE, ("tasks",)), (PLAN, ("tasks", "foundationTasks"))):
        left, right = load_ref(root, previous, path), load_ref(root, node, path)
        recovery_context = [left, right]
        if path == PLAN:
            recovery_context += [load_ref(root, parent, PLAN) for parent in incoming]
        include_recovery = path == PLAN and any(
            isinstance(document, dict) and RECOVERY.recovery_owner(document) == task_id
            for document in recovery_context
        )

        def projection(document: Any) -> Any:
            if not isinstance(document, dict):
                return None
            result = []
            own_count = 0
            for collection in collections:
                rows = document.get(collection)
                if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                    return None
                own = [row for row in rows if row.get("taskId") == task_id]
                own_count += len(own)
                result.append(own)
            if own_count > 1:
                return None
            if include_recovery:
                result.append((document.get("status"), document.get("recovery")))
            return result

        prior, actual = projection(left), projection(right)
        if prior is None or actual is None:
            return True
        if prior == actual or path in imports:
            continue
        imported = False
        if len(parents) == 2:
            for parent in incoming:
                if parent not in common_refs:
                    bases = git(root, "merge-base", "--all", previous, parent)
                    common_refs[parent] = bases.stdout.split() if bases.returncode == 0 else []
                common = common_refs[parent]
                candidate = projection(load_ref(root, parent, path))
                if candidate is not None and actual == candidate and common and all(
                    projection(load_ref(root, ancestor, path)) == prior for ancestor in common
                ):
                    imported = True
                    break
        if not imported:
            return True
    return False


def foundation_preflight_needed(root: str, task_id: str, base_ref: str, head_ref: str, before: dict[str, Any] | None, after: dict[str, Any], base_active: dict[str, Any], task_hint: str, branch_name: str, errors: list[str]) -> bool:
    """Find this actor's Review activity, including restored or blocked tips.

    An unrelated peer PR does not become work of every active Foundation.
    The submitted hint cannot conceal actual changes to another Foundation.
    """
    review_states = {"review", "integration"}
    review_seen = (before or {}).get("status") in review_states or after.get("status") in review_states
    related = task_hint == task_id or task_branch_matches(branch_name, task_id)
    if related and review_seen:
        return True
    marker = task_commit_marker(task_id)
    task_nodes, _ = integrated_task_branches(root, f"{base_ref}..{head_ref}", task_id, errors)
    history = git(root, "rev-list", "--reverse", f"{base_ref}..{head_ref}")
    if history.returncode:
        errors.append(f"Foundation {task_id} cannot inspect introduced preflight activity")
        return False
    for node in history.stdout.split():
        parent = resolve_ref(root, f"{node}^1")
        paths = RECOVERY.changed_paths(root, parent, node) if parent else None
        if paths is None:
            errors.append(f"Foundation {task_id} cannot inspect preflight node at {node}")
            continue
        task_paths = {find_task_path(root, task_id, snapshot) for snapshot in (parent, node) if snapshot} - {None}
        if not related:
            task_paths |= {path for path in paths if path == f"{TASK_DIR}/{task_id}.md" or
                           (path.startswith(f"{TASK_DIR}/{task_id}-") and path.endswith(".md"))}
            message = git(root, "show", "-s", "--format=%B", node)
            if message.returncode:
                errors.append(f"Foundation {task_id} cannot read preflight attribution at {node}")
            related = node in task_nodes or bool(marker.search(message.stdout))
            evidence_paths = {path for path in paths if path.startswith(f"evidence/{task_id}/")}
            candidates = paths & (task_paths | evidence_paths | {PLAN, ACTIVE})
            if not related and candidates:
                incoming = approved_synchronization_parents(root, node, base_ref)
                imports = clean_synchronization_paths(root, node, candidates, incoming)
                related = bool(evidence_paths - imports) or foundation_local_metadata_changed(
                    root, parent, node, task_id, paths, task_paths, imports, incoming,
                )
        if not review_seen:
            for document, collection in ((PLAN, "foundationTasks"), (ACTIVE, "tasks")):
                snapshot = load_ref(root, node, document)
                if isinstance(snapshot, dict) and mapping(snapshot.get(collection)).get(task_id, {}).get("status") in review_states:
                    review_seen = True
            for path in task_paths:
                front, _ = parse_front_matter(read_ref(root, node, path))
                if front.get("status") in review_states:
                    review_seen = True
        if related and review_seen:
            return True
    return False


def cancelled_foundations(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {task_id: row for task_id, row in mapping(plan.get("foundationTasks")).items()
            if row.get("status") == "cancelled"}


def validate_foundation_cancellation_history(
    root: str, previous: str, node: str, before: dict[str, Any], after: dict[str, Any],
    registry: dict[str, Any] | None, base_cancelled: dict[str, dict[str, Any]],
    tip_cancelled: dict[str, dict[str, Any]], errors: list[str],
) -> None:
    prior = cancelled_foundations(before)
    current = cancelled_foundations(after)
    if not prior and not current:
        return
    if not isinstance(registry, dict):
        errors.append(f"Cancelled Foundation history at {node} requires a readable registry")
    else:
        active = mapping(registry.get("tasks"))
        for task_id in (prior.keys() | current.keys()) & active.keys():
            errors.append(f"History at {node} registered cancelled Foundation {task_id} again")
    for task_id in current.keys() - prior.keys():
        if task_id in base_cancelled or current[task_id] != tip_cancelled.get(task_id):
            errors.append(f"History at {node} introduced a Foundation {task_id} cancellation outside the terminal transition")
    for task_id, row in prior.items():
        if current.get(task_id) != row:
            errors.append(f"Cancelled Foundation {task_id} provenance is immutable at {node}")
        paths = (
            f"{TASK_DIR}/{task_id}.md", f"{TASK_DIR}/{task_id}-*.md",
            f"evidence/{task_id}/{PLANNING.SPLIT_MANIFEST}", f"evidence/{task_id}/cancellation.md",
        )
        if git(root, "diff", "--quiet", "--no-ext-diff", previous, node, "--", *paths).returncode:
            errors.append(f"History at {node} must preserve cancelled Foundation {task_id} Task Spec and evidence")


def validate_foundations(
    root: str,
    base_plan: dict[str, Any],
    current_plan: dict[str, Any],
    base_active: dict[str, Any],
    current_active: dict[str, Any],
    base_ledger: dict[str, Any],
    current_ledger: dict[str, Any],
    base_ref: str,
    head_ref: str,
    branch_name: str,
    errors: list[str],
    *,
    task_hint: str = "",
) -> None:
    with _history_blob_session(root):
        _validate_foundations(root, base_plan, current_plan, base_active, current_active,
                              base_ledger, current_ledger, base_ref, head_ref, branch_name,
                              errors, task_hint=task_hint)


def _validate_foundations(
    root: str,
    base_plan: dict[str, Any],
    current_plan: dict[str, Any],
    base_active: dict[str, Any],
    current_active: dict[str, Any],
    base_ledger: dict[str, Any],
    current_ledger: dict[str, Any],
    base_ref: str,
    head_ref: str,
    branch_name: str,
    errors: list[str],
    *,
    task_hint: str = "",
) -> None:
    before_map = mapping(base_plan.get("foundationTasks"))
    after_map = mapping(current_plan.get("foundationTasks"))
    for task_id, before in before_map.items():
        after = after_map.get(task_id)
        if before.get("status") == "completed" and after != before:
            errors.append(f"Completed Foundation {task_id} provenance is immutable")
        if before.get("status") == "cancelled" and after != before:
            errors.append(f"Cancelled Foundation {task_id} provenance is immutable")
    for task_id, after in after_map.items():
        before = before_map.get(task_id)
        if after.get("status") == "cancelled" and (not before or before.get("status") != "cancelled"):
            TRANSITIONS.validate_cancel_transition(
                root, base_ref, head_ref, "" if branch_name == "main" else branch_name,
                task_id, base_plan, current_plan, base_active, current_active,
                base_ledger, current_ledger, errors,
            )
            continue
        if after.get("status") in ACTIVE_STATES and resolve_ref(root, base_ref) != resolve_ref(root, head_ref) and foundation_preflight_needed(root, task_id, base_ref, head_ref, before, after, base_active, task_hint, branch_name, errors):
            prior = [item for item in base_active.get("tasks") or [] if item.get("taskId") == task_id]
            if len(prior) != 1:
                errors.append(f"Foundation {task_id} preflight requires one prior Active Work entry")
            else:
                reservation = foundation_reservation(root, task_id, base_ref, prior[0], errors)
                if reservation:
                    foundation_post_implementation(root, task_id, base_ref, reservation[0], head_ref, errors, admitted_base=base_ref, allow_registered_work=True)
        if after.get("status") != "completed" or (before and before.get("status") == "completed"):
            continue
        if not before or before.get("status") not in ACTIVE_STATES:
            errors.append(f"Foundation {task_id} cannot complete without an active base state")
            continue
        prior_entries = [
            item for item in base_active.get("tasks") or [] if item.get("taskId") == task_id
        ]
        if len(prior_entries) != 1:
            errors.append(f"Foundation {task_id} requires one prior Active Work entry")
            continue
        if not only_task_removed(base_active, current_active, task_id):
            errors.append(f"Foundation {task_id} may only remove its own Active Work entry")
        if current_ledger != base_ledger:
            errors.append(f"Foundation {task_id} must not modify the ordinary ledger")
        if not only_plan_target_changed(
            base_plan,
            current_plan,
            "foundationTasks",
            task_id,
            {"status", "completionRef", "mergeCommit"},
        ):
            errors.append(f"Foundation {task_id} may only change completion identity fields")
        foundation_completion_plan_history(root, base_ref, head_ref, task_id, errors)
        merge_sha = str(after.get("mergeCommit") or "")
        completion_ref = str(after.get("completionRef") or "")
        validate_commit(root, merge_sha, task_id, completion_ref, f"Foundation {task_id}", errors)
        reservation = foundation_reservation(root, task_id, base_ref, prior_entries[0], errors)
        if reservation:
            reservation_commit, reserved_entry, audited_commits = reservation
            reservation_base = str(reserved_entry.get("baseSha") or "")
            if merge_sha == reservation_base or not is_ancestor(root, reservation_base, merge_sha):
                errors.append(f"Foundation {task_id} mergeCommit must strictly descend from reservation baseSha")
            same_pr_rules = merge_sha == reservation_commit and reserved_entry.get("riskLevel") == "medium"
            if not same_pr_rules and (merge_sha == reservation_commit or not is_ancestor(root, reservation_commit, merge_sha)):
                errors.append(f"Foundation {task_id} implementation must strictly follow original reservation")
            if merge_sha not in audited_commits:
                errors.append(f"Foundation {task_id} implementation is not integrated on audited first-parent history")
            elif same_pr_rules:
                # The original registration audit validated the bundled implementation.
                foundation_review_targets(root, task_id, merge_sha, base_ref, True, errors)
                foundation_post_implementation(root, task_id, merge_sha, reservation_commit, base_ref, errors)
            elif merge_sha != reservation_commit and is_ancestor(root, reservation_commit, merge_sha):
                parents = git(root, "show", "-s", "--format=%P", merge_sha)
                if parents.returncode != 0 or any(not is_ancestor(root, reservation_commit, side) for side in parents.stdout.split()[1:]):
                    errors.append(f"Foundation {task_id} implementation-side history must descend from original reservation")
                implementation_errors: list[str] = []
                foundation_implementation(root, task_id, merge_sha, reservation_commit, implementation_errors)
                errors.extend(implementation_errors)
                foundation_review_targets(root, task_id, merge_sha, base_ref, not implementation_errors, errors)
                foundation_post_implementation(root, task_id, merge_sha, reservation_commit, base_ref, errors)
        task_path = find_task_path(root, task_id, head_ref)
        if not task_path:
            errors.append(f"Foundation {task_id} has no Task Spec")
            continue
        front, body = parse_front_matter(read_ref(root, head_ref, task_path))
        if front.get("status") != "completed":
            errors.append(f"Foundation {task_id} Task Spec is not completed")
        resolved_base = resolve_ref(root, base_ref)
        if resolved_base and str(front.get("baseSha") or "") != resolved_base:
            errors.append(f"Foundation {task_id} Task Spec baseSha must equal target base")
        if branch_name and str(front.get("workBranch") or "") != branch_name:
            errors.append(f"Foundation {task_id} Task Spec branch does not match PR branch")
        stable_spec_matches(task_id, prior_entries[0], front, body, errors, reservation=False)
        evidence = str(front.get("evidencePath") or "")
        handoff = str(front.get("handoffPath") or "")
        if evidence != f"evidence/{task_id}" or handoff != f"evidence/{task_id}/handoff.md":
            errors.append(f"Foundation {task_id} Evidence/Handoff must be task-bound")
        if not os.path.isdir(os.path.join(root, evidence)) or not os.path.isfile(
            os.path.join(root, handoff)
        ):
            errors.append(f"Foundation {task_id} Evidence/Handoff does not exist")
        validate_completion_scope(
            task_id,
            task_path,
            changed_files(root, base_ref, head_ref, errors),
            True,
            errors,
        )


def main() -> int:
    args = parse_args()
    root = os.path.abspath(args.repo_root)
    errors: list[str] = []
    if not ref_exists(root, args.base_ref) or not ref_exists(root, args.head_ref):
        emit("FAIL", "Program history refs are missing")
        return 1
    try:
        base_plan = load_ref(root, args.base_ref, PLAN)
        current_plan = load_current(root, PLAN)
        base_active = load_ref(root, args.base_ref, ACTIVE)
        current_active = load_current(root, ACTIVE)
        base_ledger = load_ref(root, args.base_ref, LEDGER)
        current_ledger = load_current(root, LEDGER)
    except Exception as exc:
        emit("FAIL", f"Cannot load Program history documents: {exc}")
        return 1

    # GZ-014 is the migration that introduces an empty ledger. A missing base
    # ledger is valid only while the current ledger is still empty.
    if base_ledger is None:
        if isinstance(current_ledger, dict) and not (current_ledger.get("records") or []):
            base_ledger = {"records": []}
        else:
            errors.append("A non-empty completion ledger cannot be introduced without base history")
            base_ledger = {"records": []}

    documents = (
        base_plan,
        current_plan,
        base_active,
        current_active,
        base_ledger,
        current_ledger,
    )
    if not all(isinstance(item, dict) for item in documents):
        emit("FAIL", "Program history documents are missing or invalid")
        return 1

    TRANSITIONS.check_actor_range(root, args.base_ref, args.head_ref, errors)
    TRANSITIONS.check_work_branch_range(root, args.base_ref, args.head_ref, errors)

    planning = PLANNING.classifier(
        root, args.base_ref, args.head_ref, base_plan, current_plan, errors,
        owner_hint=args.task,
    )
    planning_affected = RECOVERY.task_ids_from_diff(
        base_plan, current_plan, base_active, current_active, base_ledger, current_ledger,
        RECOVERY.changed_paths(root, args.base_ref, args.head_ref) or set(),
    )
    # Creation changes planned definitions, not consumer execution. Only an
    # authenticated transaction may remove those IDs from consumer admission.
    if planning:
        planning_affected.difference_update(planning["targetTaskIds"])
        planning_affected.add(planning["owner"])
    if args.task:
        planning_affected.add(args.task)
    PLANNING.enforce_consumers(
        root, args.base_ref, args.head_ref, base_plan, current_plan,
        planning_affected, RECOVERY.changed_paths(root, args.base_ref, args.head_ref) or set(), errors,
    )

    # Inspect the actual introduced nodes as well as the endpoints. A restored
    # tip must not erase an earlier attempted consumer start or altered manifest.
    introduced = git(root, "rev-list", "--reverse", f"{args.base_ref}..{args.head_ref}")
    if introduced.returncode:
        errors.append("Cannot inspect introduced planning/baseline history")
    wait_history = git(
        root, "rev-list", "--full-history", f"{args.base_ref}..{args.head_ref}", "--",
        *RECOVERY.WAIT_CHECKPOINT_PATHSPECS,
    )
    if wait_history.returncode:
        errors.append("Cannot inspect introduced wait checkpoint history")
    wait_nodes = set(wait_history.stdout.split())
    base_cancelled = cancelled_foundations(base_plan)
    tip_cancelled = cancelled_foundations(current_plan)
    for node in introduced.stdout.split():
        previous = resolve_ref(root, f"{node}^1")
        if not previous:
            continue
        before_node, after_node = load_ref(root, previous, PLAN), load_ref(root, node, PLAN)
        before_registry, after_registry = load_ref(root, previous, ACTIVE), load_ref(root, node, ACTIVE)
        validate_foundation_cancellation_history(
            root, previous, node,
            before_node if isinstance(before_node, dict) else {},
            after_node if isinstance(after_node, dict) else {},
            after_registry, base_cancelled, tip_cancelled, errors,
        )
        if not all(isinstance(item, dict) for item in (before_node, after_node, before_registry, after_registry)):
            if node in wait_nodes:
                errors.append(f"Wait checkpoint history at {node} has no readable Program or Registry state")
            continue
        if node in wait_nodes or RECOVERY.wait_release_targets(
            before_node, after_node, before_registry, after_registry
        ):
            validate_wait_history_edge(
                root, previous, node, args.base_ref, before_node, after_node,
                before_registry, after_registry, errors,
            )
        activation_changed = PLANNING.activation_order(before_node) != PLANNING.activation_order(after_node)
        declared = any(PLANNING.registered_manifest_path(root, node, entry.get("taskId")) is not None for entry in after_registry.get("tasks", []))
        if not activation_changed and not declared and "planningBaselines" not in before_node and "planningBaselines" not in after_node:
            continue
        node_paths = RECOVERY.changed_paths(root, previous, node) or set()
        planning_base = canonical_planning_sync_parent(root, previous, node, args.base_ref, node_paths) or previous
        planning_before = before_node if planning_base == previous else load_ref(root, planning_base, PLAN)
        if not isinstance(planning_before, dict):
            planning_base, planning_before = previous, before_node
        planning_activation = PLANNING.activation_order(planning_before) != PLANNING.activation_order(after_node)
        node_planning = PLANNING.classifier(
            root, planning_base, node, planning_before, after_node, errors,
            observed_at=PLANNING.commit_time(root, node),
            admitted_base_ref=planning_base if planning_activation else args.base_ref,
        )
        node_affected = RECOVERY.task_ids_from_diff(
            before_node, after_node, before_registry, after_registry,
            load_ref(root, previous, LEDGER) or {"records": []},
            load_ref(root, node, LEDGER) or {"records": []}, node_paths,
        )
        if node_planning:
            node_affected.difference_update(node_planning["targetTaskIds"])
            node_affected.add(node_planning["owner"])
        PLANNING.enforce_consumers(
            root, previous, node, before_node, after_node, node_affected, node_paths, errors,
            admitted_base_ref=args.base_ref,
        )

    validate_foundations(
        root,
        base_plan,
        current_plan,
        base_active,
        current_active,
        base_ledger,
        current_ledger,
        args.base_ref,
        args.head_ref,
        args.branch_name,
        errors,
        task_hint=args.task,
    )
    for record in current_ledger.get("records") or []:
        validate_reservation_snapshot(root, record, errors)

    paths = RECOVERY.changed_paths(root, args.base_ref, args.head_ref) or set()
    repair_tasks = RECOVERY.evidence_task_ids(paths)
    if args.task:
        repair_tasks.add(args.task)
    repairs: set[str] = set()
    for task_id in sorted(repair_tasks):
        if RECOVERY.completed_evidence_candidate(base_plan, current_plan, task_id):
            RECOVERY.validate_evidence_repair(root, args.base_ref, args.head_ref, task_id, args.branch_name, errors)
            repairs.add(task_id)
    if args.task and args.task not in repairs:
        task_path = find_task_path(root, args.task, args.head_ref)
        front, _ = parse_front_matter(read_ref(root, args.head_ref, task_path or ""))
        if front.get("status") == "completed" and args.task not in mapping(
            current_plan.get("foundationTasks")
        ):
            validate_regular_completion(
                root,
                args.task,
                base_plan,
                current_plan,
                base_active,
                current_active,
                base_ledger,
                current_ledger,
                args.base_ref,
                args.head_ref,
                args.branch_name,
                errors,
            )

    if errors:
        for error in errors:
            emit("FAIL", error)
        return 1
    emit(
        "PASS",
        "Program Plan history transitions are valid",
        {
            "baseRef": args.base_ref,
            "headRef": args.head_ref,
            "completionRecords": len(current_ledger.get("records") or []),
            "auditedOwnerCapacityFailures": list(AUDITED_OWNER_CAPACITY_FAILURES.values()),
        },
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

import importlib.util
import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT = os.path.join(REPO_ROOT, "scripts", "check-program-plan-transitions.py")
SPEC = importlib.util.spec_from_file_location("program_transitions", SCRIPT)
TRANSITIONS = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(TRANSITIONS)


class TestProgramPlanTransitions(unittest.TestCase):
    def write_yaml(self, root, relative, document):
        path = os.path.join(root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            yaml.safe_dump(document, handle, sort_keys=False, allow_unicode=True)

    def write_text(self, root, relative, text):
        path = os.path.join(root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def git(self, root, *args):
        return subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        )

    def init_git(self, root):
        self.git(root, "init", "-b", "main")
        self.git(root, "config", "user.email", "test@example.com")
        self.git(root, "config", "user.name", "Test")

    def commit(self, root, message):
        self.git(root, "add", ".")
        self.git(root, "commit", "--allow-empty", "-m", message)
        return self.git(root, "rev-parse", "HEAD").stdout.strip()

    def program_task(self, task_id, wave, status, output, depends=None):
        return {
            "taskId": task_id,
            "title": f"Task {task_id}",
            "kind": "contract",
            "status": status,
            "workPackage": f"WP-{task_id}",
            "riskLevel": "medium",
            "ownerRole": "owner-agent",
            "reviewerRole": "reviewer-agent",
            "coordinationGroup": "test-group",
            "wave": wave,
            "integrationOrder": 1,
            "dependsOn": depends or [],
            "requirementIds": ["REQ-V1-0001"],
            "moduleIds": ["MOD-TEST"],
            "outputPaths": [output],
            "sharedPaths": [],
            "producesContracts": [],
            "consumesContracts": [],
            "acceptanceIds": [],
            "pocIds": [],
            "issue": int(task_id.split("-")[1]),
            "branchPattern": f"chore/{task_id}-*",
            "exitGate": f"{task_id} is independently verified.",
        }

    def active_entry(self, task):
        task_id = task["taskId"]
        return {
            "taskId": task_id,
            "issue": task["issue"],
            "title": task["title"],
            "status": task["status"],
            "riskLevel": task["riskLevel"],
            "owner": "owner",
            "coordinator": "coordinator",
            "implementer": "implementer",
            "reviewer": "reviewer",
            "integrator": "integrator",
            "agentRole": "coordinator" if task["status"] == "reserved" else "implementer",
            "branch": f"chore/{task_id}-implementation",
            "baseBranch": "main",
            "baseSha": "a" * 40,
            "workPackage": task["workPackage"],
            "programPlan": "specs/coordination/program-plan.yaml",
            "programTaskId": task_id,
            "programWave": task["wave"],
            "requirementIds": task["requirementIds"],
            "moduleIds": task["moduleIds"],
            "producesContracts": task["producesContracts"],
            "consumesContracts": task["consumesContracts"],
            "coordinationGroup": task["coordinationGroup"],
            "dependsOn": task["dependsOn"],
            "exclusivePaths": task["outputPaths"],
            "sharedPaths": task["sharedPaths"],
            "handoffPath": f"evidence/{task_id}/handoff.md",
            "integrationStrategy": "merge",
            "integrationOrder": task["integrationOrder"],
            "lease": {
                "acquiredAt": "2026-08-30T00:00:00Z",
                "expiresAt": "2026-09-01T00:00:00Z",
            },
        }

    def documents(self):
        gz4 = self.program_task("GZ-004", "W1", "planned", "specs/gz004/**")
        gz5 = self.program_task(
            "GZ-005", "W2", "planned", "specs/gz005/**", depends=["GZ-004"]
        )
        plan = {
            "$schema": "program-plan.schema.yaml",
            "schemaVersion": 1,
            "planId": "TEST-PROGRAM",
            "status": "active",
            "baseline": "GZ-014",
            "sourceOfTruth": "specs/coordination/program-plan.yaml",
            "authority": {},
            "parallelPolicy": {},
            "foundationTasks": [],
            "waves": [
                {"id": "W1", "order": 1, "name": "one", "maxConcurrent": 2, "maxHighRisk": 1},
                {"id": "W2", "order": 2, "name": "two", "maxConcurrent": 2, "maxHighRisk": 1},
            ],
            "pocs": [],
            "tasks": [gz4, gz5],
            "externalBlockers": [],
            "releasePolicy": {},
        }
        active = {
            "version": 1,
            "policy": {
                "maxActiveTasks": 3,
                "maxHighRiskTasks": 1,
                "leaseMaxHours": 168,
                "bootstrapTasks": [],
            },
            "tasks": [],
        }
        ledger = {
            "$schema": "task-completions.schema.yaml",
            "schemaVersion": 1,
            "sourceOfTruth": "specs/coordination/task-completions.yaml",
            "records": [],
        }
        return plan, active, ledger

    def prepare_base(self, root):
        plan, active, ledger = self.documents()
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_yaml(root, "specs/coordination/task-completions.yaml", ledger)
        self.init_git(root)
        self.commit(root, "base")
        return plan, active, ledger

    def write_reservation(self, root, plan, active, *, unrelated=False):
        task = next(item for item in plan["tasks"] if item["taskId"] == "GZ-004")
        task["status"] = "reserved"
        entry = self.active_entry(task)
        active["tasks"] = [entry]
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_text(root, "specs/tasks/GZ-004.md", "---\nid: GZ-004\n---\n")
        self.write_text(root, "evidence/GZ-004/handoff.md", "# Handoff\n")
        if unrelated:
            self.write_text(root, "backend/forbidden/code.txt", "implementation\n")
        return entry

    def run_script(self, root, task="GZ-004"):
        command = [
            sys.executable,
            SCRIPT,
            "--repo-root",
            root,
            "--base-ref",
            "main",
            "--head-ref",
            "HEAD",
        ]
        if task:
            command += ["--task", task, "--branch-name", f"chore/{task}-reservation"]
        return subprocess.run(command, capture_output=True, text=True)

    def write_leased_spec(self, root, entry, status=None, *, schema_version=None, native_lease_timestamp=False):
        task_id = entry["taskId"]
        front = {
            "id": task_id,
            "coordinationMode": "registry",
            "programTaskId": task_id,
            "programPlan": TRANSITIONS.PLAN,
            "status": status or entry["status"],
            "leaseExpiresAt": entry["lease"]["expiresAt"],
            "dependsOn": entry["dependsOn"],
            "requirementIds": entry["requirementIds"],
            "moduleIds": entry["moduleIds"],
            "producesContracts": entry["producesContracts"],
            "consumesContracts": entry["consumesContracts"],
        }
        for key in ("baseBranch", "baseSha", "issue", "workPackage", "coordinator",
                    "implementer", "reviewer", "integrator", "riskLevel", "coordinationGroup",
                    "agentRole", "handoffPath", "integrationStrategy", "integrationOrder"):
            front[key] = entry[key]
        front["taskOwner"] = entry["owner"]
        front["workBranch"] = entry["branch"]
        if native_lease_timestamp:
            front["leaseExpiresAt"] = datetime.fromisoformat(front["leaseExpiresAt"])
        if schema_version is not None:
            front["schemaVersion"] = schema_version
        exclusive = "".join(f"- `{path}`\n" for path in entry["exclusivePaths"])
        content = f"---\n{yaml.safe_dump(front)}---\n\n## Exclusive write scope\n\n{exclusive}\n## Shared modification scope\n"
        self.write_text(root, f"specs/tasks/{task_id}.md", content)

    def prepare_wait_source(self, root, status):
        plan, active, _ = self.prepare_base(root)
        task = plan["tasks"][0]
        task["status"] = status
        entry = self.active_entry(task)
        entry["baseSha"] = self.git(root, "rev-parse", "HEAD").stdout.strip()
        active["tasks"] = [entry]
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_leased_spec(root, entry)
        self.write_text(root, "evidence/GZ-004/handoff.md", "Existing task evidence\n")
        source = self.commit(root, "Actual source with task lease")
        return plan, active, entry, source

    def write_wait_release(self, root, plan, active, entry, source, **overrides):
        plan["tasks"][0]["status"] = "blocked"
        active["tasks"] = []
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_leased_spec(root, entry, "blocked")
        checkpoint = {
            "taskId": entry["taskId"],
            "sourceCommit": source,
            "priorStatus": entry["status"],
            "reason": "Waiting for the retained verification report.",
            "resumeWhen": "The report is accepted and the integration path is available.",
        }
        path = TRANSITIONS.RECOVERY.wait_checkpoint_path(entry["taskId"], source)
        self.write_text(root, path, json.dumps({**checkpoint, **overrides}))
        return path

    def test_wait_release_retains_history_and_frees_open_and_legacy_blocked_tasks(self):
        for status in ("in_progress", "review", "integration", "blocked"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as root:
                plan, active, entry, source = self.prepare_wait_source(root, status)
                self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
                self.write_wait_release(root, plan, active, entry, source)
                self.commit(root, "Wait without a write lease")
                result = self.run_script(root, task="")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_wait_release_rejects_unbound_checkpoints_and_write_changes(self):
        for change, expected in (
            ("missing", "must add one checkpoint"),
            ("wrong-source", "does not match the released lease"),
            ("empty-recovery", "recovery condition must be non-empty"),
            ("wrong-prior-role", "must retain the prior Task Spec identity"),
            ("own-code", "changed files outside its metadata and checkpoint"),
            ("old-evidence", "changed files outside its metadata and checkpoint"),
        ):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as root:
                plan, active, entry, source = self.prepare_wait_source(root, "in_progress")
                self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
                path = self.write_wait_release(root, plan, active, entry, source)
                if change == "missing":
                    os.remove(os.path.join(root, path))
                elif change == "wrong-source":
                    self.write_wait_release(root, plan, active, entry, source, sourceCommit="0" * 40)
                elif change == "empty-recovery":
                    self.write_wait_release(root, plan, active, entry, source, resumeWhen=" ")
                elif change == "wrong-prior-role":
                    self.write_leased_spec(root, {**entry, "agentRole": "coordinator"}, "blocked")
                elif change == "own-code":
                    self.write_text(root, "specs/gz004/code.txt", "Requires an active scope.\n")
                else:
                    self.write_text(root, "evidence/GZ-004/handoff.md", "Changed retained evidence.\n")
                self.commit(root, "Invalid wait release")
                result = self.run_script(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout)

    def test_wait_resume_requires_the_current_target_base_and_fresh_lease(self):
        for scenario in ("fresh", "stale-base", "stale-lease", "changed-owner"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                plan, active, entry, source = self.prepare_wait_source(root, "in_progress")
                checkpoint = self.write_wait_release(root, plan, active, entry, source)
                self.commit(root, "Accepted wait checkpoint")
                self.write_text(root, "peer.md", "Independent module integrated while waiting.\n")
                target = self.commit(root, "Actual main advanced")
                self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
                plan["tasks"][0]["status"] = "reserved"
                resumed = self.active_entry(plan["tasks"][0])
                acquired = datetime.now(timezone.utc).replace(microsecond=0)
                if scenario == "stale-lease":
                    acquired -= timedelta(days=1)
                resumed["lease"] = {
                    "acquiredAt": acquired.isoformat(),
                    "expiresAt": (acquired + timedelta(days=2)).isoformat(),
                }
                resumed["baseSha"] = source if scenario == "stale-base" else target
                if scenario == "changed-owner":
                    resumed["owner"] = "new-owner"
                active["tasks"] = [resumed]
                self.write_yaml(root, TRANSITIONS.PLAN, plan)
                self.write_yaml(root, TRANSITIONS.ACTIVE, active)
                self.write_leased_spec(root, resumed)
                self.commit(root, "Reserve against the updated target")
                result = self.run_script(root)
                if scenario == "fresh":
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    diff = self.git(root, "diff", "--name-only", target, "HEAD").stdout.splitlines()
                    self.assertNotIn(checkpoint, diff)
                    self.assertTrue(os.path.isfile(os.path.join(root, "peer.md")))
                elif scenario == "stale-lease":
                    self.assertIn("invalid refreshed lease", result.stdout)
                else:
                    self.assertIn("reserve from the current target base and retain the prior Task Spec identity", result.stdout)

    def prepare_parked_cancel(self, root, *, scenario="valid", frozen=False):
        plan, active, entry, source = self.prepare_wait_source(root, "in_progress")
        checkpoint = self.write_wait_release(root, plan, active, entry, source)
        checkpoint_file = os.path.join(root, checkpoint)
        with open(checkpoint_file, encoding="utf-8") as handle:
            checkpoint_text = handle.read()
        if scenario in {"missing", "introduced"}:
            os.remove(checkpoint_file)
        elif scenario == "wrong-source":
            self.write_wait_release(root, plan, active, entry, source, sourceCommit="0" * 40)
        elif scenario == "ancestor-without-lease":
            os.remove(checkpoint_file)
            ancestor = self.git(root, "rev-parse", f"{source}^").stdout.strip()
            self.write_wait_release(root, plan, active, entry, ancestor)
        self.commit(root, "Park the task")

        peer = self.program_task("GZ-006", "W1", "in_progress", "specs/gz006/**")
        peer.update(coordinationGroup="peer", integrationOrder=2)
        plan["tasks"].append(peer)
        peer_entry = self.active_entry(peer)
        active["tasks"].append(peer_entry)
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_leased_spec(root, peer_entry)
        self.write_yaml(root, TRANSITIONS.RECOVERY.OWNERSHIP,
                        {"modules": [{"id": "MOD-GOV", "ownedPaths": ["scripts/**"]}]})
        target = self.commit(root, "Accepted independent peer")

        if frozen:
            plan["tasks"][1]["status"] = "completed"
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            self.write_text(root, "specs/tasks/GZ-005.md",
                            "---\nstatus: completed\nevidencePath: evidence/GZ-005\nhandoffPath: evidence/GZ-005/handoff.md\n---\n")
            active_base = self.commit(root, "An unaffected completed task")
            now = datetime.now(timezone.utc)
            owner = self.program_task("OPS-003", "FOUNDATION", "reserved", "scripts/repair.py")
            owner.update(moduleIds=["MOD-GOV"], riskLevel="high")
            recovery_entry = self.active_entry(owner)
            recovery_entry["lease"] = {"acquiredAt": (now - timedelta(minutes=1)).isoformat(),
                                       "expiresAt": (now + timedelta(days=1)).isoformat()}
            recovery_entry["baseSha"] = active_base
            active["tasks"].append(recovery_entry)
            self.write_leased_spec(root, recovery_entry)
            plan["foundationTasks"].append({"taskId": "OPS-003", "status": "reserved",
                                           "completionRef": "ISSUE-3", "mergeCommit": None})
            plan.update(status="frozen", recovery={"taskId": "OPS-003", "reason": "Correct an independent result",
                        "affectedTasks": ["GZ-005"], "sourceCommit": active_base, "frozenAt": now.isoformat(),
                        "verificationPath": "evidence/OPS-003/recovery.json"})
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            self.write_yaml(root, TRANSITIONS.ACTIVE, active)
            target = self.commit(root, "Frozen Program with its own recovery owner")

        self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
        plan["tasks"][0]["status"] = "cancelled"
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        cancelled = {**entry, "baseSha": target, "branch": "chore/GZ-004-reservation"}
        if scenario == "identity":
            cancelled["owner"] = "another-owner"
        self.write_leased_spec(root, cancelled, "cancelled")
        if scenario == "peer":
            self.write_yaml(root, TRANSITIONS.ACTIVE, {**active, "tasks": []})
        elif scenario == "unrelated-path":
            self.write_text(root, "specs/gz006/peer.txt", "Unexpected peer edit.\n")
        elif scenario == "ledger":
            self.write_yaml(root, TRANSITIONS.LEDGER, {"records": [{"taskId": "GZ-004"}]})
        if scenario in {"introduced", "rewrite"}:
            self.write_text(root, checkpoint, checkpoint_text + "\n")
        evidence = "evidence/GZ-004/cancellation.md"
        if scenario != "no-evidence":
            self.write_text(root, evidence, "Task: GZ-004\nTransition: blocked -> cancelled\n"
                            "Reason: The planned module is retired.\nRetained Artifacts: Original handoff and checkpoint.\n"
                            "Validation: PASS\n")
        self.commit(root, "Cancel the parked task")
        return target, checkpoint, evidence

    def run_lifecycle_guard(self, root):
        return subprocess.run(
            [sys.executable, TRANSITIONS.RECOVERY.__file__, "--repo-root", root, "--base-ref", "main",
             "--head-ref", "HEAD", "--task", "GZ-004", "--branch-name", "chore/GZ-004-reservation"],
            capture_output=True, text=True,
        )

    def test_parked_task_cancellation_preserves_peer_lease_and_retained_evidence(self):
        for frozen in (False, True):
            with self.subTest(frozen=frozen), tempfile.TemporaryDirectory() as root:
                target, checkpoint, evidence = self.prepare_parked_cancel(root, frozen=frozen)
                changes = self.git(root, "diff", "--name-only", target, "HEAD").stdout.splitlines()
                self.assertEqual(set(changes), {TRANSITIONS.PLAN, "specs/tasks/GZ-004.md", evidence})
                self.assertEqual(self.git(root, "show", f"{target}:{checkpoint}").stdout,
                                 self.git(root, "show", f"HEAD:{checkpoint}").stdout)
                for result in (self.run_script(root), self.run_lifecycle_guard(root)):
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_parked_task_cancellation_rejects_missing_checkpoint_or_changed_identity(self):
        for scenario, expected in (
            ("missing", "requires one prior Active Work entry or a retained wait checkpoint"),
            ("introduced", "requires one prior Active Work entry or a retained wait checkpoint"),
            ("wrong-source", "requires one prior Active Work entry or a retained wait checkpoint"),
            ("ancestor-without-lease", "requires one prior Active Work entry or a retained wait checkpoint"),
            ("identity", "must retain the parked Task Spec identity"),
            ("peer", "may only remove its own Active Work entry"),
            ("unrelated-path", "changed unrelated files"),
            ("ledger", "must not modify the completion ledger"),
        ):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                self.prepare_parked_cancel(root, scenario=scenario)
                result = self.run_script(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout)

    def test_parked_task_cancellation_requires_evidence_and_keeps_checkpoint_immutable(self):
        for scenario, expected in (
            ("no-evidence", "must refresh evidence/GZ-004/cancellation.md"),
            ("rewrite", "Wait checkpoint can only be added by its own lease release"),
        ):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                self.prepare_parked_cancel(root, scenario=scenario)
                result = self.run_lifecycle_guard(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout)

    def prepare_foundation_cancellation(self, root, scenario="valid", *, revision=False):
        plan, active, ledger = self.documents()
        plan["parallelPolicy"] = {"maxActiveTasks": 3, "maxHighRiskTasks": 1}
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_yaml(root, TRANSITIONS.LEDGER, ledger)
        self.write_yaml(root, "specs/designs/module-ownership.yaml",
                        {"modules": [{"id": "MOD-GOV", "ownedPaths": ["specs/coordination/**"]}]})
        self.init_git(root)
        parent = self.commit(root, "Base of a typed planning fixture")
        owner = "OPS-042"
        branch = f"chore/{owner}-reservation"
        planner = self.program_task(owner, "FOUNDATION", "reserved", TRANSITIONS.PLAN)
        planner.update(riskLevel="high", moduleIds=["MOD-GOV"], requirementIds=["REQ-V1-0010"])
        entry = self.active_entry(planner)
        now = datetime.now(timezone.utc).replace(microsecond=0)
        entry.update(baseSha=parent, branch=branch, lease={
            "acquiredAt": (now - timedelta(minutes=1)).isoformat(),
            "expiresAt": (now + timedelta(days=1)).isoformat(),
        })
        row = {"taskId": owner, "title": planner["title"], "status": "reserved",
               "completionRef": "ISSUE-42", "mergeCommit": None}
        plan["foundationTasks"].append(row)
        active["tasks"] = [entry]
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_leased_spec(root, entry, schema_version=2, native_lease_timestamp=revision)
        manifest = f"evidence/{owner}/{TRANSITIONS.PLANNING.SPLIT_MANIFEST}"
        declaration = {"schemaVersion": 2, "kind": "v1-implementation-split", "taskId": owner, "issue": 42,
                       "reservationParent": parent, "child": {"taskId": "GZ-036"}}
        retained = f"evidence/{owner}/summary.md"
        if revision:
            manifest = f"evidence/{owner}/planning-revision.json"
            target = copy.deepcopy(plan["tasks"][0])
            definition = json.dumps(target, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            declaration = {
                "schemaVersion": 1, "taskId": owner, "reservationParent": parent,
                "targets": [{
                    "kind": "edit-planned-task", "id": target["taskId"],
                    "originalDefinitionSha256": hashlib.sha256(definition.encode()).hexdigest(),
                    "allowedFields": ["title"], "before": target,
                    "after": {**target, "title": "Proposed target title"},
                }],
            }
            self.write_text(root, retained, "Original registration evidence.\n")
        self.write_text(root, manifest, json.dumps(declaration))
        if scenario == "applied":
            plan["tasks"].append(self.program_task("GZ-036", "W2", "planned", "specs/gz036/**"))
        base = self.commit(root, "Canonical original V1 planning reservation")
        if scenario == "applied":
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            base = self.commit(root, "Previously applied split")
        if scenario in {"changed-target", "restored-target"}:
            plan["tasks"][0]["title"] = "Previously edited target"
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            base = self.commit(root, "Apply the target revision")
            if scenario == "restored-target":
                plan["tasks"][0] = copy.deepcopy(declaration["targets"][0]["before"])
                self.write_yaml(root, TRANSITIONS.PLAN, plan)
                base = self.commit(root, "Restore the target definition")
        if scenario in {"reverted-cancellation", "repeated-rollback", "inexact-rollback"}:
            for _ in range(2 if scenario == "repeated-rollback" else 1):
                row["status"] = "cancelled"
                active["tasks"] = []
                self.write_yaml(root, TRANSITIONS.PLAN, plan)
                self.write_yaml(root, TRANSITIONS.ACTIVE, active)
                self.write_leased_spec(root, {**entry, "baseSha": base}, "cancelled",
                                       schema_version=2, native_lease_timestamp=revision)
                attempt = self.commit(root, "Earlier metadata cancellation")
                self.git(root, "revert", "--no-commit", attempt)
                row["status"] = "reserved"
                active["tasks"] = [entry]
                if scenario == "inexact-rollback":
                    self.write_text(root, retained, "Different registration evidence.\n")
                base = self.commit(root, "Restore the original registration")
        self.git(root, "checkout", "-b", branch)
        if scenario == "noncanonical":
            self.git(root, "update-ref", "refs/heads/main", parent)
        row["status"] = "cancelled"
        active["tasks"] = []
        if scenario == "foreign-plan":
            plan["tasks"][0]["title"] = "Unrelated definition"
        if scenario == "foreign-task":
            plan["tasks"][1]["status"] = "cancelled"
        if scenario == "delete-evidence":
            Path(root, retained).unlink()
        if scenario == "manifest":
            self.write_text(root, manifest, json.dumps(declaration) + "\n")
        if scenario == "ledger":
            ledger["records"].append({"taskId": "GZ-004"})
            self.write_yaml(root, TRANSITIONS.LEDGER, ledger)
        self.write_yaml(root, TRANSITIONS.PLAN, plan)
        self.write_yaml(root, TRANSITIONS.ACTIVE, active)
        self.write_leased_spec(root, {**entry, "baseSha": base}, "cancelled",
                                   schema_version=2, native_lease_timestamp=revision)
        self.write_text(root, f"evidence/{owner}/cancellation.md",
                        f"Task: {owner}\nTransition: reserved -> cancelled\n"
                        "Reason: The unapplied split requires a corrected future declaration.\n"
                        "Retained Artifacts: Original typed declaration and verification record.\n"
                        "Validation: PASS\n")
        self.commit(root, "Cancel only the unapplied Foundation planning task")
        return owner, branch, base, plan

    def run_foundation_cancellation(self, root, owner, branch, base, script=SCRIPT):
        return subprocess.run(
            [sys.executable, script, "--repo-root", root, "--base-ref", base, "--head-ref", "HEAD",
             "--task", owner, "--branch-name", branch],
            capture_output=True, text=True,
        )

    def test_unapplied_foundation_cancellation_has_canonical_ownership(self):
        with tempfile.TemporaryDirectory() as root:
            owner, branch, base, _ = self.prepare_foundation_cancellation(root)
            history = os.path.join(REPO_ROOT, "scripts", "check-program-plan-history.py")
            for script in (SCRIPT, TRANSITIONS.RECOVERY.__file__, history):
                result = self.run_foundation_cancellation(root, owner, branch, base, script)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.git(root, "checkout", "main")
            self.git(root, "merge", "--no-ff", branch, "-m", "Ordinary cancellation merge")
            for script in (SCRIPT, history):
                result = self.run_foundation_cancellation(root, owner, branch, base, script)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_foundation_cancellation_rejects_ineligible_registration_and_foreign_changes(self):
        for scenario, message in (
            ("noncanonical", "not on canonical main history"),
            ("applied", "already applied implementation split"),
            ("foreign-plan", "may only change its Program status"),
            ("ledger", "must not modify the completion ledger"),
            ("manifest", "Original registered planning manifest changed"),
        ):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                owner, branch, base, _ = self.prepare_foundation_cancellation(root, scenario)
                result = self.run_foundation_cancellation(root, owner, branch, base)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(message, result.stdout)

    def test_unapplied_planning_edit_cancellation_passes(self):
        for scenario in ("valid", "reverted-cancellation", "repeated-rollback"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                owner, branch, base, _ = self.prepare_foundation_cancellation(root, scenario, revision=True)
                history = os.path.join(REPO_ROOT, "scripts", "check-program-plan-history.py")
                for script in (SCRIPT, TRANSITIONS.RECOVERY.__file__, history):
                    result = self.run_foundation_cancellation(root, owner, branch, base, script)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.git(root, "checkout", "main")
                self.git(root, "merge", "--no-ff", branch, "-m", "Ordinary cancellation merge")
                result = self.run_foundation_cancellation(root, owner, branch, base)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unapplied_planning_edit_cancellation_rejects_changes_outside_retirement(self):
        for scenario, message in (
            ("changed-target", "retain its original before definition"),
            ("restored-target", "retain its original before definition"),
            ("inexact-rollback", "requires an exact rollback"),
            ("foreign-task", "may only change its Program status"),
            ("delete-evidence", "must retain all existing Evidence"),
            ("manifest", "Original registered planning manifest changed"),
            ("ledger", "must not modify the completion ledger"),
        ):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                owner, branch, base, _ = self.prepare_foundation_cancellation(root, scenario, revision=True)
                result = self.run_foundation_cancellation(root, owner, branch, base)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(message, result.stdout)

    def test_cancelled_foundation_remains_historical_after_later_changes(self):
        with tempfile.TemporaryDirectory() as root:
            owner, branch, _, plan = self.prepare_foundation_cancellation(root)
            terminal = self.git(root, "rev-parse", "HEAD").stdout.strip()
            row = plan["foundationTasks"].pop()
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            self.commit(root, "Remove the cancelled record")
            plan["foundationTasks"].append(row)
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            self.commit(root, "Restore the cancelled record")
            script = os.path.join(REPO_ROOT, "scripts", "check-program-plan-history.py")
            result = self.run_foundation_cancellation(root, owner, branch, terminal, script)
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(f"Cancelled Foundation {owner} provenance is immutable", result.stdout)

    def test_foundation_cancellation_requires_one_commit(self):
        with tempfile.TemporaryDirectory() as root:
            owner, branch, base, _ = self.prepare_foundation_cancellation(root)
            evidence = f"evidence/{owner}/cancellation.md"
            original = Path(root, evidence).read_text(encoding="utf-8")
            self.write_text(root, evidence, original + "Additional fixture note.\n")
            self.commit(root, "Edit terminal evidence")
            result = self.run_foundation_cancellation(root, owner, branch, base)
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("requires one metadata commit on the exact target base", result.stdout)

    def test_cancelled_foundation_retains_evidence_during_later_changes(self):
        with tempfile.TemporaryDirectory() as root:
            owner, branch, _, _ = self.prepare_foundation_cancellation(root)
            terminal = self.git(root, "rev-parse", "HEAD").stdout.strip()
            evidence = f"evidence/{owner}/cancellation.md"
            original = Path(root, evidence).read_text(encoding="utf-8")
            self.write_text(root, evidence, original + "Edited fixture evidence.\n")
            self.commit(root, "Edit historical cancellation evidence")
            self.write_text(root, evidence, original)
            self.commit(root, "Restore historical cancellation evidence")
            script = os.path.join(REPO_ROOT, "scripts", "check-program-plan-history.py")
            result = self.run_foundation_cancellation(root, owner, branch, terminal, script)
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(f"must preserve cancelled Foundation {owner} Task Spec and evidence", result.stdout)

    def test_active_registry_scope_must_match_program(self):
        plan, active, _ = self.documents()
        task = plan["tasks"][0]
        task["status"] = "reserved"
        entry = self.active_entry(task)
        entry["exclusivePaths"] = ["backend/**"]
        active["tasks"] = [entry]
        errors = []
        TRANSITIONS.validate_active_program_scope(plan, active, errors)
        self.assertTrue(any("exclusivePaths" in error for error in errors))

    def test_later_wave_cannot_open_while_earlier_wave_is_unfinished(self):
        plan, _, _ = self.documents()
        plan["tasks"][1]["status"] = "reserved"
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertTrue(any("earlier-wave tasks remain unfinished" in error for error in errors))

    def test_dependency_policy_allows_an_independent_later_wave(self):
        plan, _, _ = self.documents()
        plan.setdefault("parallelPolicy", {})["activationOrder"] = "dependencies"
        plan["tasks"][1].update(status="reserved", dependsOn=[])
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertEqual(errors, [])

    def test_unknown_activation_policy_is_rejected(self):
        plan, _, _ = self.documents()
        plan.setdefault("parallelPolicy", {})["activationOrder"] = "unknown"
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertEqual(errors, ["Unknown Program activationOrder policy"])

    def test_same_wave_tasks_may_open_together(self):
        plan, _, _ = self.documents()
        plan["tasks"][1]["wave"] = "W1"
        plan["tasks"][0]["status"] = "reserved"
        plan["tasks"][1]["status"] = "reserved"
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertEqual(errors, [])

    def fixed_scope_plan(self):
        original = subprocess.check_output(["git", "-C", REPO_ROOT, "show", "39afaf007d800bab43d7703ac082df2bbc7e8e87:specs/coordination/program-plan.yaml"], encoding="utf-8")
        plan = yaml.safe_load(original)
        with open(os.path.join(REPO_ROOT, "evidence/OPS-011/agent-edge-104-first-use.json"), encoding="utf-8") as handle:
            first_use = json.load(handle)
        for target in first_use["targets"]:
            if target["kind"] == "add-fixed-scope-boundary":
                plan["scopeBoundary"] = target["after"]
            elif target["kind"] == "add-planned-task":
                plan["tasks"].append(target["after"])
            else:
                plan.setdefault("planningBaselines", []).append(target["after"])
        return plan

    def test_follow_up_planner_wave_does_not_wait_for_unrelated_v1_wave(self):
        plan = self.fixed_scope_plan()
        next(task for task in plan["tasks"] if task["taskId"] == "GZ-004")["status"] = "planned"
        next(task for task in plan["tasks"] if task["taskId"] == "GZ-022")["status"] = "reserved"
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertEqual(errors, [])

    def test_v1_wave_does_not_wait_for_unrelated_follow_up_wave(self):
        plan = self.fixed_scope_plan()
        next(task for task in plan["tasks"] if task["taskId"] == "POC-003")["status"] = "reserved"
        next(task for task in plan["tasks"] if task["taskId"] == "GZ-022")["wave"] = "W1"
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertEqual(errors, [])

    def test_follow_up_scope_still_blocks_its_own_unfinished_earlier_wave(self):
        plan = self.fixed_scope_plan()
        planner = next(task for task in plan["tasks"] if task["taskId"] == "GZ-022")
        worker = copy.deepcopy(planner)
        worker.update(taskId="GZ-023", kind="scaffold", riskLevel="medium", wave="W3", dependsOn=["GZ-022"], requirementIds=["REQ-EDGE-104-0001"])
        final = copy.deepcopy(worker)
        final.update(taskId="GZ-024", kind="release", riskLevel="critical", wave="W4", status="reserved", dependsOn=["GZ-023"])
        plan["tasks"].extend([worker, final])
        plan["scopeBoundary"]["agentEdge104"].update(state="defined", taskIds=["GZ-022", "GZ-023", "GZ-024"], requiredFinalTask="GZ-024")
        errors = []
        TRANSITIONS.validate_wave_activation(plan, errors)
        self.assertTrue(any("GZ-024" in error and "GZ-023" in error and "earlier-wave" in error for error in errors))

    def test_valid_reservation_transition_passes(self):
        with tempfile.TemporaryDirectory() as root:
            plan, active, _ = self.prepare_base(root)
            self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
            self.write_reservation(root, plan, active)
            self.commit(root, "GZ-004 reservation (#40)")
            result = self.run_script(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reservation_transition_rejects_implementation_files(self):
        with tempfile.TemporaryDirectory() as root:
            plan, active, _ = self.prepare_base(root)
            self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
            self.write_reservation(root, plan, active, unrelated=True)
            self.commit(root, "GZ-004 reservation (#40)")
            result = self.run_script(root)
            self.assertIn("contains implementation or unrelated files", result.stdout)

    def test_reservation_transition_rejects_other_program_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            plan, active, _ = self.prepare_base(root)
            self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
            self.write_reservation(root, plan, active)
            plan["tasks"][1]["riskLevel"] = "critical"
            self.write_yaml(root, TRANSITIONS.PLAN, plan)
            self.commit(root, "GZ-004 reservation (#40)")
            result = self.run_script(root)
            self.assertIn("may only change that Program task's status", result.stdout)

    def test_recorded_reservation_commit_must_be_metadata_only(self):
        with tempfile.TemporaryDirectory() as root:
            plan, active, _ = self.prepare_base(root)
            self.git(root, "checkout", "-b", "chore/GZ-004-reservation")
            self.write_reservation(root, plan, active, unrelated=True)
            commit = self.commit(root, "GZ-004 reservation (#40)")
            errors = []
            TRANSITIONS.validate_recorded_reservation_commit(
                root,
                {
                    "taskId": "GZ-004",
                    "reservationCommit": commit,
                    "taskSpec": "specs/tasks/GZ-004.md",
                },
                errors,
            )
            self.assertTrue(any("contains implementation or unrelated files" in error for error in errors))

    def test_same_pr_governance_rule_registration(self):
        cases = {
            "eligible": "",
            "high risk": "must be metadata-only",
            "poc path": "exact exclusive governance rule paths",
            "business path": "exact exclusive governance rule paths",
            "missing reviewer": "independent dsh-host-review",
            "expired lease": "requires a live lease",
            "missing dependency": "requires a completed baseline dependency",
            "unintegrated dependency": "must be completed and integrated",
            "missing evidence": "requires committed summary, commands and handoff Evidence",
        }
        for scenario, expected in cases.items():
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as root:
                plan, active, ledger = self.documents()
                plan["parallelPolicy"] = {"maxActiveTasks": 3, "maxHighRiskTasks": 1}
                self.init_git(root)
                dependency_merge = self.commit(root, "Integrate dependency")
                plan["foundationTasks"] = [
                    {"taskId": "GZ-003", "status": "completed", "mergeCommit": dependency_merge},
                ]
                self.write_yaml(root, TRANSITIONS.PLAN, plan)
                self.write_yaml(root, TRANSITIONS.ACTIVE, active)
                self.write_yaml(root, TRANSITIONS.LEDGER, ledger)
                self.write_yaml(root, "specs/designs/module-ownership.yaml",
                                {"modules": [{"id": "MOD-GOV", "ownedPaths": ["scripts/**"]}]})
                base = self.commit(root, "Target base")
                before_plan, before_active = copy.deepcopy((plan, active))
                task = self.program_task("OPS-042", "FOUNDATION", "reserved", "scripts/check-rule.py", ["GZ-003"])
                task["moduleIds"] = ["MOD-GOV"]
                entry = self.active_entry(task)
                now = datetime.now(timezone.utc)
                entry.update(baseSha=base, reviewer="dsh-host-review", lease={
                    "acquiredAt": (now - timedelta(hours=2)).isoformat(),
                    "expiresAt": (now + timedelta(hours=1)).isoformat(),
                })
                files = ["scripts/check-rule.py"]
                if scenario == "high risk":
                    entry["riskLevel"] = "high"
                elif scenario == "poc path":
                    files.append("specs/poc/check_program.py")
                elif scenario == "business path":
                    files.append("apps/platform/business.py")
                elif scenario == "missing reviewer":
                    entry["reviewer"] = ""
                elif scenario == "expired lease":
                    entry["lease"]["expiresAt"] = (now - timedelta(hours=1)).isoformat()
                elif scenario == "missing dependency":
                    entry["dependsOn"] = []
                elif scenario == "unintegrated dependency":
                    entry["dependsOn"] = ["GZ-004"]
                active["tasks"] = [entry]
                plan["foundationTasks"].append({
                    "taskId": entry["taskId"], "title": entry["title"], "status": "reserved",
                    "completionRef": f"ISSUE-{entry['issue']}", "mergeCommit": None,
                })
                self.write_yaml(root, TRANSITIONS.PLAN, plan)
                self.write_yaml(root, TRANSITIONS.ACTIVE, active)
                self.write_leased_spec(root, entry, schema_version=2)
                spec = Path(root, "specs/tasks/OPS-042.md")
                contents = spec.read_text(encoding="utf8")
                spec.write_text(contents.replace("---\n", f"---\ntitleZh: {entry['title']}\n", 1), encoding="utf8")
                for file in files:
                    self.write_text(root, file, "# implementation\n")
                if scenario != "missing evidence":
                    for name in ("summary.md", "commands.txt", "handoff.md"):
                        self.write_text(root, f"evidence/OPS-042/{name}", "OPS-042 evidence\n")
                head = self.commit(root, "Register and implement governance rule")
                errors = []
                TRANSITIONS.validate_foundation_registration(
                    root, base, head, entry["taskId"], before_plan, plan, before_active, active, errors,
                )
                if expected:
                    self.assertIn(expected, "\n".join(errors))
                else:
                    self.assertEqual(errors, [])

    def test_current_repository_passes(self):
        command = [
            sys.executable, SCRIPT, "--repo-root", REPO_ROOT,
            "--base-ref", "origin/main", "--head-ref", "HEAD",
        ]
        pr_branch = os.environ.get("GITHUB_HEAD_REF")
        if pr_branch:
            command.extend(("--branch-name", pr_branch))
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()

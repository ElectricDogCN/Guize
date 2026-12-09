import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT_PATH = os.path.join(REPO_ROOT, "scripts", "check-program-lifecycle-guards.py")
LIFECYCLE_GATE = os.path.join(REPO_ROOT, "scripts", "run-program-lifecycle-gate.py")
WORKFLOW = os.path.join(REPO_ROOT, ".github", "workflows", "governance-gate.yml")
MAKEFILE = os.path.join(REPO_ROOT, "Makefile")
SPEC = importlib.util.spec_from_file_location("program_lifecycle_guards", SCRIPT_PATH)
GUARDS = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(GUARDS)
WRAPPER_SPEC = importlib.util.spec_from_file_location(
    "program_lifecycle_gate_wrapper", LIFECYCLE_GATE
)
WRAPPER = importlib.util.module_from_spec(WRAPPER_SPEC)
assert WRAPPER_SPEC and WRAPPER_SPEC.loader
WRAPPER_SPEC.loader.exec_module(WRAPPER)


def lifecycle_issue_environment(environment):
    """Pass the job's credential only to the named live-Issue contract test."""
    child = dict(environment)
    issue_token = child.pop("GUIZE_GOVERNANCE_ISSUE_TOKEN", "")
    api_url = child.get("GUIZE_GITHUB_API_URL", "https://api.github.com").rstrip("/")
    if issue_token and api_url == "https://api.github.com":
        child["GITHUB_TOKEN"] = issue_token
    return child


class TestProgramLifecycleGuards(unittest.TestCase):
    def write(self, root, relative, content):
        path = os.path.join(root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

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

    def test_current_repository_passes(self):
        result = subprocess.run(
            [
                sys.executable,
                LIFECYCLE_GATE,
                "--repo-root",
                REPO_ROOT,
                "--base-ref",
                "origin/main",
                "--head-ref",
                "HEAD",
            ],
            cwd=REPO_ROOT,
            env=lifecycle_issue_environment(os.environ),
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ci_issue_credential_is_limited_to_the_live_api(self):
        token = "synthetic-ci-test"
        for endpoint, expected_token in (
            (None, token),
            ("https://api.github.com/", token),
            ("http://127.0.0.1:1", None),
        ):
            with self.subTest(endpoint=endpoint):
                original = {"GUIZE_GOVERNANCE_ISSUE_TOKEN": token}
                if endpoint is not None:
                    original["GUIZE_GITHUB_API_URL"] = endpoint
                environment = lifecycle_issue_environment(original)
                self.assertNotIn("GUIZE_GOVERNANCE_ISSUE_TOKEN", environment)
                self.assertEqual(environment.get("GITHUB_TOKEN"), expected_token)
                self.assertEqual(original["GUIZE_GOVERNANCE_ISSUE_TOKEN"], token)
        self.assertEqual(lifecycle_issue_environment({"GITHUB_TOKEN": "existing"}), {"GITHUB_TOKEN": "existing"})

    def test_wrapper_task_derivation_does_not_recurse(self):
        base_plan = {
            "foundationTasks": [],
            "tasks": [{"taskId": "GZ-004", "status": "planned"}],
            "pocs": [],
            "externalBlockers": [],
        }
        current_plan = {
            "foundationTasks": [],
            "tasks": [{"taskId": "GZ-004", "status": "reserved"}],
            "pocs": [],
            "externalBlockers": [],
        }
        original = WRAPPER.GUARD.task_ids_from_diff
        WRAPPER.GUARD.task_ids_from_diff = WRAPPER.expanded_task_ids_from_diff
        try:
            affected = WRAPPER.expanded_task_ids_from_diff(
                base_plan,
                current_plan,
                {"tasks": []},
                {"tasks": [{"taskId": "GZ-004", "status": "reserved"}]},
                {"records": []},
                {"records": []},
                {"specs/tasks/GZ-004.md"},
            )
        finally:
            WRAPPER.GUARD.task_ids_from_diff = original
        self.assertEqual(affected, {"GZ-004"})

    def test_rename_diff_includes_source_and_destination(self):
        with tempfile.TemporaryDirectory() as root:
            self.init_git(root)
            self.write(root, "backend/file.txt", "business\n")
            self.commit(root, "base")
            self.git(root, "checkout", "-b", "chore/GZ-004-metadata")
            os.makedirs(os.path.join(root, "evidence", "GZ-004"), exist_ok=True)
            self.git(root, "mv", "backend/file.txt", "evidence/GZ-004/file.txt")
            self.commit(root, "rename")
            paths = GUARDS.changed_paths(root, "main", "HEAD")
            self.assertEqual(
                paths,
                {"backend/file.txt", "evidence/GZ-004/file.txt"},
            )

    def test_affected_task_ids_are_derived_without_branch_context(self):
        base_plan = {
            "foundationTasks": [],
            "tasks": [{"taskId": "GZ-004", "status": "planned"}],
        }
        current_plan = {
            "foundationTasks": [],
            "tasks": [{"taskId": "GZ-004", "status": "reserved"}],
        }
        affected = GUARDS.task_ids_from_diff(
            base_plan,
            current_plan,
            {"tasks": []},
            {"tasks": [{"taskId": "GZ-004", "status": "reserved"}]},
            {"records": []},
            {"records": []},
            {"specs/tasks/GZ-004.md"},
        )
        self.assertEqual(affected, {"GZ-004"})

    def test_wait_checkpoints_can_only_be_appended_by_the_own_release(self):
        base = "a" * 40
        current = GUARDS.wait_checkpoint_path("GZ-004", base)
        historical = GUARDS.wait_checkpoint_path("GZ-004", "b" * 40)
        other_task = GUARDS.wait_checkpoint_path("GZ-005", base)
        errors = []
        GUARDS.validate_wait_checkpoint_changes({current}, {"GZ-004"}, base, errors)
        self.assertEqual(errors, [])
        GUARDS.validate_wait_checkpoint_changes({current, historical, other_task}, {"GZ-004"}, base, errors)
        self.assertEqual(len(errors), 2)
        self.assertTrue(any(historical in error for error in errors))
        self.assertTrue(any(other_task in error for error in errors))
        errors.clear()
        GUARDS.validate_wait_checkpoint_changes({current}, set(), base, errors)
        self.assertEqual(len(errors), 1)

    def test_wait_snapshot_binds_the_blocked_spec_and_checkpoint(self):
        with tempfile.TemporaryDirectory() as root:
            task_id = "GZ-004"
            source = "a" * 40
            task_path = f"specs/tasks/{task_id}.md"
            front = (
                f"---\nid: {task_id}\nprogramTaskId: {task_id}\nprogramPlan: {GUARDS.PLAN}\n"
                "coordinationMode: registry\nstatus: blocked\n---\n"
            )
            checkpoint = {
                "taskId": task_id,
                "sourceCommit": source,
                "priorStatus": "review",
                "reason": "Waiting for the shared contract review.",
                "resumeWhen": "The contract review is complete.",
            }
            path = GUARDS.wait_checkpoint_path(task_id, source)
            self.write(root, task_path, front)
            self.assertFalse(GUARDS.has_wait_checkpoint(root, task_id))
            self.write(root, path, json.dumps({**checkpoint, "sourceCommit": "b" * 40}))
            self.assertFalse(GUARDS.has_wait_checkpoint(root, task_id))
            self.write(root, path, json.dumps(checkpoint))
            self.assertTrue(GUARDS.has_wait_checkpoint(root, task_id))
            self.write(root, task_path, front.replace("status: blocked", "status: reserved"))
            self.assertFalse(GUARDS.has_wait_checkpoint(root, task_id))

    def test_foundation_claim_rejects_business_path_and_stale_base(self):
        entry = {
            "baseSha": "a" * 40,
            "moduleIds": ["MOD-GOV"],
            "exclusivePaths": ["backend/**"],
            "sharedPaths": [],
        }
        ownership = {
            "modules": [
                {
                    "id": "MOD-GOV",
                    "ownedPaths": ["scripts/**", "tests/governance/**"],
                }
            ]
        }
        errors = []
        GUARDS.validate_foundation_claims(
            "GZ-014", entry, ownership, "b" * 40, errors
        )
        self.assertTrue(any("baseSha must equal" in error for error in errors))
        self.assertTrue(any("outside module ownership" in error for error in errors))

    def test_foundation_claim_accepts_audited_governance_scope(self):
        entry = {
            "baseSha": "b" * 40,
            "moduleIds": ["MOD-GOV"],
            "exclusivePaths": ["scripts/**", "Makefile", ".github/**"],
            "sharedPaths": [],
        }
        ownership = {
            "modules": [{"id": "MOD-GOV", "ownedPaths": ["scripts/**"]}]
        }
        errors = []
        GUARDS.validate_foundation_claims(
            "GZ-014", entry, ownership, "b" * 40, errors
        )
        self.assertEqual(errors, [])

    def active_foundation(self, root):
        self.init_git(root)
        self.write(root, "scripts/registered.py", "# already implemented\n")
        registered_base = self.commit(root, "earlier implementation")
        self.write(root, GUARDS.PLAN, json.dumps({
            "status": "active",
            "foundationTasks": [{"taskId": "OPS-100", "status": "review"}],
        }))
        self.write(root, GUARDS.ACTIVE, json.dumps({"tasks": [{
            "taskId": "OPS-100",
            "status": "review",
            "baseSha": registered_base,
            "moduleIds": ["MOD-GOV"],
            "exclusivePaths": ["scripts/registered.py"],
        }]}))
        self.write(root, GUARDS.LEDGER, '{"records": []}')
        self.write(root, GUARDS.OWNERSHIP, '{"modules": [{"id": "MOD-GOV", "ownedPaths": ["scripts/**"]}]}')
        self.write(root, "specs/tasks/OPS-100.md", "---\nid: OPS-100\nstatus: review\n---\n")
        return self.commit(root, "reviewed")

    def run_active_guard(self, root, branch):
        return subprocess.run(
            [sys.executable, SCRIPT_PATH, "--repo-root", root, "--base-ref", "main",
             "--task", "OPS-100", "--branch-name", branch],
            capture_output=True, text=True,
        )

    def test_active_metadata_and_tests_allow_stale_registered_base_after_peer_lands(self):
        with tempfile.TemporaryDirectory() as root:
            review = self.active_foundation(root)
            self.git(root, "checkout", "-b", "feat/OPS-101-peer")
            self.write(root, "backend/peer.py", "# independent implementation\n")
            self.commit(root, "OPS-101 implements its feature")
            self.git(root, "checkout", "main")
            self.git(root, "merge", "--no-ff", "-m",
                     "Merge pull request #101 from owner/feat/OPS-101-peer", "feat/OPS-101-peer")
            self.git(root, "checkout", "-b", "chore/OPS-100-review", review)
            for path in ("AGENTS.md", "specs/notes.md", "evidence/OPS-100/note.md",
                         "tests/governance/test_new.py"):
                self.write(root, path, "review material\n")
            self.commit(root, "Add review material")
            result = self.run_active_guard(root, "chore/OPS-100-review")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_active_task_message_attributes_business_edits_even_after_revert(self):
        with tempfile.TemporaryDirectory() as root:
            self.active_foundation(root)
            self.git(root, "checkout", "-b", "fix/governance")
            self.write(root, "backend/unregistered.py", "# out of scope\n")
            commit = self.commit(root, "Follow-up\n\nRefs OPS-100")
            self.git(root, "revert", "--no-edit", commit)
            result = self.run_active_guard(root, "fix/governance")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("outside its registered scope: ['backend/unregistered.py']", result.stdout)

    def test_active_branch_attributes_reverted_edits_on_its_merged_topic(self):
        with tempfile.TemporaryDirectory() as root:
            self.active_foundation(root)
            self.git(root, "checkout", "-b", "review-topic")
            self.write(root, "backend/unregistered.py", "# out of scope\n")
            commit = self.commit(root, "Prototype")
            self.git(root, "revert", "--no-edit", commit)
            self.git(root, "checkout", "-b", "chore/OPS-100-review", "main")
            self.git(root, "merge", "--no-ff", "review-topic")
            result = self.run_active_guard(root, "chore/OPS-100-review")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("outside its registered scope: ['backend/unregistered.py']", result.stdout)

    def test_active_implementation_rejects_stale_base_even_with_review_material(self):
        with tempfile.TemporaryDirectory() as root:
            self.active_foundation(root)
            self.git(root, "checkout", "-b", "chore/OPS-100-review")
            self.write(root, "tests/governance/test_new.py", "# companion test\n")
            self.write(root, "scripts/registered.py", "# another implementation change\n")
            self.commit(root, "Update implementation")
            result = self.run_active_guard(root, "chore/OPS-100-review")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("baseSha must equal audited target base", result.stdout)
            self.assertNotIn("outside its registered scope", result.stdout)

    def test_completed_spec_must_bind_own_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            self.write(
                root,
                "specs/tasks/GZ-004.md",
                "---\nid: GZ-004\nstatus: completed\n"
                "evidencePath: evidence/GZ-999\n"
                "handoffPath: evidence/GZ-999/handoff.md\n---\n",
            )
            errors = []
            GUARDS.validate_completed_spec_binding(
                root, "GZ-004", {"tasks": []}, errors
            )
            self.assertTrue(any("evidencePath must be evidence/GZ-004" in e for e in errors))
            self.assertTrue(any("handoffPath must be evidence/GZ-004/handoff.md" in e for e in errors))

    def test_cancellation_requires_structured_fresh_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            errors = []
            GUARDS.validate_cancellation_evidence(
                root, "GZ-004", "in_progress", set(), errors
            )
            self.assertTrue(any("must refresh" in error for error in errors))
            relative = "evidence/GZ-004/cancellation.md"
            self.write(
                root,
                relative,
                "Task: GZ-004\n"
                "Transition: in_progress -> cancelled\n"
                "Reason: dependency removed\n"
                "Retained Artifacts: design notes\n"
                "Validation: PASS\n",
            )
            errors = []
            GUARDS.validate_cancellation_evidence(
                root, "GZ-004", "in_progress", {relative}, errors
            )
            self.assertEqual(errors, [])

    def write_completion_evidence(self, root, task_id, merge_sha, structured=True):
        self.write(
            root,
            f"evidence/{task_id}/summary.md",
            f"# Summary\nTask: {task_id}\nMerge: {merge_sha}\n"
            + ("Status: COMPLETED\n" if structured else "completion\n"),
        )
        self.write(
            root,
            f"evidence/{task_id}/commands.txt",
            f"Task: {task_id}\nMerge: {merge_sha}\n"
            + (
                "command: make verify\nexit code: 0\nresult: PASS\n"
                if structured
                else "completion\n"
            ),
        )
        self.write(
            root,
            f"evidence/{task_id}/test-results/README.md",
            f"# Tests\nTask: {task_id}\nMerge: {merge_sha}\n"
            + ("Result: PASS\n" if structured else "completion\n"),
        )
        self.write(
            root,
            f"evidence/{task_id}/handoff.md",
            f"# Handoff\nTask: {task_id}\nMerge: {merge_sha}\n"
            + ("Status: COMPLETED\n" if structured else "completion\n"),
        )

    def test_completion_requires_structured_results(self):
        with tempfile.TemporaryDirectory() as root:
            merge_sha = "c" * 40
            self.write_completion_evidence(root, "GZ-004", merge_sha, structured=False)
            paths = {
                "evidence/GZ-004/summary.md",
                "evidence/GZ-004/commands.txt",
                "evidence/GZ-004/test-results/README.md",
                "evidence/GZ-004/handoff.md",
            }
            errors = []
            GUARDS.validate_structured_completion_evidence(
                root, "GZ-004", merge_sha, paths, errors
            )
            self.assertTrue(any("no executed command" in error for error in errors))
            self.assertTrue(any("no successful exit code" in error for error in errors))
            self.assertTrue(any("no explicit PASS" in error for error in errors))

    def test_structured_completion_results_pass(self):
        with tempfile.TemporaryDirectory() as root:
            merge_sha = "c" * 40
            self.write_completion_evidence(root, "GZ-004", merge_sha, structured=True)
            paths = {
                "evidence/GZ-004/summary.md",
                "evidence/GZ-004/commands.txt",
                "evidence/GZ-004/test-results/README.md",
                "evidence/GZ-004/handoff.md",
            }
            errors = []
            GUARDS.validate_structured_completion_evidence(
                root, "GZ-004", merge_sha, paths, errors
            )
            self.assertEqual(errors, [])

    def test_lifecycle_guard_is_mandatory_in_workflow_and_make(self):
        with open(WORKFLOW, "r", encoding="utf-8") as handle:
            workflow = handle.read()
        with open(MAKEFILE, "r", encoding="utf-8") as handle:
            makefile = handle.read()
        self.assertGreaterEqual(
            workflow.count("python scripts/check-program-lifecycle-guards.py"), 2
        )
        self.assertIn("github.event.before", workflow)
        self.assertIn("scripts/check-program-lifecycle-guards.py", makefile)
        self.assertIn("@set -e;", makefile)


if __name__ == "__main__":
    unittest.main()

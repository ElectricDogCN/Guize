import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


RECORDER = Path(__file__).with_name("record_openlist_assessment.py")
EVIDENCE = "evidence/POC-006/"


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class OpenListAssessmentRecorderTest(unittest.TestCase):
    def test_assigned_reviewer_and_unchanged_sources(self):
        with tempfile.TemporaryDirectory(prefix="poc006-assessment-") as temporary:
            root = Path(temporary).resolve()
            evidence = root / EVIDENCE
            evidence.mkdir(parents=True)
            source = b"Synthetic documentation\n"
            (evidence / "source.txt").write_bytes(source)
            document = {"documentId": "fixture", "immutableId": "test-v1",
                        "sourceURI": "https://example.invalid/fixture", "ref": EVIDENCE + "source.txt",
                        "sha256": digest(source)}
            policy = {
                "scope": "GENERIC_OPENLIST_SANDBOX",
                "assessmentExecution": {"rubricVersion": "test-v1", "reviewerId": "test-reviewer",
                                        "evaluatorBuild": "test-build"},
                "context": {
                    "configurationRef": EVIDENCE + "configuration.json",
                    "acceptanceProfile": {"id": "local-v1"},
                    "subjectVersion": "OpenList v4.2.6",
                    "inputSamples": [{"id": "sample", "immutableId": digest(source), "checksum": digest(source)}],
                    "sourceId": "synthetic-source",
                    "sandboxId": "synthetic-sandbox",
                    "endpointURL": "http://127.0.0.1:15626/api/fs/list",
                },
                "criteria": [{"criterionId": "api", "documentation": [document], "weight": 1}],
            }
            policy_bytes = json.dumps(policy).encode()
            (evidence / "policy.json").write_bytes(policy_bytes)
            judgment = {"criterionId": "api", "disposition": "limited",
                        "rationale": "Synthetic assessment for a fixture."}
            decision = {"reviewerId": "test-reviewer", "policySha256": digest(policy_bytes), "judgments": [judgment]}
            (evidence / "decision.json").write_text(json.dumps(decision), encoding="utf-8")

            def record(reviewer, destination):
                return subprocess.run(
                    [sys.executable, str(RECORDER), "--policy", EVIDENCE + "policy.json",
                     "--policy-sha256", digest(policy_bytes), "--decision", EVIDENCE + "decision.json",
                     "--criterion", "api", "--rubric", "test-v1", "--reviewer", reviewer,
                     "--stdout", EVIDENCE + destination, "--document", EVIDENCE + "source.txt"],
                    cwd=root, capture_output=True, check=False, timeout=10,
                )

            result = record("test-reviewer", "assessment.json")
            self.assertEqual(result.returncode, 0, result.stderr)
            output = (evidence / "assessment.json").read_bytes()
            observed = json.loads(output)
            self.assertEqual(observed["documents"], [document])
            self.assertEqual(observed["context"]["criterionId"], "api")
            self.assertEqual(observed["disposition"], judgment["disposition"])
            validate = runpy.run_path(str(RECORDER.resolve().parents[2] / "specs/poc/check_program.py"))
            self.assertIsNotNone(validate["utc"](observed["observedAt"]))

            self.assertNotEqual(record("test-reviewer", "assessment.json").returncode, 0)
            self.assertEqual((evidence / "assessment.json").read_bytes(), output)
            self.assertNotEqual(record("other-reviewer", "wrong-reviewer.json").returncode, 0)
            self.assertFalse((evidence / "wrong-reviewer.json").exists())

            (evidence / "source.txt").write_bytes(b"Changed documentation\n")
            self.assertNotEqual(record("test-reviewer", "changed-source.json").returncode, 0)
            self.assertFalse((evidence / "changed-source.json").exists())


if __name__ == "__main__":
    unittest.main()

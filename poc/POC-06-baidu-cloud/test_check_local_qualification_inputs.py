from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest

from check_local_qualification_inputs import check


REPO = Path(__file__).resolve().parents[2]
SLOT = "evidence/POC-006/profiles/local-v1/v1/attempt-001"
PROFILE = f"{SLOT}/profile.json"
RESOURCE = f"{SLOT}/resource.json"
DOMAIN = f"{SLOT}/domain.json"
SOURCE = {"commit": "1" * 40, "tree": "2" * 40}


class QualificationPreflightTest(unittest.TestCase):
    def test_checks_approval_context_and_document_integrity_before_start(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("specs/poc/check_program.py", "specs/poc/program.schema.yaml",
                         "specs/poc/plans/POC-006.yaml", "specs/tasks/POC-006.md"):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / name, target)
            (root / SLOT).mkdir(parents=True)
            checker = runpy.run_path(str(root / "specs/poc/check_program.py"))
            plan = checker["load"](root / "specs/poc/plans/POC-006.yaml")
            route = checker["execution_route"](plan, "local-v1")
            now = datetime.now(timezone.utc)
            approved = (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
            start = (now + timedelta(minutes=2)).isoformat().replace("+00:00", "Z")
            reviewer = checker["task_frontmatter"](root, "POC-006", [])["reviewer"]
            identity = {"schemaVersion": 2, "pocId": "POC-06", "taskId": "POC-006",
                        "acceptanceProfile": checker["profile_identity"]("local-v1")}
            scope = "GENERIC_OPENLIST_SANDBOX"
            environment = dict.fromkeys(route["captureBeforeExecution"], "synthetic fixture")
            environment["source_validation_scope"] = scope
            environment["injected_failure_matrix"] = {"schemaVersion": 1, "scope": "LOCAL_FULL_V1", "cases": [
                {"caseId": fault, "fault": fault, "parameters": {"attempts": 1}, "observation": "exercised",
                 "rawOutputRef": f"{SLOT}/future-fault-observation.json"}
                for fault in ("http_429", "http_5xx", "network_disconnect", "auth_expired")
            ]}
            profile = {**identity, "resourceIds": sorted(route["resourceIds"]),
                       "measurementIds": sorted(item["id"] for item in route["protocol"]["measurements"]),
                       "testedSource": SOURCE, "numericDomainReviewRefs": {"maintainability": DOMAIN},
                       "approvedBy": reviewer, "decision": "approved", "approvedAt": approved,
                       "sourceValidationScope": scope,
                       "capturedSettings": {"injected_failure_matrix": environment["injected_failure_matrix"]}}
            scale = f"{SLOT}/scale.json"
            domain = {**identity, "kind": "measurement_domain_review", "measurementId": "maintainability",
                      "unit": "ordinal", "environmentCaptured": environment, "definitionRef": scale,
                      "decision": "approved", "reviewer": reviewer, "approvedAt": approved,
                      "domain": {"mode": "bounded", "minimum": 0, "maximum": 1, "integral": False}}

            def save(ref, value):
                (root / ref).write_text(json.dumps(value), encoding="utf-8")

            save(PROFILE, profile)
            save(DOMAIN, domain)
            save(scale, {"kind": "synthetic scale"})
            criteria = []
            for criterion in ("api", "sdk", "versioning", "support"):
                ref = f"{SLOT}/{criterion}.txt"
                content = f"Synthetic documentation for {criterion}.\n".encode()
                (root / ref).write_bytes(content)
                criteria.append({"criterionId": criterion, "weight": 1, "documentation": [{
                    "documentId": criterion, "immutableId": f"fixture-{criterion}",
                    "sourceURI": f"https://example.invalid/{criterion}", "ref": ref,
                    "sha256": "sha256:" + sha256(content).hexdigest(),
                }]})
            listing = {"sourceId": "source", "sandboxId": "sandbox",
                       "subjectVersion": checker["compliance_subject_version"](plan, {"environmentCaptured": {
                           **environment, "acceptanceProfile": identity["acceptanceProfile"]}}),
                       "endpointURL": "http://127.0.0.1:8000/api/fs/list", "listingPath": "/fixture",
                       "pageSize": 1, "transportCommandArgs": ["python3"], "transportToolBuild": "fixture",
                       "transportInputSpan": {"sampleId": "sample", "byteOffset": 0, "byteCount": 1},
                       "objects": [{"objectId": "object", "versionId": "v1", "name": "example", "kind": "directory",
                                    "listingMetadata": {"modified": approved, "size": 0, "hashinfo": "null"}}],
                       "minimumListingRuns": 2, "criteria": criteria,
                       "gradeValues": {"available": 1, "limited": 0.5, "unavailable": 0},
                       "assessmentExecution": {"evaluatorBuild": "fixture", "reviewerId": reviewer,
                                               "rubricVersion": "v1", "commandArgs": ["python3"]}}
            save(RESOURCE, {"configuration": {"localSourceListingPolicy": listing}})

            def run(planned_environment=environment, source=SOURCE):
                return check(root, SLOT, PROFILE, RESOURCE, planned_environment, start, source)

            self.assertEqual(run(), {"profile": "local-v1", "checkedEnvironmentFields": 14,
                                     "checkedSourceDocuments": 4, "formalQualification": False})
            with self.assertRaisesRegex(ValueError, "exact checkout"):
                run(source={**SOURCE, "tree": "3" * 40})
            with self.assertRaisesRegex(ValueError, "must bind the exact POC"):
                run(planned_environment={**environment, "runtime": "changed"})
            with self.assertRaisesRegex(ValueError, "concrete values"):
                run(planned_environment={**environment, "tool_versions": {"python": "TBD"}})
            save(DOMAIN, {**domain, "approvedAt": start})
            with self.assertRaisesRegex(ValueError, "approval"):
                run()
            save(DOMAIN, domain)
            (root / SLOT / "sdk.txt").write_text("Changed documentation.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest differs for sdk"):
                run()
            detected = b'{"password": "synthetic test fixture"}\n'
            (root / SLOT / "sdk.txt").write_bytes(detected)
            criteria[1]["documentation"][0]["sha256"] = "sha256:" + sha256(detected).hexdigest()
            save(RESOURCE, {"configuration": {"localSourceListingPolicy": listing}})
            with self.assertRaisesRegex(ValueError, "scanner flagged document sdk"):
                run()


if __name__ == "__main__":
    unittest.main()

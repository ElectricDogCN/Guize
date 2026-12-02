"""Record an independently assessed OpenList criterion against fixed sources."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path


CRITERIA = ("api", "sdk", "versioning", "support")
GRADES = ("available", "limited", "unavailable")
MAX_DOCUMENT_BYTES = 1024 * 1024
SCOPE = "GENERIC_OPENLIST_SANDBOX"
CONTEXT_FIELDS = {"configurationRef", "acceptanceProfile", "subjectVersion", "inputSamples",
                  "sourceId", "sandboxId", "endpointURL"}


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def evidence_path(root, ref):
    relative = Path(ref)
    if relative.is_absolute() or relative.as_posix() != ref or ".." in relative.parts:
        raise ValueError(f"Expected a repository-relative evidence file: {ref}")
    path = (root / relative).resolve()
    if not path.is_relative_to(root / "evidence" / "POC-006"):
        raise ValueError(f"Expected a POC-006 evidence file: {ref}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--policy-sha256", required=True)
    parser.add_argument("--decision", required=True)
    parser.add_argument("--criterion", required=True, choices=CRITERIA)
    parser.add_argument("--rubric", required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--stdout", required=True)
    parser.add_argument("--document", required=True, action="append")
    args = parser.parse_args()
    root = Path.cwd().resolve()

    try:
        raw = evidence_path(root, args.policy).read_bytes()
        if digest(raw) != args.policy_sha256:
            raise ValueError("The approved policy bytes have changed")
        policy = json.loads(raw)
        assessment = policy["assessmentExecution"]
        if (policy["scope"], assessment["rubricVersion"], assessment["reviewerId"]) != (SCOPE, args.rubric, args.reviewer):
            raise ValueError("The scope, rubric or assigned reviewer differs from the policy")
        context = policy["context"]
        if not isinstance(context, dict) or set(context) != CONTEXT_FIELDS:
            raise ValueError("The assessment context must identify the fixed profile, source and sample inputs")
        matching = [criterion for criterion in policy["criteria"] if criterion["criterionId"] == args.criterion]
        if len(matching) != 1:
            raise ValueError("The approved policy must name exactly one matching criterion")
        documentation = matching[0]["documentation"]
        refs = [document["ref"] for document in documentation]
        if not 1 <= len(refs) <= 32 or refs != args.document or len(refs) != len(set(refs)):
            raise ValueError("Use the exact, distinct approved document references in order")
        for document in documentation:
            with evidence_path(root, document["ref"]).open("rb") as source:
                data = source.read(MAX_DOCUMENT_BYTES + 1)
            if not 0 < len(data) <= MAX_DOCUMENT_BYTES or digest(data) != document["sha256"]:
                raise ValueError("A source document is missing, too large or has changed")

        decision = json.loads(evidence_path(root, args.decision).read_bytes())
        if (decision["reviewerId"], decision["policySha256"]) != (args.reviewer, args.policy_sha256):
            raise ValueError("The assigned review decision must bind the approved policy")
        judgments = [row for row in decision["judgments"] if row["criterionId"] == args.criterion]
        if len(judgments) != 1:
            raise ValueError("The review decision must contain exactly one judgment for this criterion")
        judgment = judgments[0]
        rationale = judgment["rationale"]
        if judgment["disposition"] not in GRADES or not isinstance(rationale, str) or not rationale.strip():
            raise ValueError("The review decision needs a supported grade and an evidence rationale")
        result = {
            "schemaVersion": 1,
            "kind": "native_local_source_assessment_output",
            "context": {**context, "criterionId": args.criterion},
            "documents": documentation,
            "evaluatorBuild": assessment["evaluatorBuild"],
            "reviewerId": args.reviewer,
            "rubricVersion": args.rubric,
            "disposition": judgment["disposition"],
            "rationale": rationale,
            "observedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        with evidence_path(root, args.stdout).open("x", encoding="utf-8", newline="\n") as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
            output.write("\n")
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

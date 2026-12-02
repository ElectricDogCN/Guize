"""Check the fixed OpenList qualification inputs before the local trial starts."""

from argparse import ArgumentParser
from datetime import datetime, timezone
import json
from pathlib import Path
import runpy
import subprocess


def check(root, slot, profile_ref, resource_ref, environment, start, source):
    policy_dir = root / "specs/poc"
    canonical = runpy.run_path(str(policy_dir / "check_program.py"))
    load = canonical["load"]
    ref = canonical["existing_ref"]
    utc = canonical["utc"]
    finite = canonical["ai_finite"]
    definitions = load(policy_dir / "program.schema.yaml")["$defs"]
    plan = load(policy_dir / "plans/POC-006.yaml")
    route = canonical["execution_route"](plan, "local-v1")
    identity = canonical["profile_identity"]("local-v1")
    prefix = f"{plan['evidencePath']}/profiles/local-v1/v1/"
    if not slot.startswith(prefix) or not slot[len(prefix):].startswith("attempt-") or "/" in slot[len(prefix):]:
        raise ValueError("Use a single local-v1 attempt directory")
    now = datetime.now(timezone.utc)
    window_start = utc(start)
    if window_start is None or window_start <= now:
        raise ValueError("Use a future UTC execution start")
    if not isinstance(environment, dict) or set(environment) != set(route["captureBeforeExecution"]):
        raise ValueError("Supply exactly the environment fields required before execution")
    if not all(canonical["recorded"](value) for value in environment.values()):
        raise ValueError("Required environment fields must have concrete values")

    errors = []
    task = canonical["task_frontmatter"](root, plan["taskId"], errors)
    reviewer = task.get("reviewer") if task else None
    if not reviewer or reviewer == task.get("implementer"):
        raise ValueError("The Task Spec must name an independent reviewer")

    def require_valid(reason):
        if errors:
            raise ValueError(reason)

    def schema(value, name):
        canonical["validate_schema"](value, definitions[name], name, errors)
        require_valid(f"Invalid {name} structure")

    def check_approval(record, actor):
        approved_at = utc(record.get("approvedAt"))
        if (record.get("decision") != "approved" or record.get(actor) != reviewer
                or approved_at is None or approved_at > now or approved_at > window_start):
            raise ValueError("A pre-run approval from the assigned Task reviewer is required")

    execution = {"environmentCaptured": {**environment, "acceptanceProfile": identity,
                                          "acceptanceProfileConfigurationRef": profile_ref}}
    _, profile = canonical["validate_execution_profile"](root, plan, execution, errors, slot)
    require_valid("Profile configuration must bind the exact selected task and profile")
    schema(profile, "profileConfiguration")
    check_approval(profile, "approvedBy")
    if profile["testedSource"] != source:
        raise ValueError("Approved profile must bind the exact checkout commit and tree")
    matrix = environment["injected_failure_matrix"]
    schema(matrix, "localFailureCapture")
    if profile["capturedSettings"] != {"injected_failure_matrix": matrix}:
        raise ValueError("The approved failure settings differ from the planned environment")
    cases = matrix["cases"]
    if len({case["caseId"] for case in cases}) != len(cases) or not {
        "http_429", "http_5xx", "network_disconnect", "auth_expired"
    } <= {case["fault"] for case in cases}:
        raise ValueError("The approved failure matrix must cover the required cases with distinct IDs")

    known_units = canonical["NONNEGATIVE_UNITS"] | {"boolean", "percent", "ratio", "celsius"}
    domains = {row["id"]: row["unit"] for row in route["protocol"]["measurements"] if row["unit"] not in known_units}
    refs = profile["numericDomainReviewRefs"]
    if set(refs) != set(domains) or domains != {"maintainability": "ordinal"}:
        raise ValueError("Use the current POC-006 measurement domain definition")
    domain = canonical["qualified_record"](root, refs["maintainability"], slot, definitions["measurementDomainReview"],
                                          {"pocId": plan["pocId"], "taskId": plan["taskId"],
                                           "acceptanceProfile": identity, "measurementId": "maintainability",
                                           "unit": "ordinal", "environmentCaptured": environment},
                                          "maintainability domain", errors)
    require_valid("Domain approval must bind the exact POC, measurement and planned environment and be recorded before execution")
    check_approval(domain, "reviewer")
    scale = ref(root, domain["definitionRef"], slot)
    resource = ref(root, resource_ref, slot)
    if scale is None or resource is None:
        raise ValueError("The domain definition and resource settings must be inside the selected slot")
    listing = load(resource)["configuration"]["localSourceListingPolicy"]
    schema(listing, "localSourceListingPolicy")
    if (listing["assessmentExecution"]["reviewerId"] != reviewer
            or listing["subjectVersion"] != canonical["compliance_subject_version"](plan, execution)):
        raise ValueError("Document assessment must bind the assigned reviewer and planned OpenList version")
    ratings = listing["gradeValues"].values()
    bounds = domain["domain"]
    lower, upper = bounds["minimum"], bounds["maximum"]
    if (bounds["mode"] != "bounded" or not finite(lower) or not finite(upper)
            or not all(finite(value) and lower <= value <= upper for value in ratings)
            or (bounds["integral"] and any(value != int(value) for value in ratings))):
        raise ValueError("The approved domain must cover the fixed rubric grades")
    criteria = listing["criteria"]
    if len(criteria) != 4 or {criterion["criterionId"] for criterion in criteria} != {"api", "sdk", "versioning", "support"}:
        raise ValueError("The assessment must bind all four documentary criteria")

    cache = {}
    for criterion in criteria:
        documents = criterion["documentation"]
        if len({doc["documentId"] for doc in documents}) != len(documents) or not finite(criterion["weight"]):
            raise ValueError("Document identities and assessment weights must be valid")
        for document in documents:
            path = ref(root, document["ref"], slot)
            if path is None:
                raise ValueError("A fixed source document is missing from the selected slot")
            if not 0 < path.stat().st_size <= 1048576:
                raise ValueError("A fixed source document is empty or exceeds the evidence size limit")
            observation = canonical["inspect_artifact"](path, cache)
            if observation["sha256"] != document["sha256"]:
                raise ValueError(f"Document digest differs for {criterion['criterionId']}")
            if observation["credential"]:
                raise ValueError(f"Evidence scanner flagged document {criterion['criterionId']}")
    return {"profile": identity["id"], "checkedEnvironmentFields": len(environment),
            "checkedSourceDocuments": len(cache), "formalQualification": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--slot", required=True)
    parser.add_argument("--profile-configuration", required=True)
    parser.add_argument("--resource", required=True)
    parser.add_argument("--environment", type=Path, required=True)
    parser.add_argument("--start-at", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    try:
        commit, tree = subprocess.check_output(["git", "show", "-s", "--format=%H %T", "HEAD"], cwd=root, text=True).split()
        environment = json.loads(args.environment.read_bytes())
        print(json.dumps(check(root, args.slot, args.profile_configuration, args.resource, environment,
                               args.start_at, {"commit": commit, "tree": tree})))
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

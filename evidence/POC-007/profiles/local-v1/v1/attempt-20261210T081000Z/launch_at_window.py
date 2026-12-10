"""Wait for the signed UTC window, then invoke the exact reviewed command."""

import subprocess
import time

from run_window import ATTEMPT, ROOT, START, END, REVIEWER, now, read, sha, utc, write


def verify_signed_material():
    signoff = read(ATTEMPT / "preflight-signoff.json")
    proposal_path = ATTEMPT / "preflight-proposal.json"
    if (signoff["reviewer"] != REVIEWER or signoff["decision"] != "approved"
            or signoff["proposalSha256"] != sha(proposal_path) or utc(signoff["approvedAt"]) > now()):
        raise ValueError("Invalid independent approval")
    expected = {"profile-configuration.json", "res-local-access-path.json",
                "res-openlist-local.json", "sample-approval.json"}
    records = signoff["approvedRecords"]
    if len(records) != len(expected):
        raise ValueError("Approval must bind all four required records")
    for record in records:
        path = ROOT / record["path"]
        if (path.parent != ATTEMPT or path.name not in expected or path.stat().st_size != record["byteCount"]
                or sha(path) != record["sha256"]):
            raise ValueError("An independently approved record differs from the retained bytes")
        expected.remove(path.name)
    return read(proposal_path)


def main():
    verify_signed_material()
    while now() < utc(START):
        time.sleep(max(0, min(5, (utc(START) - now()).total_seconds())))
    proposal = verify_signed_material()
    started = now()
    if not utc(START) <= started < utc(END):
        raise RuntimeError("Cannot start outside the owner-approved UTC window")
    print(f"Starting the signed collection at {started.isoformat()}", flush=True)
    with ((ATTEMPT / "launcher.stdout").open("xb") as stdout,
          (ATTEMPT / "launcher.stderr").open("xb") as stderr):
        command = subprocess.run(proposal["launchArgv"], cwd=ROOT, stdout=stdout, stderr=stderr)
    finished = now()
    write(ATTEMPT / "launch-execution.json", {
        "startedAt": started, "finishedAt": finished, "commandArgs": proposal["launchArgv"],
        "exitCode": command.returncode,
    })
    print("Exit Code:", command.returncode, flush=True)
    if finished > utc(END):
        raise RuntimeError("The formal collection finished outside the approved window")
    raise SystemExit(command.returncode)


if __name__ == "__main__":
    main()
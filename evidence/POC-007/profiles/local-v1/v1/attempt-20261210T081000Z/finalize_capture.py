"""Assemble unmodified collector output and add supplemental raw artifact bindings."""

from pathlib import Path
import shlex
import subprocess
import sys

from run_window import ATTEMPT, ROOT, read, sha, write, utc, START, END

def ref(file):
    return file.relative_to(ROOT).as_posix()

def artifact(file, kind):
    return {
        "ref": ref(file), "artifactType": kind,
        "byteCount": file.stat().st_size, "sha256": "sha256:" + sha(file),
    }

def main():
    capture = ATTEMPT / "capture"
    proposal = read(ATTEMPT / "preflight-proposal.json")
    result = read(capture / "access-replay.json")
    cleanup = read(ATTEMPT / "runtime-cleanup.json")
    if (cleanup["openListProcessPresent"] or cleanup["remainingListeners"] or cleanup["runtimeDirectoryPresent"]
            or cleanup["collectorExitCode"] != 0
            or cleanup["supplementalCases"] != ["multipart-range", "if-range-miss"]):
        raise ValueError("The collection or its cleanup did not finish")
    stamps = [utc(cleanup["startedAt"]), utc(result["startedAt"]), utc(result["finishedAt"]),
              utc(cleanup["finishedAt"])]
    if stamps != sorted(stamps) or not (utc(START) <= stamps[0] < stamps[-1] <= utc(END)):
        raise ValueError("The complete collection and cleanup must fit inside the approved window")
    context = read(ATTEMPT / "transport-context.json")
    document = {
        "schemaVersion": 1, "pocId": "POC-07", "taskId": "POC-007",
        "evidencePath": "evidence/POC-007", "executor": "/root",
        "resources": [
            {"id": "RES-LOCAL-ACCESS-PATH", "configurationRef": context["configurationRef"], "bookingRef": None},
            {"id": "RES-OPENLIST-LOCAL", "configurationRef": ref(ATTEMPT / "res-openlist-local.json"),
             "bookingRef": None},
        ],
        "environmentCaptured": {
            **proposal["environment"], "acceptanceProfile": proposal["profile"],
            "acceptanceProfileConfigurationRef": context["pathConfigurationRef"],
            "testedSource": {k: proposal["source"][k] for k in ("commit", "tree")},
            "local_tls_path_configuration": proposal["localTls"],
            "inputSampleArtifacts": [{
                "sampleId": row["id"], "immutableId": row["immutableId"], "inputArtifactRef": row["ref"],
                "byteCount": row["byteCount"], "sha256": row["checksum"],
            } for row in proposal["samples"][:1]],
        },
        "commands": [{
            "command": shlex.join(proposal["collectorArgv"]), "expectedExitCodes": [0],
            "exitCode": cleanup["collectorExitCode"], "outputRef": ref(capture / "access-replay.json"),
        }],
        "rawOutputRefs": [], "samples": [
            row | {"approved": True, "approvalRef": ref(ATTEMPT / "sample-approval.json")}
            for row in context["inputSamples"]
        ],
        "measurements": [], "provenance": {}, "complianceReviews": [],
        "notes": "One approved synthetic loopback collection. Supplemental Range and If-Range, "
                 "process memory and resource cleanup receipts are bound in the raw artifact inventory.",
    }
    command_input = ROOT.parent / "execution-metadata.json"
    command_output = ROOT.parent / "stock-execution.json"
    write(command_input, document)
    assembler = ROOT / "poc/POC-07-public-network/assemble_access_execution.py"
    subprocess.run([sys.executable, "-B", assembler, ref(capture), command_input, command_output],
                   cwd=ROOT, check=True)
    document = read(command_output)
    extra = {
        "collector.stdout": "command_output", "collector.stderr": "command_output",
        "launcher.stdout": "command_output", "launcher.stderr": "command_output",
        "launch-execution.json": "command_output",
        "collector-rss.txt": "command_output", "service-start.json": "scope_observation",
        "source-rss.json": "scope_observation", "runtime-cleanup.json": "scope_observation",
        "supplemental/multipart-range.json": "measurement_output",
        "supplemental/if-range-miss.json": "measurement_output",
        "supplemental/capture/playback/multipart-range.http": "produced_media",
        "supplemental/capture/playback/full.http": "produced_media",
    }
    for filename, kind in extra.items():
        record = artifact(ATTEMPT / filename, kind)
        document["rawOutputRefs"].append(record["ref"])
        document["environmentCaptured"]["rawExecutionArtifacts"].append(record)
    write(ATTEMPT / "execution.json", document)
    print("Assembled", len(document["measurements"]), "configured measurements")
    print("Bound", len(document["rawOutputRefs"]), "raw result artifacts")

if __name__ == "__main__":
    main()
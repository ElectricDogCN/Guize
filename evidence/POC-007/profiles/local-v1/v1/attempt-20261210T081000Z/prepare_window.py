"""Prepare the exact files and proposed approval inputs for round 64."""

import json
import os
import platform
from pathlib import Path
import shutil
import ssl
import subprocess

from run_window import ATTEMPT, ROOT, CONTROL, START, END, PORTS, SOURCE, PACKAGE, BINARY, MEDIA, WORKER, sha, write

SOURCE_ARCHIVE = Path("/mnt/c/Users/13997/.codex/poc007-r64-9d7c9e6d-source.tar")
OLD_ASSETS = Path("/mnt/c/Users/13997/.codex/guize-poc007-recovery")
ARCHIVE = OLD_ASSETS / "openlist-v4.2.6-linux-amd64-official.tar.gz"
SOURCE_SAMPLE = Path("/mnt/c/Users/13997/.codex/guize-poc007-recovery-lfs/objects/9a/30") / MEDIA
WORKER_SAMPLE = Path("/mnt/d/Guize-Lab/poc007-formal-86019306-private/output.bin")

def run(*argv):
    return subprocess.check_output(argv, text=True).strip()

def main():
    os.umask(0o077)
    CONTROL.mkdir(mode=0o700)
    ROOT.mkdir()
    subprocess.run(["tar", "-xf", SOURCE_ARCHIVE, "-C", ROOT], check=True)
    ATTEMPT.mkdir(parents=True)
    inputs = ATTEMPT / "inputs"
    inputs.mkdir()
    native_assets = (
        (ARCHIVE, CONTROL / "openlist.tar.gz", 49845443, PACKAGE),
        (OLD_ASSETS / "openlist-linux-v4.2.6/openlist", CONTROL / "openlist", 142283015, BINARY),
        (SOURCE_SAMPLE, inputs / "base.bin", 67108864, MEDIA),
        (WORKER_SAMPLE, inputs / "output.bin", 42, WORKER),
    )
    for original, target, size, digest in native_assets:
        shutil.copyfile(original, target)
        if target.stat().st_size != size or sha(target) != digest:
            raise ValueError(f"Unexpected approved bytes for {target.name}")
    (CONTROL / "openlist").chmod(0o500)
    cert = ATTEMPT / "localhost.pem"
    key = CONTROL / "localhost-key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-nodes", "-days", "2",
         "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
         "-keyout", key, "-out", cert],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    key.chmod(0o400)
    leaf = run("openssl", "x509", "-in", cert, "-noout", "-fingerprint", "-sha256").split("=")[-1]
    leaf = "sha256:" + leaf.replace(":", "").lower()
    timing = {"grantValidFrom": START, "grantValidUntil": END, "expiredAt": "2026-12-10T08:09:00Z"}
    profile = {"id": "local-v1", "version": 1, "bindingRevision": 1, "scope": "LOCAL_FULL_V1"}
    origin_port, playback_port, resource_port = PORTS
    origins = [f"http://127.0.0.1:{origin_port}", f"https://localhost:{playback_port}",
               f"http://127.0.0.1:{resource_port}"]
    openlist, entry, resource = origins
    observer = ROOT / "poc/POC-07-public-network/native_access_capture.py"
    base_argv = ["/usr/bin/python3", "-B", str(observer)]
    command_info = {"observerBuild": "sha256:" + sha(observer), "commandArgs": base_argv}
    def ref(path):
        return Path(path).relative_to(ROOT).as_posix()
    transport = {
        **command_info, "maximumResponseCaptureBytes": 68_157_440,
        "peers": [{"origin": url, "addresses": ["127.0.0.1"]} for url in origins],
        "tlsPolicy": {
            "trustStoreBuild": ssl.OPENSSL_VERSION, "trustStoreRef": ref(cert),
            "trustStoreSha256": "sha256:" + sha(cert), "trustAnchorSha256": leaf,
            "approvedProtocols": ["TLSv1.3"], "approvedCiphers": ["TLS_AES_256_GCM_SHA384"],
        },
    }
    source = {"id": "SAMPLE-RANGE-LARGEFILE", "immutableId": "guize-fresh-de8ad3f-v1-base-64m",
              "checksum": "sha256:" + MEDIA}
    subject = "Python " + platform.python_version() + "; " + ssl.OPENSSL_VERSION + "; " + run("git", "--version")
    policy = {
        **timing, "assetId": "poc007-synthetic-media", "sourceVersion": source["checksum"],
        "aclVersion": "poc007-local-fixture-v1", "authorizedUserId": "sample-owner",
        "deniedUserId": "other-sample-user", "authorizedGrantId": "current",
        "deniedGrantId": "current", "expiredGrantId": "expired",
        "protectedCacheKey": f"synthetic.bin@{MEDIA}/bytes=1024-131107",
        "maximumBufferedBytes": 65536, "rateLimit": {"maximumRequests": 4, "windowSeconds": 1.25},
        "paths": {"range": entry + "/synthetic.bin", "stream": entry + "/synthetic.bin",
                  "source": openlist + "/dav/synthetic.bin", "admin": resource + "/management/storage",
                  "worker": resource + "/worker/output.bin"},
        "requestTransport": transport, "rateTransport": command_info,
    }
    tls = {"schemaVersion": 1, "scope": "LOCAL_FULL_V1", "entryOrigin": entry,
           "openlistOrigin": openlist, "reverseProxy": "guize-poc007-local-fixture-gateway",
           "certificateIdentity": leaf, "sandboxId": "poc007-r64-20261210-wsl-loopback"}
    profile_ref = ref(ATTEMPT / "profile-configuration.json")
    resource_ref = ref(ATTEMPT / "res-local-access-path.json")
    context = {"configurationRef": resource_ref, "pathConfigurationRef": profile_ref,
               "resourceId": "RES-LOCAL-ACCESS-PATH", "acceptanceProfile": profile,
               "subjectVersion": subject, "inputSamples": [source], "inputSampleId": source["id"],
               **{k: policy[k] for k in ("assetId", "sourceVersion", "aclVersion")}}
    write(ATTEMPT / "grant-schedule.json", timing)
    write(ATTEMPT / "transport-context.json", context)
    launcher = ATTEMPT / "run_window.py"
    shutil.copyfile(Path(__file__).with_name("run_window.py"), launcher)
    driver = ATTEMPT / "prepare_window.py"
    shutil.copyfile(__file__, driver)
    command = ["/usr/bin/time", "-v", "-o", ref(ATTEMPT / "collector-rss.txt"), "/usr/bin/python3",
               "-B", "poc/POC-07-public-network/run_local_access_replay.py",
               "--fixture", ref(inputs / "base.bin"), "--output-fixture", ref(inputs / "output.bin"),
               "--origin-port", str(origin_port), "--playback-port", str(playback_port),
               "--resource-port", str(resource_port), "--certificate", ref(cert),
               "--certificate-key", str(key), "--output", ref(ATTEMPT / "capture"),
               "--cache-first", "1024", "--cache-last", "131107", "--request-limit", "4",
               "--window-seconds", "1.25", "--grant-schedule", ref(ATTEMPT / "grant-schedule.json"),
               "--native-transport", "--transport-context", ref(ATTEMPT / "transport-context.json")]
    proposal = {
        "taskId": "POC-007", "pocId": "POC-07", "executor": "/root",
        "window": {"validFrom": START, "validUntil": END}, "source": SOURCE,
        "sourceArchive": {"byteCount": SOURCE_ARCHIVE.stat().st_size, "sha256": sha(SOURCE_ARCHIVE)},
        "profile": profile, "localTls": tls,
        "resources": {
            "RES-LOCAL-ACCESS-PATH": {"accessPolicy": policy, "resourceOrigin": resource,
                                      "network": "private Linux network namespace; loopback only"},
            "RES-OPENLIST-LOCAL": {
                "loopbackOrigin": openlist, "openList": {"version": "v4.2.6", "platform": "linux/amd64",
                    "sha256": BINARY, "packageSha256": PACKAGE, "packageBytes": 49_845_443,
                    "executableBytes": 142_283_015, "native": True},
                "sampleSha256": source["checksum"], "workerFixtureSha256": WORKER,
                "workerFixtureBytes": 42, "servedFiles": ["synthetic.bin", "output.bin"],
                "storage": "disposable ext4 directory; two read-only synthetic file mounts",
            },
        },
        "samples": [
            source | {"byteCount": 67108864, "ref": ref(inputs / "base.bin")},
            {"id": "Worker output", "byteCount": 42, "checksum": "sha256:" + WORKER,
             "ref": ref(inputs / "output.bin")},
        ],
        "certificate": {"ref": ref(cert), "sha256": sha(cert), "derSha256": leaf,
                        "validity": run("openssl", "x509", "-in", cert, "-noout", "-dates").splitlines()},
        "environment": {
            "host_os": platform.freedesktop_os_release()["PRETTY_NAME"],
            "kernel": platform.release(), "cpu": next(line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")),
            "memory": Path("/proc/meminfo").read_text().splitlines()[0],
            "gpu": "WSL GPU unused by workload", "driver": "Linux TCP loopback and ext4; GPU driver unused",
            "runtime": "Python " + platform.python_version(), "tool_versions": subject,
            "network_profile": "WSL2 private Linux network namespace with loopback only",
            "storage_profile": "ext4; available bytes at preparation " + str(shutil.disk_usage(CONTROL).free),
            "openlist_version": "v4.2.6 linux/amd64, sha256:" + BINARY,
        },
        "grantSchedule": timing, "collectorArgv": command,
        "launchArgv": ["unshare", "-Urmn", "/usr/bin/python3", "-B", str(launcher)],
        "reviewedFiles": {ref(path): sha(path) for path in
                          (launcher, driver, ATTEMPT / "transport-context.json", ATTEMPT / "grant-schedule.json")},
        "supplemental": ["authenticated multipart Range (empty HTTP 400, no source access)",
                         "authenticated stale If-Range (full HTTP 200 response, same fixture digest)",
                         "per-process maximum RSS from GNU time and OpenList /proc VmHWM",
                         "process, listener, mount and temporary directory cleanup"],
    }
    write(ATTEMPT / "preflight-proposal.json", proposal)
    print(run(str(CONTROL / "openlist"), "version"))
    print("Prepared:", ATTEMPT / "preflight-proposal.json")

if __name__ == "__main__":
    main()
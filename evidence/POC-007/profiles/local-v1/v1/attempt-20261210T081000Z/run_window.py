"""Control the isolated OpenList and collect the POC-007 local-v1 window."""

from base64 import b64encode
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import file_digest
from hmac import compare_digest
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
from uuid import uuid4

CONTROL = Path("/var/tmp/guize-poc007-r64-20261210")
ROOT = CONTROL / "checkout"
ATTEMPT = ROOT / "evidence/POC-007/profiles/local-v1/v1/attempt-20261210T081000Z"
START = "2026-12-10T08:10:00Z"
END = "2026-12-10T12:00:00Z"
PORTS = 29470, 29471, 29472
SOURCE = {
    "commit": "9d7c9e6d81118d79308486ea4e870667e8f57d62",
    "tree": "a829ef0050e0f130e0b729efcbf4976e3cf33c0a",
    "playbackModuleTree": "c9124fc342b30833f696e612d5709ea840d22166",
    "rangeModuleTree": "c65e93217b4fd0633491569554f9b06f964c67b7",
}
PACKAGE = "2f2a5008efe45895292018479cb05556c83e828c3eed68a8b8cd3d35e82f03cb"
BINARY = "64d4f1af1097b8bccf9d6d43f9d05a1b83df50d49e4ccf3d8151a5bea7d53742"
MEDIA = "9a30d2bb1a4f1eabcb41baa5b6518628411ba8ac668fc1e7085983261aa5f419"
WORKER = "0ae083c8167ad266536cce8e87e4f05fea6942323168afe832d7d76f21b13f82"
REVIEWER = "/root/independent_review"


def sha(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, default=lambda at: at.isoformat())
        stream.write("\n")


def read(path):
    return json.loads(Path(path).read_bytes())


def now():
    return datetime.now(timezone.utc)


def utc(value):
    return datetime.fromisoformat(value)


def require_window():
    if not utc(START) <= now() < utc(END):
        raise RuntimeError("Outside the approved UTC collection window")


def approved_proposal():
    proposal_path = ATTEMPT / "preflight-proposal.json"
    proposal = read(proposal_path)
    signoff = read(ATTEMPT / "preflight-signoff.json")
    approved_at = utc(signoff["approvedAt"])
    if (signoff["reviewer"] != REVIEWER or signoff["decision"] != "approved"
            or signoff["proposalSha256"] != sha(proposal_path)
            or not approved_at < now()
            or proposal["source"] != SOURCE
            or proposal["window"] != {"validFrom": START, "validUntil": END}):
        raise RuntimeError("Missing exact registered preflight approval")
    for ref, digest in proposal["reviewedFiles"].items():
        if sha(ROOT / ref) != digest:
            raise RuntimeError("A preapproved input changed before execution")
    assets = ((CONTROL / "openlist.tar.gz", PACKAGE), (CONTROL / "openlist", BINARY),
              (ATTEMPT / "inputs/base.bin", MEDIA), (ATTEMPT / "inputs/output.bin", WORKER),
              (ROOT / proposal["certificate"]["ref"], proposal["certificate"]["sha256"]))
    for path, digest in assets:
        if sha(path) != digest:
            raise RuntimeError("A preapproved package, fixture or certificate changed")
    return proposal


def listeners():
    report = subprocess.check_output(["ss", "-H", "-ltnp"], text=True)
    return [line for line in report.splitlines()
            if any(f":{port} " in line for port in PORTS)]


def prepare_openlist(scratch, stack):
    from provision_openlist import api, stop_server, wait_ready

    port = PORTS[0]
    origin = f"http://127.0.0.1:{port}"
    data = scratch / "data"
    mounted = scratch / "mounted"
    dist = scratch / "dist"
    for directory in (data, mounted, dist):
        directory.mkdir(mode=0o700)
    (dist / "index.html").write_text("<!doctype html><title>POC-007</title>\n", encoding="utf-8")
    bindings = []
    for fixture, name in (("base.bin", "synthetic.bin"), ("output.bin", "output.bin")):
        destination = mounted / name
        destination.touch()
        subprocess.run(["mount", "--bind", ATTEMPT / "inputs" / fixture, destination], check=True)
        stack.callback(subprocess.run, ["umount", destination], check=True)
        subprocess.run(["mount", "-o", "remount,bind,ro", destination], check=True)
        bindings.append(subprocess.check_output(["findmnt", "-n", "-o", "TARGET,VFS-OPTIONS",
                                                "-T", destination], text=True).strip())
        if "ro" not in bindings[-1].split()[-1].split(","):
            raise RuntimeError("Fixture mount is writable")
    configuration = {
        "force": True, "site_url": origin, "cdn": "", "dist_dir": str(dist),
        "last_launched_version": "v4.2.6", "temp_dir": str(data / "temp"),
        "bleve_dir": str(data / "bleve"), "log": {"enable": False},
        "scheme": {"address": "127.0.0.1", "http_port": port, "https_port": -1, "force_https": False},
    }
    write(data / "config.json", configuration)
    admin_key = "guize_" + secrets.token_urlsafe(32)
    environment = dict(os.environ, OPENLIST_ADMIN_PASSWORD=admin_key)
    raw_log = stack.enter_context((scratch / "openlist.private.log").open("xb"))
    argv = [str(CONTROL / "openlist"), "server", "--data", str(data)]
    server = subprocess.Popen(argv, cwd=scratch, env=environment, stdout=raw_log, stderr=subprocess.STDOUT)
    stack.callback(stop_server, server)
    wait_ready(port, server)
    admin = api(port, "/api/auth/login", {"username": "admin", "password": admin_key})["token"]
    users = api(port, "/api/admin/user/list", token=admin)["content"]
    if not next(user for user in users if user["username"] == "guest")["disabled"]:
        raise RuntimeError("OpenList guest must be disabled")
    api(port, "/api/admin/storage/create", {
        "mount_path": "/", "driver": "Local", "order": 0, "cache_expiration": 0,
        "webdav_policy": "native_proxy", "enable_sign": False, "disable_proxy_sign": False,
        "disabled": False, "remark": "POC-007 read-only synthetic file mounts",
        "addition": json.dumps({"root_folder_path": str(mounted), "thumbnail": False,
                                "show_hidden": False, "directory_size": False}),
    }, token=admin)
    identities = {"management": admin}
    for role in ("playback", "worker"):
        username = f"poc007-{role}"
        reader_key = secrets.token_urlsafe(32)
        api(port, "/api/admin/user/create", {
            "username": username, "password": reader_key,
            "base_path": "/", "role": 0, "permission": 256, "disabled": False,
        }, token=admin)
        identities[role] = "Basic " + b64encode(f"{username}:{reader_key}".encode()).decode()
    return server, identities, argv, bindings


def supplemental(authorization):
    from capture_playback import capture_response
    from playback_gateway import PlaybackAuthorization, PlaybackPolicy, playback_gateway
    from replay_fixture import retained_access_http_response
    from run_local_replay import playback_grants
    from stream_fixture import FixtureSource

    ensure = ATTEMPT / "supplemental/capture/playback"
    ensure.mkdir(parents=True)
    origin_port, playback_port, _ = PORTS
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_3
    tls.load_cert_chain(ATTEMPT / "localhost.pem", CONTROL / "localhost-key.pem")
    fixture = FixtureSource(origin_port, "synthetic.bin", 67108864, MEDIA)
    allowed = "Bearer " + secrets.token_urlsafe(24)
    schedule = read(ATTEMPT / "grant-schedule.json")
    active, _ = playback_grants(schedule, now())

    def check_identity(value, occurred):
        if value.isascii() and compare_digest(value, allowed):
            return PlaybackAuthorization(active.decision("sample-owner", occurred.isoformat()),
                                         "sample-owner", active.grant_id)
        return PlaybackAuthorization("missing_identity")

    observations = []
    results = []
    policy = PlaybackPolicy((1024, 131108), 4, 1.25)
    cases = (
        ("multipart-range", "bytes=1024-1039,2048-2063", None, "multipart-range.http", 400, 0, "invalid_range"),
        ("if-range-miss", "bytes=1024-131107", '"obsolete-validator"', "full.http", 200, 67108864, "allowed"),
    )
    with playback_gateway(fixture, authorization, check_identity, tls, policy, observations.append,
                          port=playback_port) as port:
        for case, range_header, validator, filename, expected, limit, decision in cases:
            require_window()
            response_path = ensure / filename
            request_id, trace_id = uuid4().hex, uuid4().hex
            before = len(observations)
            receipt = capture_response(port, ATTEMPT / "localhost.pem", response_path, limit,
                                       request_id=request_id, trace_id=trace_id, authorization=allowed,
                                       range_header=range_header, if_range=validator)
            status, headers, size, received = retained_access_http_response(response_path)
            observed = observations[before:]
            if len(observed) != 1:
                raise RuntimeError(f"{case}: expected exactly one gateway event")
            event = observed[0]
            result = {"case": case, "requestRange": range_header, "ifRange": validator,
                      "status": status, "headers": headers, "bodyByteCount": size, "bodySha256": received,
                      "capture": asdict(receipt), "gateway": asdict(event),
                      "rawResponse": response_path.relative_to(ROOT).as_posix()}
            results.append(result)
            write(ATTEMPT / "supplemental" / f"{case}.json", result)
            body_hash = MEDIA if limit else "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            if ((status, size, received, event.decision, event.request_id, event.trace_id)
                    != (expected, limit, "sha256:" + body_hash, decision, request_id, trace_id)
                    or headers.get("content-range") is not None or event.cache_hit):
                raise RuntimeError(f"{case}: unexpected HTTP bytes or gateway event")
            if (event.transfer is None) != (limit == 0) or (event.transfer and event.transfer.peak_read_bytes > 65536):
                raise RuntimeError(f"{case}: unexpected origin access or read peak")
    return [result["case"] for result in results]


def main():
    os.umask(0o077)
    os.chdir(ROOT)
    require_window()
    proposal = approved_proposal()
    subprocess.run(["ip", "link", "set", "lo", "up"], check=True)
    if {name for _, name in socket.if_nameindex()} != {"lo"} or listeners():
        raise RuntimeError("Expected an unused private loopback network namespace")
    sys.path.insert(0, str(ROOT / "poc/POC-07-public-network"))
    sys.path.insert(0, str(ROOT / "poc/POC-06-baidu-cloud"))
    start = now()
    fixture_pid = None
    collector_exit = None
    scratch = None
    completed = []
    try:
        with TemporaryDirectory(prefix="runtime-", dir=CONTROL) as folder:
            scratch = Path(folder)
            with ExitStack() as stack:
                server, identities, command, mounts = prepare_openlist(scratch, stack)
                fixture_pid = server.pid
                write(ATTEMPT / "service-start.json", {"observedAt": now(), "pid": fixture_pid,
                      "argv": command, "listeners": listeners(), "readOnlyFileMounts": mounts,
                      "networkInterfaces": [name for _, name in socket.if_nameindex()]})
                require_window()
                with ((ATTEMPT / "collector.stdout").open("xb") as stdout,
                      (ATTEMPT / "collector.stderr").open("xb") as stderr):
                    collector_exit = subprocess.run(proposal["collectorArgv"],
                        input=(json.dumps(identities) + "\n").encode(), stdout=stdout, stderr=stderr,
                        timeout=min(120, max(1, (utc(END) - now()).total_seconds()))).returncode
                if collector_exit:
                    raise RuntimeError(f"The collector returned exit {collector_exit}")
                completed = supplemental(identities["playback"])
                memory = [line for line in Path(f"/proc/{fixture_pid}/status").read_text().splitlines()
                          if line.startswith(("VmHWM:", "VmRSS:"))]
                write(ATTEMPT / "source-rss.json", {"observedAt": now(), "pid": fixture_pid, "statusFields": memory})
    finally:
        remaining = listeners()
        source_present = fixture_pid is not None and Path(f"/proc/{fixture_pid}").exists()
        scratch_exists = scratch is not None and scratch.exists()
        write(ATTEMPT / "runtime-cleanup.json", {"startedAt": start, "finishedAt": now(),
              "openListPid": fixture_pid, "openListProcessPresent": source_present,
              "collectorExitCode": collector_exit, "supplementalCases": completed,
              "remainingListeners": remaining, "runtimeDirectory": str(scratch), "runtimeDirectoryPresent": scratch_exists})
        if remaining or source_present or scratch_exists:
            raise RuntimeError("A fixture process, listener or runtime directory remained")
    require_window()
    print("POC-007 collection and runtime cleanup complete")


if __name__ == "__main__":
    main()
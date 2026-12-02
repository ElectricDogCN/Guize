"""Observe bounded source retry behavior using a local fault server and the real OpenList fixture."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from os import getpid
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep

from fixture_state import FixtureState
from openlist_webdav import OpenListWebdav
from run_local_sync import execute, read_fixture_request


UPSTREAM = "http://127.0.0.1:15626/dav/fixture/"
FILE_PATH = "/dav/fixture/listing-a.bin"
FAULTS = {
    "http_429": (b"429 Too Many Requests", b"Retry-After: 1\r\n", b""),
    "http_5xx": (b"503 Service Unavailable", b"", b""),
    "network_disconnect": None,
    "auth_expired": (b"403 Forbidden", b"Content-Type: application/json\r\n", b'{"error":"access_denied"}'),
}


def write_json(path: Path, record: dict):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2, default=lambda value: value.isoformat(), allow_nan=False)
        stream.write("\n")


def serve_fault(case: str, output: Path):
    class FaultHandler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            if self.path != FILE_PATH:
                self.send_error(404)
                return
            response = FAULTS[case]
            raw = b""
            if response is not None:
                status, headers, body = response
                raw = (b"HTTP/1.1 " + status + b"\r\n" + headers + b"Content-Length: "
                       + str(len(body)).encode("ascii") + b"\r\nConnection: close\r\n\r\n" + body)
                self.connection.sendall(raw)
            else:
                self.connection.shutdown(socket.SHUT_WR)
            with (output / "fault-wire-response.bin").open("xb") as stream:
                stream.write(raw)
            write_json(output / "fault-observation.json", {
                "case": case, "observedAt": datetime.now(timezone.utc), "method": "GET",
                "path": self.path, "wireResponseBytes": len(raw), "forwardedOriginRequests": 0,
            })
            self.close_connection = True

    with HTTPServer(("127.0.0.1", 0), FaultHandler) as server:
        server.timeout = 12
        pending = output / "fault-server-ready.tmp"
        write_json(pending, {"port": server.server_port, "case": case, "processId": getpid()})
        pending.rename(output / "fault-server-ready.json")
        server.handle_request()
    if not (output / "fault-observation.json").exists():
        raise RuntimeError("The local test server did not observe the fixture request")


class FaultedSource:
    def __init__(self, upstream: OpenListWebdav, fault: OpenListWebdav):
        self.upstream = upstream
        self.fault = fault
        self.file_requests = 0
        self.recovery_reads = 0

    def list_files(self):
        return self.upstream.list_files()

    def read_file(self, name: str):
        self.file_requests += 1
        if self.file_requests == 1:
            return self.fault.read_file(name)
        self.recovery_reads += 1
        return self.upstream.read_file(name)


def run_case(args):
    if not args.output.is_dir() or any(args.output.iterdir()):
        raise ValueError("Use a new artifact directory for every local fault")
    credentials = args.credentials.resolve(strict=True)
    if credentials.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Use the private external sandbox principal")
    principal = json.loads(credentials.read_bytes())
    upstream = OpenListWebdav(UPSTREAM, principal["username"], principal["password"])
    sample, file_list = read_fixture_request(args.manifest, args.manifest_sha256, "poc006-local-sample-a")
    state = FixtureState(args.psql, args.socket, args.database, evidence_identity=args.evidence_identity)
    state.seed(upstream.endpoint)
    with (args.output / "fault-server.stderr").open("xb") as stderr:
        helper = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "serve", args.case, str(args.output)],
                                  stdout=subprocess.DEVNULL, stderr=stderr)
        try:
            ready = args.output / "fault-server-ready.json"
            deadline = monotonic() + 8
            while not ready.exists() and helper.poll() is None and monotonic() < deadline:
                sleep(0.05)
            if not ready.exists():
                raise RuntimeError("The local fault server did not report readiness")
            port = json.loads(ready.read_bytes())["port"]
            injected = OpenListWebdav(f"http://127.0.0.1:{port}/dav/fixture/", "fixture", "synthetic-only")
            source = FaultedSource(upstream, injected)
            result = execute(source, state, sample, file_list, "ingest", 1)
            helper.wait(timeout=5)
            if helper.returncode != 0:
                raise RuntimeError("The fault server did not finish its bounded request")
        finally:
            if helper.poll() is None:
                helper.terminate()
                helper.wait(timeout=5)

    observation = {"taskId": "POC-006", "case": args.case, "scope": "GENERIC_OPENLIST_SANDBOX",
                   "injected": True, "realOriginRecoveryReads": source.recovery_reads,
                   "clientProcessId": getpid(), "faultServerProcessId": helper.pid, **result}
    write_json(args.output / "case-observed.json", observation)
    transport = result["transport"]["read"]
    if args.case == "auth_expired":
        if (result["outcome"] != "FAILED" or source.recovery_reads or len(transport) != 1
                or transport[0]["status"] != 403 or result["after"] != result["before"]):
            raise ValueError("Test authorization denial changed the fixture state or reached the origin")
    elif (result["outcome"] != "SUCCEEDED" or source.recovery_reads != 1 or len(transport) != 2
          or transport[0]["classification"] != args.case or transport[1]["classification"] != "success"):
        raise ValueError("The injected transient fault did not recover through one real OpenList read")
    if args.case == "http_429":
        gap = (transport[1]["started_at"] - transport[0]["finished_at"]).total_seconds()
        if transport[0]["retry_after"] != 1.0 or gap < 1.0:
            raise ValueError("The actual local retry did not honor Retry-After")
    write_json(args.output / "case-result.json", {**observation, "validated": True})
    print(json.dumps({"case": args.case, "outcome": result["outcome"], "attempts": len(transport)}))


def main():
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    serve = modes.add_parser("serve")
    serve.add_argument("case", choices=FAULTS)
    serve.add_argument("output", type=Path)
    run = modes.add_parser("run")
    run.add_argument("case", choices=FAULTS)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--credentials", type=Path, required=True)
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--manifest-sha256", required=True)
    run.add_argument("--psql", type=Path, required=True)
    run.add_argument("--socket", type=Path, required=True)
    run.add_argument("--database", required=True)
    run.add_argument("--evidence-identity", action="store_true",
                     help="Record the native provider object ID and a qualified content digest")
    args = parser.parse_args()
    if args.mode == "serve":
        serve_fault(args.case, args.output)
    else:
        run_case(args)


if __name__ == "__main__":
    main()

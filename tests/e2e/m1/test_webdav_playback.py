#!/usr/bin/env python3
"""Launch the real Java service and exercise the WebDAV connector over HTTP."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
from threading import Thread
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
import yaml


ROOT = Path(__file__).resolve().parents[3]
SAMPLE = Path(__file__).with_name("sample.mp4").read_bytes()
SAMPLE_HASH = "8ee4194c28b66157ede3b8d434b5c37b9205368e4989bef20b37dc23627eaf5a"
MEDIA_ROOT = "/dav/media/"
FILENAME = MEDIA_ROOT + "sample.mp4"
SOURCE_REF = "secretref_m1_sample"
NO_INPUT = "ver_00000000000000000000000000000000"
OWNER = secrets.token_urlsafe(32)
VIEWER = secrets.token_urlsafe(32)
OWNER_PROOF = "proof_" + secrets.token_urlsafe(32)
DAV_USER = "m1-fixture"
DAV_PASSWORD = secrets.token_urlsafe(32)
JAR = ROOT / "backend/guize-source-management/target/guize-source-management-0.1.0-SNAPSHOT-local-m1.jar"
COMMON_URI = "https://guize.test/contracts/openapi/common/schemas.yaml"
with (ROOT / "contracts/openapi/common/schemas.yaml").open(encoding="utf-8") as file:
    COMMON = yaml.safe_load(file)
SCHEMAS = Registry().with_resource(COMMON_URI, Resource(COMMON, DRAFT202012))


class DavFixture(BaseHTTPRequestHandler):
    def do_PROPFIND(self):
        if not self.allowed():
            return
        if self.path != MEDIA_ROOT or self.headers.get("Depth") != "1":
            return self.reply(404)
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        members = (
            self.member(MEDIA_ROOT, "<d:collection/>", ""),
            self.member(FILENAME, "", f"<d:getcontentlength>{len(SAMPLE)}</d:getcontentlength>"
                                      f"<d:getetag>{escape(self.server.etag)}</d:getetag>"),
        )
        document = '<d:multistatus xmlns:d="DAV:">' + "".join(members) + "</d:multistatus>"
        self.reply(207, document.encode(), {"Content-Type": "application/xml"})

    def do_HEAD(self):
        if not self.allowed():
            return
        if self.path != FILENAME:
            return self.reply(404)
        self.reply(200, SAMPLE, {"ETag": self.server.etag})

    def do_GET(self):
        self.server.range_reads += 1
        if not self.allowed():
            return
        if self.path != FILENAME:
            return self.reply(404)
        etag = self.server.etag
        match = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
        if self.headers.get("If-Range") != etag or not match:
            return self.reply(200, SAMPLE, {"ETag": etag})
        start, end = map(int, match.groups())
        if start > end or end >= len(SAMPLE):
            return self.reply(416, headers={"Content-Range": f"bytes */{len(SAMPLE)}"})
        self.reply(206, SAMPLE[start:end + 1], {"ETag": etag, "Content-Range": f"bytes {start}-{end}/{len(SAMPLE)}"})

    def allowed(self):
        expected = "Basic " + base64.b64encode(f"{DAV_USER}:{DAV_PASSWORD}".encode()).decode()
        if self.headers.get("Authorization") != expected:
            self.reply(401)
            return False
        if not self.server.available:
            self.reply(503)
            return False
        return True

    @staticmethod
    def member(path, type_markup, properties):
        return (f"<d:response><d:href>{path}</d:href><d:propstat><d:prop>"
                f"<d:resourcetype>{type_markup}</d:resourcetype>{properties}</d:prop>"
                "<d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>")

    def reply(self, status, body=b"", headers=None):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, _format, *args):
        pass


class M1PlaybackCase(unittest.TestCase):
    grant_seconds = 8

    def start_java(self, *, port=0, database_url=None):
        log = tempfile.TemporaryFile(mode="w+b")
        self.addCleanup(log.close)
        env = dict(os.environ, GUIZE_M1_OWNER_SESSION=OWNER, GUIZE_M1_VIEWER_SESSION=VIEWER,
                   GUIZE_M1_OWNER_PROOF=OWNER_PROOF, GUIZE_M1_DAV_ENDPOINT=self.endpoint,
                   GUIZE_M1_DAV_ROOT="media", GUIZE_M1_DAV_CREDENTIAL_REFERENCE=SOURCE_REF,
                   GUIZE_WEBDAV_BASIC_USER=DAV_USER, GUIZE_WEBDAV_BASIC_PASSWORD=DAV_PASSWORD,
                   GUIZE_M1_CONNECTOR_PATH=str(ROOT / "plugins/connectors/webdav/package"))
        if database_url is not None:
            env["GUIZE_M1_PG_JDBC_URL"] = database_url
        java = str(Path(os.environ["JAVA_HOME"]) / "bin/java") if "JAVA_HOME" in os.environ else "java"
        profile = ["--spring.profiles.active=postgres"] if os.environ.get("M1_APP_PROFILE") == "postgres" else []
        proc = subprocess.Popen([java, "-jar", str(JAR), f"--server.port={port}", "--server.address=127.0.0.1",
                                 f"--guize.m1.grant-seconds={self.grant_seconds}",
                                 "--spring.output.ansi.enabled=never", *profile],
                                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        self.addCleanup(self.close_java, proc, log)
        until = time.monotonic() + 45
        while time.monotonic() < until and proc.poll() is None:
            output = os.pread(log.fileno(), 16000, 0).decode(errors="replace")
            ready = re.search(r"Tomcat started on port (\d+)", output)
            if ready:
                self.api = "http://127.0.0.1:" + ready.group(1)
                return proc
            time.sleep(.15)
        self.fail("The source management application did not start")

    @staticmethod
    def close_java(proc, log):
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        log.seek(0)
        print("--- Spring Boot raw output ---", flush=True)
        print(log.read().decode(errors="replace"), end="", flush=True)

    def request(self, label, path, expected, *, data=None, actor=OWNER, method="GET", key=None, headers=None,
                schema=None, origin=None, record=False):
        supplied = dict(headers or {})
        if actor is not None:
            supplied["Authorization"] = "Bearer " + actor
        if key is not None:
            supplied["Idempotency-Key"] = key
        if data is not None:
            supplied["Content-Type"] = "application/json"
        wire = json.dumps(data).encode() if data is not None else None
        req = Request((origin or self.api) + path, data=wire, headers=supplied, method=method)
        try:
            response = urlopen(req, timeout=18)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            trace = response.headers.get("X-Trace-Id")
            output = json.loads(raw) if response.headers.get_content_type() == "application/json" else raw
            print(f"{label} -> {response.status} trace={trace}"
                  + (f" content-range={response.headers['Content-Range']}" if "Content-Range" in response.headers else ""),
                  flush=True)
            if record:
                version = f"{response.version // 10}.{response.version % 10}"
                print(f"HTTP/{version} {response.status} {response.reason}\n{response.headers.as_string()}",
                      end="", flush=True)
                if response.status != 206:
                    print(raw.decode("utf-8"), flush=True)
                else:
                    print(f"body bytes={len(raw)} sha256={hashlib.sha256(raw).hexdigest()}", flush=True)
            self.assertEqual(response.status, expected)
            self.assertIsNotNone(trace)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            if isinstance(output, dict):
                self.assertEqual(output["traceId"], trace)
            if schema:
                validator = Draft202012Validator({"$ref": f"{COMMON_URI}#/{schema}"}, registry=SCHEMAS,
                                                 format_checker=FormatChecker())
                problems = [".".join(map(str, error.absolute_path)) + " (" + str(error.validator) + ")"
                            for error in validator.iter_errors(output)]
                self.assertFalse(problems, f"Response does not satisfy {schema}")
            return output, response.headers

    def finish_task(self, accepted, expected="SUCCEEDED"):
        until = time.monotonic() + 20
        while time.monotonic() < until:
            envelope, _ = self.request("task status", accepted["statusUrl"], 200, schema="TaskEnvelope")
            task = envelope["data"]
            if task["status"] in ("SUCCEEDED", "FAILED", "CANCELLED", "PARTIAL_SUCCESS"):
                self.assertEqual(task["status"], expected)
                print(f"task terminal: {task['status']} revision={task['revision']}", flush=True)
                return task
            time.sleep(.1)
        self.fail("Source sync did not finish")


class TestWebDavPlayback(M1PlaybackCase):
    def setUp(self):
        self.origin = ThreadingHTTPServer(("127.0.0.1", 0), DavFixture)
        self.origin.range_reads = 0
        self.origin.etag = '"fixture-v1"'
        self.origin.available = True
        self.endpoint = f"http://127.0.0.1:{self.origin.server_port}/dav/"
        thread = Thread(target=self.origin.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.close_origin, thread)

        self.start_java()

    def close_origin(self, thread):
        self.origin.shutdown()
        thread.join()
        self.origin.server_close()

    def test_m1_register_sync_issue_range_and_revoke(self):
        self.assertEqual(hashlib.sha256(SAMPLE).hexdigest(), SAMPLE_HASH)
        print(f"sample length={len(SAMPLE)} sha256={SAMPLE_HASH}", flush=True)
        draft = {"name": "Local M1", "kind": "WEBDAV", "endpoint": self.endpoint, "root": "media",
                 "visibility": "PRIVATE", "credentialReference": SOURCE_REF}
        proof_header = {"X-Step-Up-Proof": OWNER_PROOF}
        create = "/api/v1/data-sources"
        self.request("anonymous registration", create, 401, data=draft, actor=None, method="POST",
                     key="source_command_001")
        self.request("missing step-up", create, 403, data=draft, method="POST", key="source_command_001")
        self.request("endpoint allowlist", create, 403, data={**draft, "endpoint": self.endpoint + "other/"},
                     method="POST", key="source_command_001", headers=proof_header)
        self.request("unknown credential field", create, 400, data={**draft, "unsupported": True},
                     method="POST", key="source_command_001", headers=proof_header)
        registered, _ = self.request("register", create, 201, data=draft, method="POST",
                                     key="source_command_001", headers=proof_header, schema="DataSourceEnvelope")
        self.assertNotIn("credentialReference", registered["data"])
        source = registered["data"]["id"]
        sync_path = f"{create}/{source}:sync"

        def sync(label, key, expected=202, mode="INCREMENTAL"):
            envelope, _ = self.request(label, sync_path, expected, data={"mode": mode}, method="POST",
                                       key=key, schema="TaskAcceptedEnvelope" if expected == 202 else None)
            return envelope.get("data")

        def inventory(label):
            return self.request(label, f"{create}/{source}/objects", 200, schema="SourceObjectPage")[0]["data"]["items"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [pool.submit(sync, label, "sync_command_0001") for label in ("sync", "concurrent sync replay")]
            accepted, duplicate = [future.result() for future in requests]
        self.assertEqual(accepted, duplicate)
        self.assertEqual(self.finish_task(accepted)["inputVersionId"], NO_INPUT)
        self.assertEqual(sync("terminal sync replay", "sync_command_0001"), accepted)
        sync("reused key changed payload", "sync_command_0001", expected=409, mode="RECONCILE")
        source_objects = inventory("list synced objects")
        self.assertEqual(len(source_objects), 1)
        asset = "/api/v1/assets/" + source_objects[0]["assetId"]
        version_path = asset + "/versions"
        initial, _ = self.request("asset versions", version_path, 200, schema="AssetVersionPage")
        versions = initial["data"]["items"]
        self.assertEqual(len(versions), 1)
        version = versions[0]["id"]
        self.assertNotEqual(version, NO_INPUT)
        self.assertEqual(versions[0]["originSourceObjectId"], source_objects[0]["id"])
        self.assertEqual(versions[0]["contentLength"], len(SAMPLE))
        self.assertEqual(self.finish_task(sync("sync with new key", "sync_command_0002"))["inputVersionId"], version)
        self.assertEqual(self.request("unchanged asset versions", version_path, 200)[0]["data"]["items"], versions)
        self.request("cross-subject list", version_path, 403, actor=VIEWER)

        plan_path = asset + "/playback-plans"
        payload = {"assetVersionId": version, "supportedCodecs": ["H264"], "protocols": ["RANGE"],
                   "allowTemporaryTranscode": False}
        self.request("cross-subject signing", plan_path, 403, data=payload, actor=VIEWER, method="POST",
                     key="viewer_plan_command")
        self.request("unsupported protocol", plan_path, 422, data={**payload, "protocols": ["DASH"]}, method="POST",
                     key="unsupported_plan_01")

        def issue(label, key):
            envelope, _ = self.request(label, plan_path, 201, data=payload, method="POST", key=key,
                                       schema="PlaybackPlanEnvelope")
            plan = envelope["data"]
            expiry = datetime.fromisoformat(plan["expiresAt"])
            remaining = (expiry - datetime.now(timezone.utc)).total_seconds()
            self.assertTrue(0 < remaining <= 8)
            self.assertEqual(plan["assetVersionId"], version)
            self.assertEqual(plan["protocol"], "RANGE")
            return plan

        grant = issue("sign playback plan", "owner_plan_command_1")
        replay = issue("plan replay", "owner_plan_command_1")
        self.assertEqual(replay["grantId"], grant["grantId"])
        self.assertTrue(secrets.compare_digest(replay["grant"], grant["grant"]))

        def read(label, status, plan=grant, actor=OWNER, byte_range="bytes=16-63", extra=None):
            supplied = {"Range": byte_range, "X-Playback-Grant": plan["grant"]}
            supplied.update(extra or {})
            return self.request(label, plan["mediaPath"], status, actor=actor, headers=supplied)

        before_access = self.origin.range_reads
        read("cross-subject range", 403, actor=VIEWER)
        read("anonymous range", 403, actor=None)
        read("invalid signature", 403, extra={"X-Playback-Grant": "invalid"})
        self.assertEqual(self.origin.range_reads, before_access)
        body, headers = read("authorized byte range", 206)
        self.assertEqual(headers["Content-Range"], f"bytes 16-63/{len(SAMPLE)}")
        self.assertEqual(headers.get_content_type(), "video/mp4")
        self.assertEqual(body, SAMPLE[16:64])
        print(f"range payload length={len(body)} sha256={hashlib.sha256(body).hexdigest()}", flush=True)
        self.assertEqual(self.origin.range_reads, before_access + 1)
        _, headers = read("unsatisfiable range", 416, byte_range=f"bytes={len(SAMPLE)}-")
        self.assertEqual(headers["Content-Range"], f"bytes */{len(SAMPLE)}")
        read("stale If-Range", 412, extra={"If-Range": '"another-version"'})
        self.assertEqual(self.origin.range_reads, before_access + 1)

        revoke_path = "/api/v1/playback-grants/" + grant["grantId"] + ":revoke"
        self.request("cross-subject revoke", revoke_path, 403, actor=VIEWER, method="POST", key="revoke_command_01")
        self.request("revoke grant", revoke_path, 200, method="POST", key="revoke_command_01",
                     schema="AcknowledgementEnvelope")
        read("revoked grant replay", 403)
        self.assertEqual(self.origin.range_reads, before_access + 1)

        expires = issue("sign to check expiration", "owner_plan_command_3")
        delay = (datetime.fromisoformat(expires["expiresAt"]) - datetime.now(timezone.utc)).total_seconds()
        time.sleep(max(0, delay) + .05)
        prior_reads = self.origin.range_reads
        read("expired grant", 403, plan=expires)
        self.assertEqual(self.origin.range_reads, prior_reads)

        stale = issue("sign before source changes", "owner_plan_command_2")
        self.origin.etag = '"fixture-v2"'
        read("changed upstream version", 503, plan=stale)
        self.finish_task(sync("sync changed version", "sync_command_0003"))
        updated, _ = self.request("list changed versions", version_path, 200, schema="AssetVersionPage")
        self.assertEqual([v["versionNumber"] for v in updated["data"]["items"]], [1, 2])

        self.origin.available = False
        self.finish_task(sync("sync offline source", "sync_command_0004"), expected="FAILED")
        self.assertEqual(self.request("version list after failed sync", version_path, 200)[0]["data"], updated["data"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

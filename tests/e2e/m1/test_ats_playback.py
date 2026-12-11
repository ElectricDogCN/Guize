#!/usr/bin/env python3
"""Exercise the M1 application with real OpenList and Apache Traffic Server."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import Request, urlopen

from test_webdav_playback import (
    DAV_PASSWORD, DAV_USER, M1PlaybackCase, OWNER, OWNER_PROOF, ROOT, SAMPLE, SAMPLE_HASH, SOURCE_REF, VIEWER,
)


ATS_CONFIG = ROOT / "edge/ats"
REQUEST_RANGE = "bytes=16-63"
DAV_ACCESS = re.compile(r'\[GIN\].*\|\s*(\d{3})\s*\|.*\|\s*(GET|HEAD|PROPFIND)\s+"(/dav/[^"]*)"')


def loopback_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(observe, description, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = observe()
        if result:
            return result
        time.sleep(.05)
    raise AssertionError(f"Timed out waiting for {description}")


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class AtsPlaybackStack(M1PlaybackCase):
    sample = SAMPLE

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="guize-m1-")
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.postgres = os.environ.get("M1_APP_PROFILE") == "postgres"
        self.start_openlist()
        self.java = self.start_java()

    def start_openlist(self):
        binary = Path(os.environ["M1_OPENLIST_BINARY"]).resolve(strict=True)
        with binary.open("rb") as binary_file:
            build = hashlib.file_digest(binary_file, "sha256").hexdigest()
        print(f"OpenList executable sha256={build}", flush=True)
        data = self.work / "openlist"
        media = self.work / "mount/media"
        data.mkdir()
        media.mkdir(parents=True)
        (media / "sample.mp4").write_bytes(self.sample)
        self.dav_port = loopback_port()
        base = f"http://127.0.0.1:{self.dav_port}"
        self.endpoint = base + "/dav/"
        (data / "config.json").write_text(json.dumps({
            "force": True, "site_url": base, "last_launched_version": "v4.2.6",
            "log": {"enable": True, "filter": {"enable": False}},
            "scheme": {"address": "127.0.0.1", "http_port": self.dav_port, "https_port": -1, "force_https": False},
        }), encoding="utf-8")
        admin = secrets.token_urlsafe(32)
        self.dav_log = self.work / "openlist.log"
        self.addCleanup(self.print_dav_log)
        self.openlist_command = [str(binary), "server", "--data", str(data), "--log-std"]
        self.openlist_env = dict(os.environ, OPENLIST_ADMIN_PASSWORD=admin)
        self.launch_openlist()

        def configure(path, body, auth=None):
            headers = {"Content-Type": "application/json"}
            if auth:
                headers["Authorization"] = auth
            request = Request(base + path, json.dumps(body).encode(), headers, method="POST")
            with urlopen(request, timeout=10) as response:
                result = json.load(response)
            self.assertEqual(result["code"], 200, f"OpenList admin request failed at {path}")
            return result["data"]

        admin_session = configure("/api/auth/login", {"username": "admin", "password": admin})["token"]
        configure("/api/admin/storage/create", {
            "mount_path": "/m1", "driver": "Local", "cache_expiration": 0, "webdav_policy": "native_proxy",
            "addition": json.dumps({"root_folder_path": str(media.parent), "thumbnail": False}),
        }, admin_session)
        configure("/api/admin/user/create", {
            "username": DAV_USER, "password": DAV_PASSWORD, "base_path": "/m1", "role": 0, "permission": 256,
        }, admin_session)

    def launch_openlist(self):
        with self.dav_log.open("ab") as log:
            self.openlist = subprocess.Popen(self.openlist_command, cwd=self.work, env=self.openlist_env,
                                             stdout=log, stderr=subprocess.STDOUT)
        process = self.openlist
        self.addCleanup(stop_process, process)

        def ready():
            self.assertIsNone(process.poll(), "OpenList exited at startup")
            try:
                with urlopen(f"http://127.0.0.1:{self.dav_port}/ping", timeout=1) as response:
                    return response.status == 200
            except (URLError, TimeoutError):
                return False

        wait_until(ready, "OpenList /ping")

    def dav_requests(self):
        raw = self.dav_log.read_text(encoding="utf-8", errors="replace")
        return [match.groups() for match in DAV_ACCESS.finditer(raw)]

    def dav_gets(self):
        return sum(method == "GET" for _, method, _ in self.dav_requests())

    def print_dav_log(self):
        print("--- OpenList WebDAV access rows ---", flush=True)
        for line in self.dav_log.read_text(encoding="utf-8", errors="replace").splitlines():
            if DAV_ACCESS.search(line):
                print(line, flush=True)

    def start_ats(self, *, probe_port=None):
        ats = self.work / "ats"
        config = ats / "etc"
        config.mkdir(parents=True)
        for name in ("log", "run", "cache"):
            (ats / name).mkdir()
        (ats / "runroot.yaml").write_text(
            f"prefix: /usr\nexec_prefix: /usr\nbindir: /usr/bin\nsbindir: /usr/sbin\n"
            f"sysconfdir: {config}\nlibdir: /usr/lib/trafficserver\nlibexecdir: /usr/lib/trafficserver/modules\n"
            f"runtimedir: {ats / 'run'}\nlogdir: {ats / 'log'}\ncachedir: {ats / 'cache'}\n",
            encoding="utf-8",
        )
        port = loopback_port()
        self.edge = f"http://127.0.0.1:{port}"
        self.ats_log = ats / "log/m1-edge.log"
        for name in ("records.config", "remap.config", "logging.yaml"):
            source = (ATS_CONFIG / name).read_text(encoding="utf-8")
            rendered = source.replace("@ATS_PORT@", str(port)).replace("@APP_PORT@", self.api.rsplit(":", 1)[1])
            if probe_port is not None:
                if name == "records.config":
                    rendered = rendered.replace("proxy.config.http.cache.http INT 0",
                                                "proxy.config.http.cache.http INT 1")
                    rendered += "CONFIG proxy.config.http.cache.ignore_server_no_cache INT 0\n"
                if name == "remap.config":
                    plugin = " @plugin=cache_range_requests.so"
                    rendered = rendered.rstrip() + plugin + "\n"
                    rendered += f"map {self.edge}/cache-probe/ http://127.0.0.1:{probe_port}/cache-probe/{plugin}\n"
            (config / name).write_text(rendered, encoding="utf-8")
            print(f"--- ATS applied {name} ---\n{rendered}", end="", flush=True)
        for name in ("plugin.config", "ssl_multicert.config"):
            (config / name).write_text("", encoding="utf-8")
        storage = f"{ats / 'cache'} 128M\n" if probe_port is not None else ""
        (config / "storage.config").write_text(storage, encoding="utf-8")

        (config / "ip_allow.yaml").write_text(
            "ip_allow:\n  - apply: in\n    ip_addrs: 127.0.0.1\n    action: allow\n    methods: ALL\n",
            encoding="utf-8",
        )

        env = dict(os.environ, TS_RUNROOT=str(ats))
        subprocess.run(["traffic_server", "-C", "verify_config", "-D", str(config)], env=env, check=True)
        diagnostics = ats / "startup.log"
        with diagnostics.open("wb") as log:
            process = subprocess.Popen(["traffic_server"], env=env, cwd=ats, stdout=log, stderr=subprocess.STDOUT)
        self.addCleanup(stop_process, process)

        def listening():
            self.assertIsNone(process.poll(), diagnostics.read_text(errors="replace"))
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.5):
                    return True
            except OSError:
                return False

        wait_until(listening, "ATS loopback listener")

class TestAtsPlayback(AtsPlaybackStack):
    def test_register_sync_issue_and_read_via_ats(self):
        self.assertEqual(hashlib.sha256(SAMPLE).hexdigest(), SAMPLE_HASH)
        print(f"sample length={len(SAMPLE)} sha256={SAMPLE_HASH}", flush=True)
        create = "/api/v1/data-sources"
        draft = {"name": "OpenList M1", "kind": "WEBDAV", "endpoint": self.endpoint, "root": "media",
                 "visibility": "PRIVATE", "credentialReference": SOURCE_REF}
        registered, _ = self.request("register OpenList", create, 201, data=draft, method="POST",
                                     key="ats_source_command", headers={"X-Step-Up-Proof": OWNER_PROOF},
                                     schema="DataSourceEnvelope")
        source = f"{create}/{registered['data']['id']}"
        accepted, _ = self.request("sync OpenList", source + ":sync", 202, data={"mode": "INCREMENTAL"},
                                   method="POST", key="ats_sync_command", schema="TaskAcceptedEnvelope")
        self.finish_task(accepted["data"])
        if self.postgres:
            replay, _ = self.request("replay completed sync", source + ":sync", 202, data={"mode": "INCREMENTAL"},
                                     method="POST", key="ats_sync_command", schema="TaskAcceptedEnvelope")
            self.assertEqual(replay["data"], accepted["data"])
            refreshed, _ = self.request("resync unchanged OpenList", source + ":sync", 202,
                                         data={"mode": "INCREMENTAL"}, method="POST", key="ats_sync_second_cmd",
                                         schema="TaskAcceptedEnvelope")
            self.finish_task(refreshed["data"])
            stop_process(self.java)
            self.start_java()
            print("Restarted Java with the same isolated PostgreSQL database", flush=True)
            reopened, _ = self.request("replay registration after restart", create, 201, data=draft, method="POST",
                                       key="ats_source_command", headers={"X-Step-Up-Proof": OWNER_PROOF},
                                       schema="DataSourceEnvelope")
            self.assertEqual(reopened["data"]["id"], registered["data"]["id"])
        inventory, _ = self.request("list OpenList source objects", source + "/objects", 200, schema="SourceObjectPage")
        [obj] = inventory["data"]["items"]
        self.assertEqual(obj["sizeBytes"], len(SAMPLE))
        asset = f"/api/v1/assets/{obj['assetId']}"
        versions, _ = self.request("list asset versions", asset + "/versions", 200, schema="AssetVersionPage")
        [version] = versions["data"]["items"]
        self.assertEqual(version["originSourceObjectId"], obj["id"])
        self.assertEqual(version["contentLength"], len(SAMPLE))
        self.start_ats()

        def issue(key):
            envelope, _ = self.request("sign playback plan", asset + "/playback-plans", 201, method="POST", key=key,
                                       data={"assetVersionId": version["id"], "supportedCodecs": ["H264"],
                                             "protocols": ["RANGE"], "allowTemporaryTranscode": False},
                                       schema="PlaybackPlanEnvelope")
            plan = envelope["data"]
            self.assertEqual(plan["assetVersionId"], version["id"])
            self.assertEqual(plan["protocol"], "RANGE")
            return plan

        traces = {}
        baseline_gets = self.dav_gets()

        def read(label, status, plan, *, actor=OWNER, byte_range=REQUEST_RANGE, if_range=None):
            before = self.dav_gets()
            headers = {"Range": byte_range, "X-Playback-Grant": plan["grant"]}
            if if_range is not None:
                headers["If-Range"] = if_range
            body, returned = self.request(label, plan["mediaPath"], status, actor=actor, headers=headers,
                                          origin=self.edge)
            delta = int(status == 206)
            if delta:
                wait_until(lambda: self.dav_gets() > before, "OpenList GET access row")
            after = self.dav_gets()
            print(f"{label} OpenList GET before={before} after={after} delta={after - before}", flush=True)
            self.assertEqual(after - before, delta)
            traces[returned["X-Trace-Id"]] = (str(status), byte_range, if_range or "-")
            if delta:
                self.assertEqual(returned["Content-Range"], f"bytes 16-63/{len(SAMPLE)}")
                self.assertEqual(returned.get_content_type(), "video/mp4")
                self.assertEqual(body, SAMPLE[16:64])
                digest = hashlib.sha256(body).hexdigest()
                self.assertEqual(digest, hashlib.sha256(SAMPLE[16:64]).hexdigest())
                print(f"{label} returned length={len(body)} sha256={digest}", flush=True)
            return body, returned

        grant = issue("ats_owner_plan_01")
        if self.postgres:
            self.assertEqual(issue("ats_owner_plan_01"), grant)
        read("ATS authorized range", 206, grant)
        read("ATS matching If-Range", 206, grant, if_range=obj["etag"])
        read("ATS cross-subject replay", 403, grant, actor=VIEWER)
        read("ATS anonymous replay", 403, grant, actor=None)
        _, headers = read("ATS out-of-bounds range", 416, grant, byte_range=f"bytes={len(SAMPLE)}-")
        self.assertEqual(headers["Content-Range"], f"bytes */{len(SAMPLE)}")
        read("ATS stale If-Range", 412, grant, if_range='"stale-m1"')

        self.request("revoke grant", f"/api/v1/playback-grants/{grant['grantId']}:revoke", 200,
                     method="POST", key="ats_revoke_command", schema="AcknowledgementEnvelope")
        read("ATS revoked replay", 403, grant)
        expiring = issue("ats_owner_plan_02")
        read("ATS range before expiry", 206, expiring)
        expires = datetime.fromisoformat(expiring["expiresAt"])
        time.sleep(max(0, (expires - datetime.now(timezone.utc)).total_seconds()) + .1)
        read("ATS expired replay", 403, expiring)

        def logged_transactions():
            if self.ats_log.exists():
                lines = self.ats_log.read_text(encoding="utf-8").splitlines()
                if len(lines) >= len(traces):
                    return lines
            return None

        lines = wait_until(logged_transactions, "ATS transaction logs")
        print("--- ATS request rows (method|app status|edge status|cache|in Range|out Range|in If-Range|out If-Range|trace) ---",
              flush=True)
        print("\n".join(lines), flush=True)
        for line in lines:
            method, app, edge, cache, in_range, out_range, in_if_range, out_if_range, trace = line.split("|")
            expected_status, expected_range, expected_if_range = traces.pop(trace)
            self.assertEqual((method, app, edge, cache), ("GET", expected_status, expected_status, "TCP_MISS"))
            self.assertEqual((in_range, out_range), (expected_range, expected_range))
            self.assertEqual((in_if_range, out_if_range), (expected_if_range, expected_if_range))
        self.assertFalse(traces)
        self.assertEqual(self.dav_gets() - baseline_gets, 3)


def interrupted(signum, _frame):
    raise InterruptedError(f"M1 stack interrupted by signal {signum}")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    unittest.main(verbosity=2)

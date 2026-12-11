#!/usr/bin/env python3
"""Run the isolated PostgreSQL, OpenList fault and ATS cache drill."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import signal
import socket
import subprocess
from threading import Thread
import time
import unittest
from urllib.request import Request, urlopen
from uuid import uuid4

from test_ats_playback import AtsPlaybackStack, REQUEST_RANGE, interrupted, wait_until
from test_webdav_playback import OWNER_PROOF, SAMPLE, SAMPLE_HASH, SOURCE_REF, VIEWER


SYNC_KEY = "fault_drill_sync_key"
SLICE = SAMPLE[16:64]
CONTENT_RANGE = f"bytes 16-63/{len(SAMPLE)}"
ATS_COLUMNS = "method|origin status|edge status|cache|in Range|out Range|in If-Range|out If-Range|trace"


def event(message):
    print(f"{datetime.now(timezone.utc).isoformat()} {message}", flush=True)


class CacheProbe(BaseHTTPRequestHandler):
    """A public synthetic Range canary for the two cache directives."""

    def do_GET(self):
        if self.path not in ("/cache-probe/public", "/cache-probe/no-store") or self.headers["Range"] != REQUEST_RANGE:
            self.send_error(400)
            return
        cache = "public, max-age=60"
        if self.path.endswith("/no-store"):
            cache += ", no-store"
        self.send_response(206)
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Range", CONTENT_RANGE)
        self.send_header("Content-Length", str(len(SLICE)))
        self.send_header("Content-Type", "video/mp4")
        self.send_header("X-Trace-Id", str(uuid4()))
        self.end_headers()
        self.wfile.write(SLICE)

    def log_message(self, _format, *args):
        pass


class TestSourceFaultsAndCache(AtsPlaybackStack):
    grant_seconds = 90

    def database(self, label, expected):
        sql = """
            SELECT 'counts', (SELECT count(*) FROM source.data_sources),
                (SELECT count(*) FROM asset.asset_versions),
                (SELECT count(*) FROM asset.playback_plans);
            SELECT 'source', id, owner_id, visibility FROM source.data_sources ORDER BY id;
            SELECT 'version', id, source_id, asset_id, version_number, content_length
                FROM asset.asset_versions ORDER BY id;
            SELECT 'plan', id, actor_id, asset_id, version_id, revoked, expires_at > clock_timestamp()
                FROM asset.playback_plans ORDER BY id;
        """
        env = os.environ
        result = subprocess.run(
            [env["M1_PG_BIN"] + "/psql", "-XAt", "-v", "ON_ERROR_STOP=1", "--host", env["M1_PG_SOCKET"],
             "--port", env["M1_PG_PORT"], "--username", env["GUIZE_M1_PG_USER"], "m1_playback",
             "-c", sql], text=True, capture_output=True, check=True,
        )
        event(f"PostgreSQL {label}")
        print(result.stdout, end="", flush=True)
        counts, *rows = result.stdout.splitlines()
        self.assertEqual(tuple(map(int, counts.split("|")[1:])), expected)
        return [row.split("|") for row in rows]

    def begin_faulted_sync(self, attempt):
        # Freeze the real origin and wait for a live request in its TCP accept queue.
        self.openlist.send_signal(signal.SIGSTOP)
        event(f"attempt {attempt}: SIGSTOP OpenList pid={self.openlist.pid}")
        accepted = self.sync("same-key sync attempt")

        def pending():
            result = subprocess.check_output(
                ["ss", "-Hnt", "state", "established", f"( sport = :{self.dav_port} )"], text=True,
            )
            return next((row for row in result.splitlines() if int(row.split()[0]) > 0), None)

        waiting = wait_until(pending, "WebDAV request queued at real OpenList socket", timeout=2)
        event(f"kernel queued request (Recv-Q Send-Q Local Peer): {waiting.strip()}")
        task, _ = self.request("sync in progress", accepted["statusUrl"], 200, schema="TaskEnvelope", record=True)
        self.assertEqual(task["data"]["status"], "RUNNING")
        return accepted

    def sync(self, label, *, mode="INCREMENTAL", status=202):
        envelope, _ = self.request(label, self.source + ":sync", status, data={"mode": mode}, method="POST",
                                   key=SYNC_KEY, schema="TaskAcceptedEnvelope" if status == 202 else None)
        return envelope.get("data")

    def stop_openlist(self):
        self.openlist.kill()
        self.assertEqual(self.openlist.wait(timeout=5), -signal.SIGKILL)
        with socket.socket() as probe:
            probe.settimeout(.5)
            with self.assertRaises(ConnectionRefusedError):
                probe.connect(("127.0.0.1", self.dav_port))
        event(f"SIGKILL OpenList pid={self.openlist.pid}; loopback listener refused connection")

    def recover_openlist(self):
        self.launch_openlist()
        event(f"restarted OpenList pid={self.openlist.pid}; /ping returned 200")

    def assert_failed(self, accepted, attempt):
        self.finish_task(accepted, expected="FAILED")
        envelope, _ = self.request("raw failed task response", accepted["statusUrl"], 200,
                                   schema="TaskEnvelope", record=True)
        self.assertEqual(envelope["data"]["failure"],
                         {"code": "SOURCE_UNAVAILABLE", "retryable": True, "attempts": attempt, "details": {}})
        self.assertEqual(envelope["data"]["id"], accepted["taskId"])
        self.assertEqual(envelope["data"]["revision"], attempt * 3)
        self.database(f"after failed attempt {attempt}", (1, 0, 0))

    def start_probe(self):
        probe = ThreadingHTTPServer(("127.0.0.1", 0), CacheProbe)
        worker = Thread(target=probe.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(probe.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(probe.shutdown)
        self.start_ats(probe_port=probe.server_port)

    def ats_rows(self, count):
        def read():
            if self.ats_log.is_file():
                rows = self.ats_log.read_text(encoding="utf-8").splitlines()
                if len(rows) >= count:
                    return rows
            return None

        return wait_until(read, f"{count} ATS transaction rows")

    def assert_cache_probes(self):
        probes = {}
        for name in ("public", "no-store"):
            for attempt in (1, 2):
                request = Request(f"{self.edge}/cache-probe/{name}", headers={"Range": REQUEST_RANGE})
                with urlopen(request, timeout=5) as response:
                    self.assertEqual(response.status, 206)
                    self.assertEqual(response.headers["Content-Range"], CONTENT_RANGE)
                    self.assertEqual(response.read(), SLICE)
                    policy = "public, max-age=60" + (", no-store" if name == "no-store" else "")
                    self.assertEqual(response.headers["Cache-Control"], policy)
                    trace = response.headers["X-Trace-Id"]
                    event(f"ATS probe {name}/{attempt} status=206 cache-control={response.headers['Cache-Control']} "
                          f"range={CONTENT_RANGE} trace={trace}")
                    probes[name, attempt] = trace
                self.ats_rows(len(probes))

        rows = self.ats_rows(4)
        for index, ((name, attempt), trace) in enumerate(probes.items()):
            status = "TCP_HIT" if name == "public" and attempt == 2 else "TCP_MISS"
            columns = rows[index].split("|")
            self.assertEqual((columns[2], columns[3], columns[-1]), ("206", status, trace))
        self.assertEqual(probes["public", 1], probes["public", 2])
        self.assertNotEqual(probes["no-store", 1], probes["no-store", 2])

    def test_fault_recovery_and_private_cache_isolation(self):
        self.assertTrue(self.postgres, "use edge/ats/m1-local-up.sh --fault-drill")
        self.assertEqual(hashlib.sha256(SAMPLE).hexdigest(), SAMPLE_HASH)
        event(f"source sample bytes={len(SAMPLE)} sha256={SAMPLE_HASH}")
        create = "/api/v1/data-sources"
        draft = {"name": "OpenList fault drill", "kind": "WEBDAV", "endpoint": self.endpoint, "root": "media",
                 "visibility": "PRIVATE", "credentialReference": SOURCE_REF}
        registered, _ = self.request("register OpenList", create, 201, data=draft, method="POST",
                                     key="fault_drill_source", headers={"X-Step-Up-Proof": OWNER_PROOF},
                                     schema="DataSourceEnvelope")
        self.source = f"{create}/{registered['data']['id']}"
        self.database("after registration", (1, 0, 0))

        accepted = self.begin_faulted_sync(1)
        self.stop_openlist()
        self.assert_failed(accepted, 1)
        self.recover_openlist()

        media = self.work / "mount/media/sample.mp4"
        mode = media.stat().st_mode & 0o777
        prior_requests = len(self.dav_requests())
        try:
            self.assertEqual(self.begin_faulted_sync(2), accepted)
            media.chmod(0)
            event("chmod 000 on the OpenList source file; SIGCONT lets OpenList list it and fail to open it")
            self.openlist.send_signal(signal.SIGCONT)
            self.assert_failed(accepted, 2)
            wait_until(lambda: len(self.dav_requests()) >= prior_requests + 2, "native OpenList access rows")
            self.assertEqual(self.dav_requests()[prior_requests:], [
                ("207", "PROPFIND", "/dav/media/"), ("500", "HEAD", "/dav/media/sample.mp4"),
            ])
        finally:
            media.chmod(mode)
            self.openlist.send_signal(signal.SIGCONT)
        event("restored OpenList source file permissions")

        started = time.monotonic()
        self.assertEqual(self.begin_faulted_sync(3), accepted)
        try:
            self.assert_failed(accepted, 3)
            elapsed = time.monotonic() - started
            self.assertGreaterEqual(elapsed, 2.9)
            event(f"OpenList still suspended when sync failed after {elapsed:.3f}s")
        finally:
            self.openlist.send_signal(signal.SIGCONT)
        event("SIGCONT OpenList after connector timeout")

        self.sync("changed payload on failed key", mode="RECONCILE", status=409)
        before_retry = self.dav_gets()
        with ThreadPoolExecutor(max_workers=2) as pool:
            retries = [pool.submit(self.sync, label) for label in ("recovered same key", "concurrent same key")]
            self.assertEqual([retry.result() for retry in retries], [accepted, accepted])
        success = self.finish_task(accepted)
        self.assertEqual(success["revision"], 12)
        self.assertEqual(self.sync("replay successful sync"), accepted)
        self.assertEqual(self.dav_gets() - before_retry, 1)
        event(f"concurrent same-key retry and successful replay OpenList GET delta={self.dav_gets() - before_retry}")
        self.database("after successful retry and replay", (1, 1, 0))

        inventory, _ = self.request("list source objects", self.source + "/objects", 200, schema="SourceObjectPage")
        [obj] = inventory["data"]["items"]
        asset = f"/api/v1/assets/{obj['assetId']}"
        versions, _ = self.request("list asset versions", asset + "/versions", 200, schema="AssetVersionPage")
        [version] = versions["data"]["items"]
        self.assertEqual(version["versionNumber"], 1)
        self.assertEqual(version["contentLength"], len(SAMPLE))
        self.assertEqual(version["originSourceObjectId"], obj["id"])

        self.start_probe()
        self.assert_cache_probes()
        sign = {"assetVersionId": version["id"], "supportedCodecs": ["H264"], "protocols": ["RANGE"],
                "allowTemporaryTranscode": False}
        plan_envelope, plan_headers = self.request("owner signs plan", asset + "/playback-plans", 201, method="POST",
                                        key="fault_drill_owner_plan", data=sign, schema="PlaybackPlanEnvelope")
        event("201 response headers: " + "; ".join(
            f"{name}: {plan_headers[name]}" for name in ("Cache-Control", "Content-Type", "X-Trace-Id")
        ))
        plan = plan_envelope["data"]
        self.request("viewer signing denied", asset + "/playback-plans", 403, actor=VIEWER, method="POST",
                     key="fault_drill_viewer_plan", data=sign, record=True)
        source, _, grant = self.database("after owner sign and viewer deny", (1, 1, 1))
        self.assertEqual(grant, ["plan", plan["grantId"], source[2], obj["assetId"], version["id"], "f", "t"])

        headers = {"Range": REQUEST_RANGE, "X-Playback-Grant": plan["grant"]}
        traces = {}

        def playback(label, status, **identity):
            body, returned = self.request(label, plan["mediaPath"], status, headers=headers,
                                          origin=self.edge, record=True, **identity)
            traces[returned["X-Trace-Id"]] = str(status)
            if status == 206:
                self.assertEqual(returned["Content-Range"], CONTENT_RANGE)
                self.assertEqual(returned.get_content_type(), "video/mp4")
                self.assertEqual(body, SLICE)
            else:
                self.assertNotIn("Content-Range", returned)
                self.assertEqual(returned.get_content_type(), "application/json")
            return body

        event("owner and viewer request the same media URL, grant and Range in sequence")
        playback("owner cache-isolation Range", 206)
        before_viewer = self.dav_gets()
        self.assertEqual(playback("viewer cache-isolation Range", 403, actor=VIEWER)["code"], "ACCESS_DENIED")
        self.assertEqual(self.dav_gets(), before_viewer)
        event(f"viewer request OpenList GET delta={self.dav_gets() - before_viewer}")

        self.stop_openlist()
        failed = playback("issued grant while source is down", 503)
        self.assertEqual(failed["code"], "SOURCE_UNAVAILABLE")
        self.assertEqual(failed["details"], {})
        self.recover_openlist()
        playback("same grant after OpenList recovery", 206)

        rows = self.ats_rows(4 + len(traces))
        print(f"--- ATS request rows ({ATS_COLUMNS}) ---", flush=True)
        print("\n".join(rows), flush=True)
        for line, (trace, status) in zip(rows[4:], traces.items(), strict=True):
            method, origin, edge, cache, incoming, outgoing, _, _, logged = line.split("|")
            self.assertEqual((method, edge, cache, logged), ("GET", status, "TCP_MISS", trace))
            # The Range cache plugin temporarily normalizes the upstream 206 to 200 for storage.
            self.assertEqual(origin, "200" if status == "206" else status)
            # For an error the plugin leaves the client Range removed in ATS's final log snapshot.
            self.assertEqual(incoming, REQUEST_RANGE if status == "206" else "-")
            self.assertEqual(outgoing, REQUEST_RANGE)
        _, _, after_grant = self.database("after source recovery and ATS checks", (1, 1, 1))
        self.assertEqual(after_grant, grant)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Play, seek and exercise grant lifetime in Chromium against the local M1 stack."""
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import subprocess
import tempfile
from threading import Thread
import time
import unittest
from urllib.parse import urlsplit
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from test_ats_playback import AtsPlaybackStack, loopback_port, stop_process, wait_until
from test_webdav_playback import OWNER, OWNER_PROOF, ROOT, SOURCE_REF, VIEWER

MEDIA_RANGE = re.compile(r"bytes (\d+)-(\d+)/(\d+)")
FFMPEG_ARGS = (
    "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file,pipe",
    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=15", "-t", "32",
    "-an", "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p",
    "-g", "15", "-sc_threshold", "0", "-crf", "18", "-movflags", "+faststart",
)


class AtsResponseCapture(BaseHTTPRequestHandler):
    """Retain the actual ATS response for each browser trace before relaying it unchanged."""

    def do_GET(self):
        upstream = HTTPConnection("127.0.0.1", self.server.ats_port, timeout=18)
        try:
            headers = {name: self.headers[name] for name in ("Authorization", "X-Playback-Grant", "Range", "If-Range")
                       if name in self.headers}
            upstream.request("GET", self.path, headers=headers)
            response = upstream.getresponse()
            body = response.read(1048577)
            if len(body) > 1048576:
                self.send_error(502)
                return
            trace = response.getheader("X-Trace-Id")
            match = MEDIA_RANGE.fullmatch(response.getheader("Content-Range", ""))
            if trace and response.status == 206 and match:
                start, end, total = map(int, match.groups())
                self.server.observed[trace] = (total, len(body), hashlib.sha256(body).hexdigest(),
                                               body == self.server.sample[start:end + 1])
            self.send_response(response.status)
            for name in ("Content-Type", "Content-Range", "Accept-Ranges", "ETag", "X-Trace-Id", "Cache-Control"):
                if value := response.getheader(name):
                    self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # Chromium can cancel an old range when a seek starts.
        finally:
            upstream.close()

    def log_message(self, *_):
        pass


class TestBrowserPlayback(AtsPlaybackStack):
    def setUp(self):
        with tempfile.TemporaryDirectory(prefix="guize-m1-browser-sample-") as temp:
            sample = Path(temp) / "sample.mp4"
            ffmpeg = os.environ.get("M1_FFMPEG", "ffmpeg")
            version = subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()[0]
            subprocess.run([ffmpeg, *FFMPEG_ARGS, str(sample)], check=True)
            self.sample = sample.read_bytes()
        print(f"{version}\nFFmpeg args={FFMPEG_ARGS}\n"
              f"sample bytes={len(self.sample)} sha256={hashlib.sha256(self.sample).hexdigest()}", flush=True)
        self.assertGreater(len(self.sample), 4 * 65536)
        super().setUp()
        self.start_ats()
        capture = ThreadingHTTPServer(("127.0.0.1", 0), AtsResponseCapture)
        capture.ats_port = urlsplit(self.edge).port
        capture.observed = {}
        capture.sample = self.sample
        Thread(target=capture.serve_forever, daemon=True).start()
        self.addCleanup(capture.server_close)
        self.addCleanup(capture.shutdown)
        self.observed = capture.observed
        self.port = loopback_port()
        self.origin = f"http://127.0.0.1:{self.port}"
        server = subprocess.Popen([
            os.environ.get("M1_NODE", "node"), str(ROOT / "player/serve.mjs"),
            "--port", str(self.port), "--api-base", self.api + "/api/v1/",
            "--media-base", f"http://127.0.0.1:{capture.server_port}/media/v1/",
        ])
        self.addCleanup(stop_process, server)
        def player_ready():
            self.assertIsNone(server.poll())
            try:
                with urlopen(self.origin, timeout=1) as response:
                    return response.status == 200
            except URLError:
                return False

        wait_until(player_ready, "player loopback listener")

        create = "/api/v1/data-sources"
        registered, _ = self.request("register browser sample", create, 201, method="POST", key="browser_register",
                                     data={"name": "Browser M1", "kind": "WEBDAV", "endpoint": self.endpoint,
                                           "root": "media", "visibility": "PRIVATE", "credentialReference": SOURCE_REF},
                                     headers={"X-Step-Up-Proof": OWNER_PROOF}, schema="DataSourceEnvelope")
        source = f"{create}/{registered['data']['id']}"
        accepted, _ = self.request("sync browser sample", source + ":sync", 202, method="POST",
                                   data={"mode": "INCREMENTAL"}, key="browser_sync_command", schema="TaskAcceptedEnvelope")
        self.finish_task(accepted["data"])
        inventory, _ = self.request("find browser asset", source + "/objects", 200, schema="SourceObjectPage")
        [obj] = inventory["data"]["items"]
        self.assertEqual(obj["sizeBytes"], len(self.sample))
        self.asset = obj["assetId"]

    def verify_range(self, response):
        self.assertTrue(response.from_service_worker)
        self.assertEqual(response.status, 206)
        match = MEDIA_RANGE.fullmatch(response.header_value("content-range") or "")
        self.assertIsNotNone(match, "Chromium did not receive a valid Content-Range")
        start, end, total = map(int, match.groups())
        self.assertEqual(total, len(self.sample))
        self.assertTrue(response.request.header_value("range").startswith(f"bytes={start}-"))
        trace = response.header_value("x-trace-id")
        self.assertTrue(trace)
        captured_total, length, digest, byte_match = self.observed[trace]
        self.assertEqual(captured_total, total)
        self.assertEqual(length, end - start + 1)
        self.assertTrue(byte_match, "ATS response differs from the exact source sample slice")

        def ats_row():
            if self.ats_log.exists():
                return next((line for line in self.ats_log.read_text().splitlines() if line.endswith("|" + trace)), None)
            return None

        row = wait_until(ats_row, "ATS log for Chromium range")
        method, app, edge, cache, inbound, outbound, _, _, _ = row.split("|")
        self.assertEqual((method, app, edge, cache), ("GET", "206", "206", "TCP_MISS"))
        self.assertEqual(inbound, outbound)
        self.assertTrue(inbound.startswith(f"bytes={start}-"))
        print(f"Chromium Range {response.request.header_value('range')} -> 206 bytes {start}-{end}/{total} "
              f"length={length} sha256={digest} byte_match={byte_match}\nATS {row}", flush=True)
        return start

    @staticmethod
    def is_plan(response):
        return response.request.method == "POST" and urlsplit(response.url).path.endswith("/playback-plans")

    @staticmethod
    def is_media(response):
        return response.request.resource_type == "media" and urlsplit(response.url).path.startswith("/media/v1/")

    def load(self, page, identity, expected=201):
        page.goto(self.origin, wait_until="networkidle")
        page.get_by_label("资产 ID").fill(self.asset)
        page.get_by_label("用户会话凭据").fill(identity)
        with page.expect_response(lambda response: response.status == expected and (
            self.is_plan(response) if expected == 201 else urlsplit(response.url).path.endswith("/versions")
        )) as pending:
            page.get_by_role("button", name="加载视频").click()
        return pending.value

    def test_browser_play_seek_and_authorization(self):
        launch = {"headless": True}
        if executable := os.environ.get("M1_CHROMIUM"):
            launch["executable_path"] = executable
        evidence = os.environ.get("M1_BROWSER_SCREENSHOT")
        with sync_playwright() as playwright, playwright.chromium.launch(**launch) as browser:
            print(f"Chromium {browser.version}", flush=True)
            page = browser.new_page(viewport={"width": 1000, "height": 700})
            errors, media, plans, probes = [], [], [], []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def record(response):
                if self.is_media(response):
                    media.append(response)
                if self.is_plan(response):
                    plans.append(response)
                if (urlsplit(response.url).path.startswith("/media/v1/") and
                        response.request.resource_type == "fetch"):
                    probes.append((response.status, response.header_value("x-trace-id")))

            page.on("response", record)
            self.load(page, VIEWER, 403)
            expect(page.get_by_role("status")).to_have_text("没有此资产的播放权限")
            self.assertFalse(media)
            self.assertFalse(plans)
            print("Cross-subject asset access returned 403 and never requested media", flush=True)

            first = self.load(page, OWNER)
            first_plan = first.json()["data"]
            video = page.locator("video")
            expect(page.get_by_role("status")).to_have_text("可以播放")
            video.evaluate("video => { video.muted = true; return video.play(); }")
            wait_until(lambda: video.evaluate("video => video.currentTime > 0.15"), "video advancing")
            print("Native video started and playback time advanced", flush=True)
            initial = next(response for response in media if response.status == 206)
            before_seek = {response.request.header_value("range") for response in media}
            target = video.evaluate("video => video.duration * 0.55")

            def new_range(response):
                if not self.is_media(response) or response.status != 206 or response.url != self.origin + first_plan["mediaPath"]:
                    return False
                requested = response.request.header_value("range")
                match = MEDIA_RANGE.fullmatch(response.header_value("content-range") or "")
                return match is not None and int(match[1]) > 65536 and requested not in before_seek

            with page.expect_response(new_range) as after_seek:
                video.evaluate("(video, target) => { video.currentTime = target; }", target)
            sought = after_seek.value
            wait_until(lambda: video.evaluate("""(video, target) => {
              return !video.seeking && video.currentTime >= target - 0.2 && video.currentTime < target + 2;
            }""", target), "decoded video at the seek target")
            position = video.evaluate("video => video.currentTime")
            self.assertEqual(self.verify_range(initial), 0)
            self.assertGreater(self.verify_range(sought), 65536)
            print(f"Seek target={target:.3f}s actual={position:.3f}s", flush=True)
            deadline = time.monotonic() + 10
            while len(plans) < 2 and time.monotonic() < deadline:
                page.wait_for_timeout(100)
            self.assertEqual(len(plans), 2, (
                page.get_by_role("status").inner_text(), probes,
                [(response.status, response.header_value("x-trace-id")) for response in media],
            ))
            renewed = plans[1]
            current = renewed.json()["data"]
            self.assertEqual(renewed.status, 201)
            self.assertNotEqual(first.request.header_value("Idempotency-Key"),
                                renewed.request.header_value("Idempotency-Key"))
            self.assertEqual(current["assetVersionId"], first_plan["assetVersionId"])
            self.assertNotEqual(current["grantId"], first_plan["grantId"])
            wait_until(lambda: video.evaluate("""(video, { path, target }) => {
              return video.currentSrc.endsWith(path) && !video.paused && video.currentTime > target;
            }""", {"path": current["mediaPath"], "target": target}), "playback after renewal")
            print("Pre-expiry renewal issued a new grant and resumed the same version and position", flush=True)
            if evidence:
                presented = video.evaluate("""video => new Promise(resolve => {
                  video.requestVideoFrameCallback((_, frame) => resolve(frame.mediaTime));
                })""")
                self.assertGreater(presented, target)
                page.screenshot(path=evidence, timeout=5000)

            self.request("revoke active browser grant", f"/api/v1/playback-grants/{current['grantId']}:revoke",
                         200, method="POST", key="browser_revoke_command", schema="AcknowledgementEnvelope")
            expect(page.get_by_role("status")).to_have_text("授权已失效", timeout=9000)
            self.assertTrue(video.evaluate("video => video.paused && !video.hasAttribute('src')"))
            self.assertEqual(len(plans), 2)
            print("Active revocation stopped playback and did not mint a replacement grant", flush=True)

            second = browser.new_page()
            second.on("pageerror", lambda error: errors.append(str(error)))
            second_requests = []
            second.on("request", lambda request: second_requests.append(request)
                      if request.method == "POST" and urlsplit(request.url).path.endswith("/playback-plans") else None)
            self.load(second, OWNER)
            expect(second.get_by_role("status")).to_have_text("可以播放")
            second.locator("video").evaluate("video => { video.muted = true; return video.play(); }")
            held = []
            second.route("**/playback-plans", lambda route: held.append(route))
            expect(second.get_by_role("status")).to_have_text("授权已失效", timeout=11000)
            self.assertEqual(len(held), 1)
            self.assertEqual(len(second_requests), 2)
            self.assertTrue(second.locator("video").evaluate("video => video.paused && !video.hasAttribute('src')"))
            held[0].abort()
            expect(second.get_by_role("status")).to_have_text("授权已失效")
            self.assertEqual(len(second_requests), 2)
            self.assertFalse(errors)
            print("Outstanding renewal at expiry was aborted and playback stayed stopped without retry", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

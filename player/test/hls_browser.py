"""Check the Player's HLS transport boundary with the retained synthetic AV1 VOD."""

from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
import yaml


def check(player_origin, repository, retained):
    proof = json.loads((retained / "result.json").read_bytes())
    assert proof["sample"]["synthetic"] and proof["segmentFrames"] == [96, 96]
    manifest = "/media/v1/grt_example01/rnd_example01"
    files = {
        manifest: ("play.m3u8", "application/vnd.apple.mpegurl"),
        "/media/v1/grt_example01/init.mp4": ("init.mp4", "video/mp4"),
        "/media/v1/grt_example01/segment_000.m4s": ("segment_000.m4s", "video/iso.segment"),
        "/media/v1/grt_example01/segment_001.m4s": ("segment_001.m4s", "video/iso.segment"),
    }
    payloads = {}
    for route, (name, mime) in files.items():
        raw = (retained / name).read_bytes()
        assert sha256(raw).hexdigest() == proof["outputs"][name]
        payloads[route] = (raw, mime)
    operation = yaml.safe_load((repository / "contracts/openapi/playback/paths.yaml").read_bytes())
    ready = operation["/assets/{assetId}/playback-plans"]["post"]["responses"]["201"]
    ready = ready["content"]["application/json"]["examples"]["illustrative"]["value"]
    ready["data"].update(protocol="HLS", mediaPath=manifest, expiresAt="2099-01-01T00:00:00Z")
    requests, unexpected, errors = [], [], []

    def fetch_media(route):
        path = urlsplit(route.request.url).path
        if path not in payloads or route.request.method != "GET":
            unexpected.append(path)
            route.abort()
            return
        requests.append(path)
        payload, mime = payloads[path]
        route.fulfill(status=200, content_type=mime, body=payload)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda req: unexpected.append(req.url)
                    if urlsplit(req.url).netloc != urlsplit(player_origin).netloc else None)
            page.route(player_origin + "/media/**", fetch_media)
            page.goto(player_origin + "/test/fixture.html", wait_until="networkidle")
            page.evaluate(r"""async ready => {
              const { player, request } = fixture;
              const codec = 'video/mp4; codecs="av01.0.00M.08"';
              const once = (target, name) => new Promise(resolve => {
                target.addEventListener(name, resolve, { once: true });
              });
              window.hlsClosed = false;
              await player.open({ ...request, protocols: ["HLS"] }, {
                createPlan: () => fixture.ready(ready),
                async attach(video, plan, { signal }) {
                  if (plan.protocol !== "HLS" || !MediaSource.isTypeSupported(codec)) {
                    throw new Error("The fixed AV1 fixture requires AV1 MediaSource");
                  }
                  const manifest = new URL(plan.mediaPath, location.href);
                  const response = await fetch(manifest, { signal });
                  if (!response.ok) throw new Error("HLS manifest failed");
                  const lines = (await response.text()).trim().split(/\r?\n/);
                  const init = lines.find(line => line.startsWith("#EXT-X-MAP:"));
                  const segments = lines.filter(line => line && !line.startsWith("#"));
                  if (lines[0] !== "#EXTM3U" || lines.at(-1) !== "#EXT-X-ENDLIST" ||
                      !init || segments.length !== 2) throw new Error("Unexpected fixed VOD manifest");
                  const source = new MediaSource();
                  const opened = once(source, "sourceopen");
                  const objectUrl = URL.createObjectURL(source);
                  signal.addEventListener("abort", () => {
                    URL.revokeObjectURL(objectUrl);
                    window.hlsClosed = true;
                  }, { once: true });
                  video.src = objectUrl;
                  await opened;
                  const buffer = source.addSourceBuffer(codec);
                  for (const name of [init.split('"')[1], ...segments]) {
                    const next = await fetch(new URL(name, manifest), { signal });
                    if (!next.ok) throw new Error("HLS fragment failed");
                    const bytes = await next.arrayBuffer();
                    const appended = once(buffer, "updateend");
                    buffer.appendBuffer(bytes);
                    await appended;
                    if (buffer.buffered.length > 1) throw new Error("Discontinuous HLS fixture");
                  }
                  source.endOfStream();
                },
              });
            }""", ready)
            player = page.locator("guize-player")
            expect(player).to_have_attribute("data-state", "ready")
            playback = page.evaluate("""async () => {
              const video = fixture.player.shadowRoot.querySelector("video");
              const seek = time => new Promise((resolve, reject) => {
                const timeout = setTimeout(() => reject(new Error("HLS seek timeout")), 3000);
                video.addEventListener("seeked", () => {
                  clearTimeout(timeout);
                  resolve(video.currentTime);
                }, { once: true });
                video.currentTime = time;
              });
              return {
                before: await seek(3.75), after: await seek(4.25),
                duration: video.duration, width: video.videoWidth, height: video.videoHeight,
                bufferedEnd: video.buffered.end(0), decoded: video.getVideoPlaybackQuality().totalVideoFrames,
              };
            }""")
            assert playback["before"] < 4 < playback["after"]
            assert abs(playback["duration"] - 8) < 0.001
            assert playback["bufferedEnd"] >= 7.95 and playback["decoded"] >= 3
            assert (playback["width"], playback["height"]) == (320, 180)
            page.evaluate("fixture.player.remove()")
            assert page.evaluate("window.hlsClosed && !fixture.player.shadowRoot.querySelector('video')")
            assert requests == list(files) and not unexpected and not errors, (requests, unexpected, errors)
            return {
                "browser": browser.version,
                "syntheticInputSha256": proof["sample"]["sha256"],
                "fixtureFiles": {name: proof["outputs"][name] for name, _ in files.values()},
                "httpRequestOrder": [files[path][0] for path in requests],
                "playback": playback,
                "removedAdapterOnUnmount": True,
                "unexpectedRequests": unexpected,
                "browserErrors": errors,
            }
        finally:
            browser.close()


if __name__ == "__main__":
    repository, retained = (Path(value) for value in sys.argv[1:])
    package = Path(__file__).resolve().parents[1]
    handler = partial(SimpleHTTPRequestHandler, directory=package)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            print(json.dumps(check(f"http://127.0.0.1:{server.server_port}", repository, retained), indent=2))
        finally:
            server.shutdown()
            thread.join()

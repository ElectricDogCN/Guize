"""Exercise the standalone player against the frozen illustrative responses."""

from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
import yaml


def exercise(repository, origin, retained=None):
    playback = repository / "contracts/openapi/playback/paths.yaml"
    spec = yaml.safe_load(playback.read_bytes())
    operation = spec["/assets/{assetId}/playback-plans"]["post"]
    assert operation["operationId"] == "createPlaybackPlan"

    def example(status):
        return operation["responses"][status]["content"]["application/json"]["examples"]["illustrative"]["value"]

    accepted, ready = example("202"), example("201")
    ready["data"]["expiresAt"] = "2099-01-01T00:00:00Z"
    observed = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            errors, external = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: external.append(request.url)
                    if urlparse(request.url).netloc != urlparse(origin).netloc else None)
            page.goto(origin + "/test/fixture.html", wait_until="networkidle")
            player = page.locator("guize-player")
            status = player.get_by_role("status", include_hidden=True)
            expect(player).to_have_attribute("data-state", "idle")

            page.evaluate("""async body => {
              const f = window.fixture;
              await f.player.open(f.request, {
                createPlan: () => ({ status: 202, body }),
                attach: () => { throw new Error("Queued media must never attach"); },
              });
            }""", accepted)
            expect(status).to_have_text("正在准备播放")
            expect(player.locator("video")).to_have_count(0)
            assert page.evaluate("fixture.events") == [{
                "taskId": accepted["data"]["taskId"], "statusUrl": accepted["data"]["statusUrl"],
            }]
            observed.append("202 queues and emits the OpenAPI task identity without attaching media")

            page.evaluate("""async body => {
              const f = window.fixture;
              await f.player.open(f.request, { createPlan: () => f.ready(body), attach: f.attach.bind(f) });
            }""", ready)
            expect(status).to_have_text("可以播放")
            expect(player.locator("video")).to_have_attribute("controls", "")
            assert page.evaluate("fixture.player.shadowRoot.querySelector('video').readyState") >= 2
            observed.append("201 waits for actual media data before showing ready")

            for case in ("version", "expiry", "unavailable"):
                page.evaluate("""async ([body, kind]) => {
                  const f = window.fixture;
                  const plan = structuredClone(body);
                  if (kind === "version") plan.data.assetVersionId = "ver_example02";
                  if (kind === "expiry") plan.data.expiresAt = "2000-01-01T00:00:00Z";
                  await f.player.open(f.request, {
                    createPlan: () => kind === "unavailable"
                      ? { status: 422, body: { code: "MEDIA_UNSUPPORTED" } }
                      : f.ready(plan),
                    attach: () => { throw new Error("Unavailable media must never attach"); },
                  });
                }""", [ready, case])
                expect(status).to_have_text("暂时无法播放")
                expect(player.locator("video")).to_have_count(0)
            assert page.evaluate("fixture.tracks[0].readyState") == "ended"
            observed.append("version mismatch, expired plan and unsupported response clear old media")

            page.evaluate("""async ([ready, queued]) => {
              const f = window.fixture;
              let resolve;
              const stale = f.player.open(f.request, {
                createPlan: (request, { signal }) => {
                  f.stale = signal;
                  return new Promise(done => { resolve = done; });
                },
                attach: () => { f.staleAttached = true; },
              });
              await f.player.open(f.request, { createPlan: () => ({ status: 202, body: queued }) });
              resolve(f.ready(ready));
              await stale;
            }""", [ready, accepted])
            expect(status).to_have_text("正在准备播放")
            assert page.evaluate("fixture.stale.aborted && !fixture.staleAttached")
            observed.append("late result after asset change cannot attach or change state")

            page.evaluate("""async body => {
              const f = window.fixture;
              await f.player.open(f.request, { createPlan: () => f.ready(body), attach: f.attach.bind(f) });
            }""", ready)
            expect(status).to_have_text("可以播放")
            assert page.evaluate("""() => {
              const f = window.fixture;
              f.player.remove();
              return f.tracks.every(track => track.readyState === "ended") &&
                f.signals.every(signal => signal.aborted) &&
                !f.player.shadowRoot.querySelector("video");
            }""")
            observed.append("unmount stops media tracks and aborts and removes the active adapter")
            if retained:
                check_retained_av1(page, origin, ready, retained, observed)
            assert not errors and not external, (errors, external)
            print(json.dumps({"browser": browser.version, "passed": observed}, indent=2))
        finally:
            browser.close()


def check_retained_av1(page, origin, ready, retained, observed):
    proof = json.loads((retained / "result.json").read_bytes())
    assert proof["sample"]["synthetic"] and proof["segmentFrames"] == [96, 96]
    assert proof["continuousDecodedFrames"] == 192
    fragments = []
    for name in ("init.mp4", "segment_000.m4s", "segment_001.m4s"):
        data = (retained / name).read_bytes()
        assert sha256(data).hexdigest() == proof["outputs"][name]
        fragments.append(data)
    payload = b"".join(fragments)
    page.route(origin + "/retained-av1.mp4", lambda route: route.fulfill(
        status=200, content_type="video/mp4", body=payload,
    ))
    page.evaluate("""async body => {
      const f = window.fixture;
      document.body.append(f.player);
      await f.player.open(f.request, {
        createPlan: () => f.ready(body),
        async attach(video, plan, { signal }) {
          const response = await fetch("/retained-av1.mp4", { signal });
          const payload = await response.blob();
          if (signal.aborted) return;
          const url = URL.createObjectURL(payload);
          signal.addEventListener("abort", () => URL.revokeObjectURL(url), { once: true });
          video.src = url;
        },
      });
    }""", ready)
    player = page.locator("guize-player")
    expect(player).to_have_attribute("data-state", "ready")
    timings = page.evaluate("""async () => {
      const video = fixture.player.shadowRoot.querySelector("video");
      const seek = seconds => new Promise((resolve, reject) => {
        const deadline = setTimeout(() => reject(new Error("Synthetic AV1 seek timed out")), 3000);
        video.addEventListener("seeked", () => {
          clearTimeout(deadline);
          resolve(video.currentTime);
        }, { once: true });
        video.currentTime = seconds;
      });
      const before = await seek(3.75);
      const after = await seek(4.25);
      return { before, after, duration: video.duration, width: video.videoWidth, height: video.videoHeight,
        ready: video.readyState, decoded: video.getVideoPlaybackQuality().totalVideoFrames };
    }""")
    assert timings["before"] < 4 < timings["after"]
    assert abs(timings["duration"] - 8) < 0.001 and (timings["width"], timings["height"]) == (320, 180)
    assert timings["ready"] >= 2 and timings["decoded"] >= 3
    page.evaluate("fixture.player.close()")
    observed.append({
        "retainedSyntheticAv1": timings,
        "originalInputSha256": proof["sample"]["sha256"],
        "originalFragmentHashesVerified": True,
    })


if __name__ == "__main__":
    package = Path(__file__).resolve().parents[1]
    handler = partial(SimpleHTTPRequestHandler, directory=package)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            retained = Path(sys.argv[2]) if len(sys.argv) > 2 else None
            exercise(Path(sys.argv[1]), f"http://127.0.0.1:{server.server_port}", retained)
        finally:
            server.shutdown()
            thread.join()

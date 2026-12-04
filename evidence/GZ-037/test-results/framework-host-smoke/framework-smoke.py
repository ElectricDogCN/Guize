"""Verify the same player package in both existing frontend framework baselines."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread

from playwright.sync_api import expect, sync_playwright


def check(origin):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            issues = []
            page.on("pageerror", lambda error: issues.append(str(error)))
            page.goto(origin, wait_until="networkidle")
            for host in ("react", "vue"):
                player = page.locator(f"#{host} guize-player")
                expect(player).to_have_attribute("data-state", "idle")
                result = player.evaluate("""async player => {
                  const request = {assetVersionId: "ver_example01", protocols: ["RANGE"]};
                  await player.open(request, {
                    createPlan: () => ({status: 202, body: {code: "ACCEPTED", data: {
                      taskId: "tsk_example01", statusUrl: "/api/v1/tasks/tsk_example01",
                    }}}),
                  });
                  return [player.dataset.state, player.shadowRoot.querySelector("video") === null];
                }""")
                assert result == ["queued", True]
                player.evaluate("""(player, host) => {
                  void player.open({}, {
                    createPlan: (_, {signal}) => {
                      window.hostSignal = signal;
                      return new Promise(() => {});
                    },
                  });
                  window.playerHosts[host].unmount();
                }""", host)
                expect(player).to_have_count(0)
                assert page.evaluate("window.hostSignal.aborted")
            assert not issues, issues
            return browser.version
        finally:
            browser.close()


if __name__ == "__main__":
    handler = partial(SimpleHTTPRequestHandler, directory=Path(sys.argv[1]))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            browser_version = check(f"http://127.0.0.1:{server.server_port}")
            print(json.dumps({"versions": json.loads(sys.argv[2]), "browser": browser_version,
                              "passed": ["React mount and cleanup", "Vue mount and cleanup"]}, indent=2))
        finally:
            server.shutdown()
            thread.join()

import { clampSeek, errorMessage, grantAction, INVALID_GRANT, nextGrantCheck, RESOURCE_ID } from "./m1-plan.js";
import { createTransport } from "./m1-transport.js";

const form = document.querySelector("form");
const video = document.querySelector("video");
const status = document.querySelector("[role=status]");
const fields = form.elements;

let session;

function close(message = "") {
  const previous = session;
  session = undefined;
  previous?.controller.abort();
  clearTimeout(previous?.checkTimer);
  clearTimeout(previous?.expiryTimer);
  video.pause();
  video.removeAttribute("src");
  video.load();
  status.textContent = message;
}

function attach(current, plan, restore) {
  current.plan = plan;
  current.restore = restore;
  video.src = plan.url;
  schedule(current);
}

function schedule(current) {
  clearTimeout(current.checkTimer);
  clearTimeout(current.expiryTimer);
  current.expiryTimer = setTimeout(() => {
    if (session === current) close(INVALID_GRANT);
  }, Math.max(0, current.plan.expiresAt - Date.now()));
  current.checkTimer = setTimeout(() => verifyGrant(current), nextGrantCheck(current.plan));
}

async function verifyGrant(current) {
  if (session !== current) return;
  const plan = current.plan;
  if (grantAction(plan) === "expire") {
    close(INVALID_GRANT);
    return;
  }
  try {
    await current.transport.verify(plan);
    if (session !== current) return;
    if (grantAction(plan) === "renew") {
      const replacement = await current.transport.issue(current.versionId);
      if (session !== current) return;
      if (grantAction(plan) === "expire") {
        close(INVALID_GRANT);
        return;
      }
      if (replacement.expiresAt <= plan.expiresAt || replacement.url === plan.url) {
        throw new Error("Playback authorization did not advance");
      }
      status.textContent = "正在续签播放授权";
      attach(current, replacement, {
        position: video.currentTime,
        playing: !video.paused && !video.ended,
      });
    } else {
      schedule(current);
    }
  } catch (error) {
    if (session !== current) return;
    const message = errorMessage(error, true);
    if (message === INVALID_GRANT || grantAction(plan) === "expire") close(INVALID_GRANT);
    else if (grantAction(plan) === "renew") status.textContent = "播放授权续签失败，授权到期后将停止播放";
    else close(message);
  }
}

function sameOriginBase(path) {
  const url = new URL(path, location.href);
  if (url.origin !== location.origin || url.username || url.password ||
      url.search || url.hash || !url.pathname.endsWith("/")) {
    throw new Error("Playback base must be a same-origin directory");
  }
  return url;
}

async function enableMediaWorker() {
  if (!navigator.serviceWorker) throw new Error("Service Worker unavailable");
  await navigator.serviceWorker.register("./media-worker.js", { type: "module" });
  if (navigator.serviceWorker.controller) return;
  await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      navigator.serviceWorker.removeEventListener("controllerchange", finish);
      reject(new Error("Service Worker did not activate"));
    }, 5000);
    function finish() {
      if (!navigator.serviceWorker.controller) return;
      clearTimeout(timeout);
      navigator.serviceWorker.removeEventListener("controllerchange", finish);
      resolve();
    }
    navigator.serviceWorker.addEventListener("controllerchange", finish);
    finish();
  });
}

navigator.serviceWorker?.addEventListener("message", (event) => {
  if (event.source !== navigator.serviceWorker.controller) return;
  const current = session;
  const { type, url } = event.data;
  const active = current?.plan && current.plan.url === url;
  if (type === "m1-media-request") {
    const usable = active && grantAction(current.plan) !== "expire";
    event.ports[0].postMessage(usable ? {
      authorization: current.authorization,
      grant: current.plan.grant,
    } : null);
    if (active && !usable) close(INVALID_GRANT);
  } else if (type === "m1-media-failure" && active) {
    close(errorMessage({ status: event.data.status }, true));
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const assetId = fields.asset.value.trim();
  const identity = fields.identity.value.trim();
  fields.identity.value = "";
  close("正在获取播放授权");
  if (!RESOURCE_ID.test(assetId) || !/^[A-Za-z0-9_-]{32,128}$/.test(identity)) {
    close("请输入有效的资产 ID 和用户会话凭据");
    return;
  }
  const current = { controller: new AbortController(), authorization: "Bearer " + identity };
  session = current;
  try {
    const apiBase = sameOriginBase(form.dataset.apiBase);
    const mediaBase = sameOriginBase(form.dataset.mediaBase);
    await enableMediaWorker();
    if (session !== current) return;
    current.transport = createTransport(apiBase, mediaBase, assetId, identity, current.controller.signal);
    current.versionId = await current.transport.latestVersion();
    const plan = await current.transport.issue(current.versionId);
    if (session === current) attach(current, plan);
  } catch (error) {
    if (session === current) close(errorMessage(error));
  }
});

video.addEventListener("loadedmetadata", () => {
  const current = session;
  if (!current?.plan || video.currentSrc !== current.plan.url) return;
  if (grantAction(current.plan) === "expire") {
    close(INVALID_GRANT);
    return;
  }
  if (current.restore) {
    const { position, playing } = current.restore;
    current.restore = undefined;
    video.currentTime = clampSeek(position, video.duration);
    if (playing) void video.play().catch(() => {});
  }
});

video.addEventListener("loadeddata", () => {
  if (session?.plan?.url === video.currentSrc) status.textContent = "可以播放";
});
video.addEventListener("error", () => {
  const current = session;
  const plan = current?.plan;
  if (!plan || !video.error) return;
  // The media element hides response status. The worker normally reports it
  // first. This check also classifies failures where the browser reports first.
  current.transport.verify(plan).then(
    () => { if (session === current && current.plan === plan) close(errorMessage()); },
    (error) => { if (session === current && current.plan === plan) close(errorMessage(error, true)); },
  );
});
document.addEventListener("visibilitychange", () => {
  if (session?.plan && grantAction(session.plan) === "expire") close(INVALID_GRANT);
});
window.addEventListener("pagehide", () => close());

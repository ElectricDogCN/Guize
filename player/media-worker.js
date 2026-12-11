import { boundedRange } from "./src/m1-plan.js";

self.addEventListener("install", (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

function credentialsFor(client, url) {
  return new Promise((resolve) => {
    const { port1, port2 } = new MessageChannel();
    const finish = (credentials) => {
      clearTimeout(timeout);
      port1.close();
      resolve(credentials);
    };
    const timeout = setTimeout(() => finish(null), 3000);
    port1.onmessage = (event) => finish(event.data);
    client.postMessage({ type: "m1-media-request", url }, [port2]);
  });
}

async function readMedia(event) {
  const client = await self.clients.get(event.clientId);
  const credentials = client && await credentialsFor(client, event.request.url);
  if (!credentials) return new Response(null, { status: 403 });

  const headers = new Headers({
    Authorization: credentials.authorization,
    "X-Playback-Grant": credentials.grant,
  });
  const range = boundedRange(event.request.headers.get("Range"));
  if (range) headers.set("Range", range);
  const ifRange = event.request.headers.get("If-Range");
  if (ifRange) headers.set("If-Range", ifRange);
  const response = await fetch(event.request.url, {
    headers,
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
    signal: event.request.signal,
  });
  if (response.status !== 206) {
    client.postMessage({ type: "m1-media-failure", url: event.request.url, status: response.status });
  }
  return response;
}

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.destination === "video" && event.request.method === "GET" &&
      url.origin === self.location.origin && /\/grt_[A-Za-z0-9_-]{1,64}\/rnd_[A-Za-z0-9_-]{1,64}$/.test(url.pathname)) {
    event.respondWith(readMedia(event));
  }
});

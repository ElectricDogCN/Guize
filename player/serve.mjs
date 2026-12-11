import { readFile } from "node:fs/promises";
import http from "node:http";
import https from "node:https";
import { parseArgs } from "node:util";

const { values } = parseArgs({ options: {
  "api-base": { type: "string" },
  "media-base": { type: "string", default: "http://127.0.0.1:8081/media/v1/" },
  port: { type: "string", default: "4173" },
} });

function upstreamBase(value) {
  const url = new URL(value);
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password ||
      url.search || url.hash || !url.pathname.endsWith("/")) {
    throw new Error("Upstream base must be an HTTP(S) directory URL");
  }
  return url;
}
const apiBase = upstreamBase(values["api-base"] ?? "http://127.0.0.1:8080/api/v1/");
const mediaBase = upstreamBase(values["media-base"]);
const assets = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/index.html", ["index.html", "text/html; charset=utf-8"]],
  ["/src/m1-page.js", ["src/m1-page.js", "text/javascript; charset=utf-8"]],
  ["/src/m1-plan.js", ["src/m1-plan.js", "text/javascript; charset=utf-8"]],
  ["/src/m1-transport.js", ["src/m1-transport.js", "text/javascript; charset=utf-8"]],
  ["/media-worker.js", ["media-worker.js", "text/javascript; charset=utf-8"]],
]);
const versionPath = /^\/api\/v1\/(assets\/[a-z]{2,12}_[A-Za-z0-9_-]{1,64}\/versions)$/;
const planPath = /^\/api\/v1\/(assets\/[a-z]{2,12}_[A-Za-z0-9_-]{1,64}\/playback-plans)$/;
const mediaPath = /^\/media\/v1\/(grt_[A-Za-z0-9_-]{1,64}\/rnd_[A-Za-z0-9_-]{1,64})$/;

function forward(request, reply, target, requestHeaders, responseHeaders) {
  const send = target.protocol === "https:" ? https.request : http.request;
  const headers = Object.fromEntries(requestHeaders.filter((name) => request.headers[name] !== undefined)
    .map((name) => [name, request.headers[name]]));
  const upstream = send(target, { method: request.method, headers }, (response) => {
    // Redirects are terminal. Never replay an authorization header to a different resource.
    if (response.statusCode >= 300 && response.statusCode < 400) {
      response.resume();
      reply.writeHead(502).end();
      return;
    }
    for (const name of responseHeaders) {
      if (response.headers[name] !== undefined) reply.setHeader(name, response.headers[name]);
    }
    reply.writeHead(response.statusCode);
    response.on("error", () => reply.destroy());
    response.pipe(reply);
  });
  upstream.setTimeout(15_000, () => upstream.destroy());
  upstream.on("error", () => {
    if (reply.headersSent) reply.destroy();
    else reply.writeHead(502).end();
  });
  reply.on("close", () => {
    if (!reply.writableFinished) upstream.destroy();
  });
  request.pipe(upstream);
}

const common = ["content-type", "content-length", "x-trace-id"];
const server = http.createServer(async (request, reply) => {
  const host = "127.0.0.1:" + server.address().port;
  const origin = "http://" + host;
  reply.setHeader("Cache-Control", "no-store");
  reply.setHeader("X-Content-Type-Options", "nosniff");
  if (request.headers.host !== host || !request.url?.startsWith("/") ||
      request.url.startsWith("//") || request.headers["sec-fetch-site"] === "cross-site" ||
      (request.headers.origin && request.headers.origin !== origin)) {
    reply.writeHead(403).end();
    return;
  }
  const [path, query] = request.url.split("?", 2);
  const file = assets.get(path);
  if (request.method === "GET" && file) {
    try {
      const content = await readFile(new URL(file[0], import.meta.url));
      reply.writeHead(200, {
        "Content-Type": file[1],
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'",
      }).end(content);
    } catch {
      reply.writeHead(500).end();
    }
    return;
  }

  const version = path.match(versionPath);
  const plan = path.match(planPath);
  const media = path.match(mediaPath);
  if (request.method === "GET" && version &&
      /^limit=100(?:&cursor=[a-z]{2,12}_[A-Za-z0-9_-]{1,64})?$/.test(query ?? "")) {
    forward(request, reply, new URL(version[1] + "?" + query, apiBase), ["authorization"], common);
  } else if (request.method === "POST" && plan && query === undefined) {
    const length = Number(request.headers["content-length"]);
    if (request.headers.origin !== origin || request.headers["content-type"] !== "application/json" ||
        !Number.isSafeInteger(length) || length < 1 || length > 4096) {
      reply.writeHead(400).end();
      return;
    }
    forward(request, reply, new URL(plan[1], apiBase),
      ["authorization", "idempotency-key", "content-type", "content-length"], common);
  } else if (request.method === "GET" && media && query === undefined) {
    forward(request, reply, new URL(media[1], mediaBase),
      ["authorization", "x-playback-grant", "range", "if-range"],
      [...common, "content-range", "accept-ranges", "etag"]);
  } else {
    reply.writeHead(404).end();
  }
});

server.listen(Number(values.port), "127.0.0.1", () => {
  console.log("http://127.0.0.1:" + server.address().port + "/");
});

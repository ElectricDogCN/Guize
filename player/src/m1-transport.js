import { parsePlan, PlaybackError, RESOURCE_ID } from "./m1-plan.js";

async function readEnvelope(response, status) {
  const body = await response.json().catch(() => null);
  if (response.status !== status) throw new PlaybackError(body?.code, response.status);
  return body;
}

export function createTransport(apiBase, mediaBase, assetId, identity, signal) {
  const authorization = "Bearer " + identity;
  const asset = new URL("assets/" + assetId + "/", apiBase);
  const request = (url, options = {}) => fetch(url, {
    ...options,
    headers: { ...options.headers, Authorization: authorization },
    signal,
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
  });

  return {
    async latestVersion() {
      const seen = new Set();
      const url = new URL("versions", asset);
      url.searchParams.set("limit", "100");
      let latest;
      for (;;) {
        const body = await readEnvelope(await request(url), 200);
        if (body?.code !== "SUCCESS" || !Array.isArray(body.data?.items)) {
          throw new PlaybackError("INVALID_VERSION_PAGE");
        }
        for (const version of body.data.items) {
          if (version?.assetId !== assetId || typeof version.id !== "string" ||
              !RESOURCE_ID.test(version.id) || !Number.isSafeInteger(version.versionNumber) ||
              version.versionNumber < 1) throw new PlaybackError("INVALID_VERSION_PAGE");
          if (!latest || version.versionNumber > latest.versionNumber) latest = version;
        }
        const cursor = body.data.nextCursor;
        if (cursor == null) break;
        if (typeof cursor !== "string" || !RESOURCE_ID.test(cursor) || seen.has(cursor)) {
          throw new PlaybackError("INVALID_VERSION_PAGE");
        }
        seen.add(cursor);
        url.searchParams.set("cursor", cursor);
      }
      if (!latest) throw new PlaybackError("ACCESS_NOT_FOUND", 404);
      return latest.id;
    },

    async issue(versionId) {
      const body = await readEnvelope(await request(new URL("playback-plans", asset), {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({
          assetVersionId: versionId,
          supportedCodecs: ["H264", "AAC"],
          protocols: ["RANGE"],
          allowTemporaryTranscode: false,
        }),
      }), 201);
      return parsePlan(body, versionId, mediaBase);
    },

    async verify(plan) {
      const response = await request(plan.url, {
        headers: { Range: "bytes=0-0", "X-Playback-Grant": plan.grant },
      });
      if (response.status !== 206) await readEnvelope(response, 206);
      await response.body?.cancel();
    },
  };
}

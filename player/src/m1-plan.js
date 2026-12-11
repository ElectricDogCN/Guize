export const RESOURCE_ID = /^[a-z]{2,12}_[A-Za-z0-9_-]{1,64}$/;
export const INVALID_GRANT = "授权已失效";
const UNAVAILABLE = "暂时无法播放";
const CHECK_INTERVAL_MS = 15_000;

const messages = new Map([
  ["AUTH_REQUIRED", "请输入用户会话凭据"],
  ["AUTH_INVALID", "用户会话凭据无效"],
  ["ACCESS_DENIED", "没有此资产的播放权限"],
  ["ACCESS_NOT_FOUND", "找不到此资产或版本"],
  ["INTERNAL_INVALID_REQUEST", "资产标识或播放参数无效"],
  ["MEDIA_UNSUPPORTED", "此版本当前不支持 Range 播放"],
  ["MEDIA_GRANT_EXPIRED", INVALID_GRANT],
  ["INTERNAL_RATE_LIMITED", "请求过于频繁，请稍后手动重新加载"],
  ["INTERNAL_UNAVAILABLE", UNAVAILABLE],
  ["INTERNAL_IDEMPOTENCY_CONFLICT", "播放请求发生冲突，请手动重新加载"],
  ["INTERNAL_IDEMPOTENCY_IN_PROGRESS", "播放请求正在处理，请稍后手动重新加载"],
  ["INTERNAL_REVISION_CONFLICT", "资产版本已更新，请手动重新加载"],
]);

export function errorMessage({ code, status } = {}, active = false) {
  if (code === "MEDIA_GRANT_EXPIRED" || (active && (
    [401, 403, 404].includes(status) ||
    ["AUTH_REQUIRED", "AUTH_INVALID", "ACCESS_DENIED", "ACCESS_NOT_FOUND"].includes(code)
  ))) return INVALID_GRANT;

  return messages.get(code) ?? ({
    400: "资产标识或播放参数无效",
    401: "用户会话凭据无效",
    403: "没有此资产的播放权限",
    404: "找不到此资产或版本",
    416: "此播放位置超出可读取的范围",
    422: "此版本当前不支持 Range 播放",
    429: "请求过于频繁，请稍后手动重新加载",
  })[status] ?? UNAVAILABLE;
}

export function parsePlan(body, versionId, mediaBase, now = Date.now()) {
  const plan = body?.data;
  const expiresAt = typeof plan?.expiresAt === "string" &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(plan.expiresAt)
    ? Date.parse(plan.expiresAt) : NaN;

  if (body?.code !== "SUCCESS" || typeof versionId !== "string" || !RESOURCE_ID.test(versionId) ||
      plan?.assetVersionId !== versionId || plan.protocol !== "RANGE" || plan.rangePolicy !== "BOUNDED" ||
      !Number.isSafeInteger(plan.authorizationScopeVersion) || plan.authorizationScopeVersion < 1 ||
      typeof plan.grant !== "string" || !/^[A-Za-z0-9_-]{43}$/.test(plan.grant) ||
      typeof plan.grantId !== "string" || !/^grt_[A-Za-z0-9_-]{1,64}$/.test(plan.grantId) ||
      typeof plan.renditionId !== "string" || !/^rnd_[A-Za-z0-9_-]{1,64}$/.test(plan.renditionId) ||
      plan.mediaPath !== "/media/v1/" + plan.grantId + "/" + plan.renditionId ||
      !Number.isFinite(expiresAt)) {
    throw new PlaybackError("INVALID_PLAN");
  }
  if (expiresAt <= now) throw new PlaybackError("MEDIA_GRANT_EXPIRED");

  return {
    grant: plan.grant,
    url: new URL(plan.mediaPath.slice("/media/v1/".length), mediaBase).href,
    expiresAt,
    renewAt: expiresAt - Math.min(CHECK_INTERVAL_MS, Math.floor((expiresAt - now) / 2)),
  };
}

export function grantAction(plan, now = Date.now()) {
  if (now >= plan.expiresAt) return "expire";
  if (now >= plan.renewAt) return "renew";
  return "verify";
}

export function nextGrantCheck(plan, now = Date.now()) {
  return Math.max(0, Math.min(CHECK_INTERVAL_MS, plan.renewAt - now));
}

export function clampSeek(seconds, duration) {
  if (!Number.isFinite(seconds) || !Number.isFinite(duration) || duration <= 0) return 0;
  return Math.min(Math.max(0, seconds), duration);
}

// The local M1 endpoint requires bounded single ranges. A small read leaves native
// Chromium free to request a different offset as playback or seeking advances.
export function boundedRange(header, size = 65_536n) {
  const match = /^bytes=(\d{1,19})-(\d{0,19})$/.exec(header ?? "bytes=0-");
  if (!match) return header;
  const start = BigInt(match[1]);
  const limit = start + size - 1n;
  const end = match[2] ? BigInt(match[2]) : limit;
  return "bytes=" + start + "-" + (end < limit ? end : limit);
}

export class PlaybackError extends Error {
  constructor(code, status) {
    super(code);
    this.code = code;
    this.status = status;
  }
}

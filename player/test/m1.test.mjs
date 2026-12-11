import assert from "node:assert/strict";
import test from "node:test";
import {
  boundedRange, clampSeek, errorMessage, grantAction, INVALID_GRANT, nextGrantCheck, parsePlan,
} from "../src/m1-plan.js";

const now = Date.parse("2026-12-12T00:00:00Z");
const expiry = "2026-12-12T00:02:00.000000Z";
const base = new URL("http://127.0.0.1:4173/media/v1/");
const version = "ver_fixture";
const envelope = (changes = {}) => ({
  code: "SUCCESS",
  data: {
    assetVersionId: version, grantId: "grt_fixture", renditionId: "rnd_fixture",
    protocol: "RANGE", rangePolicy: "BOUNDED", mediaPath: "/media/v1/grt_fixture/rnd_fixture",
    expiresAt: expiry, authorizationScopeVersion: 1, grant: "a".repeat(43),
    ...changes,
  },
});

test("binds the Range plan to its version, scope, and configured media base", () => {
  const plan = parsePlan(envelope(), version, new URL("/ats/media/v1/", base), now);
  assert.equal(plan.url, "http://127.0.0.1:4173/ats/media/v1/grt_fixture/rnd_fixture");
  assert.equal(plan.expiresAt, now + 120_000);
  assert.equal(plan.grant, envelope().data.grant);
});

test("rejects unsafe or mismatched plans before media loading", () => {
  for (const changes of [
    { assetVersionId: "ver_other" }, { protocol: "HLS" }, { rangePolicy: "ANY" },
    { mediaPath: "https://other.invalid/media/v1/grt_fixture/rnd_fixture" },
    { mediaPath: "/media/v1/grt_fixture/../rnd_fixture" },
    { mediaPath: "/media/v1/grt_fixture/rnd_fixture?token=abc" },
    { mediaPath: "/media/v1/grt_other/rnd_fixture" }, { grant: "" },
    { grantId: null }, { renditionId: {} }, { authorizationScopeVersion: 0 },
    { expiresAt: "tomorrow" },
  ]) {
    assert.throws(() => parsePlan(envelope(changes), version, base, now), /INVALID_PLAN/);
  }
  assert.throws(() => parsePlan(null, version, base, now), /INVALID_PLAN/);
  assert.throws(() => parsePlan(envelope(), version, base, Date.parse(expiry)), /MEDIA_GRANT_EXPIRED/);
});

test("checks authorization periodically and renews before the exact expiry boundary", () => {
  const plan = parsePlan(envelope(), version, base, now);
  assert.equal(nextGrantCheck(plan, now), 15_000);
  assert.equal(grantAction(plan, now + 104_999), "verify");
  assert.equal(grantAction(plan, now + 105_000), "renew");
  assert.equal(grantAction(plan, now + 120_000), "expire");
  const short = parsePlan(envelope({ expiresAt: "2026-12-12T00:00:08Z" }), version, base, now);
  assert.equal(nextGrantCheck(short, now), 4000);
  assert.equal(nextGrantCheck(short, now + 3000), 1000);
  assert.equal(grantAction(short, now + 4000), "renew");
  assert.equal(grantAction(short, now + 8000), "expire");
});

test("clamps seeks to the browser media duration and handles missing metadata", () => {
  for (const [seconds, duration, expected] of [
    [-5, 10, 0], [12, 10, 10], [4.25, 10, 4.25], [NaN, 10, 0], [Infinity, 10, 0],
    [5, NaN, 0], [5, Infinity, 0], [5, 0, 0],
  ]) assert.equal(clampSeek(seconds, duration), expected);
});

test("maps stable API codes and HTTP media failures to local messages", () => {
  assert.equal(errorMessage({ code: "MEDIA_GRANT_EXPIRED", status: 403 }), INVALID_GRANT);
  assert.equal(errorMessage({ status: 403 }, true), INVALID_GRANT);
  assert.equal(errorMessage({ code: "AUTH_INVALID", status: 401 }, true), INVALID_GRANT);
  assert.equal(errorMessage({ code: "ACCESS_NOT_FOUND", status: 404 }, true), INVALID_GRANT);
  assert.equal(errorMessage({ status: 403 }), "没有此资产的播放权限");
  assert.equal(errorMessage({ code: "MEDIA_UNSUPPORTED" }), "此版本当前不支持 Range 播放");
  assert.equal(errorMessage({ status: 416 }, true), "此播放位置超出可读取的范围");
  assert.equal(errorMessage({ status: 503, message: "remote detail" }, true), "暂时无法播放");
});

test("bounds native ranges while preserving the requested start and small ranges", () => {
  assert.equal(boundedRange(null), "bytes=0-65535");
  assert.equal(boundedRange("bytes=65536-"), "bytes=65536-131071");
  assert.equal(boundedRange("bytes=20-100000"), "bytes=20-65555");
  assert.equal(boundedRange("bytes=16-63"), "bytes=16-63");
  assert.equal(boundedRange("bytes=-128"), "bytes=-128");
  assert.equal(boundedRange("bytes=9007199254740993-"), "bytes=9007199254740993-9007199254806528");
});

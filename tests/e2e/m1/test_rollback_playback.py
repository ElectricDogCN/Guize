#!/usr/bin/env python3
"""Recover the previous AssetVersion and verify its exact bytes over ATS."""
import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import unittest

from test_ats_playback import AtsPlaybackStack, REQUEST_RANGE, interrupted, stop_process, wait_until
from test_webdav_playback import DAV_PASSWORD, DAV_USER, OWNER_PROOF, ROOT, SAMPLE, SAMPLE_HASH, SOURCE_REF


DATABASE = "m1_playback"
RESTORED_DATABASE = "m1_playback_restored"
SNAPSHOT = """
SELECT 'migration', version, checksum, success FROM public.flyway_schema_history ORDER BY installed_rank;
SELECT 'source', id, owner_id, visibility FROM source.data_sources ORDER BY id;
SELECT 'version', id, asset_id, source_id, source_object_id, version_number, rendition_id, locator, content_length,
       etag, header_sha256 FROM asset.asset_versions ORDER BY asset_id, version_number;
SELECT 'plan', id, actor_id, asset_id, version_id, expires_at, revoked
    FROM asset.playback_plans ORDER BY id;
"""


class TestRollbackPlayback(AtsPlaybackStack):
    grant_seconds = 120

    def pg(self, executable, *arguments):
        env = os.environ
        command = [f"{env['M1_PG_BIN']}/{executable}", "--no-password", f"--host={env['M1_PG_SOCKET']}",
                   f"--port={env['M1_PG_PORT']}", f"--username={env['GUIZE_M1_PG_USER']}", *arguments]
        print(f"Command: {shlex.join(command)}", flush=True)
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        print(f"Exit Code: {result.returncode}", flush=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def snapshot(self, database, label):
        print(f"--- PostgreSQL {label} ---", flush=True)
        snapshot = self.pg("psql", "-XAt", "-v", "ON_ERROR_STOP=1", f"--dbname={database}", "-c", SNAPSHOT)
        print(snapshot, end="", flush=True)
        return [line.split("|") for line in snapshot.splitlines()]

    def sync(self, key):
        accepted, _ = self.request("sync OpenList fixture", self.source + ":sync", 202, method="POST",
                                   key=key, data={"mode": "INCREMENTAL"}, schema="TaskAcceptedEnvelope")
        self.finish_task(accepted["data"])

    def versions(self):
        response, _ = self.request("list versions", self.asset + "/versions", 200, schema="AssetVersionPage")
        return response["data"]["items"]

    def issue(self, version, key):
        response, _ = self.request("sign exact version", self.asset + "/playback-plans", 201,
                                   method="POST", key=key, schema="PlaybackPlanEnvelope",
                                   data={"assetVersionId": version["id"], "supportedCodecs": ["H264"],
                                         "protocols": ["RANGE"], "allowTemporaryTranscode": False})
        plan = response["data"]
        self.assertEqual(plan["assetVersionId"], version["id"])
        return plan

    def range_response(self, label, plan, expected, sample=None):
        body, headers = self.request(label, plan["mediaPath"], expected, origin=self.edge,
                                     headers={"Range": REQUEST_RANGE, "X-Playback-Grant": plan["grant"]}, record=True)
        if sample is not None:
            self.assertEqual(headers["Content-Range"], f"bytes 16-63/{len(sample)}")
            self.assertEqual(headers.get_content_type(), "video/mp4")
            self.assertEqual(body, sample[16:64])
            self.assertEqual(hashlib.sha256(body).hexdigest(), hashlib.sha256(sample[16:64]).hexdigest())
            print(f"206 version={plan['assetVersionId']} byte-for-byte match; observed and expected "
                  f"SHA-256={hashlib.sha256(body).hexdigest()}", flush=True)
        return body

    def check_origin_digest(self, version_row, expected):
        _, version_id, _, _, _, _, _, locator, length, etag, header_sha256 = version_row
        env = dict(os.environ, PYTHONPATH=str(ROOT / "plugins/connectors/webdav/package"),
                   PYTHONNOUSERSITE="1", GUIZE_M1_DAV_ENDPOINT=self.endpoint, GUIZE_M1_DAV_ROOT="media",
                   GUIZE_WEBDAV_BASIC_USER=DAV_USER, GUIZE_WEBDAV_BASIC_PASSWORD=DAV_PASSWORD)
        command = [sys.executable, "-B", "-m", "guize_webdav.local_m1"]
        print(f"Command: {shlex.join(command)} (sha256 over observed version {version_id})", flush=True)
        result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=12, input=json.dumps({
            "op": "sha256", "locator": locator, "size": int(length), "etag": etag, "header_sha256": header_sha256,
        }))
        print(f"Exit Code: {result.returncode}", flush=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, expected)
        print(f"OpenList full SHA-256={result.stdout}", flush=True)

    def test_restored_version_replays_the_original_bytes(self):
        self.assertTrue(self.postgres, "use edge/ats/m1-local-up.sh --rollback-drill")
        self.assertEqual(hashlib.sha256(SAMPLE).hexdigest(), SAMPLE_HASH)
        registered, _ = self.request("register OpenList", "/api/v1/data-sources", 201, method="POST",
                                     key="rollback_source_cmd", headers={"X-Step-Up-Proof": OWNER_PROOF},
                                     schema="DataSourceEnvelope",
                                     data={"name": "M1 rollback", "kind": "WEBDAV", "endpoint": self.endpoint,
                                           "root": "media", "visibility": "PRIVATE", "credentialReference": SOURCE_REF})
        self.source = f"/api/v1/data-sources/{registered['data']['id']}"
        self.sync("rollback_sync_v1")
        inventory, _ = self.request("list original source object", self.source + "/objects", 200,
                                    schema="SourceObjectPage")
        [obj] = inventory["data"]["items"]
        self.asset = f"/api/v1/assets/{obj['assetId']}"
        [original] = self.versions()
        self.assertEqual(original["versionNumber"], 1)
        original_plan = self.issue(original, "rollback_plan_v1")
        self.start_ats()
        baseline = self.range_response("ATS original version", original_plan, 206, SAMPLE)
        before = self.snapshot(DATABASE, "before the incorrect sync")
        self.assertEqual([row[0] for row in before], ["migration", "source", "version", "plan"])
        self.check_origin_digest(before[2], SAMPLE_HASH)

        dump = self.work / "before-sync.dump"
        self.pg("pg_dump", "--format=custom", f"--file={dump}", f"--dbname={DATABASE}")
        media = self.work / "mount/media/sample.mp4"
        source_snapshot = self.work / "sample-v1.snapshot"
        original_stat = media.stat()
        shutil.copy2(media, source_snapshot)
        # Change the MP4 movie header creation time while preserving the video and file length.
        self.assertEqual(SAMPLE[44:48], b"mvhd")
        wrong_sample = SAMPLE[:55] + bytes([SAMPLE[55] ^ 1]) + SAMPLE[56:]
        media.write_bytes(wrong_sample)
        os.utime(media, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns + 60_000_000_000))
        print(f"Source snapshot SHA-256={SAMPLE_HASH}; changed source SHA-256="
              f"{hashlib.sha256(wrong_sample).hexdigest()}", flush=True)

        self.sync("rollback_sync_v2")
        kept, wrong = self.versions()
        self.assertEqual(kept, original)
        self.assertEqual(wrong["versionNumber"], 2)
        self.assertEqual(wrong["originSourceObjectId"], original["originSourceObjectId"])
        wrong_plan = self.issue(wrong, "rollback_plan_v2")
        changed = self.range_response("ATS incorrectly synced version", wrong_plan, 206, wrong_sample)
        self.assertNotEqual(changed, baseline)
        after_error = self.snapshot(DATABASE, "after the incorrect sync")
        self.assertEqual([row[0] for row in after_error].count("version"), 2)
        self.assertEqual([row[0] for row in after_error].count("plan"), 2)
        self.assertEqual({row[1] for row in after_error if row[0] == "version"}, {original["id"], wrong["id"]})

        stop_process(self.java)
        self.pg("pg_restore", "--exit-on-error", "--single-transaction", f"--dbname={RESTORED_DATABASE}", str(dump))
        restored = self.snapshot(RESTORED_DATABASE, "after database restore")
        self.assertEqual(restored, before)
        port = int(self.api.rsplit(":", 1)[1])
        restored_jdbc = os.environ["GUIZE_M1_PG_JDBC_URL"].rsplit("/", 1)[0] + "/" + RESTORED_DATABASE
        self.java = self.start_java(port=port, database_url=restored_jdbc)
        self.assertEqual(self.versions(), [original])
        stale = self.range_response("ATS before restoring the source snapshot", original_plan, 503)
        self.assertEqual(stale["code"], "SOURCE_UNAVAILABLE")

        shutil.copy2(source_snapshot, media)
        self.assertEqual(media.stat().st_mtime_ns, original_stat.st_mtime_ns)
        self.assertEqual(media.read_bytes(), SAMPLE)
        replayed = self.range_response("ATS restored original grant", original_plan, 206, SAMPLE)
        self.assertEqual(replayed, baseline)
        self.range_response("ATS incorrect grant removed by restore", wrong_plan, 403)
        fresh = self.issue(original, "rollback_plan_restored")
        self.assertEqual(self.range_response("ATS restored version newly signed", fresh, 206, SAMPLE), baseline)
        wait_until(lambda: self.ats_log.is_file() and self.ats_log.read_text().count("\n") >= 6, "ATS rollback rows")
        print("--- ATS rollback transactions ---", flush=True)
        print(self.ats_log.read_text(), end="", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    unittest.main(verbosity=2)

"""Offline checks for the native authentication evidence contract."""

from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase

import yaml

from assemble_openlist_authentication import CONTEXT_FIELDS, assemble
from capture_openlist_authentication import AUTH_REFS, PRINCIPAL, SAMPLE_DIGEST, SCOPE, check_response, mapped_utc


REPO = Path(__file__).resolve().parents[2]


class OpenListAuthenticationEvidenceTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = runpy.run_path(str(REPO / "specs/poc/check_program.py"))
        cls.definitions = yaml.safe_load((REPO / "specs/poc/program.schema.yaml").read_bytes())["$defs"]

    def exercise(self, case, root, mutate=None):
        # These are synthetic validator inputs, with no service or credential usage.
        prefix = "evidence/POC-006/profiles/local-v1/v1/regression-fixture"
        (root / prefix).mkdir(parents=True)
        references = {key: f"{prefix}/{key}" for key in ("request", "response", "execution", "body", "origin")}
        success = case == "authenticated"
        trace = "b" * 32
        request_id = "a" * 32
        digest = "sha256:" + SAMPLE_DIGEST
        profile = self.checker["profile_identity"]("local-v1")
        context = {"configurationRef": f"{prefix}/resource.json", "acceptanceProfile": profile,
                   "subjectVersion": "synthetic-build-for-regression", "scope": SCOPE,
                   "inputSamples": [{"id": "SAMPLE-CLOUD-NONSENSITIVE", "immutableId": digest, "checksum": digest}],
                   "sourceId": "source", "sandboxId": "sandbox", "endpointURL": "http://127.0.0.1:15626/dav/fixture/listing-a.bin",
                   "objectId": "poc006-sample-a", "objectVersion": digest, "principalId": PRINCIPAL,
                   "traceId": trace, "requestId": request_id, "case": case}
        policy = {key: context[key] for key in ("sourceId", "sandboxId", "subjectVersion", "endpointURL", "objectId", "objectVersion", "principalId")}
        policy.update(authMethod="basic", authorizedAuthRef=AUTH_REFS["authenticated"], invalidAuthRef=AUTH_REFS["invalid_auth_denied"],
                      payloadSha256=digest)
        command = ["python3", "-B", "capture_openlist_authentication.py"]
        policy["nativeExecution"] = {"clientBuild": "fixture-client", "serverBuild": "fixture-server", "collectorBuild": "fixture-collector",
                                     "clientCommandArgs": command, "collectorCommandArgs": ["fixture-collector"]}
        argv = command + ["--request", references["request"], "--response", references["response"]]
        anchor = {"monotonicBeforeNs": 2000000, "utcNs": 1796169600000000000, "monotonicAfterNs": 2000200}
        request = {"schemaVersion": 1, "kind": "local_source_authentication_request", "context": context, "httpMethod": "GET",
                   "authMethod": "none" if AUTH_REFS[case] is None else "basic", "authRef": AUTH_REFS[case],
                   "requestPrincipalId": None if AUTH_REFS[case] is None else PRINCIPAL, "requestedAt": mapped_utc(anchor, 3000000)}
        client = {"processId": 17, "processStartNs": 1000000, "requestStartNs": 3000000, "responseFinishedNs": 8300000, "clockAnchor": anchor}
        events = [{"type": "authorization", "processId": 9, "traceId": trace, "monotonicNs": 4000000,
                   "decision": "allowed" if success else "denied", "authenticatedPrincipalId": PRINCIPAL if success else None}]
        body = b""
        if success:
            seed = b"guize:poc006:local-fixture:v1:listing-a.bin"
            body = b"".join(sha256(seed + index.to_bytes(4, "big")).digest() for index in range(1024))
            events.extend([
                {"type": "origin_request", "processId": 9, "traceId": trace, "monotonicNs": 5230000,
                 "objectId": context["objectId"], "requestedBytes": -1},
                {"type": "object_read", "processId": 9, "traceId": trace, "monotonicNs": 6510000,
                 "objectId": context["objectId"], "byteCount": len(body), "sha256": digest},
            ])
            head = ('HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n'
                    'Content-Disposition: attachment; filename="listing-a.bin"; filename*=utf-8\'\'listing-a.bin\r\n')
        else:
            head = 'HTTP/1.1 401 Unauthorized\r\nWWW-Authenticate: Basic realm="openlist"\r\n'
        wire = (head + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode() + body
        parsed = self.checker["parse_local_source_http_response"](wire)
        check_response(wire, parsed, case, (b"synthetic-do-not-retain",))
        if mutate:
            mutate(events, client)
        execution, row, origin = assemble(request, wire, parsed, policy, client, events, 17, 9, (0, 9000000), argv, references)

        artifacts = []
        for key, payload in (("request", request), ("response", wire), ("execution", execution), ("body", body), ("origin", origin)):
            raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            relative = references[key]
            (root / relative).write_bytes(raw)
            kinds = {"response": "produced_media", "body": "produced_media", "origin": "measurement_output"}
            artifacts.append({"ref": relative, "artifactType": kinds.get(key, "command_output"),
                              "byteCount": len(raw), "sha256": "sha256:" + sha256(raw).hexdigest()})
        selected = {"environmentCaptured": {"rawExecutionArtifacts": artifacts},
                    "rawOutputRefs": [artifact["ref"] for artifact in artifacts]}
        report = {key: context[key] for key in CONTEXT_FIELDS}
        errors = []
        window = (self.checker["utc"](mapped_utc(anchor, 1000000)), self.checker["utc"](mapped_utc(anchor, 9000000)))
        original_observation = self.checker["selected_observation"](
            root, selected, prefix, references["origin"], self.definitions, "localSourceOriginAccessObservation", "origin", errors, {}
        )
        self.checker["derive_local_source_authentication_request"](root, selected, prefix, report, policy, row, original_observation,
                                                                    window, self.definitions, "regression", errors, {}, [], set())
        self.assertEqual(errors, [])
        return wire, parsed

    def test_native_contract_reads_each_ordinary_case(self):
        for case in AUTH_REFS:
            with self.subTest(case=case), TemporaryDirectory() as folder:
                self.exercise(case, Path(folder))

    def test_read_event_must_precede_complete_response(self):
        with TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "ordered local clock"):
            self.exercise("authenticated", Path(folder), lambda events, client: events[-1].update(monotonicNs=client["responseFinishedNs"] + 1))

    def test_rejects_response_fields_outside_fixture_format(self):
        with TemporaryDirectory() as folder:
            wire, parsed = self.exercise("anonymous_denied", Path(folder))
            status, headers, body = parsed
            with self.assertRaisesRegex(ValueError, "fields outside"):
                check_response(wire, (status, {**headers, "set-cookie": "synthetic-do-not-retain"}, body), "anonymous_denied", ())
            with self.assertRaisesRegex(ValueError, "private data"):
                check_response(wire, parsed, "anonymous_denied", (b'realm="openlist"',))

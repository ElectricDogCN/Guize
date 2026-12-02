"""Bind separately observed OpenList server and client events to native evidence."""

from hashlib import sha256

from capture_openlist_authentication import AUTH_REFS, PRINCIPAL, SAMPLE_DIGEST, SCOPE, mapped_utc


CONTEXT_FIELDS = (
    "configurationRef", "acceptanceProfile", "subjectVersion", "inputSamples", "scope",
    "sourceId", "sandboxId", "endpointURL", "objectId", "objectVersion", "principalId",
)


def assemble(
    request: dict, wire: bytes, parsed: tuple[int, dict, bytes], policy: dict, client: dict,
    server_events: list[dict], client_pid: int, server_pid: int, child_exit: tuple[int, int],
    arguments: list[str], references: dict[str, str],
) -> tuple[dict, dict, dict]:
    """Build one canonical execution only from measured process and transport records."""
    context = request["context"]
    case = context["case"]
    success = case == "authenticated"
    principal = PRINCIPAL if success else None
    status, _, body = parsed
    response_hash = "sha256:" + sha256(wire).hexdigest()
    body_hash = "sha256:" + sha256(body).hexdigest()
    expected_body_hash = "sha256:" + SAMPLE_DIGEST
    native = policy["nativeExecution"]
    exit_code, exited = child_exit
    if (
        arguments != native["clientCommandArgs"] + ["--request", references["request"], "--response", references["response"]]
        or type(client_pid) is not int or type(server_pid) is not int or min(client_pid, server_pid) < 1
        or client["processId"] != client_pid or client_pid == server_pid or exit_code != 0
        or any(context[key] != policy[key] for key in
               ("sourceId", "sandboxId", "subjectVersion", "endpointURL", "objectId", "objectVersion", "principalId"))
        or request["httpMethod"] != "GET" or request["authRef"] != AUTH_REFS[case]
        or request["authMethod"] != ("none" if AUTH_REFS[case] is None else "basic")
        or request["requestPrincipalId"] != (None if AUTH_REFS[case] is None else PRINCIPAL)
        or context["scope"] != SCOPE or policy["principalId"] != PRINCIPAL
        or policy["authMethod"] != "basic" or policy["authorizedAuthRef"] != AUTH_REFS["authenticated"]
        or policy["invalidAuthRef"] != AUTH_REFS["invalid_auth_denied"]
        or policy["payloadSha256"] != expected_body_hash
    ):
        raise ValueError("Authentication evidence does not match the approved process and fixture")

    expected_events = ["authorization", "origin_request", "object_read"] if success else ["authorization"]
    if [event["type"] for event in server_events] != expected_events or any(
        event["processId"] != server_pid or event["traceId"] != context["traceId"] for event in server_events
    ):
        raise ValueError("Server events must come from this exact request and match its actual read scope")
    authorization = server_events[0]
    if (authorization["decision"], authorization["authenticatedPrincipalId"]) != ("allowed" if success else "denied", principal):
        raise ValueError("Server did not observe the required authorization decision")
    if success:
        origin, read = server_events[1:]
        if (
            (status, len(body), body_hash) != (200, 32768, expected_body_hash)
            or origin["objectId"] != context["objectId"] or read["objectId"] != context["objectId"]
            or origin.get("offset", 0) != 0 or read.get("offset", 0) != 0
            or origin["requestedBytes"] not in (-1, len(body))
            or (read["byteCount"], read["sha256"]) != (len(body), body_hash)
        ):
            raise ValueError("Observed source bytes do not match the approved object and native response")
    elif status not in (401, 403) or body not in (b"", b'{"error":"access_denied"}'):
        raise ValueError("Denial evidence contains unexpected response data")

    started, requested, finished = (client[key] for key in ("processStartNs", "requestStartNs", "responseFinishedNs"))
    ticks = [started, requested, *(event["monotonicNs"] for event in server_events), finished, exited]
    anchor = client["clockAnchor"]
    before, wall, after = (anchor[key] for key in ("monotonicBeforeNs", "utcNs", "monotonicAfterNs"))
    if (
        any(type(value) is not int or value < 1 for value in (*ticks, before, wall, after))
        or not started <= before <= after <= requested or after - before > 50000
        or any(first >= second for first, second in zip(ticks, ticks[1:]))
        or request["requestedAt"] != mapped_utc(anchor, requested)
    ):
        raise ValueError("Client and server evidence does not share a measured ordered local clock")

    def observed(kind, component, pid, value, **fields):
        return {"type": kind, "component": component, "processId": pid, "requestId": context["requestId"],
                "traceId": context["traceId"], "observedAt": mapped_utc(anchor, value), "monotonicNs": value, **fields}

    events = [observed("process_start", "client", client_pid, started), observed("request", "client", client_pid, requested),
              observed("authorization", "server", server_pid, ticks[2], decision=authorization["decision"],
                       authenticatedPrincipalId=principal)]
    if success:
        identity = {key: context[key] for key in ("objectId", "objectVersion")}
        events.extend((observed("origin_request", "server", server_pid, ticks[3], **identity),
                       observed("object_read", "server", server_pid, ticks[4], **identity, byteCount=read["byteCount"], sha256=read["sha256"])))
    events.extend((observed("response", "client", client_pid, finished, responseRef=references["response"], responseSha256=response_hash),
                   observed("process_exit", "client", client_pid, exited, exitCode=exit_code)))
    execution = {"schemaVersion": 1, "kind": "native_local_source_authentication_execution", "context": context,
                 "requestRef": references["request"], "responseRef": references["response"],
                 **{key: native[key] for key in ("clientBuild", "serverBuild", "collectorBuild", "collectorCommandArgs")},
                 "commandArgs": arguments, "clientProcessId": client_pid, "serverProcessId": server_pid, "events": events}
    row = {key: request[key] for key in ("httpMethod", "authMethod", "authRef", "requestPrincipalId", "requestedAt")}
    row.update(case=case, requestId=context["requestId"], traceId=context["traceId"], endpointURL=context["endpointURL"],
               authenticatedPrincipalId=principal, finishedAt=mapped_utc(anchor, finished), statusCode=status,
               responseBodyRef=references["body"], responseByteCount=len(body), responseSha256=body_hash,
               returnedObjectId=context["objectId"] if success else None, returnedObjectVersion=context["objectVersion"] if success else None,
               originAccessRef=references["origin"], transportExecutionRef=references["execution"])
    origin = {"schemaVersion": 1, "kind": "local_source_origin_access_observation",
              **{key: context[key] for key in CONTEXT_FIELDS},
              **{key: row[key] for key in ("case", "requestId", "httpMethod", "authRef", "requestPrincipalId",
                                           "authenticatedPrincipalId", "requestedAt", "finishedAt", "statusCode")},
              "originRequestCount": sum(event["type"] == "origin_request" for event in server_events),
              "objectReadCount": sum(event["type"] == "object_read" for event in server_events)}
    return execution, row, origin

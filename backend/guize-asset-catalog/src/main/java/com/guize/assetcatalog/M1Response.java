package com.guize.assetcatalog;

import com.guize.identityaccess.LocalPlaybackIdentity;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

public final class M1Response {
    private M1Response() {
    }

    public static HttpHeaders headers(String trace) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Trace-Id", trace);
        headers.setCacheControl("no-store");
        headers.set("X-Content-Type-Options", "nosniff");
        return headers;
    }

    public static String trace() {
        return UUID.randomUUID().toString();
    }

    public static ResponseEntity<Map<String, Object>> ok(int status, Object data) {
        return ok(status, data, trace());
    }

    public static ResponseEntity<Map<String, Object>> ok(int status, Object data, String trace) {
        String code = status == 202 ? "ACCEPTED" : "SUCCESS";
        return ResponseEntity.status(status).headers(headers(trace))
                .body(Map.of("code", code, "message", status == 202 ? "Request accepted." : "Success.",
                        "data", data, "traceId", trace));
    }

    public static Failure invalid() {
        return new Failure(400, "INTERNAL_INVALID_REQUEST");
    }

    public static String actor(LocalPlaybackIdentity identity, String authorization) {
        String actor = identity.identify(authorization);
        if (actor == null) {
            throw new M1Response.Failure(401, authorization == null ? "AUTH_REQUIRED" : "AUTH_INVALID");
        }
        return actor;
    }

    public static String resourceId(String value) {
        if (value == null || !value.matches("[a-z]{2,12}_[A-Za-z0-9_-]{1,64}")) {
            throw M1Response.invalid();
        }
        return value;
    }

    public static String key(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{16,128}")) {
            throw M1Response.invalid();
        }
        return value;
    }

    public static final class Failure extends RuntimeException {
        private final int status;
        private final String code;

        public Failure(int status, String code) {
            this.status = status;
            this.code = code;
        }

        public int status() {
            return status;
        }

        public String code() {
            return code;
        }
    }
}

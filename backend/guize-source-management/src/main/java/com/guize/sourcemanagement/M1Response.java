package com.guize.sourcemanagement;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

final class M1Response {
    private M1Response() {
    }

    static HttpHeaders headers(String trace) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Trace-Id", trace);
        headers.setCacheControl("no-store");
        headers.set("X-Content-Type-Options", "nosniff");
        return headers;
    }

    static String trace() {
        return UUID.randomUUID().toString();
    }

    static ResponseEntity<Map<String, Object>> ok(int status, Object data) {
        return ok(status, data, trace());
    }

    static ResponseEntity<Map<String, Object>> ok(int status, Object data, String trace) {
        String code = status == 202 ? "ACCEPTED" : "SUCCESS";
        return ResponseEntity.status(status).headers(headers(trace))
                .body(Map.of("code", code, "message", status == 202 ? "Request accepted." : "Success.",
                        "data", data, "traceId", trace));
    }

    static Failure invalid() {
        return new Failure(400, "INTERNAL_INVALID_REQUEST");
    }

    static final class Failure extends RuntimeException {
        final int status;
        final String code;

        Failure(int status, String code) {
            this.status = status;
            this.code = code;
        }
    }
}

package com.guize.sourcemanagement;

import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.LocalPlaybackEndpoint;
import com.guize.assetcatalog.M1Response;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.dao.DataAccessException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.TransactionException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice(assignableTypes = {M1Resources.class, LocalPlaybackEndpoint.class})
final class M1Errors {
    @ExceptionHandler({HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class})
    ResponseEntity<?> malformed() {
        return failure(M1Response.invalid());
    }

    @ExceptionHandler(WebDavBridge.Unavailable.class)
    ResponseEntity<?> sourceUnavailable() {
        return failure(new M1Response.Failure(503, "SOURCE_UNAVAILABLE"));
    }

    @ExceptionHandler({DataAccessException.class, TransactionException.class})
    ResponseEntity<?> persistenceUnavailable() {
        return failure(new M1Response.Failure(503, "INTERNAL_UNAVAILABLE"));
    }

    @ExceptionHandler(LocalSourceSync.Rejected.class)
    ResponseEntity<?> sourceFailure(LocalSourceSync.Rejected rejected) {
        return failure(switch (rejected.reason()) {
            case POLICY_BLOCKED -> new M1Response.Failure(403, "SOURCE_POLICY_BLOCKED");
            case COMMAND_CONFLICT -> new M1Response.Failure(409, "INTERNAL_IDEMPOTENCY_CONFLICT");
            case COMMAND_IN_PROGRESS -> new M1Response.Failure(409, "INTERNAL_IDEMPOTENCY_IN_PROGRESS");
            case CAPACITY -> new M1Response.Failure(429, "INTERNAL_RATE_LIMITED");
            case UNAVAILABLE -> new M1Response.Failure(503, "INTERNAL_UNAVAILABLE");
            case NOT_FOUND -> new M1Response.Failure(404, "ACCESS_NOT_FOUND");
            case DENIED -> new M1Response.Failure(403, "ACCESS_DENIED");
        });
    }
    @ExceptionHandler(LocalAssetCatalog.Rejected.class)
    ResponseEntity<?> catalogFailure(LocalAssetCatalog.Rejected rejected, HttpServletRequest request) {
        return failure(switch (rejected.reason()) {
            case NOT_FOUND -> new M1Response.Failure(404, "ACCESS_NOT_FOUND");
            case DENIED -> new M1Response.Failure(403, "ACCESS_DENIED");
            case EXPIRED -> new M1Response.Failure(request.getServletPath().startsWith("/media/") ? 403 : 401,
                    "MEDIA_GRANT_EXPIRED");
            case UNSUPPORTED -> new M1Response.Failure(422, "MEDIA_UNSUPPORTED");
            case CONFLICT -> new M1Response.Failure(409, "INTERNAL_IDEMPOTENCY_CONFLICT");
            case CAPACITY -> new M1Response.Failure(429, "INTERNAL_RATE_LIMITED");
        });
    }

    @ExceptionHandler(M1Response.Failure.class)
    ResponseEntity<?> failure(M1Response.Failure failure) {
        String trace = M1Response.trace();
        Map<String, Integer> details = "INTERNAL_IDEMPOTENCY_IN_PROGRESS".equals(failure.code())
                ? Map.of("retryAfterSeconds", 1) : Map.of();
        return ResponseEntity.status(failure.status()).headers(M1Response.headers(trace)).body(
                Map.of("code", failure.code(), "message", "Request rejected.", "details", details, "traceId", trace));
    }
}

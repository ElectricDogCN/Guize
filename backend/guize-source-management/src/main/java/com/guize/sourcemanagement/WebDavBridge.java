package com.guize.sourcemanagement;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class WebDavBridge {
    static final int RANGE_LIMIT = 1024 * 1024;
    private final ObjectMapper mapper;
    private final Path packagePath;
    private final String endpoint;
    private final String root;
    private final String credentialReference;
    private final Semaphore capacity = new Semaphore(8);

    WebDavBridge(ObjectMapper mapper, Path packagePath, String endpoint, String root, String credentialReference) {
        URI allowedOrigin = URI.create(endpoint);
        if (!Files.isDirectory(packagePath.resolve("guize_webdav")) || !"http".equals(allowedOrigin.getScheme())
                || !"127.0.0.1".equals(allowedOrigin.getHost()) || allowedOrigin.getPort() < 1
                || allowedOrigin.getUserInfo() != null || allowedOrigin.getQuery() != null
                || allowedOrigin.getFragment() != null || allowedOrigin.getRawPath() == null
                || !allowedOrigin.getRawPath().matches("/dav/(?:[a-zA-Z0-9_-]+/)*")
                || !root.matches("[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*") || root.length() > 2048
                || !credentialReference.matches("secretref_[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid local WebDAV configuration");
        }
        this.mapper = mapper;
        this.packagePath = packagePath.toAbsolutePath();
        this.endpoint = endpoint;
        this.root = root;
        this.credentialReference = credentialReference;
    }

    boolean matches(String requestedEndpoint, String requestedRoot, String requestedReference) {
        return endpoint.equals(requestedEndpoint) && root.equals(requestedRoot)
                && credentialReference.equals(requestedReference);
    }

    Observation discover() {
        try {
            Observation result = mapper.readValue(run(Map.of("op", "discover"), 65536), Observation.class);
            if (result.size_bytes() < 8 || result.locator() == null || result.locator().length() > 4096
                    || result.etag() == null || result.etag().length() > 256 || result.header_sha256() == null
                    || !result.header_sha256().matches("[a-f0-9]{64}")) {
                throw new Unavailable();
            }
            return result;
        } catch (IOException failure) {
            throw new Unavailable();
        }
    }

    String sha256(String locator, long size, String etag, String headerSha256) {
        String digest = new String(run(Map.of("op", "sha256", "locator", locator, "size", size,
                "etag", etag, "header_sha256", headerSha256), 64), StandardCharsets.US_ASCII);
        if (!digest.matches("[a-f0-9]{64}")) {
            throw new Unavailable();
        }
        return digest;
    }

    byte[] read(String locator, long size, String etag, long start, long end) {
        int length = Math.toIntExact(end - start + 1);
        byte[] bytes = run(Map.of("op", "range", "locator", locator, "size", size,
                "etag", etag, "start", start, "end", end), length);
        if (bytes.length != length) {
            throw new Unavailable();
        }
        return bytes;
    }

    private byte[] run(Map<String, ?> request, int limit) {
        if (!capacity.tryAcquire()) {
            throw new Unavailable();
        }
        Process process = null;
        try {
            ProcessBuilder builder = new ProcessBuilder("python3", "-B", "-m", "guize_webdav.local_m1");
            Map<String, String> child = builder.environment();
            for (String name : new ArrayList<>(child.keySet())) {
                if (!name.equals("PATH") && !name.equals("GUIZE_WEBDAV_BASIC_USER")
                        && !name.equals("GUIZE_WEBDAV_BASIC_PASSWORD")) {
                    child.remove(name);
                }
            }
            child.put("PYTHONPATH", packagePath.toString());
            child.put("PYTHONNOUSERSITE", "1");
            child.put("GUIZE_M1_DAV_ENDPOINT", endpoint);
            child.put("GUIZE_M1_DAV_ROOT", root);
            process = builder.directory(packagePath.toFile()).redirectError(ProcessBuilder.Redirect.DISCARD).start();
            InputStream output = process.getInputStream();
            FutureTask<byte[]> drain = new FutureTask<>(() -> {
                try (output) {
                    return output.readNBytes(limit + 1);
                }
            });
            Thread reader = new Thread(drain, "m1-webdav-output");
            reader.setDaemon(true);
            reader.start();
            try (OutputStream input = process.getOutputStream()) {
                mapper.writeValue(input, request);
            }
            byte[] response = drain.get(12, TimeUnit.SECONDS);
            if (response.length > limit || !process.waitFor(1, TimeUnit.SECONDS) || process.exitValue() != 0) {
                throw new Unavailable();
            }
            return response;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new Unavailable();
        } catch (IOException | ExecutionException | TimeoutException failure) {
            throw new Unavailable();
        } finally {
            if (process != null && process.isAlive()) {
                process.destroyForcibly();
            }
            capacity.release();
        }
    }

    record Observation(String locator, long size_bytes, String etag, String header_sha256) {
    }

    static final class Unavailable extends RuntimeException {
    }
}

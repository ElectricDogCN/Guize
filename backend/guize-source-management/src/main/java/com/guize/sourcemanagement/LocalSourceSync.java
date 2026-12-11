package com.guize.sourcemanagement;

import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.LocalAssetCatalog.Content;
import com.guize.assetcatalog.LocalAssetCatalog.Version;
import com.guize.taskworkflow.SourceSyncTask;
import com.guize.taskworkflow.SourceSyncTask.Failure;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class LocalSourceSync implements AutoCloseable {
    private static final int MAX_SOURCES = 32;
    private static final int MAX_TASKS = 1024;

    private final Map<Command, Sync> commands = new HashMap<>();
    private final Map<String, SourceSyncTask> tasks = new HashMap<>();
    private final Map<String, Sync> active = new HashMap<>();
    private final ThreadPoolExecutor worker = new ThreadPoolExecutor(1, 1, 0, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(MAX_SOURCES));
    private final LocalAssetCatalog catalog;
    private final WebDavBridge bridge;
    private final SourceRegistry registry;

    LocalSourceSync(LocalAssetCatalog catalog, WebDavBridge bridge, SourceRegistry registry) {
        this.catalog = catalog;
        this.bridge = bridge;
        this.registry = registry;
    }

    synchronized Source register(String actor, String key, Draft draft) {
        if (!"WEBDAV".equals(draft.kind()) || !"PRIVATE".equals(draft.visibility())
                || !bridge.matches(draft.endpoint(), draft.root(), draft.credentialReference())) {
            throw new Rejected(Reason.POLICY_BLOCKED);
        }
        return registry.write(() -> {
            Registration previous = registry.byKey(actor, key);
            if (previous != null) {
                if (!previous.draft().equals(draft)) {
                    throw new Rejected(Reason.COMMAND_CONFLICT);
                }
                return previous.source();
            }
            if (registry.count() >= MAX_SOURCES) {
                throw new Rejected(Reason.CAPACITY);
            }
            Source source = new Source(id("src_"), draft.name(), actor, draft.credentialReference());
            registry.save(key, new Registration(draft, source));
            return source;
        });
    }

    synchronized SourceSyncTask enqueue(String actor, String sourceId, String key, String mode) {
        Source source = get(actor, sourceId);
        Command command = new Command(sourceId, key);
        Sync previous = commands.get(command);
        if (previous != null) {
            if (!previous.mode().equals(mode)) {
                throw new Rejected(Reason.COMMAND_CONFLICT);
            }
            if (previous.task().canRetry()) {
                if (active.containsKey(sourceId)) {
                    throw new Rejected(Reason.COMMAND_IN_PROGRESS);
                }
                submit(source, previous);
                previous.task().retry();
            }
            return previous.task();
        }
        if (commands.size() >= MAX_TASKS) {
            throw new Rejected(Reason.CAPACITY);
        }
        Sync current = active.get(sourceId);
        if (current != null) {
            if (!current.mode().equals(mode)) {
                throw new Rejected(Reason.COMMAND_IN_PROGRESS);
            }
            commands.put(command, current);
            return current.task();
        }
        Version prior = catalog.latestForSource(actor, sourceId);
        Sync sync = new Sync(mode, new SourceSyncTask(actor, prior == null ? null : prior.id()));
        submit(source, sync);
        tasks.put(sync.task().id(), sync.task());
        commands.put(command, sync);
        return sync.task();
    }

    synchronized SourceSyncTask.Snapshot status(String actor, String id) {
        SourceSyncTask task = tasks.get(id);
        if (task == null) {
            throw new Rejected(Reason.NOT_FOUND);
        }
        SourceSyncTask.Snapshot data = task.snapshot();
        if (!actor.equals(data.ownerId())) {
            throw new Rejected(Reason.DENIED);
        }
        return data;
    }

    synchronized Version latest(String actor, String sourceId) {
        get(actor, sourceId);
        return catalog.latestForSource(actor, sourceId);
    }

    synchronized void authorizeVersionSource(String actor, Content content) {
        get(actor, content.sourceId());
    }

    private void submit(Source source, Sync sync) {
        try {
            worker.execute(() -> run(source, sync.task()));
        } catch (RejectedExecutionException busy) {
            throw new Rejected(Reason.UNAVAILABLE);
        }
        active.put(source.id(), sync);
    }

    private void run(Source source, SourceSyncTask task) {
        synchronized (this) {
            task.start();
        }
        try {
            WebDavBridge.Observation observed = bridge.discover();
            synchronized (this) {
                catalog.observeSource(source.owner(), new Content(source.id(), observed.locator(),
                        observed.size_bytes(), observed.etag(), observed.header_sha256()));
                task.finish(null);
                active.remove(source.id());
            }
        } catch (RuntimeException failure) {
            synchronized (this) {
                task.finish(failure instanceof WebDavBridge.Unavailable ? Failure.SOURCE_UNAVAILABLE
                        : Failure.INTERNAL_ERROR);
                active.remove(source.id());
            }
        }
    }

    private Source get(String actor, String sourceId) {
        Registration registered = registry.byId(sourceId);
        if (registered == null) {
            throw new Rejected(Reason.NOT_FOUND);
        }
        Source source = registered.source();
        if (!actor.equals(source.owner())) {
            throw new Rejected(Reason.DENIED);
        }
        Draft draft = registered.draft();
        if (!bridge.matches(draft.endpoint(), draft.root(), draft.credentialReference())) {
            throw new Rejected(Reason.POLICY_BLOCKED);
        }
        return source;
    }

    @Override
    public void close() {
        worker.shutdownNow();
    }

    private static String id(String prefix) {
        return prefix + UUID.randomUUID().toString().replace("-", "");
    }

    record Draft(String name, String kind, String endpoint, String credentialReference, String root, String visibility) {
    }

    record Source(String id, String name, String owner, String credentialReference) {
    }

    record Registration(Draft draft, Source source) {
    }

    private record Command(String sourceId, String key) {
    }

    private record Sync(String mode, SourceSyncTask task) {
    }

    enum Reason {
        POLICY_BLOCKED, COMMAND_CONFLICT, COMMAND_IN_PROGRESS, CAPACITY, UNAVAILABLE, NOT_FOUND, DENIED
    }

    static final class Rejected extends RuntimeException {
        private final Reason reason;

        Rejected(Reason reason) {
            this.reason = reason;
        }

        Reason reason() {
            return reason;
        }
    }
}

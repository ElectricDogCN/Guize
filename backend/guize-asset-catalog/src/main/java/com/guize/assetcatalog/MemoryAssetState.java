package com.guize.assetcatalog;

import com.guize.assetcatalog.LocalAssetCatalog.Command;
import com.guize.assetcatalog.LocalAssetCatalog.Issued;
import com.guize.assetcatalog.LocalAssetCatalog.OwnedVersion;
import com.guize.assetcatalog.LocalAssetCatalog.Version;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

final class MemoryAssetState implements AssetState {
    private final Map<String, OwnedVersion> byObject = new HashMap<>();
    private final Map<String, OwnedVersion> bySource = new HashMap<>();
    private final Map<String, List<OwnedVersion>> byAsset = new HashMap<>();
    private final Map<String, Issued> grants = new HashMap<>();
    private final Map<Command, Issued> commands = new HashMap<>();

    @Override
    public <T> T write(Supplier<T> command) {
        return command.get();
    }

    @Override
    public OwnedVersion latestForObject(String sourceObjectId) {
        return byObject.get(sourceObjectId);
    }

    @Override
    public OwnedVersion latestForSource(String sourceId) {
        return bySource.get(sourceId);
    }

    @Override
    public String owner(String assetId) {
        List<OwnedVersion> versions = byAsset.get(assetId);
        return versions == null ? null : versions.get(0).owner();
    }

    @Override
    public List<Version> versions(String assetId) {
        return byAsset.get(assetId).stream().map(OwnedVersion::version).toList();
    }

    @Override
    public void saveVersion(OwnedVersion owned) {
        Version version = owned.version();
        byObject.put(version.sourceObjectId(), owned);
        bySource.put(version.content().sourceId(), owned);
        byAsset.computeIfAbsent(version.assetId(), id -> new ArrayList<>()).add(owned);
    }

    @Override
    public Issued issued(Command command) {
        return commands.get(command);
    }

    @Override
    public Issued grant(String grantId) {
        return grants.get(grantId);
    }

    @Override
    public long grantCount() {
        return grants.size();
    }

    @Override
    public void saveGrant(Issued issued) {
        grants.put(issued.id(), issued);
        commands.put(issued.command(), issued);
    }

    @Override
    public void revoke(Issued issued) {
        saveGrant(new Issued(issued.id(), issued.command(), issued.expiresAt(), issued.version(), issued.request(), true));
    }
}

package com.guize.assetcatalog;

import com.guize.assetcatalog.LocalAssetCatalog.Command;
import com.guize.assetcatalog.LocalAssetCatalog.Issued;
import com.guize.assetcatalog.LocalAssetCatalog.OwnedVersion;
import com.guize.assetcatalog.LocalAssetCatalog.Version;
import java.util.List;
import java.util.function.Supplier;

interface AssetState {
    <T> T write(Supplier<T> command);

    OwnedVersion latestForObject(String sourceObjectId);

    OwnedVersion latestForSource(String sourceId);

    String owner(String assetId);

    List<Version> versions(String assetId);

    void saveVersion(OwnedVersion owned);

    Issued issued(Command command);

    Issued grant(String grantId);

    long grantCount();

    void saveGrant(Issued issued);

    void revoke(Issued issued);
}

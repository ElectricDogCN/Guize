package com.guize.assetcatalog;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(classes = AssetCatalogModule.class, webEnvironment = SpringBootTest.WebEnvironment.NONE)
class AssetCatalogModuleTest {
    @Test
    void loadsModule(@Autowired AssetCatalogModule module) {
        assertNotNull(module);
    }
}

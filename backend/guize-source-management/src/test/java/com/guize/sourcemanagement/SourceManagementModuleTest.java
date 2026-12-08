package com.guize.sourcemanagement;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(classes = SourceManagementModule.class, webEnvironment = SpringBootTest.WebEnvironment.NONE)
class SourceManagementModuleTest {
    @Test
    void loadsModule(@Autowired SourceManagementModule module) {
        assertNotNull(module);
    }
}

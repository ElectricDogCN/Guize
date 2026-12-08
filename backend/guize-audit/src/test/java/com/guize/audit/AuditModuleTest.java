package com.guize.audit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(classes = AuditModule.class, webEnvironment = SpringBootTest.WebEnvironment.NONE)
class AuditModuleTest {
    @Test
    void loadsModule(@Autowired AuditModule module) {
        assertNotNull(module);
    }
}

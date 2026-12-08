package com.guize.identityaccess;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(classes = IdentityAccessModule.class, webEnvironment = SpringBootTest.WebEnvironment.NONE)
class IdentityAccessModuleTest {
    @Test
    void loadsModule(@Autowired IdentityAccessModule module) {
        assertNotNull(module);
    }
}

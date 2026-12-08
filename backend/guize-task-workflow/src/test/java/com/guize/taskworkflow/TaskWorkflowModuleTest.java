package com.guize.taskworkflow;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(classes = TaskWorkflowModule.class, webEnvironment = SpringBootTest.WebEnvironment.NONE)
class TaskWorkflowModuleTest {
    @Test
    void loadsModule(@Autowired TaskWorkflowModule module) {
        assertNotNull(module);
    }
}

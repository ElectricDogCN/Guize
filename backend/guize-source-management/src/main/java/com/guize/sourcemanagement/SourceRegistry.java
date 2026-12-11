package com.guize.sourcemanagement;

import com.guize.sourcemanagement.LocalSourceSync.Registration;
import java.util.HashMap;
import java.util.Map;
import java.util.function.Supplier;

interface SourceRegistry {
    <T> T write(Supplier<T> command);

    Registration byId(String id);

    Registration byKey(String actor, String key);

    long count();

    void save(String key, Registration registration);

    final class Memory implements SourceRegistry {
        private final Map<String, Registration> sources = new HashMap<>();
        private final Map<RegistrationKey, Registration> registrations = new HashMap<>();

        @Override
        public <T> T write(Supplier<T> command) {
            return command.get();
        }

        @Override
        public Registration byId(String id) {
            return sources.get(id);
        }

        @Override
        public Registration byKey(String actor, String key) {
            return registrations.get(new RegistrationKey(actor, key));
        }

        @Override
        public long count() {
            return sources.size();
        }

        @Override
        public void save(String key, Registration registration) {
            sources.put(registration.source().id(), registration);
            registrations.put(new RegistrationKey(registration.source().owner(), key), registration);
        }

        private record RegistrationKey(String actor, String key) {
        }
    }
}

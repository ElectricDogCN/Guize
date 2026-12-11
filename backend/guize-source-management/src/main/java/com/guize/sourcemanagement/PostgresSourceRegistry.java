package com.guize.sourcemanagement;

import com.guize.sourcemanagement.LocalSourceSync.Draft;
import com.guize.sourcemanagement.LocalSourceSync.Registration;
import com.guize.sourcemanagement.LocalSourceSync.Source;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.function.Supplier;
import javax.sql.DataSource;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

final class PostgresSourceRegistry implements SourceRegistry {
    private final JdbcClient jdbc;
    private final TransactionTemplate transaction;

    PostgresSourceRegistry(DataSource dataSource) {
        jdbc = JdbcClient.create(dataSource);
        transaction = new TransactionTemplate(new DataSourceTransactionManager(dataSource));
    }

    @Override
    public <T> T write(Supplier<T> command) {
        return transaction.execute(status -> {
            jdbc.sql("LOCK TABLE source.data_sources IN SHARE ROW EXCLUSIVE MODE").update();
            return command.get();
        });
    }

    @Override
    public Registration byId(String id) {
        return jdbc.sql("SELECT * FROM source.data_sources WHERE id = :id")
                .param("id", id).query(PostgresSourceRegistry::registration).optional().orElse(null);
    }

    @Override
    public Registration byKey(String actor, String key) {
        return jdbc.sql("SELECT * FROM source.data_sources WHERE owner_id = :actor AND registration_key = :key")
                .param("actor", actor).param("key", key).query(PostgresSourceRegistry::registration)
                .optional().orElse(null);
    }

    @Override
    public long count() {
        return jdbc.sql("SELECT count(*) FROM source.data_sources").query(Long.class).single();
    }

    @Override
    public void save(String key, Registration registration) {
        Source source = registration.source();
        Draft draft = registration.draft();
        jdbc.sql("""
                INSERT INTO source.data_sources
                    (id, owner_id, registration_key, name, kind, endpoint, root_path, visibility, credential_reference)
                VALUES (:id, :owner, :key, :name, :kind, :endpoint, :root, :visibility, :reference)
                """).param("id", source.id()).param("owner", source.owner()).param("key", key)
                .param("name", draft.name()).param("kind", draft.kind()).param("endpoint", draft.endpoint())
                .param("root", draft.root()).param("visibility", draft.visibility())
                .param("reference", draft.credentialReference()).update();
    }

    private static Registration registration(ResultSet row, int index) throws SQLException {
        Draft draft = new Draft(row.getString("name"), row.getString("kind"), row.getString("endpoint"),
                row.getString("credential_reference"), row.getString("root_path"), row.getString("visibility"));
        return new Registration(draft, new Source(row.getString("id"), draft.name(), row.getString("owner_id"),
                draft.credentialReference()));
    }
}

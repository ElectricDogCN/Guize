package com.guize.sourcemanagement;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.jdbc.core.simple.JdbcClient;

import static org.assertj.core.api.Assertions.assertThat;

/** Runs against the empty databases created by m1-local-up.sh --rollback-drill. */
@EnabledIfEnvironmentVariable(named = "M1_PG_MIGRATION_DRILL", matches = "1")
class M1MigrationRollbackTest {
    private static final String BEFORE = "m1_schema";
    private static final String RESTORED = "m1_schema_restored";
    private static final String SCHEMA_STATE = """
            SELECT concat_ws('|', 'flyway', version, checksum, success) AS item
                FROM public.flyway_schema_history WHERE version IS NOT NULL ORDER BY installed_rank
            """;
    private static final String TABLE_STATE = """
            SELECT concat_ws('|', 'tables', to_regclass('source.data_source') IS NOT NULL,
                to_regclass('source.data_sources') IS NOT NULL, to_regclass('asset.asset_versions') IS NOT NULL,
                to_regclass('asset.playback_plans') IS NOT NULL)
            """;
    private static final String V12_ROW = """
            SELECT concat_ws('|', 'v12-source', id, kind, visibility, owner_id, status, revision, root_path)
                FROM source.data_source ORDER BY id
            """;

    @Test
    void restoresV12BackupAfterApplyingV13() throws Exception {
        Flyway before = flyway(BEFORE, "12");
        assertThat(before.migrate().migrationsExecuted).isEqualTo(12);
        JdbcClient.create(before.getConfiguration().getDataSource()).sql("""
                INSERT INTO source.data_source (id, name, kind, owner_id, status, endpoint, root_path)
                VALUES ('src_rollback', 'V12 rollback fixture', 'WEBDAV', 'usr_rollback', 'ACTIVE',
                        'http://127.0.0.1:8920/dav/', 'media')
                """).update();
        Snapshot original = snapshot("V12 before V13", before);
        assertThat(original.history()).hasSize(12);
        assertThat(original.tables()).isEqualTo("tables|t|f|f|f");
        assertThat(original.sources()).containsExactly("v12-source|src_rollback|WEBDAV|PRIVATE|usr_rollback|ACTIVE|1|media");

        Path dump = Path.of(System.getenv("M1_PG_SOCKET")).resolve("pre-v13.dump");
        pg("pg_dump", "--format=custom", "--no-password", "--file=" + dump, "--dbname=" + BEFORE);

        Flyway migrated = flyway(BEFORE, "13");
        assertThat(migrated.migrate().migrationsExecuted).isEqualTo(1);
        Snapshot afterV13 = snapshot("V13 before rollback", migrated);
        assertThat(afterV13.history()).hasSize(13).last().asString().startsWith("flyway|13|");
        assertThat(afterV13.tables()).isEqualTo("tables|t|t|t|t");
        assertThat(afterV13.sources()).isEqualTo(original.sources());

        pg("pg_restore", "--exit-on-error", "--single-transaction", "--no-password", "--dbname=" + RESTORED,
                dump.toString());
        Flyway restored = flyway(RESTORED, "12");
        restored.validate();
        assertThat(restored.info().current().getVersion().getVersion()).isEqualTo("12");
        assertThat(snapshot("V12 after restore", restored)).isEqualTo(original);
        System.out.println("V12 restore matched the original migration history, schema presence and fixture row");
    }

    private static Flyway flyway(String database, String target) throws Exception {
        Path migrations = Path.of("../../data/migrations").toRealPath();
        String port = System.getenv("M1_PG_PORT");
        String user = System.getenv("GUIZE_M1_PG_USER");
        String localPassword = Files.readString(Path.of(System.getenv("GUIZE_M1_PG_PASSWORD_FILE"))).stripTrailing();
        return Flyway.configure().dataSource("jdbc:postgresql://127.0.0.1:" + port + "/" + database, user, localPassword)
                .locations("filesystem:" + migrations, "classpath:db/migration")
                .target(target).cleanDisabled(true).validateMigrationNaming(true).load();
    }

    private static Snapshot snapshot(String label, Flyway flyway) {
        JdbcClient jdbc = JdbcClient.create(flyway.getConfiguration().getDataSource());
        Snapshot result = new Snapshot(jdbc.sql(SCHEMA_STATE).query(String.class).list(),
                jdbc.sql(TABLE_STATE).query(String.class).single(), jdbc.sql(V12_ROW).query(String.class).list());
        System.out.println("--- PostgreSQL " + label + " ---");
        result.history().forEach(System.out::println);
        System.out.println(result.tables());
        result.sources().forEach(System.out::println);
        return result;
    }

    private static void pg(String executable, String... args) throws Exception {
        var command = new ArrayList<>(List.of(System.getenv("M1_PG_BIN") + "/" + executable,
                "--host=" + System.getenv("M1_PG_SOCKET"), "--port=" + System.getenv("M1_PG_PORT"),
                "--username=" + System.getenv("GUIZE_M1_PG_USER")));
        command.addAll(List.of(args));
        System.out.println("Command: " + String.join(" ", command));
        Process process = new ProcessBuilder(command).inheritIO().start();
        if (!process.waitFor(30, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            throw new IllegalStateException("Timed out executing " + executable);
        }
        System.out.println("Exit Code: " + process.exitValue());
        assertThat(process.exitValue()).isZero();
    }

    private record Snapshot(List<String> history, String tables, List<String> sources) {
    }
}

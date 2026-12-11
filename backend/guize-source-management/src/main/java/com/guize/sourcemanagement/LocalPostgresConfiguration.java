package com.guize.sourcemanagement;

import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.identityaccess.LocalPlaybackIdentity;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Duration;
import javax.sql.DataSource;
import org.flywaydb.core.Flyway;
import org.postgresql.ds.PGSimpleDataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("postgres")
class LocalPostgresConfiguration {
    @Bean
    DataSource m1DataSource(@Value("${GUIZE_M1_PG_JDBC_URL}") String url,
                            @Value("${GUIZE_M1_PG_USER}") String user,
                            @Value("${GUIZE_M1_PG_PASSWORD_FILE}") Path passwordFile) throws IOException {
        return migratedDataSource(url, user, Files.readString(passwordFile).stripTrailing());
    }

    static DataSource migratedDataSource(String url, String user, String databasePassword) {
        if (!url.matches("jdbc:postgresql://127[.]0[.]0[.]1:[0-9]{1,5}/m1_[a-z0-9_]{1,59}")) {
            throw new IllegalArgumentException("M1 Postgres requires a dedicated m1_ database on 127.0.0.1");
        }
        if (user.isBlank() || databasePassword.isBlank()) {
            throw new IllegalArgumentException("M1 Postgres requires database credentials");
        }
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setUrl(url);
        dataSource.setUser(user);
        dataSource.setPassword(databasePassword);
        dataSource.setConnectTimeout(5);
        dataSource.setSocketTimeout(10);
        Flyway.configure().dataSource(dataSource)
                .locations("classpath:db/migration")
                .validateMigrationNaming(true)
                .cleanDisabled(true)
                .load().migrate();
        return dataSource;
    }

    @Bean
    SourceRegistry postgresSourceRegistry(DataSource dataSource) {
        return new PostgresSourceRegistry(dataSource);
    }

    @Bean
    LocalAssetCatalog postgresCatalog(DataSource dataSource, LocalPlaybackIdentity identity,
                                      @Value("${guize.m1.grant-seconds:120}") int lifetime,
                                      @Value("${GUIZE_M1_PG_SIGNING_KEY_FILE}") Path signingKeyFile) throws IOException {
        return LocalAssetCatalog.postgres(Clock.systemUTC(), Duration.ofSeconds(lifetime),
                identity::canAccessPrivateAsset, dataSource, Files.readAllBytes(signingKeyFile));
    }
}

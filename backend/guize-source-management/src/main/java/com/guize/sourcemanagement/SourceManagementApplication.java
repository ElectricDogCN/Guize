package com.guize.sourcemanagement;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.LocalPlaybackEndpoint;
import com.guize.identityaccess.LocalPlaybackIdentity;
import java.net.InetAddress;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.flyway.FlywayAutoConfiguration;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;
import org.springframework.boot.web.server.ConfigurableWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Profile;

@SpringBootApplication(exclude = {DataSourceAutoConfiguration.class, FlywayAutoConfiguration.class})
@Import(LocalPlaybackEndpoint.class)
public class SourceManagementApplication {
    public static void main(String[] arguments) {
        SpringApplication.run(SourceManagementApplication.class, arguments);
    }

    @Bean
    WebServerFactoryCustomizer<ConfigurableWebServerFactory> loopbackOnly() {
        return server -> server.setAddress(InetAddress.getLoopbackAddress());
    }

    @Bean
    Jackson2ObjectMapperBuilderCustomizer rejectUnknownInput() {
        return builder -> builder.failOnUnknownProperties(true)
                .featuresToEnable(com.fasterxml.jackson.databind.DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    @Bean
    LocalPlaybackIdentity localIdentity(@Value("${GUIZE_M1_OWNER_SESSION}") String owner,
                                         @Value("${GUIZE_M1_VIEWER_SESSION}") String viewer,
                                         @Value("${GUIZE_M1_OWNER_PROOF}") String proof) {
        return new LocalPlaybackIdentity(owner, viewer, proof);
    }

    @Bean
    @Profile("!postgres")
    LocalAssetCatalog localCatalog(LocalPlaybackIdentity identity,
                                   @Value("${guize.m1.grant-seconds:120}") int lifetime) {
        return new LocalAssetCatalog(Clock.systemUTC(), Duration.ofSeconds(lifetime), identity::canAccessPrivateAsset);
    }

    @Bean
    @Profile("!postgres")
    SourceRegistry localSourceRegistry() {
        return new SourceRegistry.Memory();
    }

    @Bean
    WebDavBridge localWebDav(ObjectMapper mapper, @Value("${GUIZE_M1_CONNECTOR_PATH}") Path packagePath,
                            @Value("${GUIZE_M1_DAV_ENDPOINT}") String endpoint,
                            @Value("${GUIZE_M1_DAV_ROOT}") String root,
                            @Value("${GUIZE_M1_DAV_CREDENTIAL_REFERENCE}") String reference) {
        return new WebDavBridge(mapper, packagePath, endpoint, root, reference);
    }

    @Bean
    M1Handoff m1Handoff(LocalPlaybackIdentity identity, LocalAssetCatalog assets,
                        LocalSourceSync sources, WebDavBridge bridge) {
        return new M1Handoff(identity, assets, sources, bridge);
    }

    @Bean(destroyMethod = "close")
    LocalSourceSync localSourceSync(LocalAssetCatalog catalog, WebDavBridge bridge, SourceRegistry registry) {
        return new LocalSourceSync(catalog, bridge, registry);
    }
}

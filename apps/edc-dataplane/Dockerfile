# syntax=docker/dockerfile:1.7
FROM tractusx/edc-dataplane-hashicorp-vault:0.12.3@sha256:40d229457e4df0021ad9ac6e908e127cadfbc0065cfb0343712e607ff295d848 AS base
USER root
RUN apk upgrade --no-cache
COPY LICENSE NOTICE.md THIRD_PARTY_NOTICES.md /usr/share/doc/tx-bootstrap/
COPY licenses/ /usr/share/doc/tx-bootstrap/licenses/
USER docker

# Compile and check the optional extension against the exact runtime we ship.
# Compile portable Java bytecode on the native builder, including for cross-builds.
FROM --platform=$BUILDPLATFORM eclipse-temurin:25-jdk AS compiler
WORKDIR /build
COPY --from=base /app/edc-runtime.jar .
COPY apps/edc-dataplane/src/ ./src/
COPY apps/edc-dataplane/resources/ ./resources/
RUN mkdir -p classes \
    && javac --release 17 -cp edc-runtime.jar -d classes src/org/txbootstrap/edc/dataplane/S3HttpPullExtension.java \
    && cp -R resources/. classes/ \
    && jar cf s3-http-pull-extension.jar -C classes .
COPY apps/edc-dataplane/tests/ ./tests/
RUN mkdir -p test-classes \
    && javac --release 17 -cp edc-runtime.jar:s3-http-pull-extension.jar -d test-classes tests/org/txbootstrap/edc/dataplane/S3HttpPullExtensionTest.java \
    && java -cp edc-runtime.jar:s3-http-pull-extension.jar:test-classes org.txbootstrap.edc.dataplane.S3HttpPullExtensionTest

FROM base AS s3
COPY --from=compiler --chown=docker:docker /build/s3-http-pull-extension.jar /app/s3-http-pull-extension.jar
# Load the separate extension through the standard SPI.
ENTRYPOINT ["java", "-javaagent:/app/opentelemetry-javaagent.jar", "-Dotel.javaagent.configuration-file=/app/opentelemetry.properties", "-Dedc.fs.config=/app/configuration.properties", "-Djava.security.egd=file:/dev/urandom", "-cp", "/app/edc-runtime.jar:/app/s3-http-pull-extension.jar", "org.eclipse.edc.boot.system.runtime.BaseRuntime"]

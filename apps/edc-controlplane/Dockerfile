# syntax=docker/dockerfile:1.7
FROM tractusx/edc-controlplane-postgresql-hashicorp-vault:0.12.3@sha256:ba290738330073ee3a10ac01efabe994b49d2f7e8d3d6ec099ccdac3cfe929e5 AS upstream

# 0.12.3 validates usage periods but does not enforce them. Backport just the
# seven policy classes from eclipse-tractusx/tractusx-edc#2668 (EDC 0.15.1).
# Compile portable Java bytecode on the native builder, including for cross-builds.
FROM --platform=$BUILDPLATFORM eclipse-temurin:25-jdk AS compiler
WORKDIR /build
COPY --from=upstream /app/edc-runtime.jar .
ADD --checksum=sha256:b9aac6ee9c8b8bdb2594b117009a0a41a7713d9699719dba2b876789476457a3 https://codeload.github.com/eclipse-tractusx/tractusx-edc/tar.gz/0cc3ef8ad51ed0b5949a1f6f510450ce5d5240a4 /tmp/policy.tar.gz
RUN tar -xzf /tmp/policy.tar.gz --strip-components=1 \
      tractusx-edc-0cc3ef8ad51ed0b5949a1f6f510450ce5d5240a4/edc-extensions/cx-policy/src/main/java \
    && cx=edc-extensions/cx-policy/src/main/java/org/eclipse/tractusx/edc/policy/cx \
    && javac --release 17 -cp edc-runtime.jar -d classes \
      "$cx"/CxPolicyExtension.java \
      "$cx"/common/AbstractDataEndDateConstraintFunction.java \
      "$cx"/common/AbstractDataEndDurationDaysConstraintFunction.java \
      "$cx"/datausage/DataUsageEndDateConstraintFunction.java \
      "$cx"/datausage/DataUsageEndDurationDaysConstraintFunction.java \
      "$cx"/dataprovisioning/DataProvisioningEndDateConstraintFunction.java \
      "$cx"/dataprovisioning/DataProvisioningEndDurationDaysConstraintFunction.java

# Keep the official runtime, including its credential verification, intact.
FROM upstream
USER root
RUN apk upgrade --no-cache
COPY LICENSE NOTICE.md THIRD_PARTY_NOTICES.md /usr/share/doc/tx-bootstrap/
COPY licenses/ /usr/share/doc/tx-bootstrap/licenses/
USER docker
COPY --from=compiler /build/classes/ /app/policy/
ENTRYPOINT ["java", "-javaagent:/app/opentelemetry-javaagent.jar", "-Dotel.javaagent.configuration-file=/app/opentelemetry.properties", "-Dedc.fs.config=/app/configuration.properties", "-Djava.security.egd=file:/dev/urandom", "-cp", "/app/policy:/app/edc-runtime.jar", "org.eclipse.edc.boot.system.runtime.BaseRuntime"]

FROM alpine:3.24

RUN apk upgrade --no-cache \
    && apk add --no-cache ca-certificates coreutils curl 'jq>=1.8.2-r0' \
    && addgroup -S participant \
    && adduser -S -D -H -G participant participant

COPY --chown=participant:participant apps/participant-init/participant-init.sh /usr/local/bin/participant-init
RUN chmod 0555 /usr/local/bin/participant-init

COPY LICENSE NOTICE.md THIRD_PARTY_NOTICES.md /usr/share/doc/tx-bootstrap/
COPY licenses/ /usr/share/doc/tx-bootstrap/licenses/
USER participant
ENTRYPOINT ["/usr/local/bin/participant-init"]

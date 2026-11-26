FROM alpine:3.22

RUN addgroup -S -g 10001 scenario \
    && adduser -S -D -H -u 10001 -G scenario scenario \
    && mkdir -p /data /scenario \
    && chown scenario:scenario /data

COPY scenario.sh /usr/local/bin/scenario.sh
RUN chmod 755 /usr/local/bin/scenario.sh

USER 10001:10001
WORKDIR /scenario

ENTRYPOINT ["/bin/sh", "-c", "cp /scenario/scenario.sh /tmp/scenario.sh && chmod 755 /tmp/scenario.sh && exec /tmp/scenario.sh \"$@\"", "scenario"]

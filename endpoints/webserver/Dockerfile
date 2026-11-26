FROM wazuh/wazuh-agent:4.14.0 AS wazuh-agent

FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl nginx openssh-server rsyslog supervisor procps; \
    rm -f /etc/nginx/sites-enabled/default; \
    rm -rf /var/lib/apt/lists/*

WORKDIR /var/www

RUN groupadd --system --gid 10002 wazuh \
    && useradd --system --uid 10002 --gid wazuh \
        --home-dir /var/ossec --no-create-home \
        --shell /usr/sbin/nologin wazuh

COPY --from=wazuh-agent /var/ossec /var/ossec

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

RUN useradd --create-home --uid 10001 appuser \
    && useradd --create-home --uid 10003 --shell /bin/bash sshadmin \
    && useradd --create-home --uid 10004 --shell /bin/bash sshoperator \
    && mkdir -p /var/log/webserver /var/log/nginx /var/ossec/logs \
    && chown -R appuser:appuser /var/www /var/log/webserver \
    && chown -R wazuh:wazuh /var/ossec \
    && chmod 0755 /var/log/nginx

COPY --chown=appuser:appuser app/app.py /var/www/app.py
COPY --chown=appuser:appuser app/templates /var/www/templates
COPY mount/nginx.conf /etc/nginx/conf.d/default.conf
COPY mount/sshd_config /etc/ssh/sshd_config
COPY run-wazuh-agent.sh start-webapp.sh start-sshd.sh resource-metrics.sh /usr/local/bin/
COPY supervisord.conf /etc/supervisor/supervisord.conf

RUN chmod 0755 /usr/local/bin/run-wazuh-agent.sh /usr/local/bin/start-webapp.sh /usr/local/bin/start-sshd.sh /usr/local/bin/resource-metrics.sh \
    && chmod 0600 /etc/ssh/sshd_config \
    && ssh-keygen -A

EXPOSE 80
EXPOSE 22

CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/supervisord.conf"]

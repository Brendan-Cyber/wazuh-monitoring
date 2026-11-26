#!/bin/sh
set -eu

: "${SSH_ADMIN_PASSWORD:?SSH_ADMIN_PASSWORD must be set}"
: "${SSH_OPERATOR_PASSWORD:?SSH_OPERATOR_PASSWORD must be set}"

getent passwd sshadmin >/dev/null 2>&1 || useradd --create-home --uid 10003 --shell /bin/bash sshadmin
getent passwd sshoperator >/dev/null 2>&1 || useradd --create-home --uid 10004 --shell /bin/bash sshoperator

printf '%s:%s\n' sshadmin "$SSH_ADMIN_PASSWORD" | chpasswd
printf '%s:%s\n' sshoperator "$SSH_OPERATOR_PASSWORD" | chpasswd

mkdir -p /run/sshd
chmod 0755 /run/sshd
exec /usr/sbin/sshd -D -e

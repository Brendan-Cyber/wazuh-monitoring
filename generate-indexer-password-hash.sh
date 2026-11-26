#!/usr/bin/env bash
set -euo pipefail

read -r -s -p 'Indexer password to hash: ' WAZUH_PASSWORD_TO_HASH
printf '\n'
export WAZUH_PASSWORD_TO_HASH
trap 'unset WAZUH_PASSWORD_TO_HASH' EXIT

docker run --rm \
    --env WAZUH_PASSWORD_TO_HASH \
    --entrypoint /bin/bash \
    wazuh/wazuh-indexer:4.14.0 \
    -lc 'JAVA_HOME=/usr/share/wazuh-indexer/jdk /usr/share/wazuh-indexer/plugins/opensearch-security/tools/hash.sh -env WAZUH_PASSWORD_TO_HASH'

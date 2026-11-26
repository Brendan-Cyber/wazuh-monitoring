#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$project_dir"

if [[ -e .env ]]; then
    printf '.env already exists; refusing to overwrite local credentials.\n' >&2
    exit 1
fi

command -v openssl >/dev/null 2>&1 || {
    printf 'openssl is required to generate local secrets.\n' >&2
    exit 1
}

temporary_env=".env.tmp.$$"
trap 'rm -f -- "$temporary_env"' EXIT
cp .env.example "$temporary_env"
chmod 600 "$temporary_env"

set_env() {
    local key=$1
    local value=$2
    if ! grep -q "^${key}=" "$temporary_env"; then
        printf 'Missing %s in .env.example.\n' "$key" >&2
        return 1
    fi
    sed -i "s|^${key}=.*|${key}=${value}|" "$temporary_env"
}

new_secret() {
    printf '%saA1!' "$(openssl rand -base64 36 | tr -d '\n')"
}

hash_password() {
    local password=$1
    local output
    output=$(WAZUH_PASSWORD_TO_HASH="$password" docker run --rm \
        --env WAZUH_PASSWORD_TO_HASH \
        --entrypoint /bin/bash \
        wazuh/wazuh-indexer:4.14.0 \
        -lc 'JAVA_HOME=/usr/share/wazuh-indexer/jdk /usr/share/wazuh-indexer/plugins/opensearch-security/tools/hash.sh -env WAZUH_PASSWORD_TO_HASH')
    if [[ ! "$output" =~ ^\$2[aby]\$12\$ ]]; then
        printf 'The Indexer did not return a valid bcrypt hash.\n' >&2
        return 1
    fi
    printf '%s' "$output"
}

mariadb_password=$(new_secret)
mariadb_root_password=$(new_secret)
app_secret_key=$(new_secret)
demo_admin_password=$(new_secret)
demo_user_password=$(new_secret)
ssh_admin_password=$(new_secret)
ssh_operator_password=$(new_secret)
indexer_admin_password=$(new_secret)
indexer_dashboard_password=$(new_secret)
wazuh_api_password=$(new_secret)
indexer_admin_hash=$(hash_password "$indexer_admin_password")
indexer_dashboard_hash=$(hash_password "$indexer_dashboard_password")

set_env MARIADB_PASSWORD "$mariadb_password"
set_env MARIADB_ROOT_PASSWORD "$mariadb_root_password"
set_env APP_SECRET_KEY "$app_secret_key"
set_env DEMO_ADMIN_PASSWORD "$demo_admin_password"
set_env DEMO_USER_PASSWORD "$demo_user_password"
set_env SSH_ADMIN_PASSWORD "$ssh_admin_password"
set_env SSH_OPERATOR_PASSWORD "$ssh_operator_password"
set_env INDEXER_ADMIN_PASSWORD "$indexer_admin_password"
set_env INDEXER_ADMIN_PASSWORD_HASH "$indexer_admin_hash"
set_env INDEXER_DASHBOARD_PASSWORD "$indexer_dashboard_password"
set_env INDEXER_DASHBOARD_PASSWORD_HASH "$indexer_dashboard_hash"
set_env WAZUH_API_PASSWORD "$wazuh_api_password"

mv -- "$temporary_env" .env
trap - EXIT
printf 'Created .env with unique random credentials. Keep it private; do not commit or share it.\n'

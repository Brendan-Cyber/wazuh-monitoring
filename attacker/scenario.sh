#!/bin/sh
set -eu

DATA_DIR=/data
JSON_EVENTS="$DATA_DIR/scenario-events.jsonl"
SSH_EVENTS="$DATA_DIR/ssh-auth.log"

usage() {
    cat <<'EOF'
Synthetic Wazuh scenario simulator. It makes no network connections, generates
no service load, and does not stop or restart containers.

Usage:
  scenario.sh ssh-failures
  scenario.sh resource webserver <cpu|ram> <warning|critical>
  scenario.sh availability webserver [duration-seconds]
  scenario.sh demo
EOF
}

valid_service() {
    case "$1" in
        webserver) return 0 ;;
        *) return 1 ;;
    esac
}

timestamp() {
    date -u '+%Y-%m-%dT%H:%M:%SZ'
}

format_duration() {
    seconds=$1
    if [ "$seconds" -ge 60 ]; then
        printf '%dm %ds' "$((seconds / 60))" "$((seconds % 60))"
    else
        printf '%ds' "$seconds"
    fi
}

simulate_ssh_failures() {
    index=1
    while [ "$index" -le 5 ]; do
        current_time=$(date -u '+%b %e %H:%M:%S')
        process_id=$((18000 + index))
        source_port=$((52000 + index))
        printf '%s webserver sshd[%s]: Failed password for scenario-user from 192.0.2.10 port %s ssh2\n' \
            "$current_time" "$process_id" "$source_port" >> "$SSH_EVENTS"
        index=$((index + 1))
        sleep 1
    done
    printf 'Appended five synthetic SSH failure records; no SSH connection was attempted.\n'
}

simulate_resource_event() {
    service=$1
    metric=$2
    threshold=$3

    case "$metric:$threshold" in
        cpu:warning) value=85 ;;
        cpu:critical|ram:critical) value=95 ;;
        ram:warning) value=80 ;;
        *)
            usage >&2
            exit 2
            ;;
    esac

    printf '{"timestamp":"%s","service":"%s","metric":"%s","value_pct":%s,"scenario":"synthetic"}\n' \
        "$(timestamp)" "$service" "$metric" "$value" >> "$JSON_EVENTS"
    printf 'Appended a synthetic %s %s threshold event for %s (%s%%); no resources were consumed on that service.\n' \
        "$threshold" "$metric" "$service" "$value"
}

simulate_availability() {
    service=$1
    duration=${2:-10}
    case "$duration" in
        ''|*[!0-9]*) usage >&2; exit 2 ;;
    esac
    if [ "$duration" -lt 1 ] || [ "$duration" -gt 300 ]; then
        printf 'Duration must be between 1 and 300 seconds.\n' >&2
        exit 2
    fi

    down_epoch=$(date +%s)
    down_timestamp=$(timestamp)
    printf '{"timestamp":"%s","service":"%s","state":"down","downtime_start":"%s","reason":"Synthetic scenario event; service state unchanged"}\n' \
        "$down_timestamp" "$service" "$down_timestamp" >> "$JSON_EVENTS"
    printf 'Appended a synthetic down event for %s; waiting %s seconds without stopping the service.\n' \
        "$service" "$duration"
    sleep "$duration"

    up_epoch=$(date +%s)
    elapsed=$((up_epoch - down_epoch))
    printf '{"timestamp":"%s","service":"%s","state":"up","downtime_start":"%s","downtime_seconds":%s,"downtime":"%s","reason":"Synthetic scenario recovery; service state unchanged"}\n' \
        "$(timestamp)" "$service" "$down_timestamp" "$elapsed" "$(format_duration "$elapsed")" >> "$JSON_EVENTS"
    printf 'Appended a synthetic recovery event for %s after %s.\n' \
        "$service" "$(format_duration "$elapsed")"
}

simulate_demo() {
    printf 'Running the complete synthetic alert demo.\n'
    simulate_ssh_failures
    simulate_resource_event webserver cpu warning
    simulate_resource_event webserver cpu critical
    simulate_resource_event webserver ram warning
    simulate_resource_event webserver ram critical
    simulate_availability webserver 10
    printf 'Demo events written; no real service was attacked, loaded, stopped, or restarted.\n'
}

if [ "$#" -lt 1 ]; then
    usage >&2
    exit 2
fi

mkdir -p "$DATA_DIR"
: >> "$JSON_EVENTS"
: >> "$SSH_EVENTS"

case "$1" in
    ssh-failures)
        if [ "$#" -ne 1 ]; then usage >&2; exit 2; fi
        simulate_ssh_failures
        ;;
    resource)
        if [ "$#" -ne 4 ] || ! valid_service "$2"; then usage >&2; exit 2; fi
        simulate_resource_event "$2" "$3" "$4"
        ;;
    availability)
        if { [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; } || ! valid_service "$2"; then
            usage >&2
            exit 2
        fi
        simulate_availability "$2" "${3:-10}"
        ;;
    demo)
        if [ "$#" -ne 1 ]; then usage >&2; exit 2; fi
        simulate_demo
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac

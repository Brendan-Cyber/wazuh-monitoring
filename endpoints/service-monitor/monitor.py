import json
import os
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import urlopen


DATA_DIR = Path(os.environ.get("MONITOR_DATA_DIR", "/data"))
STATE_FILE = DATA_DIR / "state.json"
EVENTS_FILE = DATA_DIR / "service-state.jsonl"
INTERVAL_SECONDS = int(os.environ.get("MONITOR_INTERVAL_SECONDS", "10"))
FAILURE_THRESHOLD = int(os.environ.get("MONITOR_FAILURE_THRESHOLD", "3"))
PROBES = {
    "webserver": ("http", "webserver", 80, "/healthz"),
    "database": ("tcp", "database", 3306, None),
}


def utc_timestamp(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat(timespec="seconds")


def format_duration(seconds):
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days} j")
    if hours or days:
        parts.append(f"{hours} h")
    if minutes or hours or days:
        parts.append(f"{minutes} min")
    parts.append(f"{seconds} s")
    return " ".join(parts)


def probe_service(service, probe):
    kind, host, port, path = probe
    try:
        if kind == "http":
            with urlopen(f"http://{host}:{port}{path}", timeout=3) as response:
                return response.status == 200, None
        with socket.create_connection((host, port), timeout=3):
            return True, None
    except (OSError, URLError, TimeoutError) as error:
        return False, str(error)


def write_state(state):
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=DATA_DIR, delete=False
    ) as temporary:
        json.dump(state, temporary, separators=(",", ":"))
        temporary.flush()
        os.fsync(temporary.fileno())
        temporary_path = temporary.name
    os.replace(temporary_path, STATE_FILE)


def write_event(service, status, **fields):
    event = {
        "timestamp": utc_timestamp(time.time()),
        "service": service,
        "state": status,
        **fields,
    }
    with EVENTS_FILE.open("a", encoding="utf-8") as events:
        events.write(json.dumps(event, separators=(",", ":")) + "\n")
        events.flush()
        os.fsync(events.fileno())


def default_service_state():
    return {
        "seen_up": False,
        "down": False,
        "failure_count": 0,
        "failure_since": None,
        "down_since": None,
    }


def update_service(state, service, probe, now):
    service_state = state[service]
    healthy, error = probe_service(service, probe)

    if healthy:
        service_state["failure_count"] = 0
        service_state["failure_since"] = None
        if not service_state["seen_up"]:
            service_state["seen_up"] = True
        elif service_state["down"]:
            down_since = service_state["down_since"]
            duration_seconds = max(0, int(now - down_since))
            write_event(
                service,
                "up",
                downtime_start=utc_timestamp(down_since),
                downtime_seconds=duration_seconds,
                downtime=format_duration(duration_seconds),
            )
            service_state["down"] = False
            service_state["down_since"] = None
        return

    if not service_state["seen_up"] or service_state["down"]:
        return

    if service_state["failure_count"] == 0:
        service_state["failure_since"] = now
    service_state["failure_count"] += 1
    if service_state["failure_count"] >= FAILURE_THRESHOLD:
        down_since = service_state["failure_since"]
        service_state["down"] = True
        service_state["down_since"] = down_since
        write_event(
            service,
            "down",
            downtime_start=utc_timestamp(down_since),
            reason=error or "health check failed",
        )


def main():
    if INTERVAL_SECONDS < 1:
        raise ValueError("MONITOR_INTERVAL_SECONDS must be at least 1")
    if FAILURE_THRESHOLD < 1:
        raise ValueError("MONITOR_FAILURE_THRESHOLD must be at least 1")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EVENTS_FILE.touch(exist_ok=True)
    if STATE_FILE.exists():
        with STATE_FILE.open(encoding="utf-8") as state_file:
            state = json.load(state_file)
        if not isinstance(state, dict) or set(state) != set(PROBES):
            raise ValueError(f"Unexpected health-monitor state in {STATE_FILE}")
    else:
        state = {service: default_service_state() for service in PROBES}

    while True:
        now = time.time()
        for service, probe in PROBES.items():
            update_service(state, service, probe, now)
        write_state(state)
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()

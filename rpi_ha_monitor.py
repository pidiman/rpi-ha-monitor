#!/usr/bin/env python3

import json
import os
import re
import shutil
import socket
import subprocess
import time
from datetime import timedelta
from pathlib import Path

import psutil
import paho.mqtt.client as mqtt


# =========================
# KONFIGURACIA
# =========================
APP_DIR = Path(__file__).resolve().parent
ENV_FILE = APP_DIR / ".env"


def load_env_file(path: Path) -> None:
    """
    Jednoduchy .env loader bez externej zavislosti python-dotenv.

    Podporuje hodnoty:
    MQTT_HOST=192.168.1.10
    MQTT_USER="user"
    MQTT_PASS="password"
    """
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if value.startswith('"') and value.endswith('"'):
            try:
                value = json.loads(value)
            except Exception:
                value = value[1:-1]
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1]

        os.environ.setdefault(key, value)


load_env_file(ENV_FILE)

MQTT_HOST = os.getenv("MQTT_HOST", "").strip()
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883").strip() or "1883")
MQTT_USER = os.getenv("MQTT_USER", "").strip()
MQTT_PASS = os.getenv("MQTT_PASS", "").strip()

if not MQTT_HOST:
    raise SystemExit(f"Chyba: MQTT_HOST nie je nastavene. Skontroluj subor: {ENV_FILE}")

DEVICE_NAME = socket.gethostname()
SAFE_DEVICE_NAME = re.sub(r"[^a-zA-Z0-9_]", "_", DEVICE_NAME).lower()

BASE_TOPIC = f"homeassistant/rpi_monitor/{SAFE_DEVICE_NAME}"
STATE_TOPIC = f"{BASE_TOPIC}/state"

UNIQUE_PREFIX = f"rpi_monitor_{SAFE_DEVICE_NAME}"
HA_ENTITY_PREFIX = f"raspberry_pi_{SAFE_DEVICE_NAME}"


# =========================
# POMOCNE FUNKCIE
# =========================
def run_command(cmd: str) -> str:
    try:
        return subprocess.check_output(cmd, shell=True, text=True).strip()
    except Exception:
        return ""


def get_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "unknown"


def get_cpu_temp():
    path = "/sys/class/thermal/thermal_zone0/temp"

    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return round(int(f.read().strip()) / 1000.0, 1)
        except Exception:
            pass

    out = run_command("vcgencmd measure_temp")
    if "temp=" in out:
        try:
            return float(out.split("=")[1].replace("'C", ""))
        except Exception:
            pass

    return None


def get_uptime() -> str:
    try:
        boot_time = psutil.boot_time()
        uptime_seconds = int(time.time() - boot_time)
        return str(timedelta(seconds=uptime_seconds))
    except Exception:
        return "unknown"


def internet_ok() -> bool:
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=3)
        return True
    except Exception:
        return False


def reboot_required() -> bool:
    return os.path.exists("/var/run/reboot-required")


def get_disk_usage(path: str = "/") -> dict:
    total, used, free = shutil.disk_usage(path)

    return {
        "disk_total_gb": round(total / (1024**3), 2),
        "disk_used_gb": round(used / (1024**3), 2),
        "disk_free_gb": round(free / (1024**3), 2),
        "disk_used_percent": round((used / total) * 100, 1),
    }


def get_metrics() -> dict:
    vm = psutil.virtual_memory()
    du = get_disk_usage("/")

    data = {
        "hostname": DEVICE_NAME,
        "ip": get_ip(),
        "cpu_temp": get_cpu_temp(),
        "cpu_usage": round(psutil.cpu_percent(interval=1), 1),
        "load_1m": round(os.getloadavg()[0], 2) if hasattr(os, "getloadavg") else None,
        "load_5m": round(os.getloadavg()[1], 2) if hasattr(os, "getloadavg") else None,
        "load_15m": round(os.getloadavg()[2], 2) if hasattr(os, "getloadavg") else None,
        "ram_total_mb": round(vm.total / (1024**2), 1),
        "ram_used_mb": round(vm.used / (1024**2), 1),
        "ram_used_percent": round(vm.percent, 1),
        "disk_total_gb": du["disk_total_gb"],
        "disk_used_gb": du["disk_used_gb"],
        "disk_free_gb": du["disk_free_gb"],
        "disk_used_percent": du["disk_used_percent"],
        "uptime": get_uptime(),
        "internet_ok": internet_ok(),
        "reboot_required": reboot_required(),
        "last_update": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    return data


def make_client():
    """
    Kompatibilita pre paho-mqtt 1.x aj 2.x.
    """
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except Exception:
        return mqtt.Client()


def publish_and_wait(client, topic: str, payload: str, retain: bool = True) -> None:
    info = client.publish(topic, payload, retain=retain)

    try:
        info.wait_for_publish(timeout=5)
    except TypeError:
        info.wait_for_publish()


def publish_discovery(client) -> None:
    device = {
        "identifiers": [UNIQUE_PREFIX],
        "name": f"Raspberry Pi {DEVICE_NAME}",
        "manufacturer": "Custom",
        "model": "Raspberry Pi Monitor",
        "sw_version": "1.1",
    }

    entities = [
        {
            "component": "sensor",
            "json_key": "cpu_temp",
            "ha_object_id": "cpu_teplota",
            "name": "CPU teplota",
            "unit": "°C",
            "device_class": "temperature",
            "state_class": "measurement",
            "value_template": "{{ value_json.cpu_temp }}",
        },
        {
            "component": "sensor",
            "json_key": "cpu_usage",
            "ha_object_id": "cpu_vyuzitie",
            "name": "CPU využitie",
            "unit": "%",
            "icon": "mdi:cpu-64-bit",
            "state_class": "measurement",
            "value_template": "{{ value_json.cpu_usage }}",
        },
        {
            "component": "sensor",
            "json_key": "load_1m",
            "ha_object_id": "load_1m",
            "name": "Load 1m",
            "icon": "mdi:speedometer",
            "state_class": "measurement",
            "value_template": "{{ value_json.load_1m }}",
        },
        {
            "component": "sensor",
            "json_key": "load_5m",
            "ha_object_id": "load_5m",
            "name": "Load 5m",
            "icon": "mdi:speedometer",
            "state_class": "measurement",
            "value_template": "{{ value_json.load_5m }}",
        },
        {
            "component": "sensor",
            "json_key": "load_15m",
            "ha_object_id": "load_15m",
            "name": "Load 15m",
            "icon": "mdi:speedometer",
            "state_class": "measurement",
            "value_template": "{{ value_json.load_15m }}",
        },
        {
            "component": "sensor",
            "json_key": "ram_total_mb",
            "ha_object_id": "ram_total_mb",
            "name": "RAM celkom",
            "unit": "MB",
            "icon": "mdi:memory",
            "state_class": "measurement",
            "value_template": "{{ value_json.ram_total_mb }}",
        },
        {
            "component": "sensor",
            "json_key": "ram_used_mb",
            "ha_object_id": "ram_pouzite_mb",
            "name": "RAM použité",
            "unit": "MB",
            "icon": "mdi:memory",
            "state_class": "measurement",
            "value_template": "{{ value_json.ram_used_mb }}",
        },
        {
            "component": "sensor",
            "json_key": "ram_used_percent",
            "ha_object_id": "ram_vyuzitie",
            "name": "RAM využitie",
            "unit": "%",
            "icon": "mdi:memory",
            "state_class": "measurement",
            "value_template": "{{ value_json.ram_used_percent }}",
        },
        {
            "component": "sensor",
            "json_key": "disk_total_gb",
            "ha_object_id": "disk_celkom_gb",
            "name": "Disk celkom",
            "unit": "GB",
            "icon": "mdi:harddisk",
            "state_class": "measurement",
            "value_template": "{{ value_json.disk_total_gb }}",
        },
        {
            "component": "sensor",
            "json_key": "disk_used_gb",
            "ha_object_id": "disk_pouzite_gb",
            "name": "Disk použité",
            "unit": "GB",
            "icon": "mdi:harddisk",
            "state_class": "measurement",
            "value_template": "{{ value_json.disk_used_gb }}",
        },
        {
            "component": "sensor",
            "json_key": "disk_free_gb",
            "ha_object_id": "disk_volne_gb",
            "name": "Disk voľné",
            "unit": "GB",
            "icon": "mdi:harddisk",
            "state_class": "measurement",
            "value_template": "{{ value_json.disk_free_gb }}",
        },
        {
            "component": "sensor",
            "json_key": "disk_used_percent",
            "ha_object_id": "disk_vyuzitie",
            "name": "Disk využitie",
            "unit": "%",
            "icon": "mdi:harddisk",
            "state_class": "measurement",
            "value_template": "{{ value_json.disk_used_percent }}",
        },
        {
            "component": "sensor",
            "json_key": "uptime",
            "ha_object_id": "uptime",
            "name": "Uptime",
            "icon": "mdi:clock-outline",
            "value_template": "{{ value_json.uptime }}",
        },
        {
            "component": "sensor",
            "json_key": "ip",
            "ha_object_id": "ip_adresa",
            "name": "IP adresa",
            "icon": "mdi:ip-network",
            "value_template": "{{ value_json.ip }}",
        },
        {
            "component": "binary_sensor",
            "json_key": "internet_ok",
            "ha_object_id": "internet_ok",
            "name": "Internet OK",
            "device_class": "connectivity",
            "payload_on": "true",
            "payload_off": "false",
            "value_template": "{{ value_json.internet_ok | string | lower }}",
        },
        {
            "component": "binary_sensor",
            "json_key": "reboot_required",
            "ha_object_id": "vyzaduje_reboot",
            "name": "Vyžaduje reboot",
            "device_class": "problem",
            "payload_on": "true",
            "payload_off": "false",
            "value_template": "{{ value_json.reboot_required | string | lower }}",
        },
        {
            "component": "sensor",
            "json_key": "last_update",
            "ha_object_id": "posledna_aktualizacia",
            "name": "Posledná aktualizácia",
            "icon": "mdi:update",
            "value_template": "{{ value_json.last_update }}",
        },
    ]

    for ent in entities:
        comp = ent["component"]
        unique_suffix = ent["json_key"]
        topic = f"homeassistant/{comp}/{UNIQUE_PREFIX}_{unique_suffix}/config"

        payload = {
            "name": ent["name"],
            "object_id": f"{HA_ENTITY_PREFIX}_{ent['ha_object_id']}",
            "state_topic": STATE_TOPIC,
            "unique_id": f"{UNIQUE_PREFIX}_{unique_suffix}",
            "device": device,
            "value_template": ent["value_template"],
            "entity_category": "diagnostic",
        }

        for optional_key in [
            "unit",
            "device_class",
            "state_class",
            "icon",
            "payload_on",
            "payload_off",
        ]:
            if optional_key in ent:
                ha_key = "unit_of_measurement" if optional_key == "unit" else optional_key
                payload[ha_key] = ent[optional_key]

        publish_and_wait(client, topic, json.dumps(payload), retain=True)


def main() -> None:
    client = make_client()

    if MQTT_USER or MQTT_PASS:
        client.username_pw_set(MQTT_USER, MQTT_PASS)

    client.connect(MQTT_HOST, MQTT_PORT, 60)
    client.loop_start()

    publish_discovery(client)

    metrics = get_metrics()
    publish_and_wait(client, STATE_TOPIC, json.dumps(metrics), retain=True)

    time.sleep(0.5)
    client.loop_stop()
    client.disconnect()

    print("OK, data sent:")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

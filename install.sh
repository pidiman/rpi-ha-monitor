#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="${APP_DIR:-$HOME/rpi_ha_monitor}"
RAW_BASE="${RAW_BASE:-https://raw.githubusercontent.com/pidiman/rpi-ha-monitor/main}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CURRENT_USER="$(id -un)"

echo "=================================================="
echo " Raspberry Pi Home Assistant MQTT Monitor"
echo "=================================================="
echo

read -rp "Zadaj MQTT_HOST / IP brokera [192.168.1.10]: " MQTT_HOST
MQTT_HOST="${MQTT_HOST:-192.168.1.10}"

read -rp "Zadaj MQTT_PORT [1883]: " MQTT_PORT
MQTT_PORT="${MQTT_PORT:-1883}"

read -rp "Zadaj MQTT_USER: " MQTT_USER
read -rsp "Zadaj MQTT_PASS: " MQTT_PASS
echo
echo

echo "1/6 Vytvaram aplikacny priecinok: $APP_DIR"
mkdir -p "$APP_DIR"

echo "2/6 Instalujem systemove baliky..."
sudo apt update
sudo apt install -y python3 python3-pip python3-venv curl

copy_or_download() {
  local src_name="$1"
  local dest_path="$2"

  if [[ -f "$SCRIPT_DIR/$src_name" ]]; then
    cp "$SCRIPT_DIR/$src_name" "$dest_path"
  else
    curl -fsSL "$RAW_BASE/$src_name" -o "$dest_path"
  fi
}

echo "3/6 Kopirujem projektove subory..."
copy_or_download "rpi_ha_monitor.py" "$APP_DIR/rpi_ha_monitor.py"
copy_or_download "requirements.txt" "$APP_DIR/requirements.txt"
chmod +x "$APP_DIR/rpi_ha_monitor.py"

echo "4/6 Vytvaram lokalny .env s MQTT konfiguraciou..."
python3 - "$APP_DIR/.env" "$MQTT_HOST" "$MQTT_PORT" "$MQTT_USER" "$MQTT_PASS" <<'PY'
import json
import pathlib
import sys

env_path = pathlib.Path(sys.argv[1])
values = {
    "MQTT_HOST": sys.argv[2],
    "MQTT_PORT": sys.argv[3],
    "MQTT_USER": sys.argv[4],
    "MQTT_PASS": sys.argv[5],
}

lines = [
    "# Lokalna konfiguracia - necommitovat na GitHub",
    "# Vytvorene instalatorom install.sh",
]

for key, value in values.items():
    lines.append(f"{key}={json.dumps(value)}")

env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY

chmod 600 "$APP_DIR/.env"

echo "5/6 Vytvaram Python virtualne prostredie..."
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/python" -m pip install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

echo "6/6 Vytvaram systemd service + timer..."
sudo tee /etc/systemd/system/rpi-ha-monitor.service > /dev/null <<EOF
[Unit]
Description=Raspberry Pi Home Assistant MQTT Monitor
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=$CURRENT_USER
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/python $APP_DIR/rpi_ha_monitor.py
EOF

sudo tee /etc/systemd/system/rpi-ha-monitor.timer > /dev/null <<'EOF'
[Unit]
Description=Run Raspberry Pi Home Assistant MQTT Monitor every minute

[Timer]
OnBootSec=30sec
OnUnitActiveSec=60sec
Persistent=true
Unit=rpi-ha-monitor.service

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now rpi-ha-monitor.timer

echo
echo "Spustam prvy test..."
"$APP_DIR/venv/bin/python" "$APP_DIR/rpi_ha_monitor.py"

echo
echo "HOTOVO."
echo
echo "Kontrola timeru:"
echo "  systemctl status rpi-ha-monitor.timer --no-pager"
echo
echo "Logy:"
echo "  journalctl -u rpi-ha-monitor.service -n 50 --no-pager"
echo
echo "Konfiguracia:"
echo "  nano $APP_DIR/.env"

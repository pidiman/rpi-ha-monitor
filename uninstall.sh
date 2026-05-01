#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="${APP_DIR:-$HOME/rpi_ha_monitor}"

echo "Zastavujem a vypinam rpi-ha-monitor.timer..."
sudo systemctl disable --now rpi-ha-monitor.timer 2>/dev/null || true

echo "Odstranujem systemd jednotky..."
sudo rm -f /etc/systemd/system/rpi-ha-monitor.service
sudo rm -f /etc/systemd/system/rpi-ha-monitor.timer
sudo systemctl daemon-reload

read -rp "Chces odstranit aj lokalny priecinok $APP_DIR ? [y/N]: " REMOVE_APP
REMOVE_APP="${REMOVE_APP:-N}"

if [[ "$REMOVE_APP" =~ ^[Yy]$ ]]; then
  rm -rf "$APP_DIR"
  echo "Odstranene: $APP_DIR"
else
  echo "Lokalny priecinok ponechany: $APP_DIR"
fi

echo "Hotovo."

# Raspberry Pi Home Assistant MQTT Monitor

Samostatný projekt pre Raspberry Pi, ktorý zbiera základné systémové metriky a posiela ich do Home Assistanta cez MQTT Discovery.

Vychádza zo zadania:

- vytvoriť priečinok `~/rpi_ha_monitor`
- nainštalovať potrebné Python balíky
- vytvoriť `rpi_ha_monitor.py`
- pri inštalácii sa opýtať na `MQTT_HOST`, `MQTT_USER`, `MQTT_PASS`
- pravidelne posielať dáta do Home Assistanta

## Čo sa vytvorí v Home Assistantovi

Entity budú mať názvy podobné:

```text
sensor.raspberry_pi_rpi_printer_cpu_teplota
sensor.raspberry_pi_rpi_printer_cpu_vyuzitie
sensor.raspberry_pi_rpi_printer_ram_vyuzitie
sensor.raspberry_pi_rpi_printer_disk_vyuzitie
sensor.raspberry_pi_rpi_printer_uptime
sensor.raspberry_pi_rpi_printer_ip_adresa
binary_sensor.raspberry_pi_rpi_printer_internet_ok
binary_sensor.raspberry_pi_rpi_printer_vyzaduje_reboot
```

Časť `rpi_printer` sa automaticky vytvorí z hostname Raspberry Pi.

## Rýchla inštalácia na Raspberry Pi

### Odporúčaná verzia cez Git

```bash
sudo apt update
sudo apt install -y git

git clone https://github.com/pidiman/rpi-ha-monitor.git
cd rpi-ha-monitor

chmod +x install.sh
./install.sh
```

Inštalátor sa opýta na:

```text
MQTT_HOST
MQTT_USER
MQTT_PASS
```

Heslo sa uloží iba lokálne do:

```text
~/rpi_ha_monitor/.env
```

Tento súbor sa nemá commitovať na GitHub.

### Alternatíva jedným príkazom po nahratí na GitHub

Keď bude repozitár verejný a bude sa volať `pidiman/rpi-ha-monitor`, dá sa použiť:

```bash
curl -fsSL https://raw.githubusercontent.com/pidiman/rpi-ha-monitor/main/install.sh | bash
```

## Kontrola služby

Timer:

```bash
systemctl status rpi-ha-monitor.timer --no-pager
```

Posledné logy:

```bash
journalctl -u rpi-ha-monitor.service -n 50 --no-pager
```

Ručné spustenie:

```bash
~/rpi_ha_monitor/venv/bin/python ~/rpi_ha_monitor/rpi_ha_monitor.py
```

## Zmena MQTT údajov

```bash
nano ~/rpi_ha_monitor/.env
```

Potom otestuj:

```bash
~/rpi_ha_monitor/venv/bin/python ~/rpi_ha_monitor/rpi_ha_monitor.py
```

## Odinštalovanie

```bash
cd rpi-ha-monitor
chmod +x uninstall.sh
./uninstall.sh
```

## Nahratie na GitHub

Vytvor na GitHube nový prázdny repozitár:

```text
pidiman/rpi-ha-monitor
```

Potom v priečinku projektu spusti:

```bash
git init
git branch -M main
git add .
git commit -m "Initial Raspberry Pi HA monitor"
git remote add origin git@github.com:pidiman/rpi-ha-monitor.git
git push -u origin main
```

Ak chceš radšej HTTPS remote:

```bash
git remote add origin https://github.com/pidiman/rpi-ha-monitor.git
git push -u origin main
```

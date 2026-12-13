#!/usr/bin/env bash
# Consolidate server + ball tracking onto a single Raspberry Pi 4B.
# Usage: sudo bash setup_single_pi.sh 
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Run as root: sudo bash setup_single_pi.sh" >&2
    exit 1
fi

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_USER="${SUDO_USER:-pi}"
APP_GROUP="$(id -gn "$APP_USER")"
SERVER_DIR="$REPO_DIR/system/server"
TRACKING_DIR="$REPO_DIR/tracking"
VENV_DIR="$REPO_DIR/venv"

ENABLE_HOTSPOT=false
HOTSPOT_SSID="TableFootball"
HOTSPOT_PASS="12345678"

if [[ "${1:-}" == "--hotspot" ]]; then
    ENABLE_HOTSPOT=true
    HOTSPOT_SSID="${2:-TableFootball}"
    HOTSPOT_PASS="${3:-12345678}"
fi

echo "==> Single-Pi setup for user '$APP_USER' in '$REPO_DIR'"

# 1. System packages
apt-get update
apt-get install -y \
    mosquitto mosquitto-clients sqlite3 i2c-tools \
    python3-venv python3-picamera2 python3-opencv python3-smbus2

usermod -aG i2c,video "$APP_USER"

# 2. Configure I2C bus at 9600 baud (matches system 0x42 and audio 0x43)
BOOT_CFG="/boot/firmware/config.txt"
[[ -f "$BOOT_CFG" ]] || BOOT_CFG="/boot/config.txt"
if [[ -f "$BOOT_CFG" ]]; then
    if grep -qE '^\s*dtparam=i2c_arm=' "$BOOT_CFG"; then
        sed -i -E 's|^\s*dtparam=i2c_arm=.*|dtparam=i2c_arm=on,i2c_arm_baudrate=9600|' "$BOOT_CFG"
    else
        echo "dtparam=i2c_arm=on,i2c_arm_baudrate=9600" >> "$BOOT_CFG"
    fi
fi
grep -q '^i2c-dev$' /etc/modules 2>/dev/null || echo "i2c-dev" >> /etc/modules

# 3. Mosquitto broker (listener must come before other directives)
cat > /etc/mosquitto/conf.d/football.conf <<'EOF'
listener 1883
allow_anonymous true
max_connections 20
EOF
systemctl enable mosquitto
systemctl restart mosquitto

# 4. Shared venv with system site-packages (exposes picamera2 & cv2)
if [[ ! -d "$VENV_DIR" ]]; then
    sudo -u "$APP_USER" python3 -m venv --system-site-packages "$VENV_DIR"
fi
sudo -u "$APP_USER" "$VENV_DIR/bin/pip" install --upgrade pip
sudo -u "$APP_USER" "$VENV_DIR/bin/pip" install -r "$SERVER_DIR/requirements.txt"

# 5. Server .env file
if [[ ! -f "$SERVER_DIR/.env" ]]; then
    cp "$SERVER_DIR/.env.example" "$SERVER_DIR/.env"
    SECRET_KEY="$("$VENV_DIR/bin/python" -c 'import secrets; print(secrets.token_hex(32))')"
    sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET_KEY|" "$SERVER_DIR/.env"
    chown "$APP_USER:$APP_GROUP" "$SERVER_DIR/.env"
fi

# 6. Install systemd units with detected user and paths
cat > /etc/systemd/system/football.service <<EOF
[Unit]
Description=Table Football Flask Server
After=network-online.target mosquitto.service
Wants=network-online.target
Requires=mosquitto.service

[Service]
Type=simple
User=$APP_USER
Group=$APP_GROUP
WorkingDirectory=$SERVER_DIR
EnvironmentFile=$SERVER_DIR/.env
ExecStart=$VENV_DIR/bin/python app.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=full
PrivateTmp=true
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/tracking.service <<EOF
[Unit]
Description=Table Football Ball Tracking Service
After=network-online.target mosquitto.service
Wants=network-online.target mosquitto.service

[Service]
Type=simple
User=$APP_USER
Group=$APP_GROUP
SupplementaryGroups=i2c video
WorkingDirectory=$TRACKING_DIR
ExecStart=$VENV_DIR/bin/python main.py --headless --camera picam
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable football.service tracking.service
systemctl restart football.service

# 7. Optional WiFi hotspot (run last so apt/pip finish while internet is up)
if [[ "$ENABLE_HOTSPOT" == true ]]; then
    bash "$SERVER_DIR/scripts/setup_hotspot.sh" "$HOTSPOT_SSID" "$HOTSPOT_PASS"
fi

echo "==> Done. Reboot to apply I2C 9600-baud config, then calibrate once if needed:"
echo "    $VENV_DIR/bin/python $TRACKING_DIR/main.py --camera picam --recalibrate"

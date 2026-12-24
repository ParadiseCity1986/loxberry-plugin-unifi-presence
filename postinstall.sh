#!/bin/bash
# postinstall.sh - Runs AFTER files have been deployed
# Arguments: $1=name of the temp folder $2=NAME $3=FOLDER $4=VERSION $5=LBHOMEDIR $6=full path of the temp folder

PLUGINNAME=$3
VERSION=$4
LBHOMEDIR=$5

echo "<INFO> Starting postinstall for $PLUGINNAME v$VERSION..."

BIN_DIR="$LBHOMEDIR/bin/plugins/$PLUGINNAME"
CONFIG_DIR="$LBHOMEDIR/config/plugins/$PLUGINNAME"
DATA_DIR="$LBHOMEDIR/data/plugins/$PLUGINNAME"
LOG_DIR="$LBHOMEDIR/log/plugins/$PLUGINNAME"

# Ensure directories exist
mkdir -p "$CONFIG_DIR" "$DATA_DIR" "$LOG_DIR"

# Create default configuration if not present
CONFIG_FILE="$CONFIG_DIR/plugin.json"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "<INFO> Creating default configuration..."
    cat << 'JSONEOF' > "$CONFIG_FILE"
{
  "unifi_host": "192.168.1.1",
  "unifi_port": 443,
  "unifi_user": "",
  "unifi_password": "",
  "unifi_site": "default",
  "unifi_type": "auto",
  "ssl_verify": false,
  "poll_interval": 10,
  "absence_timeout": 120,
  "mqtt_enabled": true,
  "mqtt_topic_prefix": "unifi-presence",
  "mqtt_retain": true,
  "tracked_devices": []
}
JSONEOF
    echo "<OK> Default configuration created."
fi

# Set execution permissions on all scripts
echo "<INFO> Setting permissions..."
chmod +x "$BIN_DIR"/*.sh 2>/dev/null || true
chmod +x "$BIN_DIR"/*.py 2>/dev/null || true

# Verify Python dependencies are available
echo "<INFO> Checking Python dependencies..."
python3 -c "import paho.mqtt.client; print('<OK> paho-mqtt module available')" 2>&1 || echo "<WARNING> python3-paho-mqtt not installed."

# Set ownership
chown -R loxberry:loxberry "$CONFIG_DIR" 2>/dev/null || true
chown -R loxberry:loxberry "$DATA_DIR" 2>/dev/null || true
chown -R loxberry:loxberry "$LOG_DIR" 2>/dev/null || true
chown -R loxberry:loxberry "$BIN_DIR" 2>/dev/null || true

echo "<OK> Postinstall for $PLUGINNAME completed."
exit 0

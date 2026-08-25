#!/bin/bash
# postroot.sh - Runs as ROOT after installation
# Install Python MQTT library that the daemon needs

LBHOMEDIR=$2
PLUGINNAME=$3

echo "<INFO> Installing python3-paho-mqtt..."
apt-get install -y python3-paho-mqtt 2>&1 | tail -3

# Verify installation
if python3 -c "import paho.mqtt.client" 2>/dev/null; then
    echo "<OK> paho-mqtt installed successfully"
else
    echo "<WARNING> paho-mqtt installation may have failed"
    # Try pip as fallback
    pip3 install paho-mqtt 2>/dev/null || true
fi

echo "<OK> postroot complete"
exit 0

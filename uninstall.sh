#!/bin/bash
# uninstall.sh - Plugin cleanup

LBHOMEDIR=$2
PLUGINNAME=$3

# Stop daemon if running
BIN_DIR="$LBHOMEDIR/bin/plugins/$PLUGINNAME"
if [ -x "$BIN_DIR/daemon_control.sh" ]; then
    "$BIN_DIR/daemon_control.sh" stop 2>/dev/null || true
fi

# Remove systemd service if it exists (from older versions)
systemctl stop unifi-presence.service 2>/dev/null || true
systemctl disable unifi-presence.service 2>/dev/null || true
rm -f /etc/systemd/system/unifi-presence.service 2>/dev/null || true

# Clean up data
rm -rf "$LBHOMEDIR/data/plugins/$PLUGINNAME/venv" 2>/dev/null || true
rm -f "$LBHOMEDIR/data/plugins/$PLUGINNAME/daemon.pid" 2>/dev/null || true

echo "<INFO> Uninstall complete"
exit 0

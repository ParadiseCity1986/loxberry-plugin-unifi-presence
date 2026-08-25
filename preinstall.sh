#!/bin/bash
TEMPDIR=$1
LBHOMEDIR=$2
PLUGINNAME=$3
VERSION=$4
TEMPSUB=$5
UPGRADE_FLAG=$6

# Stop any running daemon processes
echo "<INFO> Stopping existing daemon processes..."
pkill -9 -f "daemon.py" 2>/dev/null || true
systemctl stop unifi-presence.service 2>/dev/null || true

echo "<INFO> Preinstall complete"
exit 0

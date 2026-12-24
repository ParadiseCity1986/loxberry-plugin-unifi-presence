#!/bin/bash
# preinstall.sh - Runs before the files are copied
# Arguments: $1=name of the temp folder $2=NAME $3=FOLDER $4=VERSION $5=LBHOMEDIR $6=full path of the temp folder

PFOLDER=$3

# Only the daemon of this plugin, others have a daemon.py as well
echo "<INFO> Stopping existing daemon processes..."
pkill -TERM -f "/bin/plugins/$PFOLDER/daemon.py" 2>/dev/null || true

echo "<INFO> Preinstall complete"
exit 0

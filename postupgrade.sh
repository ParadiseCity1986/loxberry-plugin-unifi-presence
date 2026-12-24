#!/bin/bash
# postupgrade.sh - Runs after an update, brings back what preupgrade.sh has saved
# Arguments: $1=name of the temp folder $2=NAME $3=FOLDER $4=VERSION $5=LBHOMEDIR $6=full path of the temp folder

PFOLDER=$3
LBHOMEDIR=$5
BACKUP="$LBHOMEDIR/data/system/${PFOLDER}_upgrade"

if [ -d "$BACKUP/config" ]; then
    echo "<INFO> Restoring the settings..."
    cp -a "$BACKUP/config/." "$LBHOMEDIR/config/plugins/$PFOLDER/" || { echo "<ERROR> The settings are still in $BACKUP"; exit 1; }
fi
if [ -f "$BACKUP/running" ]; then
    bash "$LBHOMEDIR/bin/plugins/$PFOLDER/daemon_control.sh" start
fi
rm -rf "$BACKUP"
echo "<OK> Update completed."
exit 0

#!/bin/bash
# preupgrade.sh - Runs before an update deletes the old version, including its settings
# Arguments: $1=name of the temp folder $2=NAME $3=FOLDER $4=VERSION $5=LBHOMEDIR $6=full path of the temp folder

PFOLDER=$3
LBHOMEDIR=$5
BACKUP="$LBHOMEDIR/data/system/${PFOLDER}_upgrade"

echo "<INFO> Saving the settings..."
umask 077      # the settings contain passwords
rm -rf "$BACKUP"
mkdir -p "$BACKUP" || exit 2
if [ -d "$LBHOMEDIR/config/plugins/$PFOLDER" ]; then
    cp -a "$LBHOMEDIR/config/plugins/$PFOLDER" "$BACKUP/config" || exit 2
fi

CTRL="$LBHOMEDIR/bin/plugins/$PFOLDER/daemon_control.sh"
if [ -f "$CTRL" ] && bash "$CTRL" status >/dev/null 2>&1; then
    touch "$BACKUP/running"
    bash "$CTRL" stop
fi
echo "<OK> Settings saved."
exit 0

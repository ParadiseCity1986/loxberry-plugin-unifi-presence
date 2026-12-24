#!/bin/bash
# Installs, updates, starts and removes the plugin like sbin/plugininstall.pl of the LoxBerry does it.
# Needs root and a user loxberry, so only for a container: tests/test_install.sh
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd); P=unifi_presence; H=/opt/loxberry; FAILED=0
ok() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; FAILED=1; fi; }
lb() { su loxberry -s /bin/bash -c "$1"; }
running() { pgrep -u loxberry -f "/bin/plugins/$P/daemon.py" >/dev/null; }
script() { [ ! -f "$T/$1" ] || lb "cd $T && bash $T/$1 tmpname $P $P 1.0.0 $H $T"; }
install() {      # $1: update or empty
    T=$(mktemp -d); cp -r "$REPO"/. "$T"; chown -R loxberry "$T"; chmod 755 "$T"
    if [ -n "$1" ]; then
        script preupgrade.sh
        rm -rf "${H:?}"/{config,bin,data,webfrontend/htmlauth}/plugins/"${P:?}"
        rm -f "${H:?}/system/daemons/plugins/${P:?}"
    fi
    script preinstall.sh
    for d in config bin; do mkdir -p $H/$d/plugins/$P; cp -r "$T/$d"/. $H/$d/plugins/$P/; done
    mkdir -p $H/{data,log}/plugins/$P $H/system/daemons/plugins $H/data/system/uninstall
    cp "$T/daemon/daemon" $H/system/daemons/plugins/$P; chmod 755 $H/system/daemons/plugins/$P
    [ ! -f "$T/uninstall/uninstall" ] || { cp "$T/uninstall/uninstall" $H/data/system/uninstall/$P; chmod 755 $H/data/system/uninstall/$P; }
    grep -rlE 'REPLACELB' $H/bin/plugins/$P $H/system/daemons/plugins | xargs -r sed -i "s#REPLACELBHOMEDIR#$H#g; s#REPLACELBPPLUGINDIR#$P#g"
    chown -R loxberry:loxberry $H/{config,bin,data,log}
    script postinstall.sh
    [ -z "$1" ] || script postupgrade.sh
    (cd "$T" && bash postroot.sh tmpname $P $P 1.0.0 $H "$T")
}
install "" > /tmp/install.log 2>&1
ok 'package list is where LoxBerry looks for it' '[ -f "$REPO/dpkg/apt" ]'
ok 'MQTT Gateway subscribes to the topics' 'grep -qx "unifi-presence/#" $H/config/plugins/$P/mqtt_subscriptions.cfg'

# Restart of the LoxBerry: sbin/loxberryinit.sh starts everything in this folder as root
# After a power failure the old PID file is still there, the number belongs to another program now
lb "sleep 300 >/dev/null 2>&1 & echo \$! > $H/data/plugins/$P/daemon.pid"
env -i PATH="$PATH" LBHOMEDIR=$H $H/system/daemons/plugins/$P > /tmp/daemon.log 2>&1; sleep 1
ok 'daemon runs after a restart of the LoxBerry, as user loxberry' running

# Settings and the daemon survive an update, daemons of other plugins are left alone
mkdir -p $H/bin/plugins/other; echo 'import time; time.sleep(300)' > $H/bin/plugins/other/daemon.py
lb "nohup python3 $H/bin/plugins/other/daemon.py >/dev/null 2>&1 &"; sleep 1
lb "echo '{\"unifi_host\": \"192.0.2.1\", \"unifi_password\": \"x\", \"tracked_devices\": []}' > $H/config/plugins/$P/plugin.json; echo 'home/#' > $H/config/plugins/$P/mqtt_subscriptions.cfg"
install update > /tmp/update.log 2>&1; sleep 1
ok 'settings survive an update' 'grep -q 192.0.2.1 $H/config/plugins/$P/plugin.json'
ok 'own topic survives an update' 'grep -qx "home/#" $H/config/plugins/$P/mqtt_subscriptions.cfg'
ok 'no copy of the passwords is left' '! ls -d $H/data/system/*upgrade 2>/dev/null | grep -q .'
ok 'daemon runs again after an update' running
ok 'daemon of another plugin is still running' 'pgrep -f /other/daemon.py >/dev/null'

if [ -f $H/data/system/uninstall/$P ]; then (cd $H/data/system/uninstall && ./$P tmpname $P $P 1.0.0 $H /tmp) >/dev/null 2>&1; fi
ok 'daemon is stopped when the plugin is removed' '! running'
pkill -f /other/daemon.py
[ $FAILED = 0 ] || { tail -n 30 /tmp/install.log /tmp/daemon.log /tmp/update.log; ls -la $H/log/plugins/$P; tail -n 20 $H/log/plugins/$P/daemon.log; }
exit $FAILED

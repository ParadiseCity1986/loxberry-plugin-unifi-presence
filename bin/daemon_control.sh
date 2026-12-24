#!/bin/bash
# UniFi Presence Daemon Control Script (PID-based, no root required)
# This script must use LF line endings!

# Auto-detect paths from script location
# Script is at: LBHOMEDIR/bin/plugins/PLUGINNAME/daemon_control.sh
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_NAME="$(basename "$SCRIPT_DIR")"

if [ -z "$LBHOMEDIR" ]; then
    LBHOMEDIR="$(cd "$SCRIPT_DIR/../../.." && pwd)"
fi

DATA_DIR="${LBPDATADIR:-$LBHOMEDIR/data/plugins/$PLUGIN_NAME}"
LOG_DIR="${LBPLOGDIR:-$LBHOMEDIR/log/plugins/$PLUGIN_NAME}"
CONFIG_DIR="${LBPCONFIGDIR:-$LBHOMEDIR/config/plugins/$PLUGIN_NAME}"
BIN_DIR="$SCRIPT_DIR"

PID_FILE="$DATA_DIR/daemon.pid"
LOG_FILE="$LOG_DIR/daemon.log"
DAEMON_SCRIPT="$BIN_DIR/daemon.py"

mkdir -p "$DATA_DIR" "$LOG_DIR"

is_running() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE" 2>/dev/null)
        # After a power failure the old number may belong to another program
        if [ -n "$PID" ] && tr '\0' ' ' < "/proc/$PID/cmdline" 2>/dev/null | grep -qF "$DAEMON_SCRIPT"; then
            return 0
        fi
    fi
    return 1
}

start() {
    # Ensure no old process is lingering
    if is_running; then
        echo "Daemon is already running (PID $(cat "$PID_FILE"))."
        return 0
    fi

    # Terminate any stray daemon processes
    pkill -9 -f "$DAEMON_SCRIPT" 2>/dev/null || true
    rm -f "$PID_FILE" "$DATA_DIR/daemon.lock"

    echo "Starting UniFi Presence Daemon..."

    # Export environment variables for the daemon
    export LBHOMEDIR
    export LBPCONFIGDIR="$CONFIG_DIR"
    export LBPDATADIR="$DATA_DIR"
    export LBPLOGDIR="$LOG_DIR"
    export LBPBINDIR="$BIN_DIR"

    # Start daemon in background using system python3
    nohup python3 "$DAEMON_SCRIPT" >> "$LOG_FILE" 2>&1 &
    DAEMON_PID=$!

    # Wait briefly and check if it started
    sleep 2
    if kill -0 "$DAEMON_PID" 2>/dev/null; then
        echo "$DAEMON_PID" > "$PID_FILE"
        echo "Daemon started (PID $DAEMON_PID)."
        return 0
    else
        echo "Daemon failed to start. Check log: $LOG_FILE"
        return 1
    fi
}

stop() {
    echo "Stopping UniFi Presence Daemon..."
    
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE" 2>/dev/null)
        if is_running; then
            kill -TERM "$PID" 2>/dev/null
        fi
    fi

    # Terminate all daemon instances for this plugin
    pkill -TERM -f "$DAEMON_SCRIPT" 2>/dev/null || true

    # Wait up to 5 seconds
    for i in $(seq 1 5); do
        if ! pgrep -f "$DAEMON_SCRIPT" >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done

    # Force kill if still running
    pkill -9 -f "$DAEMON_SCRIPT" 2>/dev/null || true
    rm -f "$PID_FILE" "$DATA_DIR/daemon.lock"
    echo "Daemon stopped."
    return 0
}

case "$1" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        stop
        sleep 1
        start
        ;;
    status)
        if is_running; then
            echo "Running (PID $(cat "$PID_FILE"))"
            exit 0
        else
            echo "Stopped"
            exit 1
        fi
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status}"
        exit 1
esac

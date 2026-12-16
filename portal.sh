#!/bin/sh
#
# Runs the Portal (python -m dbat.portal) over and over, starting it again if it
# crashes, as autorun.sh does the game server. Run both: the Portal holds the
# telnet players' connections, and keeps them while the game server restarts.
#
#   ./portal.sh &
#
# Its settings are in portal.toml (see py/portal.toml.example), or DBAT_PORTAL_*
# variables, which .env may set. Its log is log/portal, unless log_file says
# otherwise.
#
# To stop it, send this script a SIGTERM: it ends the Portal, and so every
# telnet player's connection. To restart only the Portal, send one to the Portal
# itself with ./portal.sh restart.

cd "$(dirname "$0")" || exit 1

PORTAL='py/.venv/bin/python -m dbat.portal'
PIDFILE='portal.pid'  # the Portal's own, while it runs

if [ -r .env ]; then
  set -a
  . ./.env
  set +a
fi

# Whether the process in the file is the Portal (the number may be another's by
# now, if the machine went down with the file there)
running() {
  [ -r "$PIDFILE" ] && ps -o args= -p "$(cat "$PIDFILE")" | grep -q 'dbat\.portal'
}

if [ "$1" = restart ]; then
  if running && kill -TERM "$(cat "$PIDFILE")"; then
    exit 0
  fi
  echo "The Portal isn't running."
  exit 1
fi

if running; then
  echo "The Portal is running already (process $(cat "$PIDFILE"))."
  exit 1
fi

stopping=
pid=
trap 'stopping=1; [ -n "$pid" ] && kill -TERM "$pid" 2>/dev/null' TERM INT HUP
mkdir -p log

while [ -z "$stopping" ]; do
  echo "portal.sh: starting the Portal, $(date)" >> log/portal
  $PORTAL >> log/portal 2>&1 &
  pid=$!
  echo "$pid" > "$PIDFILE"
  wait "$pid"
  code=$?
  while kill -0 "$pid" 2>/dev/null; do  # (a signal to this script ends a wait early)
    wait "$pid"
    code=$?
  done
  pid=
  rm -f "$PIDFILE"
  echo "portal.sh: the Portal ended with $code, $(date)" >> log/portal
  if [ "$code" -eq 2 ]; then  # its settings are wrong, which starting it again won't mend
    tail -2 log/portal
    exit 1
  fi
  if [ -z "$stopping" ] && [ "$code" -ne 0 ]; then
    sleep 5 &
    wait $!
  fi
done

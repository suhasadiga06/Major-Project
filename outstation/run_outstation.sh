#!/usr/bin/env bash
# Starts the IEC 104 outstation on the Pi. Used by the cron @reboot entry (see outstation/README.md) and fine to run by hand.
#
# The outstation writes to the PLC THROUGH the IDS laptop's Security Gateway (default 100.111.93.79:5502), so IEC 104
# commands obey the same Rule A (allowlist), Rule C (replay) and Rule L (lockdown) as every other writer. If the IDS
# laptop or its gateway is off, IEC 104 commands are refused (safe-fail) and nothing reaches the PLC.
# For a standalone outstation that talks to OpenPLC directly (BYPASSES the gateway and its lockdown):
#     GATEWAY_HOST=127.0.0.1 GATEWAY_PORT=502 bash outstation/run_outstation.sh
#
# Override with environment variables: GATEWAY_HOST, GATEWAY_PORT, ALLOW (space-separated control-centre IPs).
set -u
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GATEWAY_HOST="${GATEWAY_HOST:-100.111.93.79}"
GATEWAY_PORT="${GATEWAY_PORT:-5502}"
ALLOW="${ALLOW:-100.111.93.79 127.0.0.1}"

if pgrep -f "outstation.iec104_outstation" > /dev/null; then
  echo "outstation already running"
  exit 0
fi

cd "$DIR"
export PYTHONUNBUFFERED=1
echo "$(date '+%F %T') starting outstation: PLC via ${GATEWAY_HOST}:${GATEWAY_PORT}, allow ${ALLOW}" >> "$DIR/outstation.log"
# shellcheck disable=SC2086
exec "$DIR/.venv-outstation/bin/python" -m outstation.iec104_outstation \
  --plc-host "$GATEWAY_HOST" --plc-port "$GATEWAY_PORT" --listen-ip 0.0.0.0 --port 2404 --allow $ALLOW \
  >> "$DIR/outstation.log" 2>&1

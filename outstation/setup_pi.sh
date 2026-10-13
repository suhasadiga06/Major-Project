#!/usr/bin/env bash
# Installs the IEC 104 outstation's dependencies on the Raspberry Pi (run it ON the Pi, from the repo root).
#
#   bash outstation/setup_pi.sh
#
# It creates .venv-outstation, installs c104 + pymodbus + PyYAML, and runs the read-only doctor against the local OpenPLC.
# It does NOT start the outstation, enable a service, open a firewall port or send any command.
# Tested on the Pi 2026-10-13 (aarch64, Debian 13, Python 3.13): installs cleanly from prebuilt wheels.
set -euo pipefail

ARCH="$(uname -m)"
echo "machine: $ARCH"
case "$ARCH" in
  aarch64|x86_64) echo "a prebuilt c104 wheel exists for this architecture" ;;
  armv7l|armv6l)
    echo "32-bit ARM: no prebuilt c104 wheel, pip will build it from source (slow on a Pi 3)."
    echo "installing build tools first (needs sudo)..."
    sudo apt-get update && sudo apt-get install -y cmake build-essential python3-dev python3-venv
    ;;
  *) echo "unrecognised architecture, continuing anyway" ;;
esac

python3 -m venv .venv-outstation
# shellcheck disable=SC1091
source .venv-outstation/bin/activate
pip install --upgrade pip
pip install "c104>=2.2" "pymodbus>=3.6,<4.0" "PyYAML>=6.0"

echo
echo "dependencies installed. Read-only check against the local OpenPLC:"
python -m outstation.doctor --plc-host 127.0.0.1 || true

cat <<'EOF'

next:
  source .venv-outstation/bin/activate
  bash outstation/run_outstation.sh      # through the Security Gateway on the IDS laptop (the deployed setup)
  # direct to OpenPLC, bypassing the gateway: python -m outstation.iec104_outstation --plc-host 127.0.0.1 --allow <control-centre IP>
Then, from the IDS laptop:  python -m outstation.iec104_client status --host <Pi IP>
Open TCP 2404 in the Pi's firewall only if one is active (e.g. sudo ufw allow from <IDS laptop IP> to any port 2404).
EOF

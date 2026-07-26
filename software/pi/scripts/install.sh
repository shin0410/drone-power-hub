#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo ./scripts/install.sh" >&2
  exit 1
fi

SOURCE_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
INSTALL_DIR=/opt/drone-power-hub/software/pi

install -d /opt/drone-power-hub/software
install -d "${INSTALL_DIR}"
cp -a "${SOURCE_DIR}/." "${INSTALL_DIR}/"

python3 -m venv "${INSTALL_DIR}/.venv"
"${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip
"${INSTALL_DIR}/.venv/bin/pip" install "${INSTALL_DIR}"

install -m 0644 "${INSTALL_DIR}/config/example.toml" /etc/drone-swarm.toml
install -m 0644 "${INSTALL_DIR}/systemd/drone-swarm.service" \
  /etc/systemd/system/drone-swarm.service
if [[ ! -e /etc/drone-swarm.env ]]; then
  install -m 0600 /dev/null /etc/drone-swarm.env
fi
systemctl daemon-reload

echo "Installed. Edit /etc/drone-swarm.toml and /etc/drone-swarm.env."
echo "Test first with:"
echo "  ${INSTALL_DIR}/.venv/bin/drone-swarm --config /etc/drone-swarm.toml"
echo "The service is not enabled or started automatically."

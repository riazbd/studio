#!/bin/sh
# Ship the committed code to the VPS (code only: secrets are copied separately, no media ever goes there).
# Usage: sh deploy/deploy.sh   (from the repo root, with ssh access as root)
set -e
HOST=root@194.163.191.50
git archive --format=tar HEAD | ssh $HOST "mkdir -p /opt/studio && cd /opt/studio && find . -mindepth 1 -maxdepth 1 ! -name venv ! -name secrets ! -name .env -exec rm -rf {} + && tar xf - && chown -R story:story /opt/studio"
ssh $HOST "cd /opt/studio && ( [ -x venv/bin/python ] || python3 -m venv venv ) && venv/bin/pip install -q -r requirements.txt && cp deploy/studio-orchestrator.service /etc/systemd/system/ && systemctl daemon-reload && systemctl enable --now studio-orchestrator && systemctl restart studio-orchestrator"

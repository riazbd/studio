"""Deploy to the VPS over SSH: user `story`, /opt/story-factory, a venv, the systemd units, and the .env.

    VPS_HOST=... VPS_PASS=... python deploy/deploy.py            # code + units + .env, restarts the services
    VPS_HOST=... VPS_PASS=... python deploy/deploy.py --no-start # install but leave the producer stopped

Never touches anything outside /opt/story-factory and its own two units.
"""
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[1]
DEST = "/opt/story-factory"
UNITS = ["story-producer.service", "story-tick.service", "story-tick.timer"]


def sh(ssh, cmd: str, check=True) -> str:
    _, out, err = ssh.exec_command(cmd, timeout=1800)
    code = out.channel.recv_exit_status()
    text = out.read().decode("utf-8", "replace") + err.read().decode("utf-8", "replace")
    if check and code:
        raise SystemExit(f"remote command failed ({code}): {cmd}\n{text}")
    return text


def bundle() -> bytes:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for f in files:
            tar.add(ROOT / f, arcname=f)
        for extra in ("data/token.json", "data/cast_lib", "data/narrator"):
            if (ROOT / extra).exists():
                tar.add(ROOT / extra, arcname=extra)
    return buf.getvalue()


def main():
    start = "--no-start" not in sys.argv
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(os.environ["VPS_HOST"], username=os.environ.get("VPS_USER", "root"), password=os.environ["VPS_PASS"],
                timeout=30)
    sftp = ssh.open_sftp()
    with sftp.open("/tmp/story-factory.tar.gz", "wb") as f:
        f.write(bundle())
    env = (ROOT / ".env.server") if (ROOT / ".env.server").exists() else (ROOT / ".env")
    with sftp.open("/tmp/story-factory.env", "wb") as f:
        f.write(env.read_bytes())
    print(sh(ssh, "id story >/dev/null 2>&1 || useradd --system --home-dir /opt/story-factory --shell /usr/sbin/nologin story; "
                  f"mkdir -p {DEST}/data && tar -xzf /tmp/story-factory.tar.gz -C {DEST} && rm /tmp/story-factory.tar.gz; "
                  f"install -m 600 -o story -g story /tmp/story-factory.env {DEST}/.env && rm /tmp/story-factory.env; "
                  "dpkg -s python3-venv >/dev/null 2>&1 || DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-venv; "
                  f"test -x {DEST}/venv/bin/python || python3 -m venv {DEST}/venv; "
                  f"nice -n 19 {DEST}/venv/bin/pip install -q --upgrade pip; "
                  f"cd {DEST} && nice -n 19 {DEST}/venv/bin/pip install -q . && echo pip-ok; "
                  f"chown -R story:story {DEST}"))
    for u in UNITS:
        sh(ssh, f"install -m 644 {DEST}/deploy/{u} /etc/systemd/system/{u}")
    sh(ssh, "systemctl daemon-reload && systemctl enable story-tick.timer story-producer.service >/dev/null 2>&1")
    if start:
        sh(ssh, "systemctl restart story-producer.service && systemctl start story-tick.timer")
    print(sh(ssh, "systemctl is-active story-producer.service story-tick.timer; "
                  f"cd {DEST} && sudo -u story SF_ENV={DEST}/.env SF_DATA_DIR={DEST}/data {DEST}/venv/bin/python -m sf status",
             check=False))
    ssh.close()


if __name__ == "__main__":
    main()

"""Deploy to the VPS over SSH: user `story`, /opt/story-factory, a venv, the systemd units, and the .env.

    VPS_HOST=... VPS_PASS=... python deploy/deploy.py            # code + units + .env, restarts the services
    VPS_HOST=... VPS_PASS=... python deploy/deploy.py --no-start # install but leave the producer stopped

Never touches anything outside /opt/story-factory and its own units.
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
UNITS = ["story-producer.service", "story-tick.service", "story-tick.timer", "story-dash.service"]


def sh(ssh, cmd: str, check=True) -> str:
    _, out, err = ssh.exec_command(cmd, timeout=1800)
    code = out.channel.recv_exit_status()
    text = out.read().decode("utf-8", "replace") + err.read().decode("utf-8", "replace")
    if check and code:
        raise SystemExit(f"remote command failed ({code}): {cmd}\n{text}")
    return text


def _safe(info: tarfile.TarInfo) -> tarfile.TarInfo:
    """Windows reports every file as 0666; never ship world-writable code or a readable token."""
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    if info.isdir():
        info.mode = 0o755
    elif info.name.startswith("data/"):
        info.mode = 0o600
    else:
        info.mode = 0o644
    return info


def bundle() -> bytes:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for f in files:
            tar.add(ROOT / f, arcname=f, filter=_safe)
        for extra in ("data/token.json", "data/cast_lib"):
            if (ROOT / extra).exists():
                tar.add(ROOT / extra, arcname=extra, filter=_safe)
    return buf.getvalue()


def _connect() -> paramiko.SSHClient:
    """Pin the VPS host key on first use (deploy/.known_hosts, gitignored) and refuse a changed key after that."""
    ssh = paramiko.SSHClient()
    known = ROOT / "deploy" / ".known_hosts"
    if known.exists():
        ssh.load_host_keys(str(known))
        ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
    else:
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(os.environ["VPS_HOST"], username=os.environ.get("VPS_USER", "root"), password=os.environ["VPS_PASS"],
                timeout=30)
    if not known.exists():
        ssh.save_host_keys(str(known))
    return ssh


def main():
    start = "--no-start" not in sys.argv
    ssh = _connect()
    sftp = ssh.open_sftp()
    with sftp.open("/tmp/story-factory.tar.gz", "wb") as f:
        f.write(bundle())
    env = (ROOT / ".env.server") if (ROOT / ".env.server").exists() else (ROOT / ".env")
    with sftp.open("/tmp/story-factory.env", "wb") as f:
        sftp.chmod("/tmp/story-factory.env", 0o600)  # before any secret is written
        f.write(env.read_bytes())
    print(sh(ssh, "id story >/dev/null 2>&1 || useradd --system --home-dir /opt/story-factory --shell /usr/sbin/nologin story; "
                  f"mkdir -p {DEST}/data && tar -xzf /tmp/story-factory.tar.gz -C {DEST} && rm /tmp/story-factory.tar.gz; "
                  f"install -m 600 -o story -g story /tmp/story-factory.env {DEST}/.env; rm -f /tmp/story-factory.env; "
                  "dpkg -s python3-venv >/dev/null 2>&1 || DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-venv; "
                  f"test -x {DEST}/venv/bin/python || python3 -m venv {DEST}/venv; "
                  f"nice -n 19 {DEST}/venv/bin/pip install -q --upgrade pip; "
                  f"cd {DEST} && nice -n 19 {DEST}/venv/bin/pip install -q . && echo pip-ok; "
                  # code belongs to root (the service can't rewrite it); only data/ and .env belong to story
                  f"chown -R root:root {DEST} && chmod -R go-w {DEST} && chown -R story:story {DEST}/data "
                  f"&& chown story:story {DEST}/.env && chmod 600 {DEST}/.env"))
    for u in UNITS:
        sh(ssh, f"install -m 644 {DEST}/deploy/{u} /etc/systemd/system/{u}")
    sh(ssh, "systemctl daemon-reload && systemctl enable story-tick.timer story-producer.service story-dash.service >/dev/null 2>&1")
    if start:
        sh(ssh, "systemctl restart story-producer.service story-dash.service && systemctl start story-tick.timer")
    print(sh(ssh, "systemctl is-active story-producer.service story-tick.timer story-dash.service; "
                  f"cd {DEST} && sudo -u story SF_ENV={DEST}/.env SF_DATA_DIR={DEST}/data {DEST}/venv/bin/python -m sf status",
             check=False))
    ssh.close()


if __name__ == "__main__":
    main()

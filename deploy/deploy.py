"""Deploy to the VPS over SSH: /opt/studio, a venv, the systemd units, .env and the channels' YouTube tokens.

    VPS_HOST=... python deploy/deploy.py            # code + units + .env if there is one here, restarts the services
    VPS_HOST=... python deploy/deploy.py --no-start # install but leave the services stopped

Signs in with VPS_KEY if set, then VPS_PASS, then this machine's own SSH key. CI has no .env, so the server keeps its own.

Never touches anything outside /opt/studio, its public pages, its own units and its own nginx file. The VPS only orchestrates: it never renders.
"""
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[1]
DEST = "/opt/studio"
SITE = "/var/www/story-factory"
USER = "story"
UNITS = ["studio-producer.service", "studio-tick.service", "studio-tick.timer", "studio-dashboard.service"]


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
    elif info.name.startswith("secrets/"):
        info.mode = 0o600
    else:
        info.mode = 0o644
    return info


def bundle() -> bytes:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for f in files:
            if f and (ROOT / f).exists():
                tar.add(ROOT / f, arcname=f, filter=_safe)
        for name in ("youtube", "drive"):  # the sign-in tokens; the Drive one is the owner's (finished films go there)
            secrets = ROOT / "secrets" / name
            if secrets.exists():
                tar.add(secrets, arcname=f"secrets/{name}", filter=_safe)
    return buf.getvalue()


def _env_file():
    return next((p for p in (ROOT / ".env.server", ROOT / ".env") if p.exists()), None)


def _auth() -> dict:
    if os.environ.get("VPS_KEY"):
        return {"key_filename": os.environ["VPS_KEY"], "look_for_keys": False, "allow_agent": False}
    return {"password": os.environ["VPS_PASS"]} if os.environ.get("VPS_PASS") else {}


def _connect() -> paramiko.SSHClient:
    """Pin the VPS host key on first use (deploy/.known_hosts, gitignored) and refuse a changed key after that."""
    ssh = paramiko.SSHClient()
    known = ROOT / "deploy" / ".known_hosts"
    if known.exists():
        ssh.load_host_keys(str(known))
        ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
    else:
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(os.environ["VPS_HOST"], username=os.environ.get("VPS_USER", "root"), timeout=30, **_auth())
    if not known.exists():
        ssh.save_host_keys(str(known))
    return ssh


def main():
    start = "--no-start" not in sys.argv
    ssh = _connect()
    sftp = ssh.open_sftp()
    with sftp.open("/tmp/studio.tar.gz", "wb") as f:
        f.write(bundle())
    env = _env_file()
    if env:
        with sftp.open("/tmp/studio.env", "wb") as f:
            sftp.chmod("/tmp/studio.env", 0o600)  # before any secret is written
            f.write(env.read_bytes())
    print(sh(ssh, f"id {USER} >/dev/null 2>&1 || useradd --system --home-dir {DEST} --shell /usr/sbin/nologin {USER}; "
                  f"mkdir -p {DEST}/data {DEST}/secrets/youtube && rm -rf {DEST}/src {DEST}/build {DEST}/deploy {DEST}/docs {DEST}/tests {DEST}/channels && tar -xzf /tmp/studio.tar.gz -C {DEST} && rm /tmp/studio.tar.gz; "
                  f"if [ -f /tmp/studio.env ]; then install -m 600 -o {USER} -g {USER} /tmp/studio.env {DEST}/.env; rm -f /tmp/studio.env; fi; "
                  "dpkg -s python3-venv >/dev/null 2>&1 || DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-venv; "
                  f"test -x {DEST}/venv/bin/python || python3 -m venv {DEST}/venv; "
                  f"nice -n 19 {DEST}/venv/bin/pip install -q --upgrade pip; "
                  f"cd {DEST} && nice -n 19 {DEST}/venv/bin/pip install -q '.[render]' && echo pip-ok; "
                  f"test -d {DEST}/browsers || PLAYWRIGHT_BROWSERS_PATH={DEST}/browsers nice -n 19 {DEST}/venv/bin/python -m playwright install --with-deps chromium 2>&1 | tail -1; "
                  # code belongs to root (the services can't rewrite it); only data/, secrets/ and .env belong to the service user.
                  # data/ is never handed to root, not even for a moment: the producer kept writing during a deploy on
                  # 8 November 2026 and its ffmpeg was refused mid-film.
                  f"chown root:root {DEST} && chmod go-w {DEST} && find {DEST} -mindepth 1 -maxdepth 1 ! -name data ! -name secrets ! -name .env "
                  f"-exec chown -R root:root {{}} + -exec chmod -R go-w {{}} + && chown -R {USER}:{USER} {DEST}/data {DEST}/secrets "
                  f"&& chown {USER}:{USER} {DEST}/.env && chmod 600 {DEST}/.env"))
    for u in UNITS:
        sh(ssh, f"install -m 644 {DEST}/deploy/systemd/{u} /etc/systemd/system/{u}")
    sh(ssh, f"mkdir -p {SITE} && install -m 644 {DEST}/deploy/site/*.html {SITE}/")
    sh(ssh, "systemctl daemon-reload && systemctl enable studio-tick.timer studio-producer.service studio-dashboard.service >/dev/null 2>&1")
    if start:
        sh(ssh, "systemctl restart studio-producer.service studio-dashboard.service && systemctl start studio-tick.timer")
    print(sh(ssh, "systemctl is-active studio-producer.service studio-tick.timer studio-dashboard.service; "
                  f"cd {DEST} && sudo -u {USER} STUDIO_ENV={DEST}/.env STUDIO_ROOT={DEST} {DEST}/venv/bin/python -m studio status", check=False))
    ssh.close()


if __name__ == "__main__":
    main()

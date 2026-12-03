#!/usr/bin/env python3
"""Dry run of server/cloud-init.yaml on a real Hetzner Cloud server.

  dryrun.py up [options]     create key, firewall and server, wait for the setup, run every check
  dryrun.py check [stage..]  run checks again on the existing server (default: all stages)
  dryrun.py status           the server, its address and how to log in
  dryrun.py ssh [command]    log in as dev (or run one command)
  dryrun.py log              the setup log of the server
  dryrun.py down             delete everything this script made in the project

Stages, in the order `up` runs them:
  setup     wait for cloud-init without logging in (as a participant, who logs in only after the DNS
            step: a login starts sshd, which hides failures before it), then time every step from the log
  inside    remote-checks.sh on the server: users, ssh, ufw, docker guard, tools, Coolify
  outside   from here, over IPv4 and IPv6: 22 open, 8000/6001/6002/8080 closed, also with those ports opened in the
            Hetzner firewall (that tests the rule on the server alone); password login refused
  install   copy this checkout to ~/courseware, `courseware install`, connect an sslip.io
            domain to Coolify as INSTALL.md does, run the server-check skill
  app       build and deploy a small app with Coolify, fetch it from here over http
  rerun     `sudo courseware-setup` a second time: must end ready, with the same token
  reboot    reboot (as the 04:00 kernel reboot does), then inside + outside + app again

With OPENROUTER_API_KEY in the environment (and optionally PI_MODEL), the install stage also
asks pi a real question on the server: does it see the skills and AGENTS.md, and does the
permission extension hold back a changing command. The key is not stored on the server.

What it cannot test: the steps a person does (Claude login, the GitHub code) and https with
a real domain. For those, log in on the test server (`dryrun.py status` shows how) and follow
the setup page from step 6.

The token of the Hetzner project comes from HCLOUD_TOKEN or from the file HCLOUD_TOKEN_FILE
(default ~/.config/courseware/hcloud-token). Everything the script creates carries the label
managed-by=courseware-dryrun, and `down` deletes only what has that label, so it is safe in
a project that also holds other servers. A CX23 costs about a cent per hour.

State (the test SSH key, server id, reports) lives in ~/.cache/courseware-dryrun/.
Standard library only.
"""
import argparse
import base64
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent / "dryrun"
STATE_DIR = Path(os.environ.get("DRYRUN_STATE", Path.home() / ".cache" / "courseware-dryrun"))
STATE_FILE = STATE_DIR / "state.json"
KEY = STATE_DIR / "id_ed25519"
API = "https://api.hetzner.cloud/v1"
LABEL = {"managed-by": "courseware-dryrun"}
SELECTOR = "managed-by=courseware-dryrun"
COURSE = "ai-coding-voor-onderzoek"
STAGES = ["setup", "inside", "outside", "install", "app", "rerun", "reboot"]
# Coolify's dashboard, realtime and terminal, and Traefik's own dashboard: all published by Docker.
CLOSED_PORTS = [8000, 6001, 6002, 8080]
# The firewall of step 2 on the setup page.
RULES = [
    {"direction": "in", "protocol": "tcp", "port": "22", "source_ips": ["0.0.0.0/0", "::/0"]},
    {"direction": "in", "protocol": "tcp", "port": "80", "source_ips": ["0.0.0.0/0", "::/0"]},
    {"direction": "in", "protocol": "tcp", "port": "443", "source_ips": ["0.0.0.0/0", "::/0"]},
    {"direction": "in", "protocol": "icmp", "source_ips": ["0.0.0.0/0", "::/0"]},
]


def say(msg=""):
    print(msg, flush=True)


def die(msg):
    sys.exit(f"dryrun: {msg}")


# --- Hetzner API

class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code = status, code


def token():
    t = os.environ.get("HCLOUD_TOKEN", "").strip()
    if not t:
        f = Path(os.environ.get("HCLOUD_TOKEN_FILE", Path.home() / ".config" / "courseware" / "hcloud-token"))
        if not f.is_file():
            die(f"no Hetzner token: set HCLOUD_TOKEN or put it in {f}")
        t = f.read_text().strip()
    if not re.fullmatch(r"[A-Za-z0-9]{64}", t):
        die("the Hetzner token does not look like one (64 letters and digits)")
    return t


def api(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        try:
            err = json.load(e).get("error", {})
        except ValueError:
            err = {}
        raise ApiError(e.code, err.get("code", "?"), err.get("message", "")) from None
    return json.loads(raw) if raw else {}


def place(server):
    """The location name; older API versions had it under datacenter."""
    return (server.get("location") or (server.get("datacenter") or {}).get("location") or {}).get("name", "?")


def labelled(kind):
    return api("GET", f"/{kind}?label_selector={SELECTOR}&per_page=50")[kind]


# --- state and ssh

def load_state():
    return json.loads(STATE_FILE.read_text()) if STATE_FILE.is_file() else {}


def save_state(state):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.chmod(0o700)
    STATE_FILE.write_text(json.dumps(state, indent=2))


def need_server():
    state = load_state()
    if not state.get("ip"):
        # No state file (another machine, or `up` was interrupted): take the server from the project.
        servers, firewalls = labelled("servers"), labelled("firewalls")
        if not servers or not firewalls or not KEY.is_file():
            die("no test server; start one with: dryrun.py up")
        s = servers[0]
        state = {"server": s["id"], "name": s["name"], "ip": s["public_net"]["ipv4"]["ip"], "firewall": firewalls[0]["id"],
                 "location": place(s), "type": s["server_type"]["name"], "coolify_version": "as in the file",
                 "created": datetime.fromisoformat(s["created"].replace("Z", "+00:00")).timestamp()}
        save_state(state)
    return state


def ssh_args(ip, user="dev", batch=True):
    return ["ssh", "-i", str(KEY), "-o", "IdentitiesOnly=yes", "-o", f"BatchMode={'yes' if batch else 'no'}",
            "-o", f"UserKnownHostsFile={STATE_DIR / 'known_hosts'}", "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ConnectTimeout=8", "-o", "LogLevel=ERROR", f"{user}@{ip}"]


def ssh(ip, command, user="dev", stdin=None, timeout=120):
    """(exit code, stdout+stderr). 255 when ssh itself failed."""
    try:
        p = subprocess.run(ssh_args(ip, user) + [command], input=stdin, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"
    return p.returncode, (p.stdout + p.stderr).strip()


def port_open(ip, port, timeout=4):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


# --- results

class Report:
    def __init__(self):
        self.rows = []      # (stage, level, name, detail)

    def add(self, stage, level, name, detail=""):
        self.rows.append((stage, level, name, detail))
        say(f"  {level:<4} {name:<22} {detail}")

    def check(self, stage, good, name, detail=""):
        self.add(stage, "ok" if good else "FAIL", name, detail)
        return good

    def lines(self, stage, text):
        """Lines 'ok|warn|FAIL<TAB>name<TAB>detail' from a script on the server."""
        seen = False
        for line in text.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0] in ("ok", "warn", "FAIL"):
                self.add(stage, parts[0], parts[1], parts[2] if len(parts) > 2 else "")
                seen = True
        if not seen:
            self.add(stage, "FAIL", "script", "gave no results: " + text[-300:].replace("\n", " | "))

    def fails(self):
        return [r for r in self.rows if r[1] == "FAIL"]


# --- stages

def user_data(coolify_version):
    text = (REPO / "server" / "cloud-init.yaml").read_text(encoding="utf-8")
    if coolify_version:
        text, n = re.subn(r"(?m)^(\s*COOLIFY_VERSION=)\S+", rf"\g<1>{coolify_version}", text)
        if n != 1:
            die("could not set COOLIFY_VERSION in the cloud-init")
    if len(text.encode()) > 32768:
        die("the cloud-init is larger than Hetzner's 32 KiB limit for user data")
    return text


def extra_keys(path):
    """Hetzner ids for the public keys in a file (yours, to log in on the test server by hand).
    A key the project already knows is used as it is and never deleted by `down`."""
    ids = []
    known = {" ".join(k["public_key"].split()[:2]): k["id"] for k in api("GET", "/ssh_keys?per_page=50")["ssh_keys"]}
    for i, line in enumerate(l for l in Path(path).expanduser().read_text().splitlines() if l.startswith("ssh-")):
        body = " ".join(line.split()[:2])
        if body in known:
            ids.append(known[body])
        else:
            ids.append(api("POST", "/ssh_keys", {"name": f"cw-dryrun-extra-{int(time.time())}-{i}",
                                               "public_key": line, "labels": LABEL})["ssh_key"]["id"])
    return ids


def create(args):
    if labelled("servers"):
        die("a dry-run server already exists; `dryrun.py check` uses it, `dryrun.py down` removes it")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.chmod(0o700)
    if not KEY.is_file():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "courseware-dryrun", "-f", str(KEY)], check=True)
    (STATE_DIR / "known_hosts").unlink(missing_ok=True)
    stamp = datetime.now().strftime("%m%d-%H%M")
    data = user_data(args.coolify_version)
    pub = KEY.with_suffix(".pub").read_text().strip()
    keys = [k["id"] for k in labelled("ssh_keys") if " ".join(k["public_key"].split()[:2]) == " ".join(pub.split()[:2])]
    if not keys:
        keys = [api("POST", "/ssh_keys", {"name": f"cw-dryrun-{stamp}", "public_key": pub, "labels": LABEL})["ssh_key"]["id"]]
    if args.authorize:
        keys += extra_keys(args.authorize)
    fw = api("POST", "/firewalls", {"name": f"cw-dryrun-{stamp}", "labels": LABEL, "rules": RULES})["firewall"]["id"]
    server = None
    for location in args.location.split(","):
        try:
            server = api("POST", "/servers", {
                "name": f"cw-dryrun-{stamp}", "server_type": args.type, "image": "ubuntu-24.04",
                "location": location, "ssh_keys": keys, "firewalls": [{"firewall": fw}],
                "user_data": data, "labels": LABEL,
                "public_net": {"enable_ipv4": True, "enable_ipv6": True}})["server"]
            break
        except ApiError as e:
            say(f"  {args.type} in {location}: {e}")
            if e.code not in ("resource_unavailable", "invalid_input", "placement_error"):
                raise
    if not server:
        die(f"no {args.type} available in {args.location}")
    state = {"server": server["id"], "name": server["name"], "ip": server["public_net"]["ipv4"]["ip"],
             "firewall": fw, "location": place(server), "type": args.type,
             "created": time.time(), "coolify_version": args.coolify_version or "as in the file"}
    save_state(state)
    say(f"server {state['name']} ({args.type}, {state['location']}) at {state['ip']}")
    return state


def stage_setup(state, rep):
    """Wait for cloud-init. Times: until dev can log in, until ready, and every step from the log."""
    ip, t0 = state["ip"], state["created"]
    wait = state.get("first_login_after", 0) - (time.time() - t0)
    if wait > 0:
        say(f"  no login for {wait:.0f}s, as a participant (a login starts sshd)")
        time.sleep(wait)
    first_login, last, deadline = None, "", time.time() + 40 * 60
    while time.time() < deadline:
        code, out = ssh(ip, "server-status", timeout=20)
        if code == 0:
            if first_login is None:
                first_login = time.time() - t0
                say(f"  dev can log in after {first_login:.0f}s")
            line = out.splitlines()[0] if out else ""
            if line != last:
                say(f"  +{time.time() - t0:4.0f}s  {line}")
                last = line
            if "AI-setup klaar" in out or "MISLUKT" in out:
                break
        time.sleep(10)
    total = time.time() - t0
    rep.check("setup", first_login is not None, "dev-login", f"after {first_login:.0f}s" if first_login else "never")
    rep.check("setup", "AI-setup klaar" in last, "ready", f"after {total / 60:.1f} min: {last}")
    code, log = ssh(ip, "sudo cat /var/log/courseware-setup.log", timeout=60)
    (STATE_DIR / "setup.log").write_text(log)
    steps = re.findall(r"(?m)^== (\S+) (.+)$", log)
    rep.check("setup", log.rstrip().endswith("== done"), "log", "ends with '== done'" if log.rstrip().endswith("== done")
              else "last lines: " + " | ".join(log.splitlines()[-4:]))
    times = []
    for (a, name), (b, _) in zip(steps, steps[1:] + [(None, None)]):
        if b:
            secs = (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()
            times.append((name, secs))
            say(f"        {secs:5.0f}s  {name}")
    state["timing"] = {"dev_login_s": first_login, "ready_s": total, "steps": times}
    code, ci = ssh(ip, "sudo cloud-init status --format json", timeout=60)
    try:
        c = json.loads(ci)
        rep.check("setup", c.get("status") == "done" and not c.get("errors"), "cloud-init",
                  f"status {c.get('status')}, errors {c.get('errors')}")
        for level, msgs in (c.get("recoverable_errors") or {}).items():
            rep.add("setup", "warn", f"cloud-init-{level.lower()}", "; ".join(msgs)[:300])
    except ValueError:
        rep.add("setup", "FAIL", "cloud-init", ci[-200:])
    save_state(state)


def remote_script(state, rep, stage, script, env=None, timeout=900):
    prefix = "".join(f"export {k}={shlex.quote(str(v))}\n" for k, v in (env or {}).items())
    code, out = ssh(state["ip"], "bash -s", stdin=prefix + (HERE / script).read_text(), timeout=timeout)
    (STATE_DIR / f"{stage}.out").write_text(out)
    rep.lines(stage, out)


def stage_inside(state, rep):
    remote_script(state, rep, "inside", "remote-checks.sh")


def addresses(state):
    """[(label, address)]: IPv4, and IPv6 when this machine has a route for it."""
    out = [("v4", state["ip"])]
    net = api("GET", f"/servers/{state['server']}")["server"]["public_net"].get("ipv6") or {}
    if net.get("ip"):
        v6 = net["ip"].split("/")[0] + "1"
        if port_open(v6, 22):
            out.append(("v6", v6))
    return out


def stage_outside(state, rep):
    ip, fw = state["ip"], state["firewall"]
    addrs = addresses(state)
    if len(addrs) == 1:
        rep.add("outside", "warn", "ipv6", "not reachable from here, so only IPv4 was tested")
    for label, a in addrs:
        rep.check("outside", port_open(a, 22), f"{label}-port-22", "open")
        for p in CLOSED_PORTS:
            rep.check("outside", not port_open(a, p), f"{label}-port-{p}", "closed")
    # Now without the Hetzner firewall in the way: only the rules on the server protect them.
    opened = RULES + [{"direction": "in", "protocol": "tcp", "port": str(p), "source_ips": ["0.0.0.0/0", "::/0"]}
                      for p in CLOSED_PORTS]
    try:
        api("POST", f"/firewalls/{fw}/actions/set_rules", {"rules": opened})
        time.sleep(12)
        for label, a in addrs:
            for p in CLOSED_PORTS:
                rep.check("outside", not port_open(a, p), f"{label}-guard-{p}", "closed with the Hetzner firewall open")
    finally:
        api("POST", f"/firewalls/{fw}/actions/set_rules", {"rules": RULES})
    got = api("GET", f"/firewalls/{fw}")["firewall"]["rules"]
    rep.check("outside", sorted(r.get("port") or "icmp" for r in got) == ["22", "443", "80", "icmp"],
              "firewall-restored", "22, 80, 443 and ICMP")
    p = subprocess.run(["ssh", "-o", "PubkeyAuthentication=no", "-o", "PreferredAuthentications=password,keyboard-interactive",
                        "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=no",
                        "-o", "UserKnownHostsFile=/dev/null", f"dev@{ip}", "true"], capture_output=True, text=True)
    methods = re.search(r"Permission denied \(([^)]*)\)", p.stderr)
    rep.check("outside", bool(methods) and "password" not in methods.group(1) and "keyboard" not in methods.group(1),
              "password-login", f"refused, the server offers: {methods.group(1) if methods else p.stderr.strip()[-120:]}")


def stage_install(state, rep):
    ip = state["ip"]
    files = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           capture_output=True, check=True).stdout
    tar = subprocess.run(["tar", "-C", str(REPO), "--null", "-T", "-", "-czf", "-"], input=files, capture_output=True, check=True).stdout
    p = subprocess.run(ssh_args(ip) + ["rm -rf ~/courseware && mkdir ~/courseware && tar -xzf - -C ~/courseware"],
                       input=tar, capture_output=True, timeout=120)
    if not rep.check("install", p.returncode == 0, "copy", "this checkout is ~/courseware on the server (stands in for git clone)"):
        return
    env = {"COURSE": COURSE, "DOMAIN": f"{ip}.sslip.io"}
    # Optional: a real question to pi. The key is passed to that one script and not stored on the server.
    for k in ("OPENROUTER_API_KEY", "PI_MODEL"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    remote_script(state, rep, "install", "remote-install.sh", env)


def stage_app(state, rep):
    ip = state["ip"]
    host = f"hallo.{ip}.sslip.io"
    remote_script(state, rep, "app", "remote-app.sh", {"APP_HOST": host})
    body = ""
    for _ in range(12):
        try:
            with urllib.request.urlopen(f"http://{host}/", timeout=10) as r:
                body = r.read(200).decode(errors="replace")
            if "courseware-dryrun-ok" in body:
                break
        except OSError as e:
            body = str(e)
        time.sleep(5)
    rep.check("app", "courseware-dryrun-ok" in body, "app-online", f"http://{host}/ gave: {body.strip()[:80]}")


def stage_rerun(state, rep):
    ip = state["ip"]
    before = ssh(ip, "sha256sum ~/.config/coolify/env")[1]
    t = time.time()
    code, out = ssh(ip, "sudo courseware-setup", timeout=1500)
    status = ssh(ip, "server-status")[1]
    rep.check("rerun", code == 0 and "AI-setup klaar" in status, "second-run", f"{time.time() - t:.0f}s, exit {code}: {status.splitlines()[0] if status else out[-120:]}")
    rep.check("rerun", ssh(ip, "sha256sum ~/.config/coolify/env")[1] == before, "token-kept", "the Coolify token file did not change")
    code, out = ssh(ip, "grep -c 'courseware:begin' ~/work/AGENTS.md; grep -c 'courseware: start in' ~/.bashrc")
    rep.check("rerun", out.split() == ["1", "1"], "nothing-doubled", "the installed AGENTS.md stayed, one cd line in .bashrc")


def stage_reboot(state, rep):
    ip = state["ip"]
    api("POST", f"/servers/{state['server']}/actions/reboot")
    time.sleep(20)
    t, up = time.time(), False
    while time.time() - t < 300 and not up:
        up = ssh(ip, "true", timeout=15)[0] == 0
        time.sleep(5)
    if not rep.check("reboot", up, "back", f"dev can log in {time.time() - t + 20:.0f}s after the reboot"):
        return
    for _ in range(40):     # Coolify needs a moment
        if ssh(ip, "curl -s -o /dev/null -m 3 -w '%{http_code}' http://localhost:8000/api/health")[1] == "200":
            break
        time.sleep(5)
    for stage, fn in (("inside", stage_inside), ("outside", stage_outside), ("app", stage_app)):
        sub = Report()
        if stage == "app":      # the app must still be there: only fetch it
            host = f"hallo.{ip}.sslip.io"
            try:
                with urllib.request.urlopen(f"http://{host}/", timeout=20) as r:
                    sub.check(stage, b"courseware-dryrun-ok" in r.read(200), "app-online", f"http://{host}/")
            except OSError as e:
                sub.check(stage, False, "app-online", str(e))
        else:
            fn(state, sub)
        for _, level, name, detail in sub.rows:
            if level != "ok":
                rep.add("reboot", level, f"{stage}:{name}", detail)
        rep.check("reboot", not sub.fails(), f"{stage}-after-reboot", f"{len(sub.rows)} checks")


RUN = {"setup": stage_setup, "inside": stage_inside, "outside": stage_outside, "install": stage_install,
       "app": stage_app, "rerun": stage_rerun, "reboot": stage_reboot}


def run_stages(state, stages):
    rep = Report()
    for s in stages:
        say(f"\n== {s}")
        try:
            RUN[s](state, rep)
        except Exception as e:      # one broken stage must not hide the others
            rep.add(s, "FAIL", "stage", f"{type(e).__name__}: {e}")
    write_report(state, rep, stages)
    fails = rep.fails()
    say(f"\n{len(rep.rows)} checks, {len(fails)} failed, "
        f"{sum(1 for r in rep.rows if r[1] == 'warn')} warnings. Report: {STATE_DIR / 'report.md'}")
    for _, _, name, detail in fails:
        say(f"  FAIL {name}: {detail}")
    return 1 if fails else 0


def write_report(state, rep, stages):
    t = state.get("timing", {})
    out = [f"# Dry run {datetime.now():%Y-%m-%d %H:%M}", "",
           f"- Server: {state.get('type')} in {state.get('location')}, Ubuntu 24.04, Coolify {state.get('coolify_version')}",
           f"- Stages: {', '.join(stages)}"]
    if t:
        out += [f"- dev can log in after {t['dev_login_s']:.0f}s; ready after {t['ready_s'] / 60:.1f} min", "",
                "| Step | Seconds |", "|---|---|"] + [f"| {n} | {s:.0f} |" for n, s in t["steps"]]
    out += ["", "| Stage | Result | Check | Detail |", "|---|---|---|---|"]
    out += [f"| {s} | {l} | {n} | {d.replace('|', '/')} |" for s, l, n, d in rep.rows]
    (STATE_DIR / "report.md").write_text("\n".join(out) + "\n")
    (STATE_DIR / "report.json").write_text(json.dumps({"state": {k: v for k, v in state.items()}, "rows": rep.rows}, indent=2))


# --- commands

def cmd_up(args):
    stages = [s for s in STAGES if s not in (args.skip or "").split(",")]
    say("== create")
    state = create(args)
    state["first_login_after"] = args.first_login
    code = run_stages(state, stages)
    say(f"\nThe server is still there ({state['ip']}). Log in: {sys.argv[0]} ssh    Remove it: {sys.argv[0]} down")
    return code


def cmd_check(args):
    bad = [s for s in args.stages if s not in STAGES]
    if bad:
        die(f"unknown stage {bad[0]}; choose from {', '.join(STAGES)}")
    return run_stages(need_server(), args.stages or [s for s in STAGES if s != "setup"])


def cmd_status(_):
    servers = labelled("servers")
    if not servers:
        say("no dry-run server in this project")
    for s in servers:
        ip = s["public_net"]["ipv4"]["ip"]
        say(f"{s['name']}  {s['status']}  {s['server_type']['name']}  {place(s)}  {ip}  created {s['created'][:16]}")
        say(f"  from here:        {sys.argv[0]} ssh")
        say(f"  with your own key (when given with --authorize):  ssh dev@{ip}")
    for kind in ("firewalls", "ssh_keys"):
        for r in labelled(kind):
            say(f"{kind[:-1]}  {r['name']}")


def cmd_ssh(args):
    state = need_server()
    a = ssh_args(state["ip"], batch=False)
    os.execvp("ssh", a[:1] + (["-t"] if not args.command else []) + a[1:] + args.command)


def cmd_log(_):
    say(ssh(need_server()["ip"], "sudo cat /var/log/courseware-setup.log", timeout=60)[1])


def cmd_down(_):
    for s in labelled("servers"):
        api("DELETE", f"/servers/{s['id']}")
        say(f"deleted server {s['name']}")
    for fw in labelled("firewalls"):
        for _ in range(30):     # the firewall is free once the server is gone
            try:
                api("DELETE", f"/firewalls/{fw['id']}")
                say(f"deleted firewall {fw['name']}")
                break
            except ApiError as e:
                if e.code not in ("resource_in_use", "conflict", "locked"):
                    raise
                time.sleep(3)
        else:
            say(f"firewall {fw['name']} is still in use; run down again")
    for k in labelled("ssh_keys"):
        api("DELETE", f"/ssh_keys/{k['id']}")
        say(f"deleted ssh key {k['name']}")
    STATE_FILE.unlink(missing_ok=True)
    left = [f"{kind}: {r['name']}" for kind in ("servers", "firewalls", "ssh_keys") for r in labelled(kind)]
    say("left in the project with our label: " + (", ".join(left) or "nothing"))
    return 1 if left else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("up")
    up.add_argument("--type", default="cx23")
    up.add_argument("--location", default="nbg1,fsn1,hel1", help="tried in this order")
    up.add_argument("--coolify-version", help="test another Coolify version than the one in the cloud-init")
    up.add_argument("--authorize", metavar="FILE", help="public keys that may also log in (yours, for the steps by hand)")
    up.add_argument("--skip", help="comma-separated stages to leave out")
    up.add_argument("--first-login", type=int, default=420, metavar="SECONDS",
                    help="first SSH login this long after creating the server (default 420; setup takes 3-5 minutes)")
    up.set_defaults(fn=cmd_up)
    c = sub.add_parser("check")
    c.add_argument("stages", nargs="*")
    c.set_defaults(fn=cmd_check)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    s = sub.add_parser("ssh")
    s.add_argument("command", nargs=argparse.REMAINDER)
    s.set_defaults(fn=cmd_ssh)
    sub.add_parser("log").set_defaults(fn=cmd_log)
    sub.add_parser("down").set_defaults(fn=cmd_down)
    args = p.parse_args()
    sys.exit(args.fn(args) or 0)


if __name__ == "__main__":
    main()

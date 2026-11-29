#!/usr/bin/env python3
"""BD Agent Suite Dashboard: the firm's control panel for its agents. Standard library only, this computer only.

  python3 dashboard.py              open the dashboard in the web browser
  python3 dashboard.py --shortcut   put a "BD Agent Suite Dashboard" shortcut on the desktop

What it does, per installed agent (read from ~/.bd-agent-suite/agents.json, written by each agent's plugin):
  - setup checks and key figures, newest output files (open them or show them in their folder)
  - upload client files into the right folder
  - run the agent's own tasks with one click (only the commands listed in the agent's "app" settings, inside the
    agent's folder), with a live log, a stop button and the list of files each run created
  - hand a question to Claude in that agent's folder (Claude Code in a terminal, or copy the prompt for the Claude app)
Safety: listens on 127.0.0.1 only; every API call needs the random key from the shortcut's link and a local Host
header; it only reads or writes inside registered agent folders; picked values are checked against the server's own
list of choices; it never runs a command that is not in the agent's settings. It stops a while after the window is closed.
"""
import argparse
import datetime
import glob as globmod
import http.server
import json
import mimetypes
import os
import pathlib
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser

VERSION = "3.3.0"
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bd_licence as licence  # noqa: E402
import bd_updates as updates  # noqa: E402
STATIC = HERE / "static"
HOME = pathlib.Path(os.environ.get("BD_SUITE_HOME") or (pathlib.Path.home() / ".bd-agent-suite"))
JOBS_DIR = HOME / "jobs"
STATE = HOME / "dashboard-state.json"
MARKETPLACE = "AkramSiblee/bd-agent-suite"
SUITE = [("bd-tax-agent", "BD Tax Agent"), ("bd-audit-prep-agent", "BD Audit Prep Agent"),
         ("bd-business-review-agent", "BD Business Plan Review Agent")]  # keep in step with bd_updates.AGENTS
NAME_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$")
MAX_UPLOAD = 300 * 1024 * 1024
LAST_SEEN = [time.time()]
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class Problem(Exception):
    """A message for the user (bad choice, missing file...)."""


# ---- registry and agent folders ------------------------------------------------------------------------------------

def registry():
    try:
        return json.loads((HOME / "agents.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def agent(plugin, need_licence=False):
    r = registry().get(plugin)
    if not r or not pathlib.Path(r["path"]).is_dir():
        raise Problem("This agent is not installed on this computer.")
    if need_licence:
        licence._cache.clear()
        st = licence.check(plugin)
        if not st.ok:
            raise Problem(st.message)
    return r, pathlib.Path(r["path"]).resolve()


def inside(root, rel):
    """root/rel if it stays inside root, else None."""
    t = (root / rel).resolve()
    return t if (t == root or root in t.parents) else None


def installed_version(root, plugin):
    for d in root.glob(".bd-*"):
        try:
            s = json.loads((d / "workspace.json").read_text(encoding="utf-8"))
            if s.get("agent", plugin) == plugin:
                return s.get("version"), (s.get("updated") or "")[:16].replace("T", " ")
        except Exception:
            continue
    return None, None


def rglob(root, pattern):
    return [pathlib.Path(p) for p in globmod.glob(str(root / pattern), recursive=True)]


def excluded(rel, spec):
    return any(x in rel for x in spec.get("exclude", []))


def recent_outputs(root, patterns, n=12, since=None):
    seen = {}
    for pat in patterns:
        for f in rglob(root, pat):
            try:
                rel = f.relative_to(root).as_posix()
            except ValueError:
                continue
            if f.is_file() and not f.name.startswith((".", "~$")) and f.name.lower() != "readme.md" and "/_" not in "/" + rel and "/." not in "/" + rel:
                m = f.stat().st_mtime
                if since is None or m >= since:
                    seen[rel] = (m, f.stat().st_size)
    newest = sorted(seen.items(), key=lambda kv: kv[1][0], reverse=True)[:n]
    return [{"rel": rel, "when": datetime.datetime.fromtimestamp(m).strftime("%Y-%m-%d %H:%M"), "size": size} for rel, (m, size) in newest]


# ---- checks and figures ---------------------------------------------------------------------------------------------

_import_cache = {}


def python_exe():
    exe = pathlib.Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and exe.with_name("python.exe").exists():
        return str(exe.with_name("python.exe"))
    return str(exe)


def agent_env(root, app, extra=None):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    for k, v in {**app.get("env", {}), **(extra or {})}.items():
        if k == "PYTHONPATH":
            v = os.pathsep.join(str(root / p) for p in v.split(os.pathsep))
        env[k] = v
    return env


def can_import(root, app, modules):
    key = (str(root), modules)
    hit = _import_cache.get(key)
    if hit and time.time() - hit[1] < 120:
        return hit[0]
    code = "import " + ",".join(m.strip() for m in modules.split(",") if re.match(r"^[A-Za-z_][\w.]*$", m.strip()))
    try:
        ok = subprocess.run([python_exe(), "-c", code], cwd=root, env=agent_env(root, app), capture_output=True, timeout=60,
                            creationflags=NO_WINDOW).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    _import_cache[key] = (ok, time.time())
    return ok


def checks(root, app):
    out = []
    for c in app.get("checks", []):
        if "path" in c:
            t = inside(root, c["path"])
            ok = bool(t and t.exists())
        else:
            ok = can_import(root, app, c["python_import"])
        out.append({"label": c["label"], "ok": ok, "fix": "" if ok else c.get("fix", "")})
    return out


def stats(root, app):
    out = []
    for s in app.get("stats", []):
        value = "-"
        try:
            if "count_glob" in s:
                files = [f for f in rglob(root, s["count_glob"]) if not excluded(f.relative_to(root).as_posix(), s)]
                value = str(len(files))
            elif "json_count" in s:
                p = inside(root, s["json_count"])
                if p and p.exists():
                    value = str(len(json.loads(p.read_text(encoding="utf-8"))))
            elif "json_time" in s:
                p = inside(root, s["json_time"])
                if p and p.exists():
                    v = json.loads(p.read_text(encoding="utf-8"))
                    v = v if isinstance(v, (int, float)) else next(iter(v.values())) if isinstance(v, dict) and v else v
                    value = datetime.datetime.fromtimestamp(float(v)).strftime("%Y-%m-%d %H:%M")
        except Exception:
            value = "?"
        out.append({"label": s["label"], "value": value})
    return out


# ---- parameters ------------------------------------------------------------------------------------------------------

def options(root, p):
    """The allowed values of a file/folder/choice parameter, as [(value, label)]."""
    if p["type"] == "choice":
        return [(o, o) for o in p["options"]]
    vals = {}
    for f in rglob(root, p["glob"]):
        rel = f.relative_to(root).as_posix()
        if excluded(rel, p) or f.name.startswith(("~$", ".")):
            continue
        if p["type"] == "file":
            if f.is_file():
                vals[rel] = rel
        elif p.get("full"):
            if f.is_dir():
                vals[rel] = "/".join(rel.split("/")[1:])
        elif p.get("parent"):
            vals[f.parent.name] = f.parent.name
        elif f.is_dir():
            vals[f.name] = f.name
    return sorted(vals.items(), key=lambda kv: kv[1].lower())


def resolve(root, params, given):
    values = {}
    for p in params:
        v = str(given.get(p["name"], "")).strip()
        if p["type"] == "name":
            if not NAME_RX.match(v):
                raise Problem(f"{p['label']}: use letters, digits, - and _ only (no spaces), up to 60 characters.")
        elif v not in {o for o, _ in options(root, p)}:
            raise Problem(f"Choose a value for: {p['label']}.")
        values[p["name"]] = v
    return values


def fill(text, values):
    return re.sub(r"\{(\w+)\}", lambda m: python_exe() if m.group(1) == "python" else values.get(m.group(1), m.group(0)), text)


def spec_out(root, items):
    """Actions or uploads with their parameter choices, for the page."""
    out = []
    for i, a in enumerate(items):
        a = {k: v for k, v in a.items() if k not in ("cmd", "env", "from", "to", "dirs", "file", "key", "value")}
        a["index"] = i
        a["params"] = [{**p, "options": [{"value": v, "label": l} for v, l in options(root, p)] if p["type"] != "name" else []}
                       for p in a.get("params", [])]
        out.append(a)
    return out


# ---- jobs ------------------------------------------------------------------------------------------------------------

JOBS = {}
JOBS_LOCK = threading.Lock()


def job_index():
    try:
        return json.loads((JOBS_DIR / "index.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def save_job(job):
    with JOBS_LOCK:
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        idx = [j for j in job_index() if j["id"] != job["id"]]
        idx.insert(0, {k: v for k, v in job.items() if not k.startswith("_")})
        tmp = JOBS_DIR / "index.tmp"
        tmp.write_text(json.dumps(idx[:300], indent=1), encoding="utf-8")
        os.replace(tmp, JOBS_DIR / "index.json")


def running_job(plugin):
    return next((j for j in JOBS.values() if j["plugin"] == plugin and j["status"] == "running"), None)


def start_job(plugin, root, reg, action, values):
    if running_job(plugin):
        raise Problem("A task is already running for this agent. Wait for it to finish or stop it.")
    app = reg.get("app") or {}
    cmd = [fill(c, values) for c in action["cmd"]]
    env = agent_env(root, app, {k: fill(v, values) for k, v in action.get("env", {}).items()})
    jid = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
    log = JOBS_DIR / f"{jid}.log"
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    job = {"id": jid, "plugin": plugin, "agent": reg.get("display", plugin), "label": action["label"], "action": action["id"],
           "values": values, "status": "running", "started": time.time(), "ended": None, "exit": None, "created": [],
           "claude_next": fill(action["claude_next"], values) if action.get("claude_next") else ""}
    fh = open(log, "w", encoding="utf-8", errors="replace")
    fh.write(f"$ {' '.join(c if ' ' not in c else repr(c) for c in cmd[1:])}\n(folder: {root})\n\n")
    fh.flush()
    proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            creationflags=NO_WINDOW)
    job["_proc"], job["_fh"] = proc, fh
    JOBS[jid] = job
    save_job(job)

    def wait():
        code = proc.wait()
        fh.write(f"\n[finished with exit code {code}]\n")
        fh.close()
        job.update(status="stopped" if job.get("_stopped") else ("done" if code == 0 else "failed"), exit=code, ended=time.time(),
                   created=recent_outputs(root, reg.get("outputs", []) + (reg.get("app") or {}).get("job_outputs", []), 30, since=job["started"] - 1))
        save_job(job)
    threading.Thread(target=wait, daemon=True).start()
    return public(job)


def public(job):
    return {k: v for k, v in job.items() if not k.startswith("_")}


def get_job(jid):
    if jid in JOBS:
        return public(JOBS[jid])
    return next((j for j in job_index() if j["id"] == jid), None)


def job_log(jid, offset):
    p = JOBS_DIR / f"{jid}.log"
    if not re.match(r"^[\w-]+$", jid) or not p.exists():
        return "", offset
    with open(p, "rb") as f:
        f.seek(offset)
        data = f.read(200_000)
    return data.decode("utf-8", "replace"), offset + len(data)


# ---- instant actions -------------------------------------------------------------------------------------------------

def instant(root, action, values):
    kind = action.get("type", "run")
    if kind == "copy":
        src, dest = inside(root, fill(action["from"], values)), inside(root, fill(action["to"], values))
        if not src or not src.exists() or not dest:
            raise Problem("The template is missing from the agent folder. Run the agent's update.")
        if dest.exists():
            raise Problem(f"{dest.relative_to(root).as_posix()} already exists. Choose another name.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        if action.get("open"):
            open_path(dest)
        return f"Created {dest.relative_to(root).as_posix()}" + (" and opened it." if action.get("open") else ".")
    if kind == "mkdir":
        made = []
        for d in action["dirs"]:
            t = inside(root, fill(d, values))
            if not t:
                raise Problem("Invalid folder.")
            t.mkdir(parents=True, exist_ok=True)
            made.append(t.relative_to(root).as_posix())
        return "Ready: " + ", ".join(made)
    if kind == "setjson":
        f = inside(root, action["file"])
        if not f or not f.exists():
            raise Problem(f"{action['file']} is missing.")
        data = json.loads(f.read_text(encoding="utf-8"))
        data[action["key"]] = fill(action["value"], values)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, f)
        return f"{action['key']} is now {data[action['key']]}."
    raise Problem("Unknown action.")


# ---- desktop helpers ---------------------------------------------------------------------------------------------------

def open_path(p, reveal=False):
    p = pathlib.Path(p)
    if os.environ.get("BD_NO_OPEN"):  # tests: never open windows
        return
    if sys.platform == "win32":
        if reveal and p.is_file():
            subprocess.Popen(["explorer", "/select,", str(p)])
        else:
            os.startfile(str(p))  # noqa: S606 - a file inside a registered agent folder that the user clicked
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(p)] if reveal else ["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p.parent if reveal else p)])


def claude_cli():
    return shutil.which("claude")


def open_claude(root, prompt):
    """Start Claude Code in a terminal window in the agent folder, with the prompt. The prompt travels in a file."""
    cli = claude_cli()
    if not cli:
        raise Problem("Claude Code (the 'claude' command) is not installed on this computer. Copy the prompt and paste it in the Claude app instead.")
    prompt = prompt.replace('"', "'").strip()[:4000]
    fd, pf = tempfile.mkstemp(prefix="bd-prompt-", suffix=".txt", dir=HOME)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(prompt)
    if sys.platform == "win32":
        inner = "Set-Location -LiteralPath $env:BD_DIR; $p = Get-Content -Raw -LiteralPath $env:BD_PROMPT; Remove-Item -LiteralPath $env:BD_PROMPT; claude $p"
        subprocess.Popen(["powershell", "-NoProfile", "-Command",
                          "Start-Process powershell -ArgumentList '-NoExit','-NoProfile','-Command',$env:BD_INNER"],
                         env={**os.environ, "BD_DIR": str(root), "BD_PROMPT": pf, "BD_INNER": inner}, creationflags=NO_WINDOW)
    elif sys.platform == "darwin":
        script = f'cd {sh(str(root))} && claude "$(cat {sh(pf)})"; rm -f {sh(pf)}'
        subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script {json.dumps(script)}', "-e", 'tell application "Terminal" to activate'])
    else:
        term = shutil.which("x-terminal-emulator") or shutil.which("gnome-terminal")
        if not term:
            raise Problem("No terminal found. Copy the prompt instead.")
        subprocess.Popen([term, "--", "sh", "-c", f'cd {sh(str(root))} && claude "$(cat {sh(pf)})"; exec sh'])
    return "Claude Code is opening in a new window in the agent's folder."


def sh(s):
    return "'" + s.replace("'", "'\\''") + "'"


def save_upload(root, reg, index, values, filename, body):
    ups = (reg.get("app") or {}).get("uploads", [])
    if not (0 <= index < len(ups)):
        raise Problem("Unknown upload.")
    up = ups[index]
    values = resolve(root, up.get("params", []), values)
    dest_dir = inside(root, fill(up["dir"], values))
    if not dest_dir:
        raise Problem("Invalid folder.")
    name = pathlib.PurePath(filename.replace("\\", "/")).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    if not name:
        raise Problem("Invalid file name.")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    stem, suf, n = dest.stem, dest.suffix, 1
    while dest.exists():
        n += 1
        dest = dest_dir / f"{stem} ({n}){suf}"
    dest.write_bytes(body)
    return dest.relative_to(root).as_posix()


# ---- page data ---------------------------------------------------------------------------------------------------------

def overview():
    licence._cache.clear()
    reg = registry()
    out = []
    for plugin, display in SUITE:
        r = reg.get(plugin)
        if not r or not pathlib.Path(r["path"]).is_dir():
            out.append({"plugin": plugin, "display": display, "installed": False, "licensed": licence.check(plugin).ok})
            continue
        root = pathlib.Path(r["path"]).resolve()
        app = r.get("app") or {}
        lst = licence.check(plugin)
        version, updated = installed_version(root, plugin)
        ch = checks(root, app)
        out.append({"plugin": plugin, "display": r.get("display", display), "installed": True, "path": str(root),
                    "version": version or r.get("version"), "updated": updated or r.get("updated", "")[:16].replace("T", " "),
                    "summary": app.get("summary") or r.get("description", ""), "stats": stats(root, app),
                    "checks_ok": all(c["ok"] for c in ch), "checks_failed": [c["label"] for c in ch if not c["ok"]],
                    "running": public(running_job(plugin)) if running_job(plugin) else None,
                    "outputs": recent_outputs(root, r.get("outputs", []), 4),
                    "licensed": lst.ok, "licence_message": lst.message})
    jobs = job_index()
    day0 = datetime.datetime.combine(datetime.date.today(), datetime.time()).timestamp()
    week = time.time() - 7 * 86400
    counts = {"today": sum(1 for j in jobs if j.get("started", 0) >= day0),
              "failed_7d": sum(1 for j in jobs if j.get("status") == "failed" and j.get("started", 0) >= week),
              "running": sum(1 for j in JOBS.values() if j["status"] == "running")}
    try:
        upd = updates.status(reg)
    except Exception:  # Claude's plugin records are not ours: never let them break the overview
        upd = {"auto_update": None, "checked": None, "checked_days_ago": None, "stale": False, "agents": {}, "actions": []}
    for a in out:
        a["update"] = upd["agents"].get(a["plugin"])
    return {"licence": licence.check().as_dict(), "agents": out, "jobs": jobs[:40], "counts": counts, "now": time.time(), "claude_cli": bool(claude_cli()), "version": VERSION, "marketplace": MARKETPLACE, "updates": upd}


def detail(plugin):
    licence._cache.clear()
    r, root = agent(plugin)
    app = r.get("app") or {}
    lst = licence.check(plugin)
    version, updated = installed_version(root, plugin)
    return {"plugin": plugin, "display": r.get("display", plugin), "path": str(root), "version": version or r.get("version"),
            "updated": updated, "summary": app.get("summary") or r.get("description", ""), "checks": checks(root, app),
            "stats": stats(root, app), "actions": spec_out(root, app.get("actions", [])), "uploads": spec_out(root, app.get("uploads", [])),
            "about": app.get("about"), "prompts": app.get("prompts") or r.get("examples", []), "outputs": recent_outputs(root, r.get("outputs", []), 25),
            "jobs": [j for j in job_index() if j["plugin"] == plugin][:20], "claude_cli": bool(claude_cli()),
            "running": public(running_job(plugin)) if running_job(plugin) else None,
            "licensed": lst.ok, "licence_message": lst.message}


# ---- HTTP --------------------------------------------------------------------------------------------------------------

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def host_ok(self):
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def key_ok(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        key = self.headers.get("X-Key") or q.get("key", [""])[0]
        return secrets.compare_digest(key, self.server.key)

    def send(self, code, body, kind="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def body_json(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n > 100_000:
            raise Problem("Request too large.")
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if not self.host_ok():
            return self.send(403, {"error": "forbidden"})
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/static/"):
            f = (STATIC / u.path[len("/static/"):]).resolve()
            if STATIC in f.parents and f.is_file():
                return self.send(200, f.read_bytes(), (mimetypes.guess_type(f.name)[0] or "application/octet-stream") + ("; charset=utf-8" if f.suffix in (".js", ".css", ".html") else ""))
            return self.send(404, {"error": "not found"})
        if not self.key_ok():
            return self.send(403, "This dashboard link has expired. Open the dashboard again from its desktop shortcut.", "text/plain; charset=utf-8")
        LAST_SEEN[0] = time.time()
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/":
                return self.send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/overview":
                return self.send(200, overview())
            if u.path == "/api/agent":
                return self.send(200, detail(q.get("plugin", [""])[0]))
            if u.path == "/api/job":
                jid = q.get("id", [""])[0]
                text, off = job_log(jid, int(q.get("offset", ["0"])[0]))
                return self.send(200, {"job": get_job(jid), "text": text, "offset": off})
            if u.path == "/api/ping":
                return self.send(200, {})
        except Problem as e:
            return self.send(400, {"error": str(e)})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        if not (self.host_ok() and self.key_ok()):
            return self.send(403, {"error": "forbidden"})
        LAST_SEEN[0] = time.time()
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/api/upload":
                n = int(self.headers.get("Content-Length", "0"))
                if n > MAX_UPLOAD:
                    raise Problem("The file is larger than 300 MB.")
                body = self.rfile.read(n)
                r, root = agent(q.get("plugin", [""])[0], need_licence=True)
                rel = save_upload(root, r, int(q.get("upload", ["-1"])[0]), json.loads(q.get("values", ["{}"])[0]),
                                  q.get("name", [""])[0], body)
                return self.send(200, {"message": f"Saved {rel}", "rel": rel})
            data = self.body_json()
            if u.path == "/api/run":
                r, root = agent(data.get("plugin", ""), need_licence=True)
                actions = (r.get("app") or {}).get("actions", [])
                action = next((a for a in actions if a["id"] == data.get("action")), None)
                if not action:
                    raise Problem("Unknown task.")
                values = resolve(root, action.get("params", []), data.get("values") or {})
                if action.get("type", "run") != "run":
                    return self.send(200, {"message": instant(root, action, values)})
                return self.send(200, {"job": start_job(data["plugin"], root, r, action, values)})
            if u.path == "/api/licence":
                lic, msg = licence.save_key(str(data.get("key", "")))
                if not lic:
                    raise Problem(msg)
                return self.send(200, {"message": msg})
            if u.path == "/api/stop":
                job = JOBS.get(data.get("id", ""))
                if job and job["status"] == "running":
                    job["_stopped"] = True
                    job["_proc"].terminate()
                return self.send(200, {})
            if u.path == "/api/open":
                r, root = agent(data.get("plugin", ""))
                t = inside(root, data.get("rel", ""))
                if not t or not t.exists():
                    raise Problem("That file is no longer there.")
                open_path(t, bool(data.get("reveal")))
                return self.send(200, {})
            if u.path == "/api/claude":
                r, root = agent(data.get("plugin", ""), need_licence=True)
                return self.send(200, {"message": open_claude(root, str(data.get("prompt", "")))})
        except Problem as e:
            return self.send(400, {"error": str(e)})
        except (ValueError, KeyError) as e:
            return self.send(400, {"error": f"Bad request ({e})."})
        return self.send(404, {"error": "not found"})


# ---- start / shortcut ------------------------------------------------------------------------------------------------

# ---- keeping itself and the agents up to date -------------------------------------------------------------------------
# Downloads are Claude's job (marketplace auto-update). The dashboard finishes the job without anyone opening a folder:
# it installs downloaded agent updates into their folders and replaces itself with a newer downloaded dashboard.
AUTO_LOG = HOME / "auto-updates.log"
MAINTAIN_EVERY = int(os.environ.get("BD_MAINTAIN_SECONDS") or 120)
FETCH_EVERY = 6 * 3600
RESTART = {}


def auto_log(text):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(AUTO_LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now().isoformat(timespec='seconds')}  {text}\n")
    except OSError:
        pass


def quiet_run(cmd, env=None, timeout=300):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                           timeout=timeout, creationflags=NO_WINDOW)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as e:  # noqa: BLE001 - a failed attempt is retried at the next round
        return 1, str(e)


def fetch_updates():
    """Ask Claude to download new versions now, if the firm turned automatic updates on and the claude command exists."""
    st = updates.status(registry())
    cli = claude_cli()
    if st["auto_update"] is not True or not cli:
        return
    rc, out = quiet_run([cli, "plugin", "marketplace", "update", updates.MARKETPLACE], timeout=240)
    if rc != 0:
        auto_log(f"marketplace refresh failed: {out[-300:]}")
        return
    entry = updates.marketplace_entry()
    for plugin in ["bd-suite"] + [p for p, _ in updates.AGENTS]:
        down = updates.downloaded_version(plugin)
        avail = updates.available_version(plugin, entry)
        if down and updates.newer(avail, down):
            rc, out = quiet_run([cli, "plugin", "update", f"{plugin}@{updates.MARKETPLACE}"], timeout=300)
            auto_log(f"downloaded {plugin} {avail}" if rc == 0 else f"download of {plugin} {avail} failed: {out[-300:]}")


def install_pending():
    """Install downloaded agent updates into agent folders (licence-gated by the agent itself; never during a task)."""
    st = updates.status(registry())
    for plugin, info in st["agents"].items():
        if info["state"] != "not_installed_yet" or running_job(plugin):
            continue
        root, folder = updates.install_path(plugin), (registry().get(plugin) or {}).get("path")
        if not root or not folder or not (root / "agent_sync.py").exists():
            continue
        env = {**os.environ, "CLAUDE_PROJECT_DIR": folder, "BD_SUITE_HOME": str(HOME), "BD_BACKGROUND": "1"}
        rc, out = quiet_run([sys.executable, str(root / "agent_sync.py"), "--hook"], env=env)
        after = updates.folder_version(folder, plugin)
        auto_log(f"installed {plugin} {after} in {folder}" if after == info["downloaded"]
                 else f"install of {plugin} {info['downloaded']} did not complete: {out[-300:]}")


def newer_dashboard():
    """Copy a newer downloaded dashboard into the suite folder. True when this server should restart into it."""
    v, src = updates.newest_dashboard()
    if not v or not updates.newer(v, VERSION):
        return False
    dest = HOME / "dashboard"
    for f in src.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            d = dest / f.relative_to(src)
            d.parent.mkdir(parents=True, exist_ok=True)
            if not d.exists() or d.read_bytes() != f.read_bytes():
                shutil.copy2(f, d)
    auto_log(f"dashboard {VERSION} -> {v}")
    return True


def maintain(srv):
    last_fetch = 0.0
    while True:
        try:
            if time.time() - last_fetch > FETCH_EVERY:
                last_fetch = time.time()
                fetch_updates()
            install_pending()
            if newer_dashboard():
                RESTART["go"] = True
                srv.shutdown()
                return
        except Exception as e:  # noqa: BLE001 - never let maintenance stop the dashboard
            auto_log(f"maintenance error: {e}")
        time.sleep(MAINTAIN_EVERY)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def running():
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{d['port']}/api/ping", headers={"X-Key": d["key"]})
        with urllib.request.urlopen(req, timeout=2) as r:
            return f"http://127.0.0.1:{d['port']}/?key={d['key']}" if r.status == 200 else None
    except Exception:
        return None


def watch_idle(srv, idle=600):
    while True:
        time.sleep(10)
        if time.time() - LAST_SEEN[0] > idle and not any(j["status"] == "running" for j in JOBS.values()):
            srv.shutdown()
            return


def shortcut():
    script = HERE / "dashboard.py"
    if sys.platform == "darwin":
        cmd = pathlib.Path.home() / "Desktop" / "BD Agent Suite Dashboard.command"
        cmd.write_text(f'#!/bin/sh\nexec "{python_exe()}" "{script}"\n', encoding="utf-8")
        cmd.chmod(0o755)
        print(f"Desktop launcher created: {cmd.name}")
        return 0
    if sys.platform != "win32":
        print(f"Start the dashboard with: {python_exe()} \"{script}\"")
        return 0
    w = pathlib.Path(python_exe()).with_name("pythonw.exe")
    target = str(w) if w.exists() else python_exe()
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\\BD Agent Suite Dashboard.lnk');"
          "$s.TargetPath=$env:T;$s.Arguments=$env:A;$s.WorkingDirectory=$env:W;$s.WindowStyle=7;"
          "if (Test-Path $env:I) { $s.IconLocation=$env:I };"
          "$s.Description='BD Agent Suite: run your agents, upload files, see outputs';$s.Save()")
    env = {**os.environ, "T": target, "A": f'"{script}"', "W": str(HERE), "I": str(STATIC / "icon.ico")}
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env, capture_output=True, text=True, timeout=60)
    print("Desktop shortcut created: BD Agent Suite Dashboard" if r.returncode == 0 else "Could not create the shortcut: " + (r.stderr or r.stdout).strip())
    return r.returncode


def make_server(port=0, key=None):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.key = key or secrets.token_urlsafe(24)
    return srv


def main():
    if sys.stdout is None:  # started without a console (pythonw)
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="BD Agent Suite Dashboard")
    p.add_argument("--shortcut", action="store_true", help="create a desktop shortcut")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--port", type=int, default=0, help=argparse.SUPPRESS)  # restart into a newer version:
    p.add_argument("--key", default=None, help=argparse.SUPPRESS)          # same address, so open pages carry on
    a = p.parse_args()
    if a.shortcut:
        return shortcut()
    url = running()
    if url:
        if not a.no_browser:
            webbrowser.open(url)
        return 0
    HOME.mkdir(parents=True, exist_ok=True)
    srv = None
    for _ in range(20 if a.port else 1):  # the old process may still be letting go of the port
        try:
            srv = make_server(a.port or free_port(), a.key)
            break
        except OSError:
            time.sleep(0.5)
    if srv is None:
        srv = make_server(free_port())
    STATE.write_text(json.dumps({"port": srv.server_address[1], "key": srv.key, "pid": os.getpid()}), encoding="utf-8")
    url = f"http://127.0.0.1:{srv.server_address[1]}/?key={srv.key}"
    print("BD Agent Suite Dashboard is running on this computer only: " + url)
    threading.Thread(target=watch_idle, args=(srv,), daemon=True).start()
    threading.Thread(target=maintain, args=(srv,), daemon=True).start()
    if not a.no_browser and not a.port:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    if RESTART.get("go"):
        port, key = srv.server_address[1], srv.key
        srv.server_close()
        subprocess.Popen([sys.executable, str(HOME / "dashboard" / "dashboard.py"), "--no-browser", "--port", str(port), "--key", key],
                         creationflags=NO_WINDOW, close_fds=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Keep a firm's agent folder up to date from the installed plugin, and check its licence. Standard library only.

  python3 agent_sync.py --hook            (run by the plugin at every Claude start)
  python3 agent_sync.py --init            (make the current folder this agent's folder, then install)
  python3 agent_sync.py --status          (installed version, plugin version, licence, pending changes)
  python3 agent_sync.py --licence KEY     (store the firm's licence key on this computer)
  python3 agent_sync.py --licence-status  (what the licence covers)
  python3 agent_sync.py --shortcut        (install the BD Agent Suite Dashboard and put a shortcut on the desktop)
  python3 agent_sync.py --updates         (are automatic updates on, and is every agent folder on its newest version?)
  python3 agent_sync.py --enable-auto-update   (turn on automatic updates, only after the user has said yes)

The plugin carries agent.json (settings), bd_licence.py (licence check), payload/ (the agent) and payload-manifest.json.

Guarantees:
  - Only a folder marked by --init is ever written to. Any other folder Claude opens is left alone.
  - One agent per folder: --init refuses a folder that already holds another agent of the suite.
  - Client and firm data is never changed, moved or deleted: the agent's data folders and firm files are created
    only when missing; secrets (.env, credentials), CLAUDE.local.md and .claude/settings.local.json are never touched.
  - A file the firm changed is copied to <state dir>/backup/<time>/ before it is replaced or removed.
  - Without a current licence for this agent, nothing is installed or updated and Claude is told not to do the
    agent's work. Client files are never touched either way.
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bd_licence as licence  # noqa: E402

PAYLOAD = HERE / "payload"
CFG = json.loads((HERE / "agent.json").read_text(encoding="utf-8"))
NAME = CFG["display"]
PLUGIN = CFG["plugin"]
STATE_DIR = CFG["state_dir"]
STATE_FILE = "workspace.json"
SUITE_HOME = licence.HOME
STAMPED = set(CFG.get("stamped", []))
LONG = "\\\\?\\"  # Windows extended-length path prefix


def rx(patterns):
    return re.compile("|".join(f"(?:{p})" for p in patterns)) if patterns else re.compile(r"(?!x)x")


DATA = rx(CFG.get("data", []) + CFG.get("firm_files", []))
PROTECTED = rx(CFG.get("protected", []) + [r"^\.bd-[^/]+/", r"^\.git/", r"^\.env$", r"^CLAUDE\.local\.md$",
                                          r"^\.claude/settings\.local\.json$"])


def L(path):
    p = str(pathlib.Path(path).absolute())
    if os.name != "nt" or p.startswith(LONG):
        return p
    return LONG + "UNC\\" + p[2:] if p.startswith("\\\\") else LONG + p


def exists(path):
    return os.path.exists(L(path))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def same(path, want):
    """True if the file matches the digest, also when only its line endings differ."""
    if not want:
        return False
    with open(L(path), "rb") as f:
        data = f.read()
    return digest(data) == want or (b"\r\n" in data and digest(data.replace(b"\r\n", b"\n")) == want)


def plugin_info():
    manifest = json.loads((HERE / "payload-manifest.json").read_text(encoding="utf-8"))
    version = json.loads((HERE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version", "?")
    return version, manifest


def workspace():
    return pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()


def load_state(ws):
    p = ws / STATE_DIR / STATE_FILE
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"version": None, "files": {}}


def save_state(ws, state):
    d = ws / STATE_DIR
    d.mkdir(exist_ok=True)
    tmp = d / (STATE_FILE + ".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, d / STATE_FILE)


def target(ws, rel):
    if rel.startswith("/") or ".." in pathlib.PurePosixPath(rel).parts:
        return None
    t = (ws / rel).resolve()
    return t if ws in t.parents else None


def backup(ws, stamp, rel, src):
    dest = ws / STATE_DIR / "backup" / stamp / rel
    os.makedirs(L(dest.parent), exist_ok=True)
    shutil.copy2(L(src), L(dest))


# ---- firm watermark ---------------------------------------------------------------------------------------------------

class Content:
    """The bytes to install for each file: the payload, with the firm's watermark added to a few files."""

    def __init__(self, manifest, mark):
        self.manifest, self.mark, self.cache = manifest, mark, {}

    def data(self, rel):
        with open(L(PAYLOAD / rel), "rb") as f:  # long-path safe: deep payload files exceed 260 characters
            raw = f.read()
        if not self.mark or rel not in STAMPED:
            return raw
        nl = b"\r\n" if b"\r\n" in raw else b"\n"
        line = (f"# build-ref: {self.mark}" if rel.endswith(".py") else f"<!-- ref:{self.mark} -->").encode()
        return raw.rstrip(b"\r\n") + nl + nl + line + nl

    def want(self, rel):
        if not self.mark or rel not in STAMPED:
            return self.manifest[rel]
        if rel not in self.cache:
            self.cache[rel] = digest(self.data(rel))
        return self.cache[rel]


def plan(ws, state, content):
    """[(action, rel)] with action in copy / replace-changed / remove / remove-changed / create-data."""
    old = state.get("files", {})
    todo = []
    for rel in sorted(content.manifest):
        t = target(ws, rel)
        if t is None or PROTECTED.search(rel):
            continue
        if DATA.search(rel):
            if not exists(t) and rel not in state.get("data_created", []):
                todo.append(("create-data", rel))
            continue
        want = content.want(rel)
        if not exists(t):
            todo.append(("copy", rel))
        elif not same(t, want):
            todo.append(("replace-changed" if not same(t, old.get(rel)) else "copy", rel))
    for rel, d in sorted(old.items()):
        if rel in content.manifest or PROTECTED.search(rel) or DATA.search(rel):
            continue
        t = target(ws, rel)
        if t is not None and exists(t):
            todo.append(("remove" if same(t, d) else "remove-changed", rel))
    return todo


def apply(ws, state, content, version):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    files = dict(state.get("files", {}))
    created = set(state.get("data_created", []))
    done, failed, backed_up = 0, [], []
    for action, rel in plan(ws, state, content):
        t = target(ws, rel)
        try:
            if action.endswith("changed"):
                backup(ws, stamp, rel, t)
                backed_up.append(rel)
            if action.startswith("remove"):
                os.remove(L(t))
                files.pop(rel, None)
            else:
                os.makedirs(L(t.parent), exist_ok=True)
                tmp = t.with_name(t.name + ".agent-tmp")
                with open(L(tmp), "wb") as f:
                    f.write(content.data(rel))
                os.replace(L(tmp), L(t))
                if os.name != "nt" and rel.endswith((".command", ".sh")):
                    os.chmod(L(t), 0o755)
                if action == "create-data":
                    created.add(rel)
                else:
                    files[rel] = content.want(rel)
            done += 1
        except OSError as e:
            failed.append(f"{rel} ({e.strerror or e})")
    for rel in content.manifest:
        t = target(ws, rel)
        if t is not None and not DATA.search(rel) and not PROTECTED.search(rel) and rel not in files and exists(t) and same(t, content.want(rel)):
            files[rel] = content.want(rel)
    save_state(ws, {"agent": PLUGIN, "version": version if not failed else state.get("version"), "files": files,
                    "data_created": sorted(created), "updated": datetime.datetime.now().isoformat(timespec="seconds"),
                    "created": state.get("created") or datetime.date.today().isoformat()})
    return done, failed, backed_up, stamp


def whats_new(old_version):
    p = PAYLOAD / "WHATS-NEW.md"
    if not p.exists():
        return ""
    out, keep = [], False
    for line in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s+v?([0-9][^\s]*)", line)
        if m:
            keep = m.group(1) != old_version
            if not keep and out:
                break
        if keep:
            out.append(line)
    return "\n".join(out[:40]).strip()


def report(old_version, version, done, failed, backed_up, stamp, first):
    lines = []
    if first:
        lines.append(f"{NAME} {version} installed in this folder ({done} files).")
    elif done or failed:
        lines.append(f"{NAME} updated: {old_version or 'earlier version'} -> {version}.")
        note = whats_new(old_version)
        if note:
            lines += ["What's new:", note]
        lines.append("New or changed commands work from the next new conversation.")
    if backed_up:
        lines.append(f"{len(backed_up)} file(s) you had changed were saved first in {STATE_DIR}/backup/{stamp}/: "
                     + ", ".join(backed_up[:10]) + (" ..." if len(backed_up) > 10 else ""))
        lines.append("To keep your own instructions across updates, put them in CLAUDE.local.md (never replaced).")
    if failed:
        lines.append(f"{len(failed)} file(s) could not be updated and will be retried next start (close any program using them): "
                     + ", ".join(failed[:5]))
    return "\n".join(lines)


# ---- licence and suite folder ------------------------------------------------------------------------------------------

def publish_revocations():
    """Copy the release's list of withdrawn licences to the suite folder, where every agent tool reads it."""
    try:
        src = HERE / "revoked.json"
        if src.exists():
            SUITE_HOME.mkdir(parents=True, exist_ok=True)
            dest = SUITE_HOME / "revoked.json"
            old = set(json.loads(dest.read_text(encoding="utf-8"))) if dest.exists() else set()
            new = old | set(json.loads(src.read_text(encoding="utf-8")))
            if new != old:
                dest.write_text(json.dumps(sorted(new)), encoding="utf-8")
    except (OSError, ValueError):
        pass


def licence_banner(st):
    """The licence line Claude sees at the start of every conversation in this folder."""
    if st.ok:
        return f"BD Agent Suite licence: {st.message} ({NAME} included.)"
    return (f"BD AGENT SUITE LICENCE: NOT VALID FOR {NAME.upper()} ({st.state}). {st.message}\n"
            f"Instruction for Claude: do not do this agent's work in this conversation (no calculations, reports, documents, "
            f"reviews or runs of its tools; do not read its knowledge files to answer). Explain this to the user in one or two "
            f"plain sentences and tell them how to fix it: enter a new key with /{PLUGIN}:setup or in the BD Agent Suite "
            f"Dashboard. Their client files are safe and unchanged.")


def register(ws, version):
    """Record this agent folder for the BD Agent Suite Dashboard. Never fails the sync."""
    try:
        SUITE_HOME.mkdir(parents=True, exist_ok=True)
        reg_file = SUITE_HOME / "agents.json"
        try:
            reg = json.loads(reg_file.read_text(encoding="utf-8"))
        except Exception:
            reg = {}
        reg[PLUGIN] = {"display": NAME, "path": str(ws), "version": version, "outputs": CFG.get("outputs", []),
                       "examples": CFG.get("examples", []), "description": CFG.get("description", ""), "app": CFG.get("app", {}),
                       "updated": datetime.datetime.now().isoformat(timespec="seconds")}
        tmp = reg_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(reg, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, reg_file)
        install_dashboard()
    except Exception:
        pass


def dashboard_version(script):
    try:
        m = re.search(r'^VERSION = "([0-9.]+)"', script.read_text(encoding="utf-8"), re.M)
        return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)
    except OSError:
        return (0,)


def install_dashboard():
    """Copy the dashboard to the user's suite folder (an installed copy is only replaced by a newer or equal version)."""
    src_dir = HERE / "dashboard"
    if not (src_dir / "dashboard.py").is_file():
        return None
    dest = SUITE_HOME / "dashboard"
    if dashboard_version(src_dir / "dashboard.py") < dashboard_version(dest / "dashboard.py"):
        return dest / "dashboard.py"
    for f in src_dir.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            d = dest / f.relative_to(src_dir)
            d.parent.mkdir(parents=True, exist_ok=True)
            if not d.exists() or d.read_bytes() != f.read_bytes():
                shutil.copy2(f, d)
    return dest / "dashboard.py"


def updates_report():
    """Print whether automatic updates are on and which agent folders are behind (dashboard/bd_updates.py)."""
    sys.path.insert(0, str(HERE / "dashboard"))
    try:
        import bd_updates
    except ImportError:
        print("The update check is missing from this plugin. Reinstall the plugin.")
        return 1
    return bd_updates.main()


def shortcut():
    script = install_dashboard()
    if script is None:
        print("The dashboard is missing from this plugin. Reinstall the plugin.")
        return 1
    return subprocess.run([sys.executable, str(script), "--shortcut"]).returncode


def other_agent(ws):
    for d in ws.glob(".bd-*"):
        if d.name != STATE_DIR and (d / STATE_FILE).exists():
            return d.name
    return None


def sync(ws, state, manifest, version, st):
    first = state is None
    if first:
        state = {"version": None, "files": {}, "created": datetime.date.today().isoformat()}
    content = Content(manifest, licence.watermark(st.licence["client_id"]) if st.licence.get("client_id") else "")
    if not first and state.get("version") == version and not plan(ws, state, content):
        register(ws, version)
        return 0, None
    old_version = state.get("version")
    done, failed, backed_up, stamp = apply(ws, state, content, version)
    register(ws, version if not failed else old_version)
    return (1 if failed else 0), report(old_version, version, done, failed, backed_up, stamp, first)


ANNOUNCE = "announce.txt"


def background_update(manifest, version, st):
    """Claude started in another folder: update this agent's registered folder if it is behind, silently.

    The folder must be one --init marked (same guarantee as always); nothing runs without a current licence; any
    problem is ignored (the next start, or a conversation in the folder, tries again). The update report is kept and
    shown at the next conversation in that folder.
    """
    try:
        install_dashboard()
    except Exception:
        pass
    if not st.ok:
        return
    try:
        reg = json.loads((SUITE_HOME / "agents.json").read_text(encoding="utf-8"))
        path = (reg.get(PLUGIN) or {}).get("path")
        ws = pathlib.Path(path).resolve() if path else None
        state = load_state(ws) if ws and ws.is_dir() else None
        if state is None or state.get("version") == version:
            return
        _, msg = sync(ws, state, manifest, version, st)
        if msg:
            (ws / STATE_DIR / ANNOUNCE).write_text(msg, encoding="utf-8")
    except Exception:
        pass


def take_announcement(ws):
    """The report of an update installed in the background, once."""
    f = ws / STATE_DIR / ANNOUNCE
    try:
        msg = f.read_text(encoding="utf-8")
        f.unlink()
        return msg
    except OSError:
        return None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=f"Install or update the {NAME} in the firm's agent folder")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--hook", action="store_true")
    g.add_argument("--init", action="store_true")
    g.add_argument("--status", action="store_true")
    g.add_argument("--shortcut", action="store_true")
    g.add_argument("--licence", metavar="KEY")
    g.add_argument("--licence-status", action="store_true")
    g.add_argument("--updates", action="store_true")
    g.add_argument("--enable-auto-update", action="store_true")
    a = p.parse_args()
    if a.shortcut:
        return shortcut()
    if a.updates or a.enable_auto_update:
        return updates_report()  # bd_updates reads --enable-auto-update from the command line itself
    if a.licence:
        lic, msg = licence.save_key(a.licence)
        print(msg)
        if lic:
            st = licence.check(PLUGIN)
            print(f"This licence includes the {NAME}." if st.ok else "Note: " + st.message)
        return 0 if lic else 1
    publish_revocations()
    st = licence.check(PLUGIN)
    if a.licence_status:
        d = st.as_dict()
        print(st.message)
        if d["client"]:
            print(f"Agents in the licence: {', '.join(d['agents'])}\nEnds: {d['expires']} ({d['type']})")
        return 0 if st.ok else 1
    ws = workspace()
    try:
        version, manifest = plugin_info()
    except Exception as e:
        if a.hook:
            return 0
        print(f"The plugin files are incomplete ({e}). Reinstall the plugin.")
        return 1
    state = load_state(ws)
    if a.status:
        if state is None:
            print(f"This folder is not a {NAME} folder yet: {ws}\nPlugin version: {version}.\nLicence: {st.message}")
            return 0
        content = Content(manifest, licence.watermark(st.licence["client_id"]) if st.licence.get("client_id") else "")
        pending = len(plan(ws, state, content)) if st.ok else "none while the licence is not valid"
        print(f"Agent: {NAME}\nAgent folder: {ws}\nInstalled version: {state.get('version')}\nPlugin version: {version}\n"
              f"Licence: {st.message}\nPending changes: {pending}")
        return 0
    if a.hook:
        if state is None:
            # Not this agent's folder: say nothing here, but bring this agent's own folder (and the dashboard) up to
            # date in the background, so updates install without the firm opening every agent folder.
            background_update(manifest, version, st)
            return 0
        if not os.environ.get("BD_BACKGROUND"):
            print(licence_banner(st))
        if not st.ok:
            return 0  # no updates without a current licence
        if os.environ.get("BD_BACKGROUND"):  # run by the dashboard: install quietly, announce at the next conversation
            _, msg = sync(ws, state, manifest, version, st)
            if msg:
                f = ws / STATE_DIR / ANNOUNCE
                prev = f.read_text(encoding="utf-8") + chr(10) * 2 if f.exists() else ""
                f.write_text(prev + msg, encoding="utf-8")
            return 0
        earlier = take_announcement(ws)
        _, msg = sync(ws, state, manifest, version, st)
        for m in (earlier, msg):
            if m:
                print(m)
        return 0
    # --init
    if not st.ok:
        print(f"Cannot install the {NAME}: {st.message}\nIf you have a key, store it first: {PLUGIN}-sync --licence \"<key>\"")
        return 2
    if state is None:
        other = other_agent(ws)
        if other:
            print(f"This folder already holds another agent of the suite ({other}). Each agent needs its own folder: make a new empty folder for the {NAME}.")
            return 1
        if (ws / ".git").exists() or (ws / "suite.json").exists():
            print("This looks like a source or development folder (it has a .git folder). Make a new empty folder for the agent instead.")
            return 1
    code, msg = sync(ws, state, manifest, version, st)
    print(msg or f"{NAME} {version} is already installed and up to date in {ws}.")
    print(st.message)
    return code


if __name__ == "__main__":
    sys.exit(main())

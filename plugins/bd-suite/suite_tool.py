#!/usr/bin/env python3
"""BD Agent Suite installer: one licence key, every licensed agent installed in its own folder. Standard library only.

  bd-suite licence --set "<key>"         store the firm's licence key on this computer
  bd-suite licence                       what the licence covers
  bd-suite install --root "<folder>"     install every licensed agent in <folder>/<Agent name>/
        [--plugins]                       also install missing agent plugins (runs: claude plugin install <agent>@bd-agent-suite)
        [--libraries]                     also install each agent's Python libraries
  bd-suite status                        licence, and every agent folder on this computer
  bd-suite shortcut                      put the BD Agent Suite Dashboard on the desktop
  bd-suite updates                       are automatic updates on, and is every agent folder on its newest version?
  bd-suite updates --enable-auto-update  turn automatic updates on (only after the user has said yes)
"""
import argparse
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bd_licence as licence  # noqa: E402

SUITE = json.loads((HERE / "suite_agents.json").read_text(encoding="utf-8"))  # [{plugin, display, requirements}]
MARKETPLACE = SUITE["marketplace"]
PLUGINS_FILE = pathlib.Path(os.environ.get("CLAUDE_PLUGINS_FILE") or (pathlib.Path.home() / ".claude" / "plugins" / "installed_plugins.json"))


def installed_plugin(plugin):
    """Folder of the newest installed copy of an agent plugin, or None."""
    try:
        data = json.loads(PLUGINS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entries = data.get("plugins", {}).get(f"{plugin}@{MARKETPLACE}", [])
    paths = [pathlib.Path(e["installPath"]) for e in entries if e.get("installPath")]
    paths = [p for p in paths if (p / "agent_sync.py").exists()]
    return paths[-1] if paths else None


def cmd_licence(a):
    if a.set:
        lic, msg = licence.save_key(a.set)
        print(msg)
        if not lic:
            return 1
    st = licence.check()
    print(st.message)
    d = st.as_dict()
    if d["client"]:
        names = {x["plugin"]: x["display"] for x in SUITE["agents"]}
        print("Agents in the licence: " + ", ".join(names.get(p, p) for p in d["agents"]))
        print(f"Ends: {d['expires']} ({d['type']})")
    return 0 if st.ok else 1


def run(cmd, cwd=None, env=None):
    print("  $ " + " ".join(cmd))
    r = subprocess.run(cmd, cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace", capture_output=True)
    out = (r.stdout + r.stderr).strip()
    if out:
        print("    " + out.replace("\n", "\n    ")[-2500:])
    return r.returncode


def cmd_install(a):
    st = licence.check()
    if not st.ok:
        print(f"Cannot install: {st.message}\nStore the key first: bd-suite licence --set \"<key>\"")
        return 2
    root = pathlib.Path(a.root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    wanted = [x for x in SUITE["agents"] if x["plugin"] in st.licence.get("agents", [])]
    print(f"Licence: {st.message}\nInstalling {len(wanted)} agent(s) in {root}\n")
    problems = []
    claude = shutil.which("claude")
    for ag in wanted:
        print(f"== {ag['display']}")
        plugin_dir = installed_plugin(ag["plugin"])
        if plugin_dir is None and a.plugins:
            if not claude:
                problems.append(f"{ag['display']}: the 'claude' command is not available; install the plugin from the Claude app (Customize > Plugins).")
                continue
            run([claude, "plugin", "install", f"{ag['plugin']}@{MARKETPLACE}"])
            plugin_dir = installed_plugin(ag["plugin"])
        if plugin_dir is None:
            problems.append(f"{ag['display']}: its plugin is not installed. Install '{ag['plugin']}' from the {MARKETPLACE} marketplace, then run this again.")
            continue
        folder = root / ag["display"]
        folder.mkdir(exist_ok=True)
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(folder)}
        if run([sys.executable, str(plugin_dir / "agent_sync.py"), "--init"], env=env) != 0:
            problems.append(f"{ag['display']}: install failed (see above).")
            continue
        if a.libraries and ag.get("requirements"):
            cmd = [sys.executable if c in ("python3", "python") else c for c in shlex.split(ag["requirements"])]
            if run(cmd, cwd=folder) != 0:
                problems.append(f"{ag['display']}: libraries did not install (see above).")
        print()
    not_licensed = [x["display"] for x in SUITE["agents"] if x not in wanted]
    if not_licensed:
        print("Not in this licence (not installed): " + ", ".join(not_licensed))
    if problems:
        print("\nTo finish:\n- " + "\n- ".join(problems))
        return 1
    print("\nDone. Open each agent's folder in Claude (Code tab) to work with it, or use the BD Agent Suite Dashboard.")
    return 0


def cmd_status(a):
    st = licence.check()
    print("Licence: " + st.message)
    try:
        reg = json.loads((licence.HOME / "agents.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        reg = {}
    for ag in SUITE["agents"]:
        r = reg.get(ag["plugin"])
        lic = "licensed" if licence.check(ag["plugin"]).ok else "not licensed"
        where = f"{r['path']} (v{r.get('version')})" if r and pathlib.Path(r["path"]).is_dir() else "not installed"
        print(f"- {ag['display']}: {lic}; {where}")
    return 0


def cmd_shortcut(a):
    script = HERE / "dashboard" / "dashboard.py"
    dest = licence.HOME / "dashboard"
    for f in (HERE / "dashboard").rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            d = dest / f.relative_to(HERE / "dashboard")
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, d)
    return subprocess.run([sys.executable, str(dest / "dashboard.py"), "--shortcut"]).returncode if script.exists() else 1


def cmd_updates(a):
    sys.path.insert(0, str(HERE / "dashboard"))
    try:
        import bd_updates
    except ImportError:
        print("The update check is missing from this plugin. Reinstall the BD Agent Suite plugin.")
        return 1
    return bd_updates.main()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="bd-suite", description="BD Agent Suite installer")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("licence"); s.add_argument("--set", metavar="KEY"); s.set_defaults(fn=cmd_licence)
    s = sub.add_parser("install"); s.add_argument("--root", required=True); s.add_argument("--plugins", action="store_true")
    s.add_argument("--libraries", action="store_true"); s.set_defaults(fn=cmd_install)
    s = sub.add_parser("status"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("shortcut"); s.set_defaults(fn=cmd_shortcut)
    s = sub.add_parser("updates"); s.add_argument("--enable-auto-update", action="store_true"); s.set_defaults(fn=cmd_updates)
    a = p.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())

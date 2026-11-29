#!/usr/bin/env python3
"""Are this computer's BD agents up to date? Standard library only; reads Claude's plugin records, writes nothing.

  python3 bd_updates.py             one line per agent and whether automatic updates are on
  python3 bd_updates.py --json      the same as JSON
  python3 bd_updates.py --enable-auto-update   turn automatic updates on (only after the user has said yes)

Three versions per agent:
  folder      what the agent folder runs (the plugin installs it there when a conversation starts in that folder)
  downloaded  the plugin version Claude has installed (~/.claude/plugins/installed_plugins.json)
  available   the newest version in Claude's copy of the marketplace on this computer (refreshed by auto-update or
              by "Update marketplace"); newer releases on GitHub are only seen after that refresh
Automatic updates: the marketplace's "autoUpdate" flag in ~/.claude/plugins/known_marketplaces.json.

These are Claude's own files, not a documented format: anything missing or unreadable is reported as unknown (None),
never as a problem. Tests point CLAUDE_PLUGINS_DIR at a folder holding both files.
"""
import json
import os
import pathlib
import re
import sys

MARKETPLACE = "bd-agent-suite"
AGENTS = [("bd-tax-agent", "BD Tax Agent"), ("bd-audit-prep-agent", "BD Audit Prep Agent"),
          ("bd-business-review-agent", "BD Business Plan Review Agent")]
SUITE_HOME = pathlib.Path(os.environ.get("BD_SUITE_HOME") or (pathlib.Path.home() / ".bd-agent-suite"))

TURN_ON = ("In the Claude app open Customize > Plugins > Marketplaces, select bd-agent-suite and turn on Auto-update "
           "(or type /plugin in the Code tab: Marketplaces > bd-agent-suite > Enable auto-update).")
UPDATE_NOW = ("In the Claude app open Customize > Plugins > Marketplaces, select bd-agent-suite, click Update marketplace, "
              "then Update next to each agent under Installed plugins, and restart Claude.")
INSTALL_NOW = "Open the agent's folder in the Claude app (Code tab) and start a new conversation: the update installs there."


def plugins_dir():
    if os.environ.get("CLAUDE_PLUGINS_DIR"):
        return pathlib.Path(os.environ["CLAUDE_PLUGINS_DIR"])
    base = os.environ.get("CLAUDE_CONFIG_DIR") or (pathlib.Path.home() / ".claude")
    return pathlib.Path(base) / "plugins"


def vkey(v):
    """'1.4.1' -> (1, 4, 1); None or junk -> None."""
    if not isinstance(v, str) or not re.fullmatch(r"\d+(\.\d+)*", v.strip()):
        return None
    return tuple(int(x) for x in v.strip().split("."))


def newer(a, b):
    """True when version a is newer than version b (False when either is unknown)."""
    ka, kb = vkey(a), vkey(b)
    return bool(ka and kb and ka > kb)


def _json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def marketplace_entry():
    data = _json(plugins_dir() / "known_marketplaces.json")
    entry = data.get(MARKETPLACE) if isinstance(data, dict) else None
    return entry if isinstance(entry, dict) else None


def downloaded_version(plugin):
    data = _json(plugins_dir() / "installed_plugins.json")
    entries = (data or {}).get("plugins", {}).get(f"{plugin}@{MARKETPLACE}") if isinstance(data, dict) else None
    if isinstance(entries, dict):
        entries = [entries]
    versions = [e.get("version") for e in entries or [] if isinstance(e, dict) and vkey(e.get("version"))]
    return max(versions, key=vkey) if versions else None


def install_path(plugin):
    """Folder of the newest downloaded copy of a plugin (Claude's plugin cache), or None."""
    data = _json(plugins_dir() / "installed_plugins.json")
    entries = (data or {}).get("plugins", {}).get(f"{plugin}@{MARKETPLACE}") if isinstance(data, dict) else None
    if isinstance(entries, dict):
        entries = [entries]
    best = None
    for e in entries or []:
        if isinstance(e, dict) and vkey(e.get("version")) and e.get("installPath") and pathlib.Path(e["installPath"]).is_dir():
            if best is None or vkey(e["version"]) > vkey(best["version"]):
                best = e
    return pathlib.Path(best["installPath"]) if best else None


def dashboard_version_of(script):
    try:
        m = re.search(r'^VERSION = "([0-9.]+)"', pathlib.Path(script).read_text(encoding="utf-8"), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def newest_dashboard():
    """(version, folder) of the newest dashboard among the downloaded BD plugins, or (None, None)."""
    best = (None, None)
    for plugin in ["bd-suite"] + [p for p, _ in AGENTS]:
        root = install_path(plugin)
        d = root / "dashboard" if root else None
        v = dashboard_version_of(d / "dashboard.py") if d else None
        if v and (best[0] is None or vkey(v) > vkey(best[0])):
            best = (v, d)
    return best


def available_version(plugin, entry):
    loc = entry.get("installLocation") if entry else None
    if not loc:
        return None
    data = _json(pathlib.Path(loc) / "plugins" / plugin / ".claude-plugin" / "plugin.json")
    v = data.get("version") if isinstance(data, dict) else None
    return v if vkey(v) else None


def folder_version(path, plugin):
    """Version the agent folder runs, from its .bd-*/workspace.json."""
    for d in pathlib.Path(path).glob(".bd-*"):
        data = _json(d / "workspace.json")
        if isinstance(data, dict) and data.get("agent", plugin) == plugin and vkey(data.get("version")):
            return data["version"]
    return None


def status(registry=None):
    """{'auto_update': True/False/None, 'checked': ISO time or None, 'agents': {plugin: {...}}, 'actions': [...]}."""
    if registry is None:
        registry = _json(SUITE_HOME / "agents.json") or {}
    entry = marketplace_entry()
    auto = None if entry is None else bool(entry.get("autoUpdate"))
    agents, actions = {}, []
    for plugin, display in AGENTS:
        r = registry.get(plugin) if isinstance(registry, dict) else None
        installed = bool(r and pathlib.Path(r.get("path", "")).is_dir())
        folder = (folder_version(r["path"], plugin) or r.get("version")) if installed else None
        down, avail = downloaded_version(plugin), available_version(plugin, entry)
        state = "not_installed"
        if installed:
            if newer(avail, down):
                state = "update_available"     # a newer plugin is in the marketplace copy, not yet downloaded
            elif newer(down, folder):
                state = "not_installed_yet"    # downloaded, waiting for a conversation in the agent's folder
            elif vkey(folder):
                state = "up_to_date"
            else:
                state = "unknown"
        agents[plugin] = {"display": display, "installed": installed, "folder": folder, "downloaded": down,
                          "available": avail, "state": state}
        if state == "update_available":
            actions.append(f"{display}: version {avail} is available (this computer has {down}). {UPDATE_NOW}")
        elif state == "not_installed_yet":
            actions.append(f"{display}: version {down} is downloaded but its folder still runs {folder}. {INSTALL_NOW}")
    checked = entry.get("lastUpdated") if entry else None
    days = days_since(checked)
    stale = days is not None and days > STALE_DAYS
    if stale:
        actions.insert(0, f"Claude last checked for new agent versions {days} days ago, so newer releases may exist. "
                          f"{UPDATE_NOW}")
    if auto is False:
        actions.insert(0, f"Automatic updates are off. {TURN_ON}")
    return {"auto_update": auto, "checked": checked, "checked_days_ago": days, "stale": stale, "agents": agents,
            "actions": actions}


STALE_DAYS = 14


def days_since(iso):
    """Whole days since an ISO timestamp such as '2026-11-13T04:07:03.711Z'; None if unreadable."""
    import datetime
    try:
        t = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return max(0, (datetime.datetime.now(datetime.timezone.utc) - t).days)


def enable_auto_update():
    """Turn on automatic updates for this marketplace, the way the Claude app's toggle does. (ok, message).

    Only run when the user has said yes. Changes one flag in Claude's known_marketplaces.json, nothing else: the file
    is copied to known_marketplaces.json.bd-backup first, written atomically, and read back to confirm. If Claude's
    file is missing or not in the expected shape, nothing is written and the user is given the click-through steps.
    """
    path = plugins_dir() / "known_marketplaces.json"
    data = _json(path)
    if not isinstance(data, dict) or not isinstance(data.get(MARKETPLACE), dict):
        return False, (f"Could not find Claude's record of the {MARKETPLACE} marketplace on this computer, so nothing "
                       f"was changed. {TURN_ON}")
    if data[MARKETPLACE].get("autoUpdate") is True:
        return True, "Automatic updates were already on."
    try:
        raw = path.read_bytes()
        (path.parent / (path.name + ".bd-backup")).write_bytes(raw)
        data[MARKETPLACE]["autoUpdate"] = True
        tmp = path.parent / (path.name + ".bd-tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        return False, f"Could not change Claude's settings ({e.strerror or e}). Nothing was changed. {TURN_ON}"
    check = marketplace_entry()
    if not (check and check.get("autoUpdate") is True):
        return False, f"The change did not stick. {TURN_ON}"
    return True, ("Automatic updates are now on. Restart the Claude app, then check Customize > Plugins > Marketplaces > "
                  f"{MARKETPLACE}: Auto-update should show as on. If it does not, turn it on there.")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--enable-auto-update" in sys.argv[1:]:
        ok, msg = enable_auto_update()
        print(msg)
        return 0 if ok else 1
    st = status()
    if "--json" in sys.argv[1:]:
        print(json.dumps(st, indent=1))
        return 0
    auto = {True: "ON", False: "OFF", None: "unknown (Claude's plugin settings were not found on this computer)"}
    print(f"Automatic updates: {auto[st['auto_update']]}")
    for a in st["agents"].values():
        if not a["installed"]:
            print(f"- {a['display']}: not installed on this computer")
            continue
        label = {"up_to_date": "up to date", "update_available": "UPDATE AVAILABLE",
                 "not_installed_yet": "UPDATE DOWNLOADED, NOT INSTALLED YET", "unknown": "version unknown"}[a["state"]]
        print(f"- {a['display']}: {label} (folder {a['folder'] or '?'}, downloaded {a['downloaded'] or '?'}, "
              f"available {a['available'] or '?'})")
    if st["actions"]:
        print("\nTo do:\n- " + "\n- ".join(st["actions"]))
    else:
        print("\nNothing to do.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

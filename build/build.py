#!/usr/bin/env python3
"""Build one agent plugin (or all) of the BD Agent Suite from its source folder.

  python build/build.py bd-tax-agent          build one
  python build/build.py --all                 build every agent in build/agents.json
  python build/build.py bd-tax-agent --check  show what would ship, write nothing
  python build/build.py bd-suite              refresh only the hub (also done after every agent build)

For each agent it:
  1. takes the files committed in the source repo, as committed at HEAD (git ls-files + git cat-file), so local client
     files, caches, secrets and working-copy line-ending changes never ship;
  2. drops the agent's `exclude` patterns (publisher-only tools, internal research notes);
  3. applies `replace`, `strip_sections` and `append` edits, then copies the plugin's own `overrides/` on top;
  4. writes plugins/<agent>/payload/ and payload-manifest.json (sha256 per file);
  5. copies the shared code (agent_sync.py, bd_licence.py, dashboard/) and writes bin/<agent>-sync;
  6. inserts the licence check (bd_licence.require) into every file matching the agent's `licence_check` globs.

The source folder is only read, never changed. Refuses to build if the source has uncommitted changes to files that
ship (pass --allow-dirty to override while testing).
"""
import argparse
import fnmatch
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "build" / "agents.json").read_text(encoding="utf-8"))
SHARED = ROOT / "shared"

BIN = """#!/bin/sh
# Install or update the {display} in the current folder. See agent_sync.py.
HERE="$(dirname "$0")/.."
if command -v python3 >/dev/null 2>&1 && python3 -c "" >/dev/null 2>&1; then exec python3 "$HERE/agent_sync.py" "$@"; fi
exec python "$HERE/agent_sync.py" "$@"
"""


def L(path):
    """Windows extended-length path, so payload files deeper than 260 characters can be written and removed."""
    import os
    s = str(pathlib.Path(path).absolute())
    if os.name != "nt" or s.startswith("\\\\?\\"):
        return s
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


def git_files(src):
    out = subprocess.run(["git", "-C", str(src), "ls-files", "-z"], capture_output=True, check=True).stdout
    return [f for f in out.decode("utf-8").split("\0") if f]


def committed(src, files):
    """{path: bytes} of each file as committed at HEAD (one git cat-file process for all files)."""
    proc = subprocess.run(["git", "-C", str(src), "cat-file", "--batch"], capture_output=True, check=True,
                          input="".join(f"HEAD:{f}\n" for f in files).encode("utf-8"))
    out, i, blobs = proc.stdout, 0, {}
    for f in files:
        end = out.index(b"\n", i)
        header = out[i:end].split()
        i = end + 1
        if len(header) < 3 or header[1] != b"blob":      # missing, or a submodule / symlink entry: skip
            continue
        size = int(header[2])
        blobs[f] = out[i:i + size]
        i += size + 1                                     # the blob is followed by one newline
    return blobs


def dirty(src, files):
    out = subprocess.run(["git", "-C", str(src), "status", "--porcelain", "-z"], capture_output=True, check=True).stdout
    changed = [e[3:] for e in out.decode("utf-8").split("\0") if e and e[:2] != "??"]
    return [f for f in changed if f in files]


def strip_section(text, heading):
    """Remove a '## heading' section up to the next heading of the same level."""
    lines, out, skip = text.splitlines(keepends=True), [], False
    for line in lines:
        if line.rstrip() == heading:
            skip = True
            continue
        if skip and line.startswith("## "):
            skip = False
        if not skip:
            out.append(line)
    if len(out) == len(lines):
        raise SystemExit(f"strip_sections: heading not found: {heading!r}")
    return "".join(out)


def transform(rel, data, acfg):
    # (old, new, required): rules named for this exact file must match, or the build stops (source text changed).
    rules = [(a, b, pat == rel) for pat, rs in acfg.get("replace", {}).items()
             if pat == "*" or fnmatch.fnmatch(rel, pat) for a, b in rs]
    strips = acfg.get("strip_sections", {}).get(rel, [])
    extra = acfg.get("append", {}).get(rel)
    if not (rules or strips or extra):
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    crlf = "\r\n" in text  # working copy checked out with Windows line endings: match rules in that form
    for a, b, required in rules:
        if crlf and "\n" in a and a not in text:
            a, b = a.replace("\n", "\r\n"), b.replace("\n", "\r\n")
        if required and a not in text:
            raise SystemExit(f"replace: text not found in {rel}: {a[:60]!r}")
        text = text.replace(a, b)
    for h in strips:
        text = strip_section(text, h)
    if extra:
        nl = "\r\n" if crlf else "\n"
        text = text.rstrip("\r\n") + nl + extra.replace("\n", nl)
    return text.encode("utf-8")


LICENCE_SNIPPET = """# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("{agent}")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---
"""


def inject_licence(text, agent):
    """Insert the licence check after the module docstring and any `from __future__` imports."""
    if "_bd_licence_check" in text:
        return text
    lines = text.splitlines(keepends=True)
    i = 1 if lines and lines[0].startswith("#!") else 0
    head = lines[i].lstrip() if i < len(lines) else ""
    for q in ('"""', "'''"):
        if head.startswith(q):
            if head.count(q) >= 2:
                i += 1
            else:
                i += 1
                while i < len(lines) and q not in lines[i]:
                    i += 1
                i += 1
            break
    while i < len(lines) and lines[i].startswith("from __future__"):
        i += 1
    return "".join(lines[:i]) + LICENCE_SNIPPET.format(agent=agent) + "\n" + "".join(lines[i:])


def build(name, check=False, allow_dirty=False):
    acfg = CFG["agents"][name]
    src = (ROOT / acfg["source"]).resolve()
    plugin = ROOT / "plugins" / name
    meta = json.loads((plugin / "agent.json").read_text(encoding="utf-8"))
    excl = re.compile("|".join(f"(?:{p})" for p in acfg.get("exclude", []))) if acfg.get("exclude") else None
    files = [f for f in git_files(src) if not (excl and excl.search(f))]
    d = dirty(src, files)
    if d and not allow_dirty:
        raise SystemExit(f"{src.name} has uncommitted changes to shipped files: {', '.join(d[:8])}. Commit first (or --allow-dirty).")
    content = {}
    blobs = committed(src, files)  # committed bytes, not the working copy (checkouts may rewrite line endings)
    for rel in files:
        if rel in blobs:
            content[rel] = transform(rel, blobs[rel], acfg)
            if any(fnmatch.fnmatch(rel, g) for g in acfg.get("licence_check", [])):
                content[rel] = inject_licence(content[rel].decode("utf-8"), name).encode("utf-8")
    over = plugin / "overrides"
    if over.is_dir():
        for p in sorted(over.rglob("*")):
            if p.is_file():
                content[p.relative_to(over).as_posix()] = p.read_bytes()
    for f in [ROOT / "plugins" / name / "WHATS-NEW.md", SHARED / "bd_licence.py"]:
        content[f.name] = f.read_bytes()
    if check:
        for rel in sorted(content):
            print(rel)
        print(f"\n{len(content)} files would ship ({sum(map(len, content.values())) // 1024} KB).")
        return
    payload = plugin / "payload"
    if payload.exists():
        shutil.rmtree(L(payload))
    manifest = {}
    for rel, data in sorted(content.items()):
        t = payload / rel
        pathlib.Path(L(t.parent)).mkdir(parents=True, exist_ok=True)
        pathlib.Path(L(t)).write_bytes(data)
        manifest[rel] = hashlib.sha256(data).hexdigest()
    (plugin / "payload-manifest.json").write_text(json.dumps(manifest, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    for f in ["agent_sync.py", "bd_licence.py"]:
        shutil.copy2(SHARED / f, plugin / f)
    if (plugin / "dashboard").exists():
        shutil.rmtree(plugin / "dashboard")
    shutil.copytree(SHARED / "dashboard", plugin / "dashboard", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(SHARED / "bd_licence.py", plugin / "dashboard" / "bd_licence.py")
    (plugin / "bin").mkdir(exist_ok=True)
    (plugin / "bin" / f"{name}-sync").write_text(BIN.format(display=meta["display"]), encoding="utf-8", newline="\n")
    if not (plugin / "revoked.json").exists():
        (plugin / "revoked.json").write_text("[]", encoding="utf-8")
    version = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    print(f"Built {name} {version}: {len(manifest)} files from {src.name} (commit {head(src)}).")


HUB = "bd-suite"


def build_hub():
    """Refresh the bd-suite hub: shared licence + dashboard code, and suite_agents.json from every agent plugin."""
    hub = ROOT / "plugins" / HUB
    agents = []
    for name in CFG["agents"]:
        meta_path = ROOT / "plugins" / name / "agent.json"
        if not (ROOT / "plugins" / name / "payload-manifest.json").exists():
            continue  # not built yet: firms could not install it
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        agents.append({"plugin": name, "display": meta["display"], "requirements": meta.get("requirements", "")})
    (hub / "suite_agents.json").write_text(json.dumps({"marketplace": "bd-agent-suite", "agents": agents}, indent=2) + "\n",
                                           encoding="utf-8")
    shutil.copy2(SHARED / "bd_licence.py", hub / "bd_licence.py")
    if (hub / "dashboard").exists():
        shutil.rmtree(hub / "dashboard")
    shutil.copytree(SHARED / "dashboard", hub / "dashboard", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(SHARED / "bd_licence.py", hub / "dashboard" / "bd_licence.py")
    version = json.loads((hub / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    print(f"Built {HUB} {version}: hub for {', '.join(a['plugin'] for a in agents)}.")


def head(src):
    return subprocess.run(["git", "-C", str(src), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("agent", nargs="?")
    p.add_argument("--all", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    names = list(CFG["agents"]) if a.all else [a.agent]
    if not names or names == [None]:
        p.error("name an agent, bd-suite, or pass --all")
    for n in names:
        if n != HUB:
            build(n, a.check, a.allow_dirty)
    if not a.check:
        build_hub()  # always: the hub carries the same dashboard and licence code as the agents


if __name__ == "__main__":
    sys.exit(main())

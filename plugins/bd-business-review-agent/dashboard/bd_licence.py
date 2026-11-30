"""BD Agent Suite licence check. Standard library only.

A licence key is  BD1.<payload>.<signature>  (base64url). The payload is JSON:
  {"v": 1, "id": "LIC-...", "client": "ABC & Co. Chartered Accountants", "client_id": "C-...", "agents": [...], "type": "trial|subscription",
   "issued": "YYYY-MM-DD", "expires": "YYYY-MM-DD"}
The signature is RSA (PKCS#1 v1.5, SHA-256) made with the publisher's private key; this file holds only the public key,
so a key cannot be created or changed here. The key is stored in ~/.bd-agent-suite/licence.key.

  check(agent) -> Status          used by the plugin, the dashboard and the agent's own tools
  require(agent)                  stops the program (exit code 3) when the licence does not cover the agent
"""
import base64
import datetime
import hashlib
import json
import os
import pathlib
import sys

PUBLIC_KEY = {"n": "aa773b63bfdf4fa5cdef8b368722dc7202effaeaaa46464f5cd201c253daac57b35db3796fa0990b77f7b00819c965f57aaebca75bece6701eacdef4bf0979362d09313c2c73cb4a9d05183e5e9ed5f403fa9d82fed84887c45587caf0355f9eae24cdbc07d97ba1b9c401ef97405dc4f67b69a5944a8172157e8c1efd9ef130a126ad0460d704560852bb2415f4fdd49bc5d0ae4862c0b430ac5dea1366c7d8aeca8700f713fee9148dc2b04a05a181dbea07efa3d069d36a8d71ade205aa24f086404a87fd06e07d0135a17f62134b93c1d8a767c4befc97d6ec5a888e2bc1d47ad330b54f220bdb762a76b245e7b398518ba720798b4259c5842091355525", "e": 65537}
EMBEDDED_REVOKED = []  # filled in at build time
PUBLISHER = "your BD Agent Suite provider"
GRACE_DAYS = 3
WARN_DAYS = 14
HOME = pathlib.Path(os.environ.get("BD_SUITE_HOME") or (pathlib.Path.home() / ".bd-agent-suite"))
KEY_FILE = HOME / "licence.key"
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")
_cache = {}


class Status:
    def __init__(self, ok, state, message, lic=None, days_left=None):
        self.ok, self.state, self.message, self.licence, self.days_left = ok, state, message, lic or {}, days_left

    def as_dict(self):
        lic = self.licence
        return {"ok": self.ok, "state": self.state, "message": self.message, "client": lic.get("client"),
                "agents": lic.get("agents", []), "expires": lic.get("expires"), "type": lic.get("type"),
                "id": lic.get("id"), "days_left": self.days_left}


def _b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _verify(data, sig):
    n, e = int(PUBLIC_KEY["n"], 16), PUBLIC_KEY["e"]
    k = (n.bit_length() + 7) // 8
    if len(sig) != k:
        return False
    s = int.from_bytes(sig, "big")
    if s >= n:
        return False
    em = pow(s, e, n).to_bytes(k, "big")
    t = _SHA256_PREFIX + hashlib.sha256(data).digest()
    expected = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return em == expected


def decode(key):
    """The licence dict if the key is genuine, else None."""
    key = "".join((key or "").split())
    parts = key.split(".")
    if len(parts) != 3 or parts[0] != "BD1":
        return None
    try:
        payload, sig = _b64d(parts[1]), _b64d(parts[2])
    except (ValueError, TypeError):
        return None
    if not _verify(payload, sig):
        return None
    try:
        return json.loads(payload)
    except ValueError:
        return None


def read_key():
    try:
        return KEY_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def save_key(key):
    """Store a key after checking it. Returns (licence or None, message)."""
    lic = decode(key)
    if not lic:
        return None, "This licence key is not valid. Copy the whole key exactly as it was sent to you."
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = KEY_FILE.with_suffix(".tmp")
    tmp.write_text("".join(key.split()) + "\n", encoding="utf-8")
    os.replace(tmp, KEY_FILE)
    _cache.clear()
    return lic, f"Licence saved: {lic.get('client')}, valid until {lic.get('expires')}."


def revoked_ids():
    ids = set(EMBEDDED_REVOKED)
    try:
        ids |= set(json.loads((HOME / "revoked.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return ids


def _today():
    """Today's date; a clock set back by more than 2 days (against the latest date seen) counts as the latest date."""
    today = datetime.date.today()
    seen_file = HOME / ".seen"
    try:
        seen = datetime.date.fromisoformat(seen_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        seen = None
    if seen and today < seen - datetime.timedelta(days=2):
        return seen
    if not seen or today > seen:
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            seen_file.write_text(today.isoformat(), encoding="utf-8")
        except OSError:
            pass
    return today


def contact():
    return f"Contact {PUBLISHER} to buy, renew or extend the licence."


def check(agent=None):
    """Status of the stored licence for one agent (or for the suite when agent is None)."""
    if agent in _cache:
        return _cache[agent]
    key = read_key()
    if not key:
        st = Status(False, "missing", "No BD Agent Suite licence key is installed on this computer. " + contact())
        return _cache.setdefault(agent, st)
    lic = decode(key)
    if not lic:
        return _cache.setdefault(agent, Status(False, "invalid", "The installed licence key is not valid (it was changed or damaged). " + contact()))
    if lic.get("id") in revoked_ids():
        return _cache.setdefault(agent, Status(False, "revoked", f"The licence for {lic.get('client')} has been withdrawn. " + contact(), lic))
    try:
        expires = datetime.date.fromisoformat(lic["expires"])
    except (KeyError, ValueError):
        return _cache.setdefault(agent, Status(False, "invalid", "The licence key has no valid end date. " + contact(), lic))
    days_left = (expires - _today()).days
    if days_left < -GRACE_DAYS:
        return _cache.setdefault(agent, Status(False, "expired", f"The licence for {lic.get('client')} ended on {lic['expires']}. " + contact(), lic, days_left))
    if agent and agent not in lic.get("agents", []):
        return _cache.setdefault(agent, Status(False, "not_included", f"The licence for {lic.get('client')} does not include this agent. " + contact(), lic, days_left))
    if days_left < 0:
        msg = f"The licence for {lic.get('client')} ended on {lic['expires']}; it stops working in {GRACE_DAYS + days_left + 1} day(s). " + contact()
    elif days_left <= WARN_DAYS:
        msg = f"Licensed to {lic.get('client')} until {lic['expires']} ({days_left} day(s) left). " + contact()
    else:
        msg = f"Licensed to {lic.get('client')} until {lic['expires']}."
    return _cache.setdefault(agent, Status(True, "ok", msg, lic, days_left))


def watermark(client_id):
    return hashlib.sha256(("bd-wm:" + client_id).encode()).hexdigest()[:12]


def require(agent):
    st = check(agent)
    if not st.ok:
        sys.stderr.write(f"\nLICENCE: {st.message}\nThis tool is part of the BD Agent Suite and needs a current licence.\n")
        sys.stderr.flush()
        raise SystemExit(3)
    return st

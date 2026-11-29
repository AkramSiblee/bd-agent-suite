#!/usr/bin/env python3
"""BD Agent Suite licence tool (PUBLISHER ONLY - never shipped to firms).

  python publisher/licence_tool.py keygen
      Make the signing key pair once. The private key is written to ~/.bd-agent-suite-publisher/ (outside this repo
      and outside OneDrive); the public key is written into shared/bd_licence.py. Refuses to overwrite an existing key:
      a new key pair invalidates every licence already issued.

  python publisher/licence_tool.py issue --client "ABC & Co." --client-id C-0001 --agents bd-tax-agent bd-audit-prep-agent \
         --expires 2027-06-30 [--type subscription|trial] [--id LIC-...]
      Print a signed BD1. licence key to send to the firm.

  python publisher/licence_tool.py show KEY      decode a key (no signature check)

Needs the `cryptography` package (pip install cryptography). Back up the private key: without it no new key can be
issued and existing firms keep working only until their licences end.
"""
import argparse
import base64
import datetime
import json
import pathlib
import re
import secrets
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LICENCE_PY = ROOT / "shared" / "bd_licence.py"
KEY_DIR = pathlib.Path.home() / ".bd-agent-suite-publisher"
PRIVATE = KEY_DIR / "licence_private_key.pem"
AGENTS = ["bd-tax-agent", "bd-audit-prep-agent", "bd-business-review-agent"]


def b64e(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def keygen():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    if PRIVATE.exists():
        print(f"A private key already exists at {PRIVATE}. Not overwritten (that would invalidate every issued licence).")
        return 1
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    KEY_DIR.mkdir(parents=True, exist_ok=True)
    PRIVATE.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    nums = key.public_key().public_numbers()
    text = LICENCE_PY.read_text(encoding="utf-8")
    text = re.sub(r'^PUBLIC_KEY = \{.*\}$', f'PUBLIC_KEY = {{"n": "{nums.n:x}", "e": {nums.e}}}', text, count=1, flags=re.M)
    LICENCE_PY.write_text(text, encoding="utf-8", newline="\n")
    print(f"Private key: {PRIVATE}  <- BACK THIS UP somewhere safe and private (not in git, not in a shared drive).")
    print(f"Public key written into {LICENCE_PY.relative_to(ROOT)}. Rebuild the plugins.")
    return 0


def issue(a):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    bad = [x for x in a.agents if x not in AGENTS]
    if bad:
        print(f"Unknown agent(s): {', '.join(bad)}. Known: {', '.join(AGENTS)}")
        return 1
    datetime.date.fromisoformat(a.expires)
    key = serialization.load_pem_private_key(PRIVATE.read_bytes(), password=None)
    lic = {"v": 1, "id": a.id or f"LIC-{secrets.token_hex(4).upper()}", "client": a.client, "client_id": a.client_id,
           "agents": a.agents, "type": a.type, "issued": datetime.date.today().isoformat(), "expires": a.expires}
    payload = json.dumps(lic, separators=(",", ":")).encode()
    sig = key.sign(payload, padding.PKCS1v15(), hashes.SHA256())
    print(f"BD1.{b64e(payload)}.{b64e(sig)}")
    sys.stderr.write(f"Issued {lic['id']} to {lic['client']} for {', '.join(lic['agents'])} until {lic['expires']}.\n")
    return 0


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("keygen")
    i = s.add_parser("issue")
    i.add_argument("--client", required=True)
    i.add_argument("--client-id", required=True)
    i.add_argument("--agents", nargs="+", required=True)
    i.add_argument("--expires", required=True)
    i.add_argument("--type", default="subscription", choices=["subscription", "trial"])
    i.add_argument("--id")
    sh = s.add_parser("show")
    sh.add_argument("key")
    a = p.parse_args()
    if a.cmd == "keygen":
        return keygen()
    if a.cmd == "issue":
        return issue(a)
    print(json.dumps(json.loads(b64d("".join(a.key.split()).split(".")[1])), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

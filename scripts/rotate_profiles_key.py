#!/usr/bin/env python3
"""Rotate the Fernet key protecting profiles.json.

Reads the profile file with the current key (DOC_TOOLS_PROFILES_KEY or the
`<profiles>.key` file), re-encrypts with a new key and writes it back.

Usage:
    python3 scripts/rotate_profiles_key.py --profiles /data/profiles.json
    python3 scripts/rotate_profiles_key.py --new-key <fernet-key>
    python3 scripts/rotate_profiles_key.py --new-passphrase 'secret'

Without --new-key/--new-passphrase a fresh Fernet key is generated and printed
so it can be placed in DOC_TOOLS_PROFILES_KEY. A `.bak` of the old file is kept.
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import sys

from cryptography.fernet import Fernet


def derive(passphrase: str) -> bytes:
    d = hashlib.pbkdf2_hmac("sha256", passphrase.encode(), b"doc_tools-profiles", 100_000)
    return base64.urlsafe_b64encode(d[:32])


def old_key(profiles_path: str) -> bytes:
    env = os.environ.get("DOC_TOOLS_PROFILES_KEY", "").strip()
    if env:
        if env.startswith("pass:"):
            return derive(env[5:])
        return env.encode()
    with open(profiles_path + ".key", "rb") as f:
        return f.read().strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles",
                    default=os.environ.get("DOC_TOOLS_PROFILES", "profiles.json"))
    ap.add_argument("--new-key", default="")
    ap.add_argument("--new-passphrase", default="")
    args = ap.parse_args()

    if args.new_passphrase:
        new = derive(args.new_passphrase)
        shown = "pass:" + args.new_passphrase
    elif args.new_key:
        new = args.new_key.encode()
        shown = args.new_key
    else:
        new = Fernet.generate_key()
        shown = new.decode()

    try:
        raw = open(args.profiles, "rb").read()
    except OSError:
        print(f"no profiles file at {args.profiles}; new key: {shown}")
        return 0
    try:
        plain = Fernet(old_key(args.profiles)).decrypt(raw)
    except Exception:
        plain = raw  # legacy plaintext
    json.loads(plain.decode("utf-8"))
    shutil.copyfile(args.profiles, args.profiles + ".bak")
    with open(args.profiles, "wb") as f:
        f.write(Fernet(new).encrypt(plain))
    os.chmod(args.profiles, 0o600)
    if not args.new_passphrase and not args.new_key:
        with open(args.profiles + ".key", "wb") as f:
            f.write(new)
        os.chmod(args.profiles + ".key", 0o600)
    print(f"re-encrypted {args.profiles}; new key: {shown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

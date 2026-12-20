#!/usr/bin/env python3
"""Publish the public main:course tree as one verified static release."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote

REPO = "lidesheng-lab/-lidesheng-lab.github.io"
API = "https://api.github.com/repos/" + REPO
STATE = Path("/var/lib/course-site-sync")
PUBLIC = Path("/var/www/course.lidesheng.art/course")
CURRENT = STATE / "current"
RELEASES = STATE / "releases"
VERSION = "deployment-version.txt"
CURL = ["curl", "--fail", "--silent", "--show-error", "--location",
        "--proto", "=https", "--proto-redir", "=https", "--retry", "2",
        "--connect-timeout", "12", "--max-time", "180"]


def api(path):
    return json.loads(subprocess.check_output([*CURL, API + path]))


def sha(value):
    if not re.fullmatch("[0-9a-f]{40}", value):
        raise ValueError("Invalid Git object ID")
    return value


def git_blob(path):
    h = hashlib.sha1(b"blob %d\0" % path.stat().st_size)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def public_files(tree):
    data = api("/git/trees/" + tree + "?recursive=1")
    if data["truncated"] or data["sha"] != tree:
        raise ValueError("Incomplete course tree")
    files = {}
    for item in data["tree"]:
        if item["type"] == "tree":
            continue
        name = item["path"]
        parts = name.split("/")
        if any(not p or p in (".", "..") for p in parts):
            raise ValueError("Invalid path")
        if (any(p.startswith(".") or p in {"uploads", "logs", "data", "config"} for p in parts)
                or name.endswith((".key", ".pem", ".db", ".sqlite", ".sqlite3"))):
            continue
        if item["mode"] not in ("100644", "100755") or name == VERSION:
            raise ValueError("Unsupported static file: " + name)
        files[name] = sha(item["sha"])
    if "index.html" not in files:
        raise ValueError("The course has no index.html")
    return files


def build(commit, tree, target):
    files = public_files(tree)
    source = CURRENT if CURRENT.exists() else PUBLIC
    with tempfile.TemporaryDirectory(dir=STATE) as scratch:
        stage = Path(scratch) / "site"
        stage.mkdir(mode=0o755)
        downloads = 0
        for name, digest in files.items():
            old = source / name
            dst = stage / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if old.is_file() and not old.is_symlink() and git_blob(old) == digest:
                shutil.copyfile(old, dst)
            else:
                url = f"https://raw.githubusercontent.com/{REPO}/{commit}/course/{quote(name)}"
                subprocess.run([*CURL, "-o", str(dst), url], check=True)
                downloads += 1
            if git_blob(dst) != digest:
                raise ValueError("File verification failed: " + name)
            dst.chmod(0o644)
        (stage / VERSION).write_text(tree + "\n")
        stage.rename(target)
        print(f"Verified {len(files)} course files, downloaded {downloads}", flush=True)


def sync():
    commit = sha(api("/git/ref/heads/main")["object"]["sha"])
    head = STATE / "last-head"
    if head.exists() and head.read_text().strip() == commit and CURRENT.is_dir():
        return
    root = api("/git/trees/" + commit)
    tree = sha(next(x["sha"] for x in root["tree"] if x["path"] == "course" and x["type"] == "tree"))
    RELEASES.mkdir(exist_ok=True)
    target = RELEASES / tree
    if not target.is_dir():
        build(commit, tree, target)
    previous = CURRENT.resolve() if CURRENT.is_symlink() else None
    if target != previous:
        pending = STATE / "next"
        pending.unlink(missing_ok=True)
        pending.symlink_to(target)
        os.replace(pending, CURRENT)
        print("Published course tree " + tree, flush=True)
        for old in RELEASES.iterdir():
            if re.fullmatch("[0-9a-f]{40}", old.name) and old not in (previous, target):
                shutil.rmtree(old)
    tmp = STATE / "last-head.tmp"
    tmp.write_text(commit + "\n")
    tmp.replace(head)


if __name__ == "__main__":
    sync()

#!/usr/bin/env python3
"""
MiniGit - Building a Version Control System from Scratch
Author : Harshit Kumar | MCA First Year | Bennett University
Subject: Advanced Data Structures

A tiny version control system that rebuilds the core idea of Git.

Repository layout (inside the .minigit folder):
    objects/   file contents stored under the SHA-1 hash of the content (hash map)
    commits/   one JSON record per commit, with a link to its parent (linked list / DAG)
    index      staging area: {file name: blob hash} (dictionary)
    HEAD       hash of the latest commit (pointer)

Commands:
    python minigit.py init
    python minigit.py add <file>
    python minigit.py commit -m "message"
    python minigit.py log
    python minigit.py checkout <commit>
"""

import argparse
import hashlib
import json
import os
import sys
import time

REPO = ".minigit"
OBJECTS = os.path.join(REPO, "objects")
COMMITS = os.path.join(REPO, "commits")
INDEX = os.path.join(REPO, "index")
HEAD = os.path.join(REPO, "HEAD")


# --------------------------------------------------------------------------
# Helper functions
# --------------------------------------------------------------------------
def sha1_of(data: bytes) -> str:
    """Return the SHA-1 hash of the given bytes."""
    return hashlib.sha1(data).hexdigest()


def repo_exists() -> bool:
    return os.path.isdir(REPO)


def require_repo():
    if not repo_exists():
        print("Error: not a MiniGit repository. Run 'init' first.")
        sys.exit(1)


def read_index() -> dict:
    """Load the staging area (file name -> blob hash)."""
    with open(INDEX, "r") as f:
        return json.load(f)


def write_index(index: dict):
    with open(INDEX, "w") as f:
        json.dump(index, f, indent=2)


def read_head() -> str:
    """Return the hash of the current commit ('' if there is none yet)."""
    with open(HEAD, "r") as f:
        return f.read().strip()


def write_head(commit_id: str):
    with open(HEAD, "w") as f:
        f.write(commit_id)


def load_commit(commit_id: str) -> dict:
    with open(os.path.join(COMMITS, commit_id + ".json"), "r") as f:
        return json.load(f)


def resolve_commit(prefix: str) -> str:
    """Allow short hashes: find the full commit id from its first characters."""
    matches = [name[:-5] for name in os.listdir(COMMITS)
               if name.endswith(".json") and name.startswith(prefix)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        print(f"Error: no commit found for '{prefix}'.")
    else:
        print(f"Error: '{prefix}' matches more than one commit, use more characters.")
    sys.exit(1)


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------
def cmd_init(args):
    """init: creates the .minigit folder."""
    if repo_exists():
        print("MiniGit repository already exists.")
        return
    os.makedirs(OBJECTS)
    os.makedirs(COMMITS)
    write_index({})
    write_head("")
    print(f"Initialized empty MiniGit repository in {os.path.abspath(REPO)}")


def cmd_add(args):
    """add <file>: hash the file, save it in objects/, update the index."""
    require_repo()
    path = args.file
    if not os.path.isfile(path):
        print(f"Error: file '{path}' not found.")
        sys.exit(1)

    with open(path, "rb") as f:
        data = f.read()

    blob_hash = sha1_of(data)
    blob_path = os.path.join(OBJECTS, blob_hash)

    # Identical content is stored only once.
    if not os.path.exists(blob_path):
        with open(blob_path, "wb") as f:
            f.write(data)

    index = read_index()
    index[path] = blob_hash
    write_index(index)
    print(f"Added '{path}' ({blob_hash[:7]})")


def cmd_commit(args):
    """commit -m "msg": snapshot the index, link to parent, move HEAD."""
    require_repo()
    index = read_index()
    if not index:
        print("Nothing to commit. Use 'add <file>' first.")
        sys.exit(1)

    parent = read_head()

    # Do not create an empty commit if nothing changed since the parent.
    if parent and load_commit(parent)["files"] == index:
        print("Nothing to commit, files are unchanged.")
        return

    commit = {
        "message": args.message,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "parent": parent if parent else None,
        "files": index,
    }
    serialized = json.dumps(commit, sort_keys=True).encode()
    commit_id = sha1_of(serialized)

    with open(os.path.join(COMMITS, commit_id + ".json"), "w") as f:
        json.dump(commit, f, indent=2)

    write_head(commit_id)
    print(f"[{commit_id[:7]}] {args.message}")


def cmd_log(args):
    """log: walk the parent links from HEAD (linked list, O(n))."""
    require_repo()
    current = read_head()
    if not current:
        print("No commits yet.")
        return

    while current:
        commit = load_commit(current)
        print(f"commit {current}")
        print(f"Date:   {commit['timestamp']}")
        print(f"    {commit['message']}")
        print(f"    files: {', '.join(commit['files']) or '-'}")
        print()
        current = commit["parent"]


def cmd_checkout(args):
    """checkout <commit>: restore files from the stored objects."""
    require_repo()
    commit_id = resolve_commit(args.commit)
    commit = load_commit(commit_id)

    # Remove files tracked now that do not exist in the target commit.
    for name in read_index():
        if name not in commit["files"] and os.path.isfile(name):
            os.remove(name)

    # Restore every file from its blob.
    for name, blob_hash in commit["files"].items():
        folder = os.path.dirname(name)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(os.path.join(OBJECTS, blob_hash), "rb") as src:
            data = src.read()
        with open(name, "wb") as dst:
            dst.write(data)

    write_index(dict(commit["files"]))
    write_head(commit_id)
    print(f"Checked out commit {commit_id[:7]}: {commit['message']}")


# --------------------------------------------------------------------------
# Command line interface
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="minigit",
        description="MiniGit - a small version control system written in Python.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create an empty repository").set_defaults(func=cmd_init)

    p_add = sub.add_parser("add", help="stage a file for the next commit")
    p_add.add_argument("file")
    p_add.set_defaults(func=cmd_add)

    p_commit = sub.add_parser("commit", help="save a snapshot of staged files")
    p_commit.add_argument("-m", "--message", required=True, help="commit message")
    p_commit.set_defaults(func=cmd_commit)

    sub.add_parser("log", help="show commit history").set_defaults(func=cmd_log)

    p_checkout = sub.add_parser("checkout", help="restore files from a commit")
    p_checkout.add_argument("commit", help="commit hash (short hash is fine)")
    p_checkout.set_defaults(func=cmd_checkout)

    return parser


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

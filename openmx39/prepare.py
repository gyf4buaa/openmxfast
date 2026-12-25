#!/usr/bin/env python3
"""Copy pristine OpenMX 3.9 source/ into a new directory and apply a stage."""
# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

PATCHES = Path(__file__).resolve().parent / "patches"
SERIES = json.loads((PATCHES / "series.json").read_text(encoding="utf-8"))


def check(path, expected):
    actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
    if actual != expected:
        raise ValueError(f"Unexpected contents of {path} (expected {expected}, got {actual})")


def prepare(source, dest, stage):
    source = source.resolve(strict=True)
    dest = dest.resolve()
    if dest.exists() or source in dest.parents or dest == source:
        raise ValueError("Choose a new destination outside the input tree")
    if not (source / "openmx.c").is_file() or not (source / "makefile").is_file():
        raise ValueError("Pass the source directory of the original 3.9 release")
    if any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("Use a clean source tree without symbolic links")
    # Verify every affected upstream file, including for the stock copy.
    touched = set()
    for entry in SERIES:
        check(PATCHES / entry["file"], entry["sha256"])
        for name, sha in entry["before"].items():
            if name not in touched:
                check(source / name, sha)
                touched.add(name)
    shutil.copytree(source, dest)
    if stage == "stock":
        return
    for entry in SERIES:
        for name, sha in entry["before"].items():
            check(dest / name, sha)
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index",
                        "--whitespace=nowarn", str(PATCHES / entry["file"])],
                       cwd=dest, check=True)
        for name, sha in entry["after"].items():
            check(dest / name, sha)
        print("Verified", entry["file"])
        if entry["stage"] == stage:
            return
    raise ValueError("Unknown stage")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("stage", choices=["stock"] + [entry["stage"] for entry in SERIES])
    args = parser.parse_args()
    prepare(args.source, args.dest, args.stage)

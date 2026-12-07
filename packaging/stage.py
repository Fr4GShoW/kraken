#!/usr/bin/env python3
"""Copy the distributable part of the repo into a staging folder.

usage: stage.py <dest>
Skips virtualenvs, runtime data, caches, backups and unrelated folders.
"""
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INCLUDE = ["app", "bin", "kraken", "examples", "LICENSE", "README.md",
           "install.sh", "install.ps1", "install.bat", "uninstall.sh", "uninstall.bat"]
SKIP_DIRS = {"kraken_env", "__pycache__", ".pytest_cache", "logs", "sessions", "memory",
             "awareness", "cache", "toolbin", ".keys", ".git", "node_modules"}
SKIP_SUFFIX = (".pyc", ".pyo", ".log", ".bak", ".pid")


def ignore(dirpath, names):
    rel = Path(dirpath).relative_to(REPO)
    out = []
    for n in names:
        p = Path(dirpath) / n
        if n.endswith(SKIP_SUFFIX) or n.startswith(".kraken"):
            out.append(n)
        # runtime-data dirs only at the top of kraken/ (core/cache is code!)
        elif p.is_dir() and n in SKIP_DIRS and (rel == Path("kraken") or n in
                                                 {"kraken_env", "__pycache__", ".git", "toolbin"}):
            out.append(n)
    return out


def main() -> None:
    dest = Path(sys.argv[1])
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for item in INCLUDE:
        src = REPO / item
        if src.is_dir():
            shutil.copytree(src, dest / item, ignore=ignore, symlinks=False)
        elif src.exists():
            shutil.copy2(src, dest / item)
    # keep empty runtime dirs so a writable install works out of the box
    for d in ("logs", "sessions", "memory", "awareness", "cache"):
        (dest / "kraken" / d).mkdir(exist_ok=True)
    n = sum(1 for _ in dest.rglob("*") if _.is_file())
    print(f"staged {n} files → {dest}")


if __name__ == "__main__":
    main()

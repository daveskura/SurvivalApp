#!/usr/bin/env python3
"""Keep Pixabay photos out of the public repo.

Their license does not allow sharing the separate files, so every Pixabay photo in images/credits.csv is
listed in .gitignore. A photo replaced by one with an open licence comes off the list. Git ignores only
files it isn't tracking yet, so a tracked photo that becomes a Pixabay one is untracked too (the file stays
on this computer).

fetch_photos.py runs this whenever it saves photos. After adding one by hand, run:  python tools/skip_list.py
"""
import csv
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = "# Pixabay photos:"


def update(root=ROOT):
    with (root / "images" / "credits.csv").open(newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("file")]
    pixabay = {r["file"] for r in rows if "pixabay" in f"{r['license']} {r['source']}".lower()}
    shareable = {r["file"] for r in rows} - pixabay

    path = root / ".gitignore"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    start = next((i for i, line in enumerate(lines) if line.startswith(HEADER)), None)
    if start is None:
        lines += ["", HEADER + " their license does not allow sharing the separate files (see README.md)"]
        start = len(lines) - 1
    end = start + 1
    while end < len(lines) and lines[end].startswith("images/"):
        end += 1
    listed = {line[len("images/"):] for line in lines[start + 1:end]}
    wanted = (listed - shareable) | pixabay
    if wanted != listed:
        lines[start + 1:end] = [f"images/{f}" for f in sorted(wanted)]
        path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
        print(f"  Updated .gitignore: {len(wanted)} Pixabay photos stay off GitHub.")

    if not (root / ".git").exists():
        return
    git = ["git", "-C", str(root)]
    try:
        out = subprocess.run(git + ["ls-files", "-z", "--", "images"], capture_output=True, check=True).stdout
        tracked = [f for f in out.decode("utf-8").split("\0") if f[len("images/"):] in wanted]
        if tracked:
            subprocess.run(git + ["rm", "--cached", "-f", "-q", "--"] + tracked, capture_output=True, check=True)
            print("  Git will stop sharing: " + ", ".join(tracked))
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"  WARNING: couldn't check Git ({e}). Before you push, make sure no Pixabay photo is included.")


if __name__ == "__main__":
    update()

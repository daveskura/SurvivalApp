#!/usr/bin/env python3
"""Validate the knowledge base, process photos, and build the app.

Usage:  python3 tools/build.py            (run from the SurvivalApp folder)

Photos: put any JPG, PNG or WebP in images/, named after a topic id
(images/cattail.jpg, images/cattail-2.jpg for a second photo). Credits go in
images/credits.csv. Photos are shrunk automatically into images/_small/
(needs the Pillow package: pip install pillow).

Outputs:
  index.html             the whole app in one file (viewer + data + photos). Works offline, anywhere.
  dist/kb.json           all content in one JSON file (for the future mobile app)
  kb.bundle.js           data as a script, used by app.html while editing
  images-needed.csv      every topic that still has no photo
"""
import base64
import copy
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IMAGES = ROOT / "images"
SMALL = IMAGES / "_small"
REQUIRED = ["id", "title", "summary", "tags", "regions", "seasons", "priority"]
PRIORITIES = {"critical", "high", "normal"}
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_SIDE = 480

try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None


def load_credits():
    path = IMAGES / "credits.csv"
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return {Path(r["file"]).stem: r for r in csv.DictReader(fh) if r.get("file")}


def shrink(src: Path) -> Path:
    """Return a small .webp copy of src (cached), or src itself without Pillow."""
    if Image is None:
        return src
    SMALL.mkdir(exist_ok=True)
    out = SMALL / (src.stem + ".webp")
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    im.save(out, "WEBP", quality=62, method=6)
    return out


def main() -> int:
    meta = json.loads((DATA / "_categories.json").read_text(encoding="utf-8"))
    cat_ids = {c["id"] for c in meta["categories"]}
    region_ids = {r["id"] for r in meta["regions"]}
    seasons = set(meta["seasons"]) | {"all"}

    entries, errors, warnings = [], [], []
    for path in sorted(DATA.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            errors.append(f"{path.name}: invalid JSON: {e}")
            continue
        cat = doc.get("category")
        if cat not in cat_ids:
            errors.append(f"{path.name}: unknown category '{cat}'")
        for e in doc.get("entries", []):
            e["category"] = cat
            where = f"{path.name}:{e.get('id', '?')}"
            for k in REQUIRED:
                if k not in e:
                    errors.append(f"{where}: missing '{k}'")
            if e.get("priority") not in PRIORITIES:
                errors.append(f"{where}: bad priority '{e.get('priority')}'")
            for r in e.get("regions", []):
                if r not in region_ids:
                    errors.append(f"{where}: unknown region '{r}'")
            for s in e.get("seasons", []):
                if s not in seasons:
                    errors.append(f"{where}: unknown season '{s}'")
            if not (e.get("steps") or e.get("sections") or e.get("plant")):
                warnings.append(f"{where}: has no steps, sections or plant info")
            entries.append(e)

    ids = [e["id"] for e in entries if "id" in e]
    for d in {i for i in ids if ids.count(i) > 1}:
        errors.append(f"duplicate id '{d}'")
    idset = set(ids)
    for e in entries:
        for r in e.get("related", []):
            if r not in idset:
                errors.append(f"{e['id']}: related id '{r}' does not exist")
        for lk in (e.get("plant") or {}).get("lookalikes", []):
            if lk.get("id") and lk["id"] not in idset:
                errors.append(f"{e['id']}: lookalike id '{lk['id']}' does not exist")
    for f in meta.get("featured", []):
        if f not in idset:
            errors.append(f"featured id '{f}' does not exist")

    # ---- photos: images/<id>.jpg, images/<id>-2.jpg ... ----
    credits = load_credits()
    by_entry = {}
    if Image is None:
        warnings.append("Pillow not installed: photos are used at full size (pip install pillow)")
    for p in sorted(IMAGES.iterdir()) if IMAGES.exists() else []:
        if p.suffix.lower() not in PHOTO_EXT or not p.is_file():
            continue
        m = re.match(r"^(.*?)(?:-(\d+))?$", p.stem)
        eid, n = (p.stem, 1) if p.stem in idset else (m[1], int(m[2] or 1))
        if eid not in idset:
            warnings.append(f"images/{p.name}: no topic with id '{eid}' (check the spelling)")
            continue
        c = credits.get(p.stem, {})
        if not c.get("credit"):
            warnings.append(f"images/{p.name}: no credit in images/credits.csv")
        small = shrink(p)
        by_entry.setdefault(eid, []).append((n, {
            "file": small.relative_to(ROOT).as_posix(),
            "caption": c.get("caption", ""),
            "credit": c.get("credit") or "Unknown",
            "license": c.get("license") or "Unknown licence",
            "source": c.get("source", ""),
        }))
    for e in entries:
        if e["id"] in by_entry:
            e["images"] = [im for _, im in sorted(by_entry[e["id"]], key=lambda x: x[0])]

    for w in warnings:
        print("warning:", w)
    if errors:
        for err in errors:
            print("ERROR:", err)
        print(f"\n{len(errors)} error(s). Nothing written.")
        return 1

    kb = {**meta, "entries": entries}
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist" / "kb.json").write_text(json.dumps(kb, ensure_ascii=False), encoding="utf-8")
    (ROOT / "kb.bundle.js").write_text(
        "// Generated by tools/build.py. Do not edit; edit data/*.json instead.\n"
        "window.SURVIVAL_KB = " + json.dumps(kb, ensure_ascii=False) + ";\n", encoding="utf-8")

    # Topics still missing a photo, for whoever is hunting for pictures.
    cat_name = {c["id"]: c["name"] for c in meta["categories"]}
    with (ROOT / "images-needed.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file name to use", "topic", "category"])
        for e in sorted(entries, key=lambda e: (cat_name[e["category"]], e["title"])):
            if not e.get("images") and e["category"] != "numbers":
                w.writerow([e["id"] + ".jpg", e["title"], cat_name[e["category"]]])

    # One self-contained file with photos embedded.
    html = (ROOT / "app.html").read_text(encoding="utf-8")
    tag = '<script src="kb.bundle.js"></script>'
    kb_inline = copy.deepcopy(kb)
    for e in kb_inline["entries"]:
        for im in e.get("images", []):
            f = ROOT / im["file"]
            mime = {".webp": "image/webp", ".png": "image/png"}.get(f.suffix.lower(), "image/jpeg")
            im["file"] = f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()
    data = json.dumps(kb_inline, ensure_ascii=False).replace("</", "<\\/")
    (ROOT / "index.html").write_text(html.replace(tag, "<script>window.SURVIVAL_KB = " + data + ";</script>"), encoding="utf-8")

    with_photo = sum(1 for e in entries if e.get("images"))
    print(f"OK: {len(entries)} topics in {len(cat_ids)} categories, {with_photo} with photos "
          f"({len(entries) - with_photo} listed in images-needed.csv) -> index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Validate the knowledge base, process photos, and build the app.

Usage:  python3 tools/build.py            (run from the SurvivalApp folder)

Photos: put any JPG, PNG or WebP in images/, named after a topic id
(images/cattail.jpg, images/cattail-2.jpg for a second photo). Credits go in
images/credits.csv. Photos are shrunk automatically into images/_small/
(needs the Pillow package: pip install pillow).

Outputs:
  index.html             the whole app in one file (viewer + data + photos). Works offline, anywhere.
  kb.bundle.js           data as a script, used by app.html while editing
  images-needed.csv      every topic that still has no photo
  sw.js                  service worker so the guide installs and works offline
"""
import base64
import copy
import csv
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IMAGES = ROOT / "images"
SMALL = IMAGES / "_small"
REQUIRED = ["id", "title", "summary", "tags", "regions", "seasons", "priority"]
PRIORITIES = {"critical", "high", "normal"}
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_SIDE = 480
SOURCES = {}  # photo file name -> fingerprint of the photo its small copy was made from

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
    """Return a small .webp copy of src (cached), or src itself without Pillow.

    _small/sources.json remembers which photo each small copy was made from. File dates can't tell:
    a replacement photo is often older than the copy of the one it replaces.
    """
    if Image is None:
        return src
    SMALL.mkdir(exist_ok=True)
    out = SMALL / (src.stem + ".webp")
    made_from = SMALL / "sources.json"
    if not SOURCES and made_from.exists():
        SOURCES.update(json.loads(made_from.read_text(encoding="utf-8")))
    stamp = hashlib.sha1(src.read_bytes()).hexdigest()
    if out.exists() and SOURCES.get(src.name) == stamp:
        return out
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    im.save(out, "WEBP", quality=62, method=6)
    for other in [k for k in SOURCES if Path(k).stem == src.stem]:
        del SOURCES[other]  # x.jpg replaced by x.png
    SOURCES[src.name] = stamp
    made_from.write_text(json.dumps(SOURCES, indent=0, sort_keys=True), encoding="utf-8")
    return out


# Lists of elected people, such as data/mps.csv. "reps" in data/_categories.json names each file and its date.
# Headings can be worded in different ways: capitals, spaces and punctuation are ignored.
REP_COLUMNS = {
    "name": ["name", "fullname", "mp", "mpname", "member", "memberofparliament", "representative"],
    "first": ["firstname", "first", "givenname"],
    "last": ["lastname", "last", "surname", "familyname"],
    "riding": ["riding", "ridingname", "constituency", "constituencyname", "electoraldistrict", "electoraldistrictname", "district", "districtname", "municipality"],
    "prov": ["province", "provinceterritory", "provinceorterritory", "constituencyprovince", "prov", "provincename", "region"],
    "role": ["role", "position"],
    "party": ["party", "partyname", "politicalaffiliation", "caucus", "affiliation"],
    "phone": ["phone", "telephone", "phonenumber", "tel", "localphone", "constituencyphone", "ridingphone", "constituencyofficephone", "officephone"],
    "phone2": ["phone2", "ottawaphone", "hillphone", "parliamentphone", "hillofficephone", "queensparkphone"],
    "free": ["tollfree", "tollfreephone"],
    "email": ["email", "emailaddress"],
    "address": ["address", "constituencyaddress", "constituencyoffice", "constituencyofficeaddress", "officeaddress", "localoffice", "mailingaddress"],
    "more": ["otheroffices"],  # several are separated by " | "
    "web": ["website", "web", "url", "webpage"],
    "end": ["enddate"],
    "id": ["personid"],
}
REP_IGNORED = {"honorifictitle", "startdate"}  # in the House of Commons export, but not shown


def load_reps(path, errors, warnings, contacts=None, by_place=False):
    """Read a member list. contacts is an optional second file with phones and offices, matched by Person ID.
    by_place sorts by municipality ("Town of Ajax" under A) instead of by province and riding."""
    extra = {}
    if contacts:
        with contacts.open(newline="", encoding="utf-8-sig") as fh:
            names = {a: k for k, v in REP_COLUMNS.items() for a in v}
            for row in csv.DictReader(fh):
                got = {names.get(re.sub(r"[^a-z0-9]", "", (h or "").lower())): (v or "").strip() for h, v in row.items() if isinstance(v, str)}
                extra[got.get("id", "")] = {k: v for k, v in got.items() if k in ("phone", "phone2", "email", "address", "more") and v}
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # how Excel on Windows saves a plain CSV
    rows = list(csv.reader(text.splitlines(keepends=True)))
    if not rows:
        errors.append(f"{path.name}: the file is empty")
        return []
    lookup = {a: k for k, names in REP_COLUMNS.items() for a in names}
    cols, unused = {}, []
    for i, h in enumerate(rows[0]):
        k = lookup.get(re.sub(r"[^a-z0-9]", "", h.lower()))
        if k and k not in cols:
            cols[k] = i
        elif h.strip() and re.sub(r"[^a-z0-9]", "", h.lower()) not in REP_IGNORED:
            unused.append(h.strip())
    if unused:
        warnings.append(f"{path.name}: columns not shown in the app: {', '.join(unused)}")
    if "riding" not in cols or not ("name" in cols or {"first", "last"} <= set(cols)):
        errors.append(f"{path.name}: needs a riding (or constituency) column, and a name column or first and last name columns")
        return []
    out, seen = [], set()
    for n, row in enumerate(rows[1:], 2):
        r = {k: " ".join(row[i].split()) for k, i in cols.items() if i < len(row) and row[i].strip()}
        if not r or r.pop("end", ""):  # an end date means they no longer hold the seat
            continue
        first, last = r.pop("first", ""), r.pop("last", "")
        r["name"] = r.get("name") or f"{first} {last}".strip()
        if not r.get("riding") or not r["name"]:
            warnings.append(f"{path.name} line {n}: skipped, no name or no riding")
            continue
        if (r["riding"].lower(), r.get("prov", "")) in seen:
            warnings.append(f"{path.name} line {n}: riding '{r['riding']}' is listed more than once")
        seen.add((r["riding"].lower(), r.get("prov", "")))
        pid = r.pop("id", "")
        if extra:
            r = {**r, **extra.get(pid, {})}
            if pid not in extra:
                warnings.append(f"{contacts.name}: no contact details for {r['name']}, {r['riding']} (Person ID {pid or 'missing'})")
        out.append(r)
    if by_place:
        return sorted(out, key=lambda r: re.sub(r"^(City|Town|Township|United Townships|Village|Municipality|County) of |^The ", "", r["riding"]))
    return sorted(out, key=lambda r: (r.get("prov", ""), r["riding"]))


def load_search(entries, errors, warnings):
    """Everyday words for the search ("puking" also looks for "vomiting") and the first topics for common searches."""
    path = DATA / "_search.json"
    if not path.exists():
        warnings.append("data/_search.json is missing: search only finds the guide's own words")
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        errors.append(f"_search.json: invalid JSON: {e}")
        return {}

    def plain(s):
        s = unicodedata.normalize("NFD", s.lower().replace("'", "").replace("\u2019", ""))
        return re.sub(r"[^a-z0-9]+", " ", re.sub(r"[\u0300-\u036f]", "", s)).strip()

    text = plain(json.dumps(entries, ensure_ascii=False))
    ids = {e.get("id") for e in entries}
    for part in ("means", "best"):
        for said, found in doc.get(part, {}).items():
            if not (isinstance(found, list) and all(isinstance(x, str) for x in found)):
                errors.append(f"_search.json: '{said}' must have a list of text")
                continue
            for x in found:
                if part == "best" and x not in ids:
                    errors.append(f"_search.json: '{said}' names the topic '{x}', which does not exist")
                if part == "means" and plain(x) not in text:
                    warnings.append(f"_search.json: '{said}' looks for '{x}', which is nowhere in the guide")
    return {k: v for k, v in doc.items() if k != "about"}


SW_TEMPLATE = """// Generated by tools/build.py. Caches the whole guide for offline use.
// "reload" skips the browser's own cache, which could still hold the previous version.
// Other apps on the same web address have their own caches, so only old survival-guide ones are deleted.
const CACHE = "survival-guide-__VERSION__";
const FILES = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, { cache: "reload" })))).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("survival-guide-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  e.respondWith(caches.match(e.request, { ignoreSearch: true }).then(hit => hit || fetch(e.request).then(res => {
    if (res.ok && new URL(e.request.url).origin === location.origin) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
    return res;
  }).catch(() => caches.match("./index.html"))));
});
"""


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
            for k in ("tags", "problems", "regions", "seasons", "steps", "warnings", "related", "phases", "mine"):
                if k in e and not (isinstance(e[k], list) and all(isinstance(x, str) for x in e[k])):
                    errors.append(f"{where}: '{k}' must be a list of text")
            for sec in e.get("sections", []):
                if "list" in sec and not (isinstance(sec["list"], list) and all(isinstance(x, str) for x in sec["list"])):
                    errors.append(f"{where}: section '{sec.get('heading')}' list must be a list of text")
                if "text" in sec and not isinstance(sec["text"], str):
                    errors.append(f"{where}: section '{sec.get('heading')}' text must be text")
            if not (e.get("steps") or e.get("sections") or e.get("plant")):
                warnings.append(f"{where}: has no steps, sections or plant info")
            entries.append(e)

    # "mine" names lines of the My family info checklist (ME_SLOTS in app.html)
    slots = set(re.findall(r'\{ slot: "([^"]+)"', (ROOT / "app.html").read_text(encoding="utf-8"))) | {"person"}
    for e in entries:
        for m in e.get("mine", []):
            if m not in slots:
                errors.append(f"{e.get('id', '?')}: 'mine' has '{m}', which is not on the My family info checklist")

    ids = [e["id"] for e in entries if "id" in e]
    for d in {i for i in ids if ids.count(i) > 1}:
        errors.append(f"duplicate id '{d}'")
    idset = set(ids)
    for e in entries:
        for sec in e.get("sections", []):
            for r in sec.get("links", []):
                if r not in idset:
                    errors.append(f"{e['id']}: section link '{r}' does not exist")
            for p in sec.get("phases", []):
                if p not in {x["id"] for x in meta.get("phases", [])}:
                    errors.append(f"{e['id']}: section '{sec.get('heading')}' has unknown phase '{p}'")
        for r in e.get("related", []):
            if r not in idset:
                errors.append(f"{e['id']}: related id '{r}' does not exist")
        for lk in (e.get("plant") or {}).get("lookalikes", []):
            if lk.get("id") and lk["id"] not in idset:
                errors.append(f"{e['id']}: lookalike id '{lk['id']}' does not exist")
    phase_ids = {p["id"] for p in meta.get("phases", [])}
    for e in entries:
        for p in e.get("phases", []):
            if p not in phase_ids:
                errors.append(f"{e['id']}: unknown phase '{p}'")
    for blk in meta.get("quickRef", []) + meta.get("infraFailure", []):
        for i in blk.get("links", []):
            if i not in idset:
                errors.append(f"quick reference link '{i}' does not exist")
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

    reps = {}
    for kind, info in meta.get("reps", {}).items():
        path = DATA / info["file"]
        contacts = DATA / info["contacts"] if info.get("contacts") else None
        missing = [p.name for p in (path, contacts) if p and not p.exists()]
        if missing:
            errors.extend(f"data/{m} is missing" for m in missing)
        else:
            reps[kind] = {"asOf": info.get("asOf", ""), "note": info.get("note", ""), "people": load_reps(path, errors, warnings, contacts, kind == "mayor")}

    search = load_search(entries, errors, warnings)

    here = {p.stem for p in IMAGES.iterdir()} if IMAGES.exists() else set()
    missing = [name for name in credits if name not in here]
    if missing:
        warnings.append(f"{len(missing)} photos in images/credits.csv are not in images/, so index.html will be built WITHOUT them. "
                        "The Pixabay photos are not on GitHub (see README.md): copy them in before you publish.")

    for w in warnings:
        print("warning:", w)
    if errors:
        for err in errors:
            print("ERROR:", err)
        print(f"\n{len(errors)} error(s). Nothing written.")
        return 1

    kb = {**meta, "reps": reps, "search": search, "entries": entries}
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
    out_html = html.replace(tag, "<script>window.SURVIVAL_KB = " + data + ";</script>")
    # Inline the bundled libraries (QR code maker and scanner) so the file works with no network.
    def _inline(m):
        src = (ROOT / m.group(1)).read_text(encoding="utf-8").replace("</script", "<\\/script")
        return "<script>/* " + m.group(1) + " */\n" + src + "\n</script>"
    out_html = __import__("re").sub(r'<script src="(lib/[^"]+\.js)"></script>', _inline, out_html)
    (ROOT / "index.html").write_text(out_html, encoding="utf-8")

    # Service worker for offline install. Its cache name changes whenever index.html does,
    # so installed copies pick up new content the next time they are online.
    ver = kb.get("contentVersion", "0") + "-" + hashlib.sha1(out_html.encode("utf-8")).hexdigest()[:10]
    (ROOT / "sw.js").write_text(SW_TEMPLATE.replace("__VERSION__", ver), encoding="utf-8")

    with_photo = sum(1 for e in entries if e.get("images"))
    print(f"OK: {len(entries)} topics in {len(cat_ids)} categories, {with_photo} with photos "
          f"({len(entries) - with_photo} listed in images-needed.csv) -> index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Find openly licensed photos for topics, and let you pick the best one.

Usage (from the SurvivalApp folder):
    python tools/fetch_photos.py                 # download up to 6 choices per topic without a photo
    python tools/fetch_photos.py --limit 10      # just the first 10 topics
    python tools/fetch_photos.py --only cattail poison-ivy   # these topics, even if they have a photo
    python tools/fetch_photos.py --redo          # also redo topics whose photo is a .jpg
                                                 # (the hand-checked .webp photos are left alone)
    python tools/fetch_photos.py --choices 10    # more choices per topic

Then open pick-photos.html, click the best photo for each topic (click a second
one to add it as an extra photo), press "Save my picks" and run:
    python tools/fetch_photos.py --apply         # reads picks.json from your Downloads folder
    python tools/build.py

    python tools/fetch_photos.py --auto          # old behaviour: just take the first photo found

Where photos come from:
  * Plants, trees, fungi and animals: iNaturalist (research-grade observations), by scientific name.
  * Everything else: Wikimedia Commons, then Pixabay (needs a free key, see below), then Openverse
    (only 10 searches a day without an account), using each topic's "photoQuery" search terms
    (most specific first). Edit those in the data/*.json files to steer the search.
Pixabay key: log in at https://pixabay.com/api/docs/ , copy your key from that page and save it as
the only line in tools/pixabay-key.txt (git ignores that file), or set PIXABAY_KEY.
Only CC0, public-domain, CC BY, CC BY-SA and Pixabay-licence photos are accepted. Credits go into
images/credits.csv automatically. Wrong photos on plant pages are dangerous: check every one.
"""
import argparse
import csv
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import urllib.parse
import urllib.request
from pathlib import Path

import skip_list

# Wikimedia asks automated tools to include a way to contact the operator.
# Put your email or a web page here (optional but recommended).
CONTACT = "dskura@gmail.com"

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IMAGES = ROOT / "images"
CREDITS = IMAGES / "credits.csv"
REVIEW = ROOT / "photo-review.html"
CANDS = ROOT / "photo-candidates"
PICKER = ROOT / "pick-photos.html"
REJECTED_FILE = CANDS / "rejected.json"
REJECTED = {}  # topic id -> photo URLs you said "none of these" to
DONE_FILE = CANDS / "done.json"  # topics already picked


def load_done():
    return set(json.loads(DONE_FILE.read_text(encoding="utf-8"))) if DONE_FILE.exists() else set()
UA = "open-photo-fetcher/0.3 (personal non-commercial use" + (f"; {CONTACT}" if CONTACT else "") + ")"

SKIP_CATEGORIES = {"numbers"}
VERBOSE = True
OPEN_INAT = {"cc0", "cc-by", "cc-by-sa"}
OPEN_COMMONS = re.compile(r"^(CC0|Public domain|PD\b|CC BY(-SA)? [0-9.]+)", re.I)
BAD_WORDS = re.compile(r"herbarium|specimen|illustration|drawing|diagram|map|stamp|logo|icon|gall\b", re.I)

# Scientific names for animal topics (plant topics already have them in the data).
ANIMALS = {
    "bears": "Ursus arctos horribilis", "cougars": "Puma concolor", "moose": "Alces alces",
    "wolves-coyotes": "Canis lupus", "ticks-lyme": "Ixodes scapularis", "rattlesnakes": "Crotalus oreganus",
    "small-game-snares": "Lepus americanus", "survival-game-sources": "Canachites canadensis",
    "improvised-fishing": "Esox lucius", "ice-fishing": "Perca flavescens", "shellfish": "Mytilus edulis",
    "spiders": "Latrodectus hesperus", "leeches": "Hirudinea", "bee-wasp-nests": "Dolichovespula maculata",
    "biting-flies": "Simuliidae", "caterpillars-and-blister-beetles": "Euproctis chrysorrhoea",
    "rabbit-starvation": "Lepus americanus", "field-dressing": "Odocoileus virginianus",
    "cleaning-fish": "Salvelinus fontinalis",
}


class RateLimited(Exception):
    """A site told us to stop asking for a while."""
    def __init__(self, wait):
        super().__init__(f"rate limited for {wait}s")
        self.wait = wait


def get_json(url, tries=4):
    for i in range(tries):
        wait = 10 * (i + 1)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:  # too many requests: do what the site asks instead of hammering it
                after = e.headers.get("Retry-After") or ""
                wait = int(after) + 1 if after.isdigit() else 30 * (i + 1)
                if wait > 120 or i == tries - 1:
                    raise RateLimited(max(wait, 600)) from None
            problem = f"HTTP error {e.code}"
        except Exception as e:  # network hiccups
            problem = type(e).__name__
        print(f"    (network problem: {problem}; retrying in {wait}s)")
        time.sleep(wait)
    return {}


# Sites that asked us to slow down: name -> time we may ask again.
PAUSED = {}


def available(site):
    return time.time() >= PAUSED.get(site, 0)


def ask(site, search, *args):
    """Run one search, leaving a site alone for as long as it asks."""
    if not available(site):
        return []
    try:
        return search(*args)
    except RateLimited as e:
        PAUSED[site] = time.time() + e.wait
        print(f"    {site} asked us to stop for {max(1, round(e.wait / 60))} min; using the other sites until then.")
        return []


def download(url, dest, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                dest.write_bytes(r.read())
            return True
        except Exception as e:
            wait = 10 * (i + 1)
            print(f"    (download problem: {e}; retrying in {wait}s)")
            time.sleep(wait)
    return False


def strip_html(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


# ---------- iNaturalist ----------
SKIP = set()  # URLs to leave out for the topic being searched


def inat_photos(name, want):
    q = urllib.parse.urlencode({"q": name, "per_page": 5})
    taxa = get_json(f"https://api.inaturalist.org/v1/taxa?{q}").get("results", [])
    time.sleep(1)
    if not taxa:
        return []
    # Prefer an exact scientific-name match.
    taxon = next((t for t in taxa if t.get("name", "").lower() == name.lower()), taxa[0])
    out = []
    dp = taxon.get("default_photo") or {}
    if dp.get("license_code") in OPEN_INAT and dp.get("medium_url") and dp["medium_url"].replace("medium", "large") not in SKIP:
        out.append({"url": dp["medium_url"].replace("medium", "large"),
                    "credit": dp.get("attribution", "").replace("(c) ", "").split(", some rights")[0],
                    "license": dp["license_code"].upper().replace("CC-", "CC ").replace("CC0", "CC0"),
                    "source": f"https://www.inaturalist.org/taxa/{taxon['id']}",
                    "caption": taxon.get("preferred_common_name") or taxon.get("name", "")})
    if len(out) < want:
        q = urllib.parse.urlencode({"taxon_id": taxon["id"], "quality_grade": "research", "photo_license": "cc0,cc-by,cc-by-sa",
                                    "order_by": "votes", "per_page": 50, "photos": "true"})
        for ob in get_json(f"https://api.inaturalist.org/v1/observations?{q}").get("results", []):
            for ph in ob.get("photos", [])[:1]:
                if ph.get("license_code") not in OPEN_INAT:
                    continue
                url = ph["url"].replace("square", "large")
                if url in SKIP or any(o["url"] == url for o in out):
                    continue
                out.append({"url": url,
                            "credit": ph.get("attribution", "").replace("(c) ", "").split(", some rights")[0],
                            "license": ph["license_code"].upper().replace("CC-", "CC "),
                            "source": f"https://www.inaturalist.org/observations/{ob['id']}",
                            "caption": (taxon.get("preferred_common_name") or taxon.get("name", "")) +
                                       (f", {ob.get('place_guess')}" if ob.get("place_guess") else "")})
            if len(out) >= want:
                break
        time.sleep(1)
    return out[:want]


# ---------- Openverse (Flickr, Wikimedia and other open collections) ----------
OV_LICENSE = {"cc0": "CC0", "pdm": "Public domain", "by": "CC BY", "by-sa": "CC BY-SA"}


def openverse_photos(query, want):
    q = urllib.parse.urlencode({"q": query, "license": "cc0,pdm,by,by-sa", "page_size": 20, "mature": "false"})
    d = get_json(f"https://api.openverse.org/v1/images/?{q}")
    time.sleep(2)
    res = d.get("results", [])
    if VERBOSE:
        print(f"    Openverse '{query}': {len(res)} results" + (f" ({d.get('detail')})" if d.get("detail") else ""))
    out = []
    for r in res:
        url = r.get("url") or ""
        if not url.startswith("https://") or url in SKIP:
            continue
        if (r.get("width") or 9999) < 600 or (r.get("filetype") or "jpg").lower() not in ("jpg", "jpeg"):
            continue
        if BAD_WORDS.search((r.get("title") or "") + " " + " ".join(t.get("name", "") for t in r.get("tags") or [])):
            continue
        lic = OV_LICENSE.get(r.get("license", ""), "")
        if not lic:
            continue
        if r.get("license_version") and lic.startswith("CC BY"):
            lic += " " + r["license_version"]
        out.append({"url": url, "credit": (r.get("creator") or "Unknown")[:120], "license": lic,
                    "source": r.get("foreign_landing_url") or "", "caption": (r.get("title") or query)[:120]})
        if len(out) >= want:
            break
    return out


# ---------- Pixabay ----------
PIXABAY_KEY_FILE = ROOT / "tools" / "pixabay-key.txt"


def pixabay_key():
    key = os.environ.get("PIXABAY_KEY", "")
    if not key and PIXABAY_KEY_FILE.exists():
        key = PIXABAY_KEY_FILE.read_text(encoding="utf-8-sig")
    return key.strip()


def pixabay_photos(query, want):
    q = urllib.parse.urlencode({"key": pixabay_key(), "q": query[:100], "image_type": "photo", "safesearch": "true",
                                "min_width": 600, "per_page": 30})
    res = get_json(f"https://pixabay.com/api/?{q}").get("hits", [])
    time.sleep(2)
    if VERBOSE:
        print(f"    Pixabay '{query}': {len(res)} results")
    out = []
    # Pixabay also returns loose matches ("warfarin tablets" finds tablet computers), so every word must be in the tags.
    words = [w.rstrip("s") for w in re.findall(r"[a-z0-9]{3,}", query.lower())]
    for r in res:
        url, page = r.get("largeImageURL") or "", r.get("pageURL") or ""
        tags = r.get("tags") or ""
        if not all(w in tags.lower() for w in words):
            continue
        # Computer-generated pictures are no use in a survival guide.
        if r.get("isAiGenerated") or re.search(r"\bai[ -]generated\b", tags, re.I) or BAD_WORDS.search(tags):
            continue
        if not url.startswith("https://") or page in SKIP:  # image addresses change daily, page addresses don't
            continue
        out.append({"url": url, "credit": f"{r.get('user') or 'Unknown'} / Pixabay", "license": "Pixabay Content License",
                    "source": page, "caption": tags[:120] or query})
        if len(out) >= want:
            break
    return out


# ---------- Wikimedia Commons ----------
COMMONS_GAP = 35  # Commons allows roughly one search per half minute and calls the rest "too busy"
COMMONS_LAST = 0.0


def commons_photos(query, want):
    global COMMONS_LAST
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6", "gsrlimit": "50",
              "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size",
              "iiurlwidth": "800", "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription"}
    category = query.lower().startswith("category:")
    if category:  # a hand-sorted Commons category, e.g. "category:Outhouses": not a search, so no long gap
        for k in ("gsrnamespace", "gsrlimit", "gsrsearch"):
            del params[k]
        params.update(generator="categorymembers", gcmtitle="Category:" + query[9:].strip(), gcmtype="file", gcmlimit="50")
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for wait in (40, 80, 120, 0):
        time.sleep(5 if category else max(0, COMMONS_LAST + COMMONS_GAP - time.time()))
        d = get_json(url)
        if not category:
            COMMONS_LAST = time.time()
        err = d.get("error")
        if not err:
            break
        info = str(err.get("info", err))
        if not re.search(r"busy|rate|too many|maxlag|try again", info, re.I):
            print(f"    Commons said: {info}")
            return []
        if not wait:
            raise RateLimited(600)
        print(f"    Commons is busy, waiting {wait}s and trying again...")
        time.sleep(wait)
    pages = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    if VERBOSE:
        print(f"    Commons '{query}': {len(pages)} results")
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = strip_html(md.get("LicenseShortName", {}).get("value"))
        desc = strip_html(md.get("ImageDescription", {}).get("value"))
        if ii.get("mime") != "image/jpeg" or ii.get("width", 0) < 600 or not OPEN_COMMONS.match(lic):
            continue
        if BAD_WORDS.search(pg["title"] + " " + desc):
            continue
        if (ii.get("thumburl") or ii["url"]) in SKIP:
            continue
        out.append({"url": ii.get("thumburl") or ii["url"], "credit": strip_html(md.get("Artist", {}).get("value"))[:120] or "Unknown",
                    "license": lic, "source": ii.get("descriptionurl", ""), "caption": desc[:120]})
        if len(out) >= want:
            break
    return out


# ---------- main ----------
def load_entries():
    entries = []
    for f in sorted(DATA.glob("*.json")):
        if f.name.startswith("_"):
            continue
        doc = json.loads(f.read_text(encoding="utf-8"))
        for e in doc.get("entries", []):
            e["category"] = doc.get("category")
            entries.append(e)
    return entries


def has_photo(eid):
    return any((IMAGES / f"{eid}{ext}").exists() for ext in (".jpg", ".jpeg", ".png", ".webp"))


def search_name(e):
    pq = e.get("photoQuery") or []
    if isinstance(pq, str):
        pq = [pq]
    latin = (e.get("plant") or {}).get("latin") or ANIMALS.get(e["id"])
    if latin and not pq:
        latin = re.sub(r"\(.*?\)", "", latin)
        first = re.split(r",| and ", latin)[0].replace(" species", "").strip()
        first = re.sub(r"\s+", " ", first)
        return "inat", first
    queries = list(pq) or [t for t in e.get("tags", [])[:2] if len(t) > 2]
    queries.append(re.sub(r"\(.*?\)|:.*$", "", e["title"]).strip())
    seen = []
    for q in queries:
        if q.lower() not in [x.lower() for x in seen]:
            seen.append(q)
    return "commons", seen


def find_photos(e, want):
    SKIP.clear()
    SKIP.update(REJECTED.get(e["id"], []))
    if SKIP:
        print(f"    (skipping {len(SKIP)} photos you rejected before)")
    source, name = search_name(e)
    print(f"  -> {source}: {name if source == 'inat' else ', '.join(name)}")
    found = []

    def add(photos):
        for ph in photos:
            if all(ph["url"] != f["url"] for f in found):
                found.append(ph)

    queries = [name] if source == "inat" else name
    if source == "inat":
        add(ask("iNaturalist", inat_photos, name, want))
    cats = [q for q in queries if q.lower().startswith("category:")]
    queries = [q for q in queries if q not in cats]
    sites = [("Commons", commons_photos, cats + queries)]
    if pixabay_key():  # one slow Commons search for up to half the choices, then Pixabay for the rest
        sites = [("Commons", commons_photos, cats + queries[:1]), ("Pixabay", pixabay_photos, queries)]
    sites.append(("Openverse", openverse_photos, queries))
    for site, search, qs in sites:
        limit = (want + 1) // 2 if site == "Commons" and len(sites) == 3 and not cats else want
        for q in qs:
            if len(found) >= limit:
                break
            add(ask(site, search, q, limit - len(found)))
    return found[:want]


def photo_files(eid):
    return [f for f in IMAGES.glob(f"{eid}*") if re.fullmatch(re.escape(eid) + r"(-\d+)?\.(jpe?g|png|webp)", f.name, re.I)]


def read_credits():
    if not CREDITS.exists():
        return []
    with CREDITS.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_credits(rows):
    with CREDITS.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "caption", "credit", "license", "source"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    skip_list.update()


def apply_picks(path):
    if isinstance(path, dict):
        picks = path
    else:
        if path is None:
            path = Path.home() / "Downloads" / "picks.json"
        path = Path(path)
        if not path.exists():
            print(f"Can't find {path}. Pass the file, e.g.  python tools/fetch_photos.py --apply C:\\path\\picks.json")
            return 1
        picks = json.loads(path.read_text(encoding="utf-8"))
    meta = json.loads((CANDS / "candidates.json").read_text(encoding="utf-8"))
    credits = read_credits()
    done = 0
    rejected = json.loads(REJECTED_FILE.read_text(encoding="utf-8")) if REJECTED_FILE.exists() else {}
    retry = []
    for eid, nums in picks.items():
        cands = meta.get(eid, [])
        if nums == "none":
            rejected[eid] = sorted(set(rejected.get(eid, [])) | {c["url"] for c in cands}
                                   | {c["source"] for c in cands if "pixabay.com" in c["source"]})
            meta.pop(eid, None)
            retry.append(eid)
            continue
        chosen = [c for n in nums for c in cands if c["n"] == n]
        if not chosen:
            continue
        old = photo_files(eid)
        old_names = {f.name for f in old}
        for f in old:
            f.unlink()
        credits = [r for r in credits if r["file"] not in old_names]
        for i, c in enumerate(chosen):
            fname = f"{eid}{'' if i == 0 else '-' + str(i + 1)}.jpg"
            (IMAGES / fname).write_bytes((CANDS / eid / c["file"]).read_bytes())
            credits.append({"file": fname, "caption": c["caption"], "credit": c["credit"],
                            "license": c["license"], "source": c["source"]})
        done += 1
        print(f"  {eid}: {len(chosen)} photo(s) saved" + (f" (replaced {len(old)})" if old else ""))
    write_credits(credits)
    REJECTED_FILE.write_text(json.dumps(rejected, indent=1), encoding="utf-8")
    picked = {k for k, v in picks.items() if v != "none" and k in meta}
    for k in picked:
        meta.pop(k, None)
    DONE_FILE.write_text(json.dumps(sorted(load_done() | picked), indent=1), encoding="utf-8")
    (CANDS / "candidates.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    write_picker(meta, {e["id"]: e["title"] for e in load_entries()})
    print(f"\nApplied picks for {done} topics. Now run:  python tools/build.py")
    if retry:
        print(f"\n{len(retry)} topics had no good photo: {', '.join(retry)}")
        print("Run  python tools/fetch_photos.py --only " + " ".join(retry))
        print("to get 6 different choices (the rejected ones are skipped). If they're still wrong, edit that")
        print("topic's \"photoQuery\" search terms in data/*.json and try again.")
    print("(You can delete the photo-candidates folder once you're happy.)")
    return 0


def run_build():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], capture_output=True, text=True, cwd=ROOT)
    out = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, (out[-1] if out else "")


def serve_picker(port=8765):
    """Open pick-photos.html in the browser. Save applies the picks and rebuilds the guide."""
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ROOT), **k)

        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")  # always show the latest page and photos
            super().end_headers()

        def do_POST(self):
            if self.path != "/save":
                self.send_error(404)
                return
            try:
                picks = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                n_photo = sum(1 for v in picks.values() if v != "none")
                n_none = sum(1 for v in picks.values() if v == "none")
                print(f"\nSaving {n_photo} topics with photos, {n_none} marked 'none of these'...")
                apply_picks(picks)
                ok, line = run_build()
                print("  build: " + line)
                msg = f"Saved photos for {n_photo} topics and rebuilt index.html." if ok else "Saved, but the build failed: " + line
                if n_none:
                    msg += f" {n_none} 'none of these' topics will get new choices next time you run the script."
                code = 200 if ok else 500
            except Exception as e:  # show the problem on the page instead of crashing
                msg, code = f"Something went wrong: {e}", 500
                print("  " + msg)
            body = msg.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    class Server(ThreadingHTTPServer):
        # On Windows, address reuse would let two copies of this script share one port,
        # so the browser could end up talking to an old one.
        allow_reuse_address = sys.platform != "win32"

    for p in range(port, port + 20):
        try:
            srv = Server(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    else:
        print("Couldn't start the picking page. Open pick-photos.html by hand instead.")
        return 1
    url = f"http://127.0.0.1:{srv.server_address[1]}/pick-photos.html"
    print(f"\nOpening the picking page: {url}")
    print("Pick photos, press 'Save my picks'. Leave this window open while you pick.")
    print("Press Ctrl+C here when you're finished.")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Run  python tools/fetch_photos.py  again any time for more choices.")
    return 0


def write_picker(meta, titles):
    done = load_done()
    # Also treat a topic as done if its photo is one of its own choices (picked with an older version).
    for k, cands in meta.items():
        if k in done or not cands:
            continue
        for f in photo_files(k):
            size = f.stat().st_size
            for c in cands:
                cf = CANDS / k / c["file"]
                if cf.exists() and cf.stat().st_size == size and cf.read_bytes() == f.read_bytes():
                    done.add(k)
    data = json.dumps({k: {"title": titles.get(k, k), "c": v} for k, v in meta.items() if v and k not in done}, ensure_ascii=False)
    PICKER.write_text("""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Pick photos</title>
<style>
body{font:15px system-ui;margin:0;padding:16px 20px 90px;background:#f4f4f1}
h1{margin:0 0 4px}.topic{background:#fff;border-radius:10px;padding:10px 12px;margin:12px 0}
.topic h2{font-size:17px;margin:0 0 8px}.topic h2 small{font-weight:normal;color:#777}
.row{display:flex;gap:8px;overflow-x:auto}
.c{flex:0 0 220px;cursor:pointer;border:4px solid transparent;border-radius:8px;position:relative;background:#eee}
.c img{width:100%;height:165px;object-fit:cover;display:block;border-radius:4px}
.c p{margin:4px;font-size:12px;color:#555;max-height:3.2em;overflow:hidden}
.c.on{border-color:#1a7f37}.c .badge{position:absolute;top:6px;left:6px;background:#1a7f37;color:#fff;border-radius:12px;padding:2px 9px;font-weight:bold;display:none}
.c.on .badge{display:block}.c a{font-size:12px}
.done{opacity:.6}.topic.none .row{display:none}
.nobtn{margin-left:10px;font-size:13px;padding:3px 10px;border-radius:6px;border:1px solid #b33;background:#fff;color:#b33;cursor:pointer}
.topic.none .nobtn{background:#b33;color:#fff}
#bar{position:fixed;left:0;right:0;bottom:0;background:#222;color:#fff;padding:12px 20px;display:flex;gap:16px;align-items:center}
#bar button{font-size:16px;padding:8px 18px;border-radius:8px;border:0;background:#1a7f37;color:#fff;cursor:pointer}
#bar label{font-size:14px}#msg{font-size:14px;color:#9fe0a8}
</style></head><body>
<h1>Pick the best photo for each topic</h1>
<p>Click the photo that shows the topic best. You can pick up to 3 per topic: click more photos to add them (the numbers show the order, and photo 1 is the main one). Click again to unselect.
If none fit, press <b>None of these</b> and you'll get 6 different choices next time. For plants and mushrooms, only pick a photo if you're sure it's the right species with its key features visible.
Your picks are remembered in this browser. Press <b>Save my picks</b> whenever you like: the photos go straight into the guide and index.html is rebuilt.</p>
<div id="list"></div>
<div id="bar"><span id="count"></span><label><input type="checkbox" id="hide"> Hide topics I've picked</label><button id="save">Save my picks</button><span id="msg"></span></div>
<script>
const D = """ + data.replace("</", "<\\/") + """;
const KEY = "sg.picks";
let picks = JSON.parse(localStorage.getItem(KEY) || "{}");
// Forget old picks for topics that have new choices, or that are no longer offered.
const stamp = id => D[id] ? D[id].c.map(c => c.url).join("|") : null;
let stamps = JSON.parse(localStorage.getItem(KEY + ".stamps") || "{}");
for (const id of Object.keys(picks)) if (!D[id] || stamps[id] !== stamp(id)) delete picks[id];
function store(){ stamps = {}; for (const id of Object.keys(picks)) stamps[id] = stamp(id);
  localStorage.setItem(KEY, JSON.stringify(picks)); localStorage.setItem(KEY + ".stamps", JSON.stringify(stamps)); }
store();
const list = document.getElementById("list");
function el(t, cls, txt){const e=document.createElement(t); if(cls) e.className=cls; if(txt!=null) e.textContent=txt; return e;}
function render(){
  list.textContent = "";
  const hide = document.getElementById("hide").checked;
  for (const [id, t] of Object.entries(D)) {
    const none = picks[id] === "none";
    const mine = none ? [] : (picks[id] || []);
    if (hide && (mine.length || none)) continue;
    const box = el("div", "topic" + (mine.length || none ? " done" : "") + (none ? " none" : ""));
    const h = el("h2", null, t.title + " "); h.appendChild(el("small", null, "(" + id + ")"));
    const nb = el("button", "nobtn", none ? "None of these (click to undo)" : "None of these");
    nb.addEventListener("click", () => { if (none) delete picks[id]; else picks[id] = "none"; store(); render(); });
    h.appendChild(nb); box.appendChild(h);
    const row = el("div", "row");
    for (const c of t.c) {
      const idx = mine.indexOf(c.n);
      const card = el("div", "c" + (idx >= 0 ? " on" : ""));
      const img = el("img"); img.src = "photo-candidates/" + id + "/" + c.file; img.loading = "lazy"; card.appendChild(img);
      card.appendChild(el("span", "badge", String(idx + 1)));
      card.appendChild(el("p", null, c.caption + " (" + c.license + ", " + c.credit + ")"));
      if (/^https:/.test(c.source)) { const a = el("a", null, "source"); a.href = c.source; a.target = "_blank"; a.addEventListener("click", ev => ev.stopPropagation()); card.appendChild(a); }
      card.addEventListener("click", () => {
        const cur = Array.isArray(picks[id]) ? picks[id] : []; const i = cur.indexOf(c.n);
        if (i >= 0) cur.splice(i, 1); else if (cur.length < 3) cur.push(c.n); else { alert("Up to 3 photos per topic. Click a selected one to unselect it first."); return; }
        if (cur.length) picks[id] = cur; else delete picks[id];
        store(); render();
      });
      row.appendChild(card);
    }
    box.appendChild(row); list.appendChild(box);
  }
  const ks = Object.keys(picks).filter(k => D[k]);
  const nn = ks.filter(k => picks[k] === "none").length;
  if (!Object.keys(D).length) list.appendChild(el("p", null, "Nothing left to pick. Run python tools/fetch_photos.py again for more topics."));
  document.getElementById("count").textContent = (ks.length - nn) + " picked, " + nn + " none fit, " + (Object.keys(D).length - ks.length) + " to go";
}
document.getElementById("hide").addEventListener("change", render);
document.getElementById("save").addEventListener("click", async () => {
  const btn = document.getElementById("save");
  if (location.protocol.startsWith("http")) {
    btn.disabled = true; btn.textContent = "Saving and rebuilding...";
    try {
      const r = await fetch("/save", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(picks)});
      const msg = await r.text();
      document.getElementById("msg").textContent = msg;
      if (r.ok) { setTimeout(() => { location.href = location.pathname + "?t=" + Date.now(); }, 2500); }
    } catch (e) {
      document.getElementById("msg").textContent = "Couldn't reach the script. Is the command window still open?";
    }
    btn.disabled = false; btn.textContent = "Save my picks";
    return;
  }
  const blob = new Blob([JSON.stringify(picks, null, 1)], {type: "application/json"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "picks.json"; a.click();
});
render();
</script></body></html>""", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="topic ids to fetch (even if they already have a photo)")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many topics")
    ap.add_argument("--choices", type=int, default=6, help="photos to offer per topic (default 6)")
    ap.add_argument("--redo", action="store_true", help="also redo topics whose photo is a .jpg")
    ap.add_argument("--refresh", action="store_true", help="search again even if choices were already downloaded")
    ap.add_argument("--apply", nargs="?", const=None, default=False, metavar="PICKS_JSON",
                    help="apply picks.json saved from pick-photos.html (default: Downloads/picks.json)")
    ap.add_argument("--pick", action="store_true", help="just open the picking page (no new searches)")
    ap.add_argument("--no-pick", action="store_true", help="search only; don't open the picking page afterwards")
    ap.add_argument("--auto", action="store_true", help="skip picking: take the first photo found")
    ap.add_argument("--per-topic", type=int, default=1, help="with --auto: photos per topic (default 1)")
    args = ap.parse_args()

    IMAGES.mkdir(exist_ok=True)
    if REJECTED_FILE.exists():
        REJECTED.update(json.loads(REJECTED_FILE.read_text(encoding="utf-8")))
    if args.apply is not False:
        return apply_picks(args.apply)
    if args.pick:
        if not PICKER.exists():
            print("No choices downloaded yet. Run  python tools/fetch_photos.py  first.")
            return 1
        # Rebuild the page first: the one on disk may be old and still list finished topics.
        meta_path = CANDS / "candidates.json"
        if meta_path.exists():
            write_picker(json.loads(meta_path.read_text(encoding="utf-8")), {e["id"]: e["title"] for e in load_entries()})
        return serve_picker()

    entries = [e for e in load_entries() if e["category"] not in SKIP_CATEGORIES]
    titles = {e["id"]: e["title"] for e in entries}
    if args.only:
        todo = [e for e in entries if e["id"] in set(args.only)]
    else:
        done = load_done()

        def wanted(e):
            files = photo_files(e["id"])
            if not files:
                return True
            return args.redo and e["id"] not in done and not any(f.suffix.lower() == ".webp" for f in files)
        todo = [e for e in entries if wanted(e)]
    todo.sort(key=lambda e: search_name(e)[0] != "inat")  # plants and animals first
    if args.auto:
        return auto_mode(todo[: args.limit] if args.limit else todo, args.per_topic)

    CANDS.mkdir(exist_ok=True)
    meta_path = CANDS / "candidates.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    if not args.refresh and not args.only:
        todo = [e for e in todo if not meta.get(e["id"])]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(todo)} topics to search, up to {args.choices} choices each. This takes a while.\n")
    if not pixabay_key():
        print("Tip: add a free Pixabay key for more photos and fewer waits (see the top of this script).\n")
    again = set()
    n = 0
    while n < len(todo):  # topics cut short by a busy site are added to the end for one more try
        e = todo[n]
        n += 1
        print(f"[{n}/{len(todo)}] {e['title']}")
        if not available("Commons") and (not pixabay_key() or not available("Pixabay")):
            wait = PAUSED["Commons"] - time.time()
            print(f"    Every site is busy. Waiting {max(1, round(wait / 60))} min before going on...")
            time.sleep(max(0, wait))
        found = find_photos(e, args.choices)
        if not found and e["id"] not in again and not available("Commons"):
            again.add(e["id"])
            todo.append(e)
            print("    will try this one again at the end")
        folder = CANDS / e["id"]
        folder.mkdir(exist_ok=True)
        for old in folder.glob("*.jpg"):
            old.unlink()
        saved = []
        for i, ph in enumerate(found, 1):
            fname = f"{i}.jpg"
            if download(ph["url"], folder / fname):
                saved.append(dict(ph, n=i, file=fname))
            time.sleep(1)
        meta[e["id"]] = saved
        if e["id"] in load_done():
            DONE_FILE.write_text(json.dumps(sorted(load_done() - {e["id"]}), indent=1), encoding="utf-8")
        print(f"    {len(saved)} choices saved" if saved else "    nothing with an open licence found")
        meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        write_picker(meta, titles)  # update as we go, so you can start picking early
    write_picker(meta, titles)
    if args.no_pick:
        print(f"\nDone. Run  python tools/fetch_photos.py --pick  to choose photos.")
        return 0
    return serve_picker()


def auto_mode(todo, per_topic):
    print(f"{len(todo)} topics need photos. This takes a few seconds per topic.\n")
    new_credits, added, missed = [], [], []
    for n, e in enumerate(todo, 1):
        print(f"[{n}/{len(todo)}] {e['title']}")
        found = find_photos(e, per_topic)
        if not found:
            print("    nothing with an open licence found")
            missed.append(e)
            continue
        for i, ph in enumerate(found):
            fname = f"{e['id']}{'' if i == 0 else '-' + str(i + 1)}.jpg"
            if download(ph["url"], IMAGES / fname):
                new_credits.append({"file": fname, "caption": ph["caption"], "credit": ph["credit"],
                                    "license": ph["license"], "source": ph["source"]})
                added.append((e, fname, ph))
                print(f"    saved images/{fname}  ({ph['license']}, {ph['credit'][:40]})")
            time.sleep(1)

    if new_credits:
        exists = CREDITS.exists()
        with CREDITS.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["file", "caption", "credit", "license", "source"])
            if not exists:
                w.writeheader()
            w.writerows(new_credits)
        skip_list.update()

    # A page to check every new photo quickly.
    rows = "".join(
        f'<figure><img src="images/{html.escape(f)}" loading="lazy"><figcaption><b>{html.escape(e["title"])}</b><br>'
        f'file: images/{html.escape(f)}<br>{html.escape(ph["license"])} · {html.escape(ph["credit"][:60])}<br>'
        f'<a href="{html.escape(ph["source"])}">source</a></figcaption></figure>' for e, f, ph in added)
    miss = "".join(f"<li>{html.escape(e['id'])}.jpg: {html.escape(e['title'])}</li>" for e in missed)
    REVIEW.write_text(f"""<!DOCTYPE html><meta charset="utf-8"><title>Photo review</title>
<style>body{{font:15px system-ui;margin:20px}}main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}}
figure{{margin:0;border:1px solid #ccc;border-radius:8px;padding:8px}}img{{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:6px}}</style>
<h1>Check each photo</h1><p>Does it clearly show the topic? For plants: is it really that species, and are the key features visible?
Delete wrong photos from the images folder (and their line in images/credits.csv), then run <code>python tools/build.py</code>.</p>
<main>{rows or '<p>No new photos this time.</p>'}</main>
<h2>Still missing ({len(missed)})</h2><ul>{miss}</ul>""", encoding="utf-8")

    print(f"\nDone: {len(added)} photos saved, {len(missed)} topics still without one.")
    print(f"Now open {REVIEW.name} to check them, then run:  python tools/build.py")


if __name__ == "__main__":
    sys.exit(main())

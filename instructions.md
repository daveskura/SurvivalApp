# Offline Survival Guide: Canada (prototype)

A survival knowledge base stored as plain JSON files, plus a single HTML page that
reads it with no internet. The goal is to turn this into a free Android and iPhone app.

## Try it

- **Easiest:** open `dist/survival-guide.html`. It is one self-contained file (about 145 KB)
  with the viewer and all content inside. Copy it to a phone and open it in the browser,
  or double-click it on a computer.
- **While editing content:** open `index.html` (it loads `kb.bundle.js` next to it).

After changing anything in `data/`, rebuild:

```
python3 tools/build.py
```

The build checks every file (required fields, valid regions and seasons, no duplicate ids,
every "related" and "lookalike" link points to a real entry) and refuses to write output if
anything is wrong. It produces:

| File | What it is |
|---|---|
| `kb.bundle.js` | Data as a script, used by `index.html` |
| `dist/kb.json` | All content in one JSON file. This is what the mobile app will ship. |
| `dist/survival-guide.html` | Viewer and data in one file |

## Folder layout

```
data/_categories.json   categories, regions, seasons, featured emergency topics
data/<category>.json    one file per category, each holding a list of entries
tools/build.py          validator and bundler (Python 3, no packages needed)
index.html              the viewer
```

## Entry format

Every entry lives in its category file under `"entries"`:

```json
{
  "id": "cattail",                       // unique, lowercase-with-dashes, used in links
  "title": "Cattail",
  "summary": "One or two plain sentences.",
  "tags": ["cattail", "wetland"],        // search words
  "problems": ["hungry", "need tinder"], // plain-language problems; power the "I have a problem" screen
  "regions": ["all"],                    // ids from _categories.json
  "seasons": ["all"],                    // spring | summer | fall | winter | all
  "priority": "critical | high | normal",
  "steps": ["Numbered instructions, in order."],
  "sections": [{ "heading": "...", "text": "...", "list": ["..."] }],
  "warnings": ["Shown in a red box at the top."],
  "related": ["other-entry-id"],

  "plant": {                             // optional, for plant and fungus entries
    "latin": "Typha latifolia",
    "identify": ["Key features to check"],
    "edibleParts": ["What to eat and how"],
    "uses": ["Medicinal or other uses"],
    "habitat": "Where it grows",
    "when": "When to find it",
    "lookalikes": [{ "name": "Blue flag iris", "id": "blue-flag-iris", "note": "How to tell apart" }]
  }
}
```

Only `id`, `title`, `summary`, `tags`, `regions`, `seasons` and `priority` are required.
Everything else is optional, so a new entry can start small.

## What the viewer does

- Search with plain words ("stop bleeding", "charge phone", "fell through ice"), with a small synonym list.
- Browse 15 categories; "I have a problem" list built from the `problems` field.
- Emergency tab with every critical topic.
- Region and season filters (remembered on the device).
- Dark mode by default (saves battery on OLED phones), large-text option, saved topics.
- Plant pages show identification, edible parts, and dangerous lookalikes linked to their own pages.

## Content status

106 starter topics written from general survival and first-aid knowledge. **They have not been
reviewed by a medical professional, a botanist or a wilderness instructor.** Before a public
release, each topic should be checked by a qualified reviewer, and plant entries need photos or
drawings, since identification from text alone is risky.

## Path to a phone app

1. Keep growing and reviewing `data/`.
2. Add plant photos (stored locally, compressed) and a `"images"` field.
3. Wrap the viewer as an app. Two good options:
   - **Capacitor** (wraps this same HTML into real Android and iOS apps; least rework).
   - **PWA** (installable from a website, works offline after first visit; no app store needed, but iPhone support is weaker).
4. Ship `dist/kb.json` inside the app so nothing needs downloading after install.

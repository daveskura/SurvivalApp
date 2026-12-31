# Offline Survival Guide: Canada

A survival knowledge base stored as plain JSON files, with a single-page app that works with no internet.
The app is that one complete HTML page, which people put on their own device. There is no native Android or Apple app.

## Architecture

`tools/build.py` combines `app.html` (the viewer), `data/*.json` (the content), `images/` (the photos) and `lib/` (the QR code tools) into one file, `index.html`. Nothing in it loads from the internet. It reaches people in two ways:

| | Installed from the website | Downloaded or shared file |
|---|---|---|
| **How** | Open the https address, then **Install** or **Add to Home Screen** | Save `index.html`, or use "Save or send a copy of the guide" in the app |
| **Files needed** | `index.html`, `sw.js`, `manifest.webmanifest`, `icon-192.png` and `icon-512.png` | `index.html` only |
| **Works offline because** | `sw.js` saves the page in the browser's storage | The whole guide is in the file |
| **Updates** | `sw.js` gets the new version when the app is opened online; it shows the next time the app is opened | Never; send or download a new file |
| **Best for** | iPhone, iPad and Android | Computers, backups, and sharing with no internet |

**Limits to design around**

- **iPhone and iPad:** the Files app previews an HTML file without running its scripts, and Safari doesn't offer to open one. A downloaded copy is not usable there, so people need to install from the website.
- **Android:** Chrome can usually open a downloaded file, but this depends on the file manager. Camera, location and saved data may not work from a file, so test on real phones before relying on them.
- **Computers:** a downloaded file runs in full in Chrome. What other browsers save for a local file can vary, and moving or renaming the file can hide what was entered.
- **Saved data belongs to one copy.** `localStorage` is separate for the website and for each downloaded file. On iPhone, the installed app is also separate from Safari. People should install first, enter family info in the copy they will keep, and use the backup files to move it.
- **Safari can erase a site that is not installed.** After seven days of Safari use without a visit, it can delete the site's `localStorage` and offline copy ([WebKit's explanation](https://webkit.org/?p=10218)). In an iPhone or iPad browser, the app shows a warning to install first (`iosTabNote` in `app.html`).
- **Clearing browser data** erases family info and the vault, and can erase the installed copy.
- **Low storage:** a browser can clear a site's data by itself when the device runs low on space. When someone saves family info or the vault, the app asks the browser to keep it (`navigator.storage.persist()`, `askKeep` in `app.html`). The browser can refuse, so the note on those pages shows its real answer. A yes doesn't cover the owner clearing data or a lost device, and Safari's seven-day rule may still apply to a page that is not installed. Backups still matter.

Keep it to one file: don't add anything that loads from a web address, because it would fail offline.

## Files

| File | What it is |
|---|---|
| `index.html` | **The app.** Viewer, all content and all photos in one file. Open it anywhere, host it on GitHub Pages, or copy it to a phone. Generated: don't edit it by hand. |
| `app.html` | The editing copy of the viewer (loads `kb.bundle.js`). Change the look and behaviour here. |
| `data/*.json` | The content, one file per category. `data/_categories.json` lists categories, regions and the featured emergency topics. |
| `images/` | Photos, named after topic ids, plus `images/credits.csv`. |
| `images-needed.csv` | Every topic that still has no photo, with the file name to use. |
| `lib/` | QR code maker ([qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator), MIT) and scanner ([jsQR](https://github.com/cozmo/jsQR), Apache 2.0), built into `index.html` so they work offline. |
| `LICENSE`, `LICENSE-TEXT.txt` | The licenses: MIT for the code, CC BY-NC-ND 4.0 for the guide's text and diagrams. The README explains what each covers. |
| `tools/build.py` | Checks everything and rebuilds `index.html`, `kb.bundle.js` and `sw.js`. |

After any change, run:

```
python3 tools/build.py
```

It needs Python 3. For automatic photo shrinking, also run `pip install pillow` once.
The build refuses to write anything if it finds a mistake (a missing field, a broken link between topics, a duplicate id) and tells you where.

## Adding photos

1. Open `images-needed.csv`. The first column is the file name to use, for example `water-hemlock.jpg`.
2. Save your photo into `images/` with that name. JPG, PNG or WebP, any size. The build shrinks it to 480 px automatically (into `images/_small/`).
3. For more than one photo of a topic, add `-2`, `-3`: `water-hemlock-2.jpg`. They show in that order.
4. Add a line to `images/credits.csv`:

   ```
   file,caption,credit,license,source
   water-hemlock-2.jpg,Chambered root of water hemlock,Jane Smith,CC BY-SA 4.0,https://commons.wikimedia.org/wiki/File:...
   ```

   For your own photos, put your name and something like "Own work" or "CC BY 4.0".
5. Run the build. The photo appears on its page, as a thumbnail in lists, and on the Photo credits page.

To replace a photo, delete the old file and add the new one with the same name.

**Licences:** only use photos you took yourself, or ones with an open licence (CC0, public domain, CC BY, CC BY-SA). Avoid "NC" (non-commercial) and "ND" (no derivatives) if the app might ever be sold or modified. Wikimedia Commons and iNaturalist (filter by licence) are good sources.

**For plants:** show the features people need to check: leaves, flowers, berries, stems, roots. A second photo of the key difference from a dangerous lookalike is very valuable.

## Finding photos automatically (Windows)

`tools/fetch_photos.py` looks up openly licensed photos for every topic that has none, saves them into `images/` with the right names, and fills in `images/credits.csv`. Plants, trees and animals come from iNaturalist (searched by scientific name). Everything else comes from Wikimedia Commons, then Pixabay, then Openverse. It only accepts CC0, public domain, CC BY, CC BY-SA and Pixabay-licence photos.

**One-time setup**
1. Install Python from https://www.python.org/downloads/ . On the first installer screen, tick **"Add python.exe to PATH"**.
2. Open the `SurvivalApp` folder in File Explorer, click the address bar, type `cmd` and press Enter. A command window opens in that folder.
3. Type `pip install pillow` and press Enter.
4. Recommended: get a free Pixabay key. Sign up at https://pixabay.com, open https://pixabay.com/api/docs/ while logged in, and copy the key shown there. Save it as the only line in `tools\pixabay-key.txt`. Git ignores that file, so the key stays private.

**Each time**
1. In that command window, type `python tools\fetch_photos.py` and press Enter. It downloads up to 6 choices per topic into a `photo-candidates` folder (try `--limit 10` first). Wikimedia allows only about one search every half minute, so the script paces itself. Openverse allows only 10 searches a day without an account. Add `--redo` to also offer new choices for topics whose photo is a `.jpg` (the hand-checked `.webp` photos are left alone).
2. When it finishes, the picking page opens in your browser by itself. Click the best photo for each topic, up to 3 (photo 1 is the main one). If none fit, press **None of these**. For plants and mushrooms, only pick a photo if you're sure it's the right species.
3. Press **Save my picks** whenever you like. The photos go into `images\`, `images\credits.csv` is updated and `index.html` is rebuilt automatically. Pixabay photos are also added to `.gitignore`, so they stay on your PC and are never uploaded to GitHub. Leave the command window open while you pick, and press Ctrl+C in it when you're done.
4. Run `python tools\fetch_photos.py` again later for topics you skipped or marked "None of these". Rejected photos are never offered again.

To reopen the picking page without searching, run `python tools\fetch_photos.py --pick`. (Without the script running, you can still open `pick-photos.html` directly: Save then downloads `picks.json`, which `python tools\fetch_photos.py --apply` reads from your Downloads folder.)

**Steering the search:** each topic in `data\*.json` has a `photoQuery` list of search terms, most specific first, e.g. `"photoQuery": ["rocket stove cooking", "rocket stove"]`. Edit them and run `python tools\fetch_photos.py --only rocket-stove` to get new choices for one topic. Plants and animals are searched on iNaturalist by scientific name instead, unless they have a `photoQuery`.

Other options: `--choices 10` for more choices per topic, `--refresh` to search again for topics that already have choices, and `--auto` to skip picking and take the first photo found. Topics with no choices stay in `images-needed.csv` for you to fill by hand.

## Adding or editing content

Each topic is an entry in its category file:

```json
{
  "id": "cattail",                       // unique, lowercase-with-dashes; also the photo file name
  "title": "Cattail",
  "summary": "One or two plain sentences.",
  "tags": ["cattail", "wetland"],        // search words
  "problems": ["hungry", "need tinder"], // plain-language problems for the "I have a problem" screen
  "regions": ["all"],                    // ids from _categories.json
  "seasons": ["all"],                    // spring | summer | fall | winter | all
  "priority": "critical | high | normal",
  "steps": ["Numbered instructions, in order."],
  "stepsHeading": "Immediate action",     // optional; medical topics use this label
  "phases": ["24h", "d2-3"],              // optional; ids from "phases" in _categories.json (shown on the Timeline)
  "order": 1,                              // optional; sorts topics of the same priority (used for the almanac months)
  "tool": "sky",                           // optional; adds a button: "sky" (sun and moon calendar), "me" (My family info), "savecopy" (save or send the guide)
  "mine": ["plumber", "home"],             // optional; shows these My family info answers on the topic. Names are the slots in ME_SLOTS in app.html; "person" is all family members
  "sections": [{ "heading": "...", "text": "...", "list": ["..."], "links": ["other-topic-id"], "phases": ["24h"] }],  // links and phases are optional and show as buttons under the section. "Ongoing care" and "Danger signs" headings get their own colours
  "warnings": ["Shown in a red box at the top."],
  "related": ["other-topic-id"],
  "plant": {                             // optional, for plants, trees and fungi
    "latin": "Typha latifolia",
    "identify": ["Key features"],
    "edibleParts": ["What to eat and how"],
    "uses": ["Medicinal or other uses"],
    "habitat": "Where it grows",
    "when": "When to find it",
    "lookalikes": [{ "name": "Blue flag iris", "id": "blue-flag-iris", "note": "How to tell apart" }]
  }
}
```

Only `id`, `title`, `summary`, `tags`, `regions`, `seasons` and `priority` are required.

`data/_categories.json` also holds the survival phases (`phases`), the emergency quick-reference cards on the home screen (`quickRef`, `infraFailure`), the content version and the `updated` date shown at the bottom of the app. Bump `contentVersion` and `updated` when you publish changes.

## Search and the A to Z index

Both are built inside the app from the topics, so new topics are included after a build. They use the `title`, `tags`, `problems`, section headings and text, so good `tags` matter most: each one becomes a line in the index (`#/index`).

`data/_search.json` holds the parts written by hand:

- **`means`**: everyday words and brand names, and the guide's words for them, such as `"puking": ["vomiting"]`. The search looks for both, and the index shows a "see" line. Add a line when someone searches for a word and doesn't find the right topic. The build warns if a word on the right is nowhere in the guide.
- **`best`**: the topic ids to show first for the most common searches, such as `"fire": ["fire-basics", "house-fire"]`.
- **`notInIndex`**: words left out of the index because they are no use there, such as "tips".

How results are ordered (`search` in `app.html`): a match in a title or tag counts most, then headings, the summary and the text, and rare words count for more. Words that say someone is hurt (`HURT`) move first aid up. A result can open a topic at the matching step or section (`#/e/<topic>/at/s2`). The search includes family info and elected people, but never the vault.

## The MP list

"Find your MP" (`#/reps/mp`, linked from My local numbers) is built from `data/mps.csv` (the members) and `data/mps-contacts.csv` (their phones, emails and offices, matched by Person ID). To update it after an election or by-election:

1. Download the member list as a CSV from https://www.ourcommons.ca/members/en/search and save it over `data/mps.csv`.
2. In `data/_categories.json`, under `reps`, change `asOf` (year and month) and `note` (any vacant ridings).
3. Run the build. It warns about any member with no line in `data/mps-contacts.csv`. Add one from https://www.ourcommons.ca/members/en/addresses (emails are on each member's own page). Separate several "Other offices" with ` | `.

The member file needs a riding (or constituency) column, and a name column or first and last name columns. Province, party, phone, email, address and website columns are used if they are there. The headings the build recognizes are in `REP_COLUMNS` in `tools/build.py`; it warns about any others. Rows with an end date are left out.

## The Ontario MPP and mayor lists

- **MPPs** (`#/reps/mpp`, `data/mpps.csv`): from the contact CSV at https://www.ola.org/en/members/current/contact-information, with one line per MPP. Their local office comes first; more offices go in "Other Offices", separated by ` | `.
- **Mayors and reeves** (`#/reps/mayor`, `data/mayors.csv`): the winners on https://elections2026.amo.on.ca/, with each municipal office's phone from the same site and websites from https://data.ontario.ca/dataset/municipalities. Emails are only listed where they belong to an office, such as clerk@, not to a named employee. County wardens and regional chairs are not included. The next election is in October 2030; mayors who leave before then have to be changed by hand.

Edit either file in Excel (save as "CSV UTF-8"), change `asOf` under `reps` in `data/_categories.json`, and run the build.

## Content status

320 topics in 31 categories. Written from general survival, first-aid and pharmacy knowledge; emergency phone numbers were checked against official sources in December 2026.
**Nothing has been reviewed by a doctor, pharmacist, botanist or wilderness instructor yet.** That review is essential before a public release, especially for Medications, First aid and the plant pages.

## Publishing a new version

1. Get expert review of new medical, medication and plant content.
2. Bump `contentVersion` and `updated` in `data/_categories.json`, then run the build.
3. Commit and push. GitHub Pages serves the repository at https://daveskura.github.io/SurvivalApp/, and installed copies update the next time they are opened online.
4. Check the live page on a phone: install it, turn on airplane mode and open it from its icon.

## My family info

The `#/me` page lets each person enter family members, medical details, meeting places, neighbours and important numbers. It is stored only in that browser (`localStorage`, key `sg.me`), never in the data files or `index.html`. People can share chosen entries face to face as QR codes (several codes in a row when there is a lot), scan them in with the camera or from a photo, print them, and save or restore a backup file. None of this is encrypted: not the stored info, the QR codes (`SG1:`) or the backup file.

**The checklist.** `ME_SLOTS` in `app.html` lists every question. The answers show on `#/me`, on the "My local numbers and family information" topic (`"tool": "me"`, with blanks to write on when printed), on topics that name a line in `"mine"`, in search results, and the home address on the emergency page. To add a question, add a line to `ME_SLOTS` with a new `slot` name. Don't rename or remove slots: saved entries use them. On topics marked critical that have steps, only answers already filled in are shown.

**Updating by QR.** Each entry has an `id`. A share carries that id and any others the entry is known by (`ids`), and the receiving device keeps them, so later updates find the same entry even after its name changes. Entries that were never linked are matched by name, then phone (`meSame`), or by category, name, username and account number in the vault (`vaultSame`). `pairUp` uses each existing entry only once. A locked vault is opened before matching. `#/me/duplicates` and `#/vault/duplicates` combine entries that are already in twice (`twinMerge`): a value that isn't picked goes into the notes.

## Get ready in 5 steps

The `#/setup` page is the newcomer checklist, and the home page shows its progress. Installing, and adding a family member plus a meeting place, tick themselves; people tick the rest. Ticks are stored in `localStorage` key `sg.setup`. The steps are the `SETUP` list in `app.html`.

## Private vault

The `#/vault` page holds the most sensitive details (bank, card, ID and passport numbers). It is encrypted in the browser with AES-256-GCM, using a key made from the owner's passphrase with PBKDF2-SHA256 (600,000 rounds, random salt), and stored in `localStorage` key `sg.vault`. A new passphrase needs at least 12 characters, and obviously weak ones are refused (`passWeak` in `app.html`); this is never checked when opening an existing vault. The passphrase is never stored, so a forgotten passphrase cannot be recovered. It locks after an idle time the owner chooses (1, 5, 15 or 60 minutes; default 5). It is never in the family backup or copies of the guide, and has its own encrypted backup file. Chosen items can be shared by QR code (`SV1:` codes): they are encrypted with a separate share passphrase (fresh salt and IV) before going into the codes, and the receiving phone asks for that passphrase, then saves them into its own vault.

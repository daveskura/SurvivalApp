# 🧭 Offline Survival Guide: Canada: 
https://daveskura.github.io/SurvivalApp/

**A survival guide that still works when the internet doesn't.** It has 320 topics and 644 photos and diagrams, from stopping severe bleeding to charging a phone without grid power, all in one HTML file that runs in a web browser.

### [▶ Open the guide](https://daveskura.github.io/SurvivalApp/)

<p>
  <img src="docs/screenshots/home.png" width="24%" alt="Home page with an emergency button and three choices: find an answer, my family info, private vault">
  <img src="docs/screenshots/stroke.png" width="24%" alt="Stroke topic with a FAST diagram: face, arms, speech, time">
  <img src="docs/screenshots/spruce-tips.png" width="24%" alt="Edible plant topic for spruce, fir and pine needles, with a photo">
  <img src="docs/screenshots/sun-moon.png" width="24%" alt="Sun and moon calendar showing sunrise, sunset and moon phase for Toronto">
</p>

> [!WARNING]
> **No doctor, pharmacist, botanist or wilderness instructor has reviewed this guide yet.** It is general information for when professional help isn't available, and it does not replace medical care or training. Never eat a wild plant or mushroom unless you are completely certain what it is. If you can reach 911, call 911.

## Get it on your phone or computer

**The web page is the app.** There is nothing to get from an app store. You put the complete page, about 17 MB, on your device while you still have a connection, and it works without one from then on.

| Device | Best way | How |
|---|---|---|
| **iPhone or iPad** | Install from the website | Open [the guide](https://daveskura.github.io/SurvivalApp/) in Safari, tap **Share**, then **Add to Home Screen** |
| **Android** | Install from the website, and keep the file as a backup | Open [the guide](https://daveskura.github.io/SurvivalApp/) in Chrome and tap **Install** |
| **Windows, Mac or Linux** | Download the file | Open [index.html](index.html) on GitHub, choose **Download raw file**, and open the download in your browser |

After installing, open the guide from its new icon while you're online and keep it open until the home page says **Ready offline**. The installed copy uses about 35 MB. Then turn on airplane mode and open it again, to check that it works.

**Good to know:**

- **On an iPhone or iPad, a downloaded file isn't enough.** The Files app only previews the page, so search and buttons don't work. Install it from the website instead.
- **On Android, use the installed copy for family details and the vault.** A downloaded file is a good backup for reading, but whether it opens fully and keeps what you enter depends on the browser and file manager.
- **On an iPhone or iPad, install before you enter anything.** If you only visit the website, Safari can erase the guide and everything you typed after seven days of Safari use without opening it. Details typed in Safari also don't move to the installed app. If you already entered some, save a backup in Safari and restore it in the installed app.
- **Clearing your browser's data can remove an installed copy** and everything you entered in it. The downloaded file stays, but anything you entered in it can be erased too.
- **Only the installed copy updates itself.** It checks for a new version when you open it online. To update a downloaded file, download it again.

## What it does

- **Shows newcomers where to start.** The home page has an emergency button and three choices: find an answer, family info and the vault. A 5-step checklist covers installing, testing with no internet, adding family details, sharing and backing up.
- **Finds answers quickly.** Search in your own words, such as "tooth hurts" or "pipes froze". It understands everyday words, brand names and typing mistakes, and shows the step or section that matches. You can also open the emergency topics or pick a problem.
- **Has an A to Z index.** Look up a word, like in the back of a book, and see every topic about it.
- **Fits the situation.** Filter by region of Canada and by season, or use the timeline, which runs from the first 24 hours to beyond three months. "Months without power" is a step-by-step plan for a long outage.
- **Helps you tell plants apart.** Plant pages list identifying features, and some also describe dangerous lookalikes.
- **Lists who to call.** There are emergency numbers for Canada as a whole and for every province and territory.
- **Works out sun and moon times** on your device, with no connection.
- **Keeps your family's details together.** Save contacts, meeting places and medical information, then print them or share them face to face by QR code. They stay on your device unless you share them, but they are not locked.
- **Lists every federal MP, and every MPP and mayor in Ontario.** Search by place or name with no internet, see their phone numbers and offices, and save yours to your family info.
- **Locks away sensitive details.** An encrypted vault holds things like ID and account numbers, and opens only with your passphrase. You can share items you choose by encrypted QR code. A forgotten passphrase can't be recovered.
- **Passes itself on.** You can save or send a copy of the whole guide from inside the app.

You can also save topics, print them, enlarge the text, and switch between light and dark.

### Topics

| Area | Categories |
|---|---|
| **Emergencies and health** | Emergency first steps, First aid, Medications, Emergency phone numbers, Worst-case scenarios |
| **Staying alive outdoors** | Cold & weather, Water, Fire, Shelter, Navigation & signals |
| **Food** | Edible plants, Fishing, Hunting & trapping, Growing food, Food safety & storage |
| **Nature** | Trees & regional guides, Medicinal plants, Dangerous plants, Wildlife & tracking, Insects & bugs |
| **Long outages** | Preparation, Sanitation & hygiene, Rural (no power or gas), Neighbours & community, Pets & livestock |
| **Power and skills** | Power, electronics & phone, Fuel, DIY projects, Radio, flags & Morse, Boating & sailing, Charts & almanac |

## Your information stays with you

There are no accounts and no analytics. Family details and the vault are stored in your browser on your device, and the guide never uploads them. They are not included when you send someone a copy of the guide.

**Family details are private, but not locked.** They leave your device only when you share them by QR code, print them or save a backup file. Anyone using your unlocked phone can read them, and the QR codes and the backup file are not encrypted.

**The vault is encrypted** with AES-256-GCM, using a key made from your passphrase. [NIST expects AES to stay secure](https://csrc.nist.gov/projects/post-quantum-cryptography/faqs) even against quantum computers, so the weak point is a passphrase that is easy to guess. The app refuses obviously weak ones, but it can't spot every easy guess, so use four or five random words. You can share items you choose by QR code, encrypted with a passphrase you set for that share. The vault's backup file is encrypted too.

**Nobody can recover a forgotten passphrase.** Write it on paper and keep it somewhere safe, away from the phone.

**Save a backup of each.** Clearing your browser's data or losing the phone loses both the family details and the vault, and each has its own backup.

## How it is designed

The app is one self-contained HTML page, with no native Android or Apple version. The text, photos, search, sun and moon calculations and QR code tools are all inside `index.html`, so it needs no server, account or connection once it is on a device.

```
data/*.json  ┐
images/      ├─ tools/build.py ─► index.html ─┬─► installed from the website
app.html     │                                └─► downloaded or shared as a file
lib/         ┘
```

- **One file can be passed along.** It can go to Android phones and computers by USB stick, Bluetooth or a phone's hotspot when the internet is down.
- **One version runs everywhere.** Phones and computers use the same page, with no app store in between.
- **The website copy can be installed.** A small service worker, `sw.js`, saves the page on the device so its icon opens it offline.

The trade-off is that the browser is in charge of storage. It holds the installed copy and anything you enter, which is why backups matter.

## Build on it

The content is plain JSON and the viewer is one HTML page with no framework. You can use the code to make a guide of your own, for another region or subject, with your own text.

The guide's text has a stricter license. You can change it for your own use, but you can't share a changed or translated version without permission. See [License](#license).

| Path | What it is |
|---|---|
| `data/*.json` | The topics, one file per category |
| `app.html` | The viewer: edit this to change how the app looks or works |
| `images/` | Photos and their credits |
| `tools/build.py` | Checks the content and builds the app |
| `index.html` | The finished app, generated by the build, so don't edit it by hand |

To make a change:

1. Read [Photos that are not in this repository](#photos-that-are-not-in-this-repository). Building replaces the ready-made `index.html`, and without those photos yours will have 278 instead of 644.
2. Install Python 3, then run `pip install pillow` once.
3. Edit the files in `data/` or `app.html`.
4. Run `python3 tools/build.py` (on Windows, `python tools\build.py`). If it finds a mistake, such as a missing field or a broken link between topics, it tells you where and writes nothing.
5. Open `index.html` to see the result.

If you use `tools/fetch_photos.py` to find photos, first change `CONTACT` near the top to your own email address. The script sends it to the photo sites.

[instructions.md](instructions.md) covers the topic format, adding photos and the photo finder.

## Photos that are not in this repository

366 of the photos in the app come from Pixabay. The [Pixabay Content License](https://pixabay.com/service/license-summary/) does not allow sharing its photos on their own, so those files are not in `images/`. The ready-made `index.html` already shows every photo, so you don't need to do anything just to use the guide.

To include them in your own build:

1. Open [images/credits.csv](images/credits.csv) and find the rows whose license is `Pixabay Content License`.
2. Open each row's `source` link and download the photo from Pixabay.
3. Save it in `images/` under the exact name in the `file` column.
4. Run the build.

You can do this for as many photos as you like, because topics without a photo still work.

`.gitignore` lists these file names so that they are not committed by accident. `tools/fetch_photos.py` adds any new Pixabay photo it saves to that list. After adding one by hand, with its row in `images/credits.csv`, run `python3 tools/skip_list.py`.

## License

Copyright © 2026 David Skura. The code and the guide's text have different licenses.

- **The app's code** is free to use, copy and adapt under the [MIT License](LICENSE). This covers `app.html`, `sw.js` and `tools/`, apart from any guide text inside them.
- **The guide's text and diagrams** are under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/) ([full license](LICENSE-TEXT.txt)). This covers the topics in `data/` and the drawings in `diagrams/`, and the copies built into `index.html` and the app. You can share them for free, unchanged and with David Skura credited. You can't sell them or share a changed version.

**Passing along the whole app is welcome**, as long as it is free and unchanged.

These keep their own terms:

- **Photos.** Each photo keeps its own license, listed with its creator and source in [images/credits.csv](images/credits.csv). This also applies to the copies built into `index.html` and the app.
- **Bundled libraries in `lib/`.** The QR code scanner, [jsQR](https://github.com/cozmo/jsQR), is under the [Apache License 2.0](lib/jsQR-LICENSE.txt). The QR code maker, [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator), is under its own MIT license.

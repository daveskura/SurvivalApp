# Offline Survival Guide: Canada

A survival guide app that works with no internet. See [instructions.md](instructions.md) for how it is organized and built.

## License

The code in this repository is free to use, copy and adapt under the [MIT License](LICENSE).

The MIT License does not cover:

- **Photos.** Each photo keeps its own license, listed with its creator and source in [images/credits.csv](images/credits.csv). This also applies to the copies built into `index.html` and the app.
- **Bundled libraries in `lib/`.** The QR code scanner, [jsQR](https://github.com/cozmo/jsQR), is under the [Apache License 2.0](lib/jsQR-LICENSE.txt). The QR code maker, [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator), is under its own MIT license.

## Photos that are not in this repository

369 of the photos in the app come from Pixabay. The [Pixabay Content License](https://pixabay.com/service/license-summary/) does not allow sharing its photos on their own, so those files are not in `images/`. The ready-made `index.html` already shows every photo, so you don't need to do anything just to use the guide.

Rebuilding with `python3 tools/build.py` replaces `index.html` with one that only has the photos in your `images/` folder. To include the Pixabay photos in your own build:

1. Open [images/credits.csv](images/credits.csv) and find the rows whose license is `Pixabay Content License`.
2. Open each row's `source` link and download the photo from Pixabay.
3. Save it in `images/` under the exact name in the `file` column.
4. Run `pip install pillow` once, then `python3 tools/build.py`.

You can do this for as many photos as you like. Topics without a photo still work. `.gitignore` lists these file names so that they are not committed by accident. `tools/fetch_photos.py` adds any new Pixabay photo it saves to that list. After adding one by hand, with its row in `images/credits.csv`, run `python3 tools/skip_list.py`.

// Copies the built guide (../index.html and its icons) into www/ so Capacitor bundles it
// inside the app. Run tools/build.py first so index.html is up to date.
const fs = require("fs");
const path = require("path");
const root = path.resolve(__dirname, "..", "..");
const www = path.resolve(__dirname, "..", "www");
fs.rmSync(www, { recursive: true, force: true });
fs.mkdirSync(www, { recursive: true });
for (const f of ["index.html", "icon-192.png", "icon-512.png", "manifest.webmanifest"]) {
  fs.copyFileSync(path.join(root, f), path.join(www, f));
}
const cats = JSON.parse(fs.readFileSync(path.join(root, "data", "_categories.json"), "utf8"));
const version = cats.contentVersion || "0.0.0";
fs.writeFileSync(path.join(www, "version.txt"), version);
const mb = (fs.statSync(path.join(www, "index.html")).size / 1048576).toFixed(1);
console.log(`Copied the guide into www/ (index.html ${mb} MB, content version ${version})`);

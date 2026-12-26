// Builds the signed release APK and copies it to mobile/release/ with a readable name.
const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const os = require("os");

const android = path.resolve(__dirname, "..", "android");
const env = { ...process.env };
// Capacitor needs Java 21. Use Android Studio's built-in Java if JAVA_HOME isn't already Java 21+.
const studioJava = "C:/Program Files/Android/Android Studio/jbr";
if (process.platform === "win32" && fs.existsSync(studioJava) && !/jdk-2[1-9]|jbr/i.test(env.JAVA_HOME || "")) {
  env.JAVA_HOME = studioJava;
}
const signing = process.env.SURVIVAL_SIGNING || path.join(os.homedir(), "SurvivalApp-signing", "signing.properties");
if (!fs.existsSync(signing)) {
  console.error(`No signing key found at ${signing}. Restore the SurvivalApp-signing folder from your backup first.`);
  process.exit(1);
}
const gradlew = path.join(android, process.platform === "win32" ? "gradlew.bat" : "gradlew");
const r = spawnSync(`"${gradlew}" assembleRelease`, { cwd: android, env, stdio: "inherit", shell: true });
if (r.status !== 0) process.exit(r.status || 1);

const built = path.join(android, "app", "build", "outputs", "apk", "release", "app-release.apk");
const version = fs.readFileSync(path.resolve(__dirname, "..", "www", "version.txt"), "utf8").trim();
const outDir = path.resolve(__dirname, "..", "release");
fs.mkdirSync(outDir, { recursive: true });
const out = path.join(outDir, `SurvivalGuide-${version}.apk`);
fs.copyFileSync(built, out);
console.log(`\nDone: ${out} (${(fs.statSync(out).size / 1048576).toFixed(1)} MB)`);

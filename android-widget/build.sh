#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/build-tools/35.0.0:$PATH"
jarfile="$ANDROID_HOME/platforms/android-35/android.jar"
out=$(mktemp -d)
mkdir "$out/classes"
mkdir -p "$out/res/drawable-nodpi"
cp ../app/static/icons/android/maskable-512.png "$out/res/drawable-nodpi/pwa_launcher.png"
aapt2 compile --dir "$out/res" -o "$out/icon.zip"
aapt2 compile --dir res -o "$out/resources.zip"
aapt2 link -o "$out/base.apk" --manifest AndroidManifest.xml -I "$jarfile" --java "$out" -A assets "$out/resources.zip" "$out/icon.zip"
python3 generate_dates.py "$out/Ramadan.java"
javac -encoding UTF-8 --release 8 -cp "$jarfile" -d "$out/classes" src/*.java "$out/Ramadan.java" "$out/tr/com/cagrivakti/widget/R.java"
jar cf "$out/app.jar" -C "$out/classes" .
d8 --lib "$jarfile" --min-api 26 --output "$out" "$out/app.jar"
python3 -c 'import zipfile,sys; d=sys.argv[1]; zipfile.ZipFile(d+"/base.apk","a").write(d+"/classes.dex","classes.dex")' "$out"
zipalign -f 4 "$out/base.apk" "$out/aligned.apk"
apksigner sign --ks "$KEYSTORE" --ks-pass env:STOREPASS --out "$APK" "$out/aligned.apk"
apksigner verify --verbose "$APK"

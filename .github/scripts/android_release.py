"""Publish the same signed Android build advertised by /api/android-release."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SIGNER = "6da70e25b7bf06e2644cc55a570e3cfc5960b3b5de552441c3f8280f55005a78"


def metadata():
    tree = ast.parse(Path("app/config/release.py").read_text())
    config = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ReleaseConfig")
    return next(ast.literal_eval(n.value) for n in config.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "ANDROID_RELEASE" for t in n.targets))


def output(*args):
    return subprocess.check_output(args, text=True)


def verify(apk, version, code):
    certs = output("apksigner", "verify", "--print-certs", apk)
    if re.findall(r"Signer #\d+ certificate SHA-256 digest: (\w+)", certs) != [SIGNER]:
        sys.exit("APK yayın imzası eşleşmedi.")
    package = output("aapt2", "dump", "badging", apk).splitlines()[0]
    fields = dict(re.findall(r"(\w+)='([^']*)'", package))
    if (fields.get("name"), fields.get("versionName"), fields.get("versionCode")) != (
            "tr.com.cagrivakti.widget", version, str(code)):
        sys.exit("APK paketi veya sürümü ANDROID_RELEASE ile eşleşmedi.")


def publish(apk, release, digest, pages):
    version = release["version"]
    tag = "android-v" + version
    for item in (r for page in pages for r in page):
        if item["tag_name"] != tag:
            continue
        asset = next((a for a in item["assets"] if a["name"] == apk.name), None)
        if item["draft"] or not asset or asset.get("digest") != "sha256:" + digest:
            sys.exit(f"{tag} mevcut ama paket farklı veya eksik. Mevcut yayın değiştirilmedi.")
        print(f"{tag} aynı APK ile zaten yayında.")
        return
    notes = (release["notes"] + "\n\nAndroid 8 ve üzeri için imzalı APK. "
             "1.15 ve sonraki sürümlerde Widget → Güncellemeleri kontrol et yolunu izleyin. "
             "Daha eski sürümlerde APK’yı mevcut uygulamanın üzerine kurun."
             f"\n\nSHA-256: `{digest}`")
    subprocess.run(["gh", "release", "create", tag, apk, "--target", os.environ["GITHUB_SHA"],
                    "--latest", "--title", "Çağrı Vakti • Android " + version, "--notes", notes],
                   check=True)


if __name__ == "__main__":
    release = metadata()
    version = release["version"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", version):
        sys.exit("Geçersiz sürüm adı.")
    apk = Path("app/static/data") / f"CagriVakti-{version}.apk"
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    temp = Path(os.environ["RUNNER_TEMP"])
    verified = temp / "verified-android.sha256"
    if sys.argv[1:] == ["--publish"]:
        if verified.read_text() != digest:
            sys.exit("Doğrulama sonrasında APK değişti.")
        publish(apk, release, digest, json.loads((temp / "releases.json").read_text()))
    else:
        verify(apk, version, release["code"])
        verified.write_text(digest)
        print(f"{apk} doğrulandı. SHA-256: {digest}")

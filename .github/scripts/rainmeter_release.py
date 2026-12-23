"""Check the website's Rainmeter package and publish it once per version."""
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rainmeter.release import CODE, FILENAME, VERSION

# Update only after reviewing a new WebView plugin release.
PLUGINS = {
    "Plugins/32bit/WebView.dll": "e7576bd0d930ed009f7924af5d7477ddb8877f83787418b366d5d03560430ab3",
    "Plugins/64bit/WebView.dll": "0cf8a120c5754761a8f891910d9277dfce228e005cf247ab11a6c2aa99feea25",
}


def verify(package):
    if not re.fullmatch(r"\d+\.\d+", VERSION) or package.name != f"CagriVakti-Rainmeter-{VERSION}.rmskin":
        sys.exit("Rainmeter dosya adı veya sürümü geçersiz.")
    data = package.read_bytes()
    if data[-16:] != struct.pack("<QB7s", len(data)-16, 0, b"RMSKIN\0"):
        sys.exit("RMSKIN son kaydı geçersiz.")
    with ZipFile(package) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            sys.exit("Paket bozuk veya yinelenen dosyalar içeriyor.")
        ini = configparser.ConfigParser(interpolation=None)
        ini.read_string(archive.read("RMSKIN.ini").decode("ascii"))
        info = ini["rmskin"]
        if info["Version"] != VERSION or info["Name"] != "Cagri Vakti - Rainmeter":
            sys.exit("RMSKIN.ini paket adı veya sürümü eşleşmedi.")
        base = "Skins/cagrivakti/"
        menu = archive.read(base + "Menu/Menu.ini").decode("utf-16")
        if f"IfCondition=VersionCode > {CODE}" not in menu.splitlines():
            sys.exit("Menüdeki güncelleme kodu sürümle eşleşmedi.")
        for skin in ["Ayarlar", "Vakitler", "GununIcerigi", "DiniGunler", "MilliGunler", "Kible"]:
            if not archive.getinfo(f"{base}{skin}/{skin}.ini").file_size:
                sys.exit(f"Boş bileşen: {skin}")
        plugins = {n for n in names if n.lower().endswith(".dll")}
        if plugins != set(PLUGINS):
            sys.exit("Beklenmeyen veya eksik Rainmeter eklentisi.")
        for name, expected in PLUGINS.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                sys.exit(f"WebView doğrulaması başarısız: {name}")
    return hashlib.sha256(data).hexdigest()


def publish(package, digest, pages):
    tag = f"rainmeter-v{VERSION}"
    for release in (r for page in pages for r in page):
        if release["tag_name"] != tag:
            continue
        asset = next((a for a in release["assets"] if a["name"] == package.name), None)
        if release["draft"] or not asset or asset.get("digest") != "sha256:" + digest:
            sys.exit(f"{tag} mevcut ama paket farklı veya eksik. Mevcut yayın değiştirilmedi.")
        print(f"{tag} aynı paketle zaten yayında.")
        return
    notes = ("Windows 10 ve üzeri için Çağrı Vakti masaüstü widgetları. "
             "[Rainmeter](https://www.rainmeter.net/) ve WebView2 gereklidir. "
             "RMSKIN dosyasını açıp Install düğmesine basın. Menüden widgetları, "
             "konumu ve boyutu ayarlayabilirsiniz."
             f"\n\nSHA-256: `{digest}`")
    subprocess.run(["gh", "release", "create", tag, package, "--target", os.environ["GITHUB_SHA"],
                    "--latest=false", "--title", "Çağrı Vakti • Rainmeter " + VERSION,
                    "--notes", notes], check=True)


if __name__ == "__main__":
    package = Path("app/static/data") / FILENAME
    digest = verify(package)
    print(f"{package} doğrulandı. SHA-256: {digest}")
    if sys.argv[1:] == ["--publish"]:
        pages = json.loads((Path(os.environ["RUNNER_TEMP"]) / "releases.json").read_text())
        publish(package, digest, pages)

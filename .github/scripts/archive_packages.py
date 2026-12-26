"""Archive known historical builds and prune only verified, superseded packages."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from android_release import metadata
sys.path.insert(0, str(Path.cwd()))
from rainmeter.release import VERSION

DATA = Path("app/static/data")
PATTERN = re.compile(r"CagriVakti-(Rainmeter-)?(\d+\.\d+(?:\.\d+)?)\.(apk|rmskin)")
CURRENT = {"android": metadata()["version"], "rainmeter": VERSION}
KNOWN = json.loads(Path(__file__).with_name("historic-builds.json").read_text())


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def releases():
    pages = json.loads(gh("api", "--paginate", "--slurp",
                          "repos/{owner}/{repo}/releases?per_page=100"))
    return {r["tag_name"]: r for page in pages for r in page}


def verified(item, path, digest):
    return (item and not item["draft"] and not item["prerelease"]
            and any(a["name"] == path.name and a["state"] == "uploaded"
                    and a.get("digest") == "sha256:" + digest
                    and a["size"] == path.stat().st_size for a in item["assets"]))


def version(s):
    return tuple(map(int, s.split(".")))


def main():
    published = releases()
    builds = []
    ready = set()
    for path in sorted(DATA.iterdir()):
        match = PATTERN.fullmatch(path.name)
        if not match or path.is_symlink() or not path.is_file():
            continue
        rain, number, suffix = match.groups()
        if bool(rain) != (suffix == "rmskin"):
            continue
        platform = "rainmeter" if rain else "android"
        tag = f"{platform}-v{number}"
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if number == CURRENT[platform]:
            if verified(published.get(tag), path, digest):
                ready.add(platform)
            continue
        if version(number) >= version(CURRENT[platform]):
            continue
        if tag not in published and KNOWN.get(path.name) == digest:
            gh("release", "create", tag, str(path), "--latest=false",
               "--target", os.environ["GITHUB_SHA"], "--title",
               f"Çağrı Vakti • {platform.title()} {number} (Arşiv)",
               "--notes", f"Eski sürüm. Güncel sürümü kullanmanız önerilir.\n\nSHA-256: `{digest}`")
        builds.append((platform, tag, path, digest))
    if not builds:
        return
    published = releases()
    remove = []
    for platform, tag, path, digest in builds:
        if platform not in ready:
            print("Güncel yayın bekleniyor:", platform)
            continue
        if not verified(published.get(tag), path, digest):
            sys.exit(f"Arşiv doğrulanamadı: {path.name}")
        remove.append(str(path))
    if remove:
        subprocess.run(["git", "rm", "--", *remove], check=True)


if __name__ == "__main__":
    main()

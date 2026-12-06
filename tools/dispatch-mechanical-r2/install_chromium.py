"""Verify and install an immutable, unbranded Chromium snapshot in private tooling."""
import base64
import hashlib
import json
import os
from pathlib import PurePosixPath
import shutil
import stat
import subprocess
from urllib.parse import quote, urlencode
import urllib.request
import zipfile

TOTAL_BYTES = 1536 * 1024 * 1024


def snapshot_url(pin):
    name = quote(pin["object"], safe="")
    query = urlencode({"generation": pin["generation"], "alt": "media"})
    return f"https://storage.googleapis.com/download/storage/v1/b/{pin['bucket']}/o/{name}?{query}"


def download_snapshot(archive, pin):
    sha256 = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    count = 0
    with urllib.request.urlopen(snapshot_url(pin), timeout=30) as response, archive.open("xb") as file:
        generation = response.headers.get("x-goog-generation")
        if generation is not None and generation != pin["generation"]:
            raise ValueError("Chromium response generation differs from reviewed snapshot")
        while chunk := response.read(1024 * 1024):
            count += len(chunk)
            if count > pin["archive_bytes"]:
                raise ValueError("Chromium snapshot exceeds its reviewed size")
            sha256.update(chunk)
            md5.update(chunk)
            file.write(chunk)
    if (count != pin["archive_bytes"]
            or base64.b64encode(md5.digest()).decode("ascii") != pin["archive_md5_base64"]):
        raise ValueError("Chromium snapshot size or MD5 differs from official object metadata")
    return sha256.hexdigest()


def extract_snapshot(archive, directory, *, maximum_bytes):
    directory.mkdir()
    seen = set()
    with zipfile.ZipFile(archive) as package:
        members = package.infolist()
        if len(members) > 10_000 or sum(member.file_size for member in members) > maximum_bytes:
            raise ValueError("Expanded Chromium snapshot exceeds its scratch budget")
        for member in members:
            name = PurePosixPath(member.filename)
            mode = member.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if (name.is_absolute() or ".." in name.parts or not name.parts
                    or name.parts[0] != "chrome-linux" or member.filename != member.orig_filename
                    or "\\" in member.filename or name in seen
                    or kind not in (0, stat.S_IFDIR if member.is_dir() else stat.S_IFREG)):
                raise ValueError(f"Unsafe or duplicate Chromium snapshot entry: {member.orig_filename}")
            seen.add(name)
            path = directory / name
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            with package.open(member) as source, path.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            path.chmod(0o755 if mode & 0o111 else 0o644)
    return directory / "chrome-linux/chrome"


def write_receipt(path, receipt):
    with path.open("x") as file:
        file.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


def snapshot_version(browser, version, *, receipt=None):
    if not browser.is_file() or not os.access(browser, os.X_OK):
        raise ValueError("Snapshot lacks an executable chrome-linux/chrome")
    result = subprocess.run([browser, "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, timeout=15)
    output = result.stdout.strip()
    if receipt is not None:
        write_receipt(receipt, {"expected": f"Chromium {version}", "observed": output,
                                "exit_code": result.returncode})
    if result.returncode or output != f"Chromium {version}":
        raise ValueError(f"Expected unbranded Chromium {version}, observed {output}")
    return output


def install_snapshot(pin, scratch, tools, summary):
    archive = scratch / "chromium-snapshot.zip"
    archive_sha256 = download_snapshot(archive, pin)
    write_receipt(summary / "chromium-archive-acquisition.json",
                  {**pin, "download_url": snapshot_url(pin), "observed_sha256": archive_sha256,
                   "status": "verified-generation-bound-size-and-md5"})
    browser = extract_snapshot(archive, tools / "chromium",
                               maximum_bytes=TOTAL_BYTES - pin["archive_bytes"])
    archive.unlink()
    return browser, archive_sha256, snapshot_version(
        browser, pin["version"], receipt=summary / "chromium-version.json")

"""Private extraction of the exact native Python used by the hosted probe."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import urllib.request

VERSION = "3.11.15"
RELEASE = "3.11.15-27649667267"
FILENAME = "python-3.11.15-linux-24.04-x64.tar.gz"
URL = f"https://github.com/actions/python-versions/releases/download/{RELEASE}/{FILENAME}"
ARCHIVE_BYTES = 92_521_776
ARCHIVE_SHA256 = "a972aa7e44f1596aa63274a9ac58dbc2349c321f3f78b1c0fc5a60d5d69a6402"
TOTAL_BYTES = 1536 * 1024 * 1024
ALIAS = {"python": "bin/python3.11", "bin/python": "python3.11"}


def download_archive(path, *, url=URL, size=ARCHIVE_BYTES, sha256=ARCHIVE_SHA256):
    digest = hashlib.sha256()
    count = 0
    with urllib.request.urlopen(url, timeout=30) as response, path.open("xb") as file:
        while chunk := response.read(1024 * 1024):
            count += len(chunk)
            if count > size:
                raise ValueError("Python archive exceeds its reviewed size")
            digest.update(chunk)
            file.write(chunk)
    if count != size or digest.hexdigest() != sha256:
        raise ValueError("Python archive size or digest differs from the reviewed pin")


def extract_runtime(archive, prefix, *, maximum_bytes=TOTAL_BYTES - ARCHIVE_BYTES):
    prefix.mkdir(parents=True, exist_ok=False)
    seen = set()
    expanded = 0
    with tarfile.open(archive, "r:gz") as package:
        for member in package:
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts:
                raise ValueError(f"Invalid Python archive path: {member.name}")
            if name == PurePosixPath(".") and member.isdir():
                continue
            if not (member.type in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE,
                                    tarfile.SYMTYPE, tarfile.LNKTYPE)
                    and not member.issparse()):
                raise ValueError(f"Unexpected archive member type: {member.name}")
            if name in seen or len(seen) >= 100_000:
                raise ValueError(f"Duplicate path or too many Python archive members: {member.name}")
            seen.add(name)
            expanded += member.size
            if member.size < 0 or expanded > maximum_bytes:
                raise ValueError("Expanded Python archive exceeds its scratch budget")
            destination = prefix / name
            parents = destination.relative_to(prefix).parents
            if any((prefix / parent).is_symlink() for parent in parents):
                raise ValueError(f"Archive member has a symlink parent: {member.name}")
            if destination.is_symlink() or (destination.exists() and not member.isdir()):
                raise ValueError(f"Archive member would overwrite a path: {member.name}")
            package.extract(member, prefix, set_attrs=True, filter="data")

    executable = prefix / "bin/python3.11"
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise RuntimeError("Python archive lacks an executable bin/python3.11")
    for alias, target in ALIAS.items():
        path = prefix / alias
        if not path.exists() and not path.is_symlink():
            path.symlink_to(target)
    return prefix / "bin/python"


def loader_environment(prefix, env):
    library = (prefix / "lib").resolve()
    if not library.is_dir() or not library.is_relative_to(prefix.resolve()):
        raise RuntimeError("Native Python library directory is outside the expected prefix or missing")
    existing = env.get("LD_LIBRARY_PATH")
    path = f"{library}:{existing}" if existing else str(library)
    return {**env, "LD_LIBRARY_PATH": path}


IDENTITY_SCRIPT = """
import importlib.metadata as m
import json
from pathlib import Path
import platform
import sys

libraries = set()
for line in Path("/proc/self/maps").read_text().splitlines():
    parts = line.split(maxsplit=5)
    if len(parts) == 6:
        candidate = Path(parts[-1])
        if candidate.name == "libpython3.11.so" or candidate.name.startswith("libpython3.11.so."):
            libraries.add(str(candidate))
pip = next((distribution.version for distribution in m.distributions(name="pip")), None)
print(json.dumps(dict(version=platform.python_version(), prefix=sys.prefix,
                      base_prefix=sys.base_prefix, pip=pip, mapped_libraries=sorted(libraries))))
"""


def runtime_identity(python, prefix, env, *, venv=None):
    output = subprocess.check_output([python, "-I", "-c", IDENTITY_SCRIPT],
                                     text=True, timeout=15, env=env)
    identity = json.loads(output)
    if identity["version"] != VERSION:
        raise RuntimeError(f"Native runtime must be Python {VERSION}")
    expected_prefix = venv or prefix
    if (Path(identity["prefix"]).resolve() != expected_prefix.resolve()
            or Path(identity["base_prefix"]).resolve() != prefix.resolve()):
        raise RuntimeError("Native Python prefix or venv base does not match the selected runtime")
    libraries = [Path(path) for path in identity.pop("mapped_libraries")]
    library_dir = (prefix / "lib").resolve()
    if (len(libraries) != 1 or not libraries[0].is_absolute() or not libraries[0].is_file()
            or not libraries[0].resolve().is_relative_to(library_dir)):
        raise RuntimeError(f"Native Python must load libpython from {library_dir}, observed {libraries}")
    identity["mapped_libpython"] = str(libraries[0].resolve())
    return identity


def record_source(summary, source):
    with (summary / "native-runtime-source.json").open("x") as file:
        file.write(json.dumps(source, indent=2, sort_keys=True) + "\n")


def native_python(env, tools, summary):
    cache = env.get("RUNNER_TOOL_CACHE")
    if cache:
        prefix = Path(cache) / "Python" / VERSION / "x64"
        executable = prefix / "bin/python"
        if executable.is_file() and os.access(executable, os.X_OK):
            source = {"backend": "runner-tool-cache", "expected_prefix": str(prefix),
                      "library_directory": str((prefix / "lib").resolve())}
            record_source(summary, source)
            identity = runtime_identity(executable, prefix, loader_environment(prefix, env))
            if identity["pip"] is None:
                raise RuntimeError("Cached native Python lacks pip")
            return executable, {**source, **identity}

    scratch = Path(env["TMPDIR"])
    archive = scratch / FILENAME
    prefix = tools / "Python" / VERSION / "x64"
    source = {"backend": "private-actions-python-versions-archive", "archive_url": URL,
              "archive_bytes": ARCHIVE_BYTES, "archive_sha256": ARCHIVE_SHA256,
              "archive_platform": "linux-24.04-x64", "expected_prefix": str(prefix),
              "library_directory": str((prefix / "lib").resolve())}
    record_source(summary, source)
    download_archive(archive)
    executable = extract_runtime(archive, prefix)
    archive.unlink()
    child_env = loader_environment(prefix, env)
    identity = runtime_identity(executable, prefix, child_env)
    if identity["pip"] is None:
        subprocess.run([executable, "-I", "-m", "ensurepip"], check=True, timeout=60, env=child_env)
        identity = runtime_identity(executable, prefix, child_env)
        if identity["pip"] is None:
            raise RuntimeError("Private native Python lacks pip after ensurepip")
    return executable, {**source, **identity}

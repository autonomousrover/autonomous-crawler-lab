"""Coordinate explicitly requested mechanical R2 jobs on GitHub-hosted Linux."""
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode, urlsplit

from install_chromium import install_snapshot, snapshot_url
from install_native_python import VERSION as PYTHON, loader_environment, native_python, runtime_identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = ROOT / "configs/dispatch"
VENDOR = HERE / "vendor"
CONTROLS_MODE = "native-controls059-attempt01"
STATE_MODE = "native-state060-attempt01"
OWNED_MODE = "native-owned061-attempt01"
SOURCE_MODE = "native-source062-attempt01"
PAIR_LOCAL_MODE = "native-pair-local063-attempt01"
CORPUS_MODE = "native-interface064-attempt01"
SOURCE_POSITIVE_MODE = "native-source-positive065-attempt01"
REPLAY_MODE = "capture-replay058-064-attempt01"
REPLAY_MANIFEST = CONFIG / f"{REPLAY_MODE}-manifest.json"
SOURCE_POSITIVE_REPLAY_MODE = "capture-source065-attempt01"
SOURCE_POSITIVE_REPLAY_MANIFEST = CONFIG / f"{SOURCE_POSITIVE_REPLAY_MODE}-manifest.json"
SOURCE_POSITIVE_REPLAY_SECOND_MODE = "capture-source065-attempt02"
SOURCE_POSITIVE_REPLAY_SECOND_MANIFEST = CONFIG / f"{SOURCE_POSITIVE_REPLAY_SECOND_MODE}-manifest.json"
SOURCE_POSITIVE_REPLAY_THIRD_MODE = "capture-source065-attempt03"
SOURCE_POSITIVE_REPLAY_THIRD_MANIFEST = CONFIG / f"{SOURCE_POSITIVE_REPLAY_THIRD_MODE}-manifest.json"
GNSS_MODE = "native-gnss067-attempt01"
GNSS_MODULE = "experiments.mechanical_r2_gnss_finish_probe"
GNSS_PINSET = CONFIG / f"{GNSS_MODE}-inputs.json"
GNSS_PINSET_SHA256 = "9194152160cf530c99e5adbb6a119d4a357ea7c9d8b790677beeeb52b09ab587"
GNSS_REPLAY_MODE = "capture-gnss067-attempt01"
GNSS_REPLAY_MANIFEST = CONFIG / f"{GNSS_REPLAY_MODE}-manifest.json"
GNSS_REPLAY_MANIFEST_SHA256 = "4d758c1d5bfde9b3744bf4380b4fcde24db37e6d50029d78193c87ffa7e1e298"
PCB8_RELIEF_MODE = "native-pcb8-relief068-attempt01"
PCB8_RELIEF_MODULE = "experiments.mechanical_r2_pcb8_relief_probe"
PCB8_RELIEF_PINSET = CONFIG / f"{PCB8_RELIEF_MODE}-inputs.json"
PCB8_RELIEF_PINSET_SHA256 = "bda9eaf613af30c8547bfddedc12ee1c3cd5c39575e780c2e8c08b0d27af97a7"
PCB8_RELIEF_REPLACEMENTS = {
    "experiments/mechanical_r2_material_plan.py":
        "f1ddf6091c9c19138405b55a44715271b1c17a869cba1839d506d2cad01b3e3f",
    "experiments/mechanical_r2_docking.py":
        "21f34b772f6856ce6ff0702e3ef495ef18b2655667562578e2146d9f614a0987",
}
PCB8_REPLAY_MODE = "capture-pcb8-relief068-attempt01"
PCB8_REPLAY_MANIFEST = CONFIG / f"{PCB8_REPLAY_MODE}-manifest.json"
PCB8_REPLAY_MANIFEST_SHA256 = "077220cd28cc310162320df9949b4deb6989005c1d0472b677aa332dcc72f77d"
PCB8_TOPOLOGY_MODE = "native-pcb8-topology069-attempt01"
PCB8_TOPOLOGY_MODULE = "experiments.mechanical_r2_pcb8_topology_069"
PCB8_TOPOLOGY_PINSET = CONFIG / f"{PCB8_TOPOLOGY_MODE}-inputs.json"
PCB8_TOPOLOGY_PINSET_SHA256 = "ad6ac50a506f6c59ec99169e5b6f955cbf530059dcbe4a8c1cb4a15a2a86638d"
PCB8_TOPOLOGY_SCOPE = "research/evidence/mechanical-pcb8-topology-069/preregistration/scope.json"
PCB8_TOPOLOGY_REPLAY_MODE = "capture-pcb8-topology069-attempt01"
PCB8_TOPOLOGY_REPLAY_MANIFEST = CONFIG / f"{PCB8_TOPOLOGY_REPLAY_MODE}-manifest.json"
PCB8_TOPOLOGY_REPLAY_MANIFEST_SHA256 = "640579b3e967697b0c01ac5449e500eb0d41787521eae8560e234d973548df2a"
PCB8_TOPOLOGY_REPLAY_STAGE = "mechanical-pcb8-topology-069"
PCB8_TOPOLOGY_REPLAY_PROOF = {
    "path": f"research/evidence/{PCB8_TOPOLOGY_REPLAY_STAGE}/attempt01/band-0-entire-tray-intersection-census.json.gz",
    "bytes": 7202,
    "sha256": "c0511ee90f3d5ff74b77cfba2abfb6b1cbfaa892f8e22b0dcc7943b94d8edb9a",
}
PCB8_LOCAL_TRIM_MODE = "native-pcb8-local-trim070-attempt01"
PCB8_LOCAL_TRIM_MODULE = "experiments.mechanical_r2_pcb8_local_trim_070"
PCB8_LOCAL_TRIM_PINSET = CONFIG / f"{PCB8_LOCAL_TRIM_MODE}-inputs.json"
PCB8_LOCAL_TRIM_PINSET_SHA256 = "1a9bfba15cd7269491c02976fd23c8dad7ed9d426321217209da620faea5d40a"
PCB8_LOCAL_TRIM_PREREG = "research/evidence/mechanical-pcb8-local-trim-070/preregistration"
PCB8_LOCAL_TRIM_SCOPE = f"{PCB8_LOCAL_TRIM_PREREG}/scope-v3.json"
PCB8_LOCAL_TRIM_PROTOCOL = f"{PCB8_LOCAL_TRIM_PREREG}/protocol-v3.json"
PCB8_LOCAL_TRIM_REPLAY_MODE = "capture-pcb8-local-trim070-attempt01"
PCB8_LOCAL_TRIM_REPLAY_MANIFEST = CONFIG / f"{PCB8_LOCAL_TRIM_REPLAY_MODE}-manifest.json"
PCB8_LOCAL_TRIM_REPLAY_MANIFEST_SHA256 = "288389804f0040a62a09b6750570099116f827ffbe296307f8e5365c90f967ce"
PCB8_LOCAL_TRIM_REPLAY_STAGE = "mechanical-pcb8-local-trim-070"
PCB8_LOCAL_TRIM_REPLAY_PROOF = {
    "path": f"research/evidence/{PCB8_LOCAL_TRIM_REPLAY_STAGE}/attempt01/attempted-manifest.json.gz",
    "bytes": 47775,
    "sha256": "4aab7a1d26886ce8cb11a9528a702addddf0a178a1510e2c9f751b1511ef4760",
}
INTERACTIVE_REPLAY_PROOFS = {
    PCB8_TOPOLOGY_REPLAY_MODE: PCB8_TOPOLOGY_REPLAY_PROOF,
    PCB8_LOCAL_TRIM_REPLAY_MODE: PCB8_LOCAL_TRIM_REPLAY_PROOF,
}
AUTH_HISTORY_MODES = (SOURCE_POSITIVE_REPLAY_THIRD_MODE, GNSS_MODE, GNSS_REPLAY_MODE,
                      PCB8_RELIEF_MODE, PCB8_REPLAY_MODE, PCB8_TOPOLOGY_MODE, PCB8_TOPOLOGY_REPLAY_MODE,
                      PCB8_LOCAL_TRIM_MODE, PCB8_LOCAL_TRIM_REPLAY_MODE)
HISTORY_TOKEN_ENV = "MECHANICAL_R2_HISTORY_TOKEN"
SINGLE_REPLAY_MODES = (SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE,
                       SOURCE_POSITIVE_REPLAY_THIRD_MODE)
REPLAY_MODES = (REPLAY_MODE, *SINGLE_REPLAY_MODES, GNSS_REPLAY_MODE, PCB8_REPLAY_MODE,
                PCB8_TOPOLOGY_REPLAY_MODE, PCB8_LOCAL_TRIM_REPLAY_MODE)
REPLAY_STAGES = (
    "mechanical-interface-probe-058",
    "mechanical-native-controls-059",
    "mechanical-operand-state-localization-060",
    "mechanical-owned-context-controls-061",
    "mechanical-source-interface-062",
    "mechanical-pair-local-interface-063",
    "mechanical-interface-corpus-064",
)
MODES = ("interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE, OWNED_MODE,
         SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
         SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, *AUTH_HISTORY_MODES)
RUNNER_IMAGES = {MODES[0]: "ubuntu-24.04", MODES[1]: "ubuntu-22.04",
                 CONTROLS_MODE: "ubuntu-24.04", STATE_MODE: "ubuntu-24.04",
                 OWNED_MODE: "ubuntu-24.04", SOURCE_MODE: "ubuntu-24.04",
                 PAIR_LOCAL_MODE: "ubuntu-24.04", CORPUS_MODE: "ubuntu-24.04",
                 REPLAY_MODE: "ubuntu-22.04", SOURCE_POSITIVE_MODE: "ubuntu-24.04",
                 SOURCE_POSITIVE_REPLAY_MODE: "ubuntu-22.04",
                 SOURCE_POSITIVE_REPLAY_SECOND_MODE: "ubuntu-22.04",
                 SOURCE_POSITIVE_REPLAY_THIRD_MODE: "ubuntu-22.04", GNSS_MODE: "ubuntu-24.04",
                 GNSS_REPLAY_MODE: "ubuntu-22.04", PCB8_RELIEF_MODE: "ubuntu-24.04",
                 PCB8_REPLAY_MODE: "ubuntu-22.04", PCB8_TOPOLOGY_MODE: "ubuntu-24.04",
                 PCB8_TOPOLOGY_REPLAY_MODE: "ubuntu-22.04", PCB8_LOCAL_TRIM_MODE: "ubuntu-24.04",
                 PCB8_LOCAL_TRIM_REPLAY_MODE: "ubuntu-22.04"}
PROBE_MODULE = "experiments.mechanical_r2_interface_probe"
CONTROLS_MODULE = "experiments.mechanical_r2_probe_controls"
STATE_MODULE = "experiments.mechanical_r2_operand_state_probe"
OWNED_MODULE = "experiments.mechanical_r2_owned_controls"
SOURCE_MODULE = "experiments.mechanical_r2_source_probe"
PAIR_LOCAL_MODULE = "experiments.mechanical_r2_pair_local_probe"
CORPUS_MODULE = "experiments.mechanical_r2_interface_corpus"
SOURCE_POSITIVE_MODULE = "experiments.mechanical_r2_source_positive_probe"
CAD_LOCK = "configs/mechanical-r2/cad-requirements-lock.txt"
CONTROLS_INPUTS = (
    "experiments/mechanical_r2_interface_probe.py",
    "experiments/mechanical_r2_probe_controls.py",
    CAD_LOCK,
)
STATE_INPUTS = (
    *CONTROLS_INPUTS,
    "experiments/mechanical_r2_operand_state_probe.py",
    "experiments/mechanical_r2_routing_support.py",
    "experiments/mechanical_r2_boolean.py",
)
OWNED_INPUTS = (*STATE_INPUTS, "experiments/mechanical_r2_owned_controls.py")
SOURCE_INPUTS = (*OWNED_INPUTS, "experiments/mechanical_r2_source_probe.py")
PAIR_LOCAL_INPUTS = (*SOURCE_INPUTS, "experiments/mechanical_r2_pair_local_probe.py")
CORPUS_INPUTS = (*PAIR_LOCAL_INPUTS, "experiments/mechanical_r2_interface_corpus.py")
SOURCE_POSITIVE_INPUTS = (*CORPUS_INPUTS, "experiments/mechanical_r2_source_positive_probe.py")
ARCHIVED_GLOBAL_DIR = "research/evidence/mechanical-source-interface-062/attempt01"
ARCHIVED_GLOBAL_HASHES = {
    f"{ARCHIVED_GLOBAL_DIR}/persistent-jacket.json":
        "d29b61b10abfa3da4301e74529bdfc27db7d4a41a28fe70abd3bd9c15872e1b9",
    f"{ARCHIVED_GLOBAL_DIR}/manifest.json":
        "0bcb7d06d2cc010ebe91da192c9b6cdebb85eeaf5d99645661f3de1e02cafb6b",
}
CURRENT_NATIVE_INPUTS = {CONTROLS_MODE: CONTROLS_INPUTS, STATE_MODE: STATE_INPUTS,
                         OWNED_MODE: OWNED_INPUTS, SOURCE_MODE: SOURCE_INPUTS,
                         PAIR_LOCAL_MODE: PAIR_LOCAL_INPUTS, CORPUS_MODE: CORPUS_INPUTS,
                         SOURCE_POSITIVE_MODE: SOURCE_POSITIVE_INPUTS}
PRODUCER = "ec3613b07d71b56f0af1f5e352ff44840919b4ca"
PACKET = "3c6a9e56c2b2158010849db401d04a96ad3782e5"
PACKET_DIR = "results/mechanical-r2/056-run-01"
PACKET_RUNTIME_SHA256 = "f65582e0dcd027c1f98ffd597db8e346323d01063d02659c55f0cfc451fdc033"
CAPTURE = ROOT / "research/evidence/mechanical-checkpointed-system-056/capture-06"
NODE = "26.13.1"
PLAYWRIGHT = "1.65.2"
PLAYWRIGHT_BUNDLE_SHA256 = "874451b4e7acf90cda4330be42db2259c9e5036c22150f18016f04768434234c"
CHROMIUM_PIN = CONFIG / "capture056-attempt06-chromium.json"
REPOSITORY = "pwdel/autonomous-crawler-lab"
ORIGIN = f"https://github.com/{REPOSITORY}.git"
WORKFLOW_RUNS_API = f"https://api.github.com/repos/{REPOSITORY}/actions/workflows/mechanical-r2-dispatch.yml/runs"
HISTORY_PAGE_SIZE = 50
HISTORY_MAX_PAGES = 20
HISTORY_VISIBILITY_TIMEOUT_SECONDS = 30
HISTORY_VISIBILITY_POLL_SECONDS = 1
PORT = 8878
DIAGNOSTIC_FILE_BYTES = 1024 * 1024
DIAGNOSTIC_TOTAL_BYTES = 8 * DIAGNOSTIC_FILE_BYTES
BASE_PATHS = ("/tools/dispatch-mechanical-r2/", "/configs/dispatch/")


def json_write(path, value):
    with path.open("x") as file:
        file.write(json.dumps(value, indent=2, sort_keys=True) + "\n")


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def git(*args, input=None):
    return subprocess.check_output(
        ["git", "-c", "gc.auto=0", *args], cwd=ROOT, input=input, text=True,
        env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
    ).strip()


def marker_subject(mode):
    return f"Dispatch mechanical R2 {mode}"


def request_path(mode):
    return f"configs/dispatch/{mode}-request.json"


def request_mode(env, event):
    if env["GITHUB_RUN_ATTEMPT"] != "1":
        raise ValueError("Only the first GitHub run attempt is authorized")
    if env["GITHUB_REPOSITORY"] != REPOSITORY or env["RUNNER_ENVIRONMENT"] != "github-hosted":
        raise ValueError("An exact repository and GitHub-hosted runner are required")
    if (env["GITHUB_EVENT_NAME"] != "push" or event.get("created") is not True
            or event.get("deleted") is not False):
        raise ValueError("Only a newly created exact push ref is authorized")
    mode = env["GITHUB_REF"].removeprefix("refs/heads/dispatch/mechanical-r2/")
    if event.get("head_commit", {}).get("message") != marker_subject(mode):
        raise ValueError("Unexpected push marker message")
    if event.get("after") != env["GITHUB_SHA"]:
        raise ValueError("Push event SHA differs from checkout request")
    if mode not in MODES or env["GITHUB_REF"] != f"refs/heads/dispatch/mechanical-r2/{mode}":
        raise ValueError("Unexpected mode or dispatch branch")
    return mode


def validate_marker(mode, event_name, requested_sha, head, parents, message, changes, request):
    expected = {"schema_version": 1, "mode": mode, "event": event_name,
                "source_commit": parents[0] if len(parents) == 1 else None}
    if head != requested_sha or len(parents) != 1 or not re.fullmatch("[0-9a-f]{40}", parents[0]):
        raise ValueError("Exact marker SHA with one source parent required")
    if message != marker_subject(mode) or changes != [f"A\t{request_path(mode)}"]:
        raise ValueError("Marker must add only the exact request file")
    if type(request.get("schema_version")) is not int or request != expected:
        raise ValueError("Request must match the exact mode, event, and marker source parent")


class RefuseHistoryRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_authenticated_history(request, *, timeout):
    url = urlsplit(request.full_url)
    expected = urlsplit(WORKFLOW_RUNS_API)
    if ((url.scheme, url.netloc, url.path) != (expected.scheme, expected.netloc, expected.path)
            or url.fragment or request.get_method() != "GET" or request.data is not None):
        raise ValueError("Authenticated history requires the exact HTTPS workflow GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), RefuseHistoryRedirects())
    return opener.open(request, timeout=timeout)


def read_run_history(branch, head, run_id, summary, *, token=None):
    receipt = {"observed_at": datetime.now(timezone.utc).isoformat(), "branch": branch,
               "head": head, "run_id": run_id, "pages": [], "observed_run_ids": [],
               "observations": [], "status": "denied"}
    route = branch.removeprefix("dispatch/mechanical-r2/")
    authenticated = route in AUTH_HISTORY_MODES and branch == f"dispatch/mechanical-r2/{route}"
    wait_for_empty = authenticated or branch == f"dispatch/mechanical-r2/{SOURCE_POSITIVE_REPLAY_SECOND_MODE}"
    deadline = time.monotonic() + HISTORY_VISIBILITY_TIMEOUT_SECONDS if wait_for_empty else None
    try:
        if authenticated and (not isinstance(token, str) or not re.fullmatch(r"[!-~]+", token)):
            raise ValueError("Opt-in workflow history requires the hosted history token")
        while True:
            if deadline is not None and time.monotonic() >= deadline:
                raise ValueError("Workflow run history remained empty past its visibility deadline")
            observation = {"observed_at": datetime.now(timezone.utc).isoformat(),
                           "pages": [], "observed_run_ids": [], "status": "observing"}
            receipt["observations"].append(observation)
            receipt["pages"] = observation["pages"]
            receipt["observed_run_ids"] = observation["observed_run_ids"]
            runs = {}
            total = None
            for page in range(1, HISTORY_MAX_PAGES + 1):
                query = urlencode({"branch": branch, "event": "push", "page": page,
                                   "per_page": HISTORY_PAGE_SIZE})
                headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
                if authenticated:
                    headers["Authorization"] = f"Bearer {token}"
                request = urllib.request.Request(f"{WORKFLOW_RUNS_API}?{query}", headers=headers)
                timeout = 15 if deadline is None else min(15, deadline - time.monotonic())
                if timeout <= 0:
                    raise ValueError("Workflow run history exceeded its visibility deadline")
                if authenticated:
                    try:
                        with open_authenticated_history(request, timeout=timeout) as response:
                            body = response.read(2 * 1024 * 1024 + 1)
                    except urllib.error.HTTPError:
                        raise
                    except Exception:
                        raise ValueError("Authenticated workflow history transport failed") from None
                else:
                    with urllib.request.urlopen(request, timeout=timeout) as response:
                        body = response.read(2 * 1024 * 1024 + 1)
                if len(body) > 2 * 1024 * 1024:
                    raise ValueError("Workflow run history page exceeds its evidence limit")
                observation["pages"].append({"number": page, "sha256": hashlib.sha256(body).hexdigest()})
                if deadline is not None and time.monotonic() >= deadline:
                    raise ValueError("Workflow run history response arrived after its visibility deadline")
                payload = json.loads(body)
                count, page_runs = payload["total_count"], payload["workflow_runs"]
                if not isinstance(page_runs, list):
                    raise ValueError("Workflow run history rows must be a list")
                if type(count) is not int or not 0 <= count < HISTORY_MAX_PAGES * HISTORY_PAGE_SIZE:
                    raise ValueError("Workflow run history is outside the readable range")
                if total is not None and count != total:
                    raise ValueError("Workflow run history changed while paginating")
                total = count
                if len(page_runs) != min(HISTORY_PAGE_SIZE, total - len(runs)):
                    raise ValueError("Workflow run history page is incomplete")
                for run_record in page_runs:
                    seen_id = run_record["id"]
                    if (type(seen_id) is not int or seen_id <= 0 or seen_id in runs
                            or run_record["head_branch"] != branch or run_record["event"] != "push"):
                        raise ValueError("Workflow run history returned inconsistent rows")
                    source_sha = run_record["head_sha"]
                    if wait_for_empty and (not isinstance(source_sha, str)
                                           or not re.fullmatch(r"[0-9a-f]{40}", source_sha)):
                        raise ValueError("Workflow run history returned a malformed source revision")
                    runs[seen_id] = source_sha
                    observation["observed_run_ids"].append(seen_id)
                if len(runs) == total:
                    break
            if len(runs) != total:
                raise ValueError("Workflow run history snapshot is incomplete")
            observation["total_count"] = total
            # Only the new request may wait, and only after a complete valid empty snapshot.
            # No transport, malformed, nonempty, wrong-source or earlier-run denial is retried.
            if wait_for_empty and total == 0:
                observation["status"] = "waiting-valid-empty"
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ValueError("Workflow run history remained empty past its visibility deadline")
                time.sleep(min(HISTORY_VISIBILITY_POLL_SECONDS, remaining))
                continue
            if not runs or runs.get(run_id) != head:
                raise ValueError("Workflow run history lacks the exact current run")
            if min(runs) != run_id:
                raise ValueError("An earlier push run already exists for this branch")
            if deadline is not None and time.monotonic() >= deadline:
                raise ValueError("Workflow run history snapshot exceeded its visibility deadline")
            observation["status"] = "accepted-first-push"
            receipt["status"] = "accepted-first-push"
            break
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if receipt["observations"] and receipt["observations"][-1]["status"] == "observing":
            receipt["observations"][-1]["status"] = "denied"
        if isinstance(exc, urllib.error.HTTPError):
            if type(exc.code) is int and 100 <= exc.code <= 599:
                receipt["http_status"] = exc.code
        elif type(exc) is ValueError:
            receipt["reason"] = str(exc)
        raise RuntimeError("Read-only workflow history did not establish an eligible first push") from None
    finally:
        json_write(summary / "workflow-history.json", receipt)


def runner_image(mode):
    release = platform.freedesktop_os_release()
    actual = f"{release.get('ID')}-{release.get('VERSION_ID')}"
    if actual != RUNNER_IMAGES[mode]:
        raise ValueError(f"Expected {RUNNER_IMAGES[mode]}, observed {actual}")
    return actual


def kernel_namespace_context():
    paths = {
        "apparmor_enabled": "/sys/module/apparmor/parameters/enabled",
        "apparmor_restrict_unprivileged_userns": "/proc/sys/kernel/apparmor_restrict_unprivileged_userns",
        "unprivileged_userns_clone": "/proc/sys/kernel/unprivileged_userns_clone",
        "max_user_namespaces": "/proc/sys/user/max_user_namespaces",
        "current_apparmor_label": "/proc/self/attr/current",
    }
    result = {}
    for name, path in paths.items():
        try:
            result[name] = Path(path).read_text().strip()
        except OSError as error:
            result[name] = {"value": None, "errno": error.errno}
    return result


def verify_vendor(vendor=VENDOR):
    provenance = json.loads((vendor / "provenance.json").read_text())
    names = {"scripts/job_dispatch.py", "references/dispatch-policy.json"}
    if (provenance["release"], provenance["package"]) != ("v0.8.0", "research-workflow"):
        raise ValueError("Unexpected dispatcher release")
    if set(provenance["sha256"]) != names:
        raise ValueError("Unexpected dispatcher provenance file list")
    for name, expected in provenance["sha256"].items():
        if sha(vendor / name) != expected:
            raise ValueError(f"Vendored byte hash mismatch: {name}")
    return provenance


def check_policy(path):
    spec = json.loads(path.read_text())
    if (spec["max_concurrent_jobs"] != 1 or spec["min_free_disk_gib"] < 6
            or spec["min_available_memory_mib"] < 2048):
        raise ValueError("Hosted policy must reserve headroom and allow one active job")
    return spec


def run(*args, **options):
    subprocess.run(args, cwd=ROOT, check=True, **options)


def fetch_blob_paths(commit, paths):
    listing = git("ls-tree", "-r", commit, "--", *paths).splitlines()
    object_ids = sorted({info.split()[2] for line in listing
                         for info, _ in [line.split("\t", 1)] if info.split()[1] == "blob"})
    if not object_ids:
        raise ValueError(f"No pinned blobs found for {commit}")
    git("fetch", "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no",
        "--filter=blob:none", ORIGIN, "--stdin", input="\n".join(object_ids) + "\n")


def replay_asset_index(manifest):
    return {record["path"]: record for replay in manifest["replays"]
            for group in ("viewer_inputs", "raw_fetch_inputs") for record in replay[group]}


def replay_manifest_path(mode):
    paths = {REPLAY_MODE: REPLAY_MANIFEST,
             SOURCE_POSITIVE_REPLAY_MODE: SOURCE_POSITIVE_REPLAY_MANIFEST,
             SOURCE_POSITIVE_REPLAY_SECOND_MODE: SOURCE_POSITIVE_REPLAY_SECOND_MANIFEST,
             SOURCE_POSITIVE_REPLAY_THIRD_MODE: SOURCE_POSITIVE_REPLAY_THIRD_MANIFEST,
             GNSS_REPLAY_MODE: GNSS_REPLAY_MANIFEST, PCB8_REPLAY_MODE: PCB8_REPLAY_MANIFEST,
             PCB8_TOPOLOGY_REPLAY_MODE: PCB8_TOPOLOGY_REPLAY_MANIFEST,
             PCB8_LOCAL_TRIM_REPLAY_MODE: PCB8_LOCAL_TRIM_REPLAY_MANIFEST}
    if mode not in paths:
        raise ValueError("Unexpected static replay mode")
    return paths[mode]


def load_replay_manifest(mode=REPLAY_MODE):
    path = replay_manifest_path(mode)
    if mode == REPLAY_MODE:
        stages, path_count, mobile_suffix = REPLAY_STAGES, 63, "063"
    elif mode == GNSS_REPLAY_MODE:
        stages, path_count, mobile_suffix = ("mechanical-gnss-finish-067",), 6, "067"
    elif mode == PCB8_REPLAY_MODE:
        stages, path_count, mobile_suffix = ("mechanical-pcb8-relief-068",), 6, "068"
    elif mode == PCB8_TOPOLOGY_REPLAY_MODE:
        stages, path_count, mobile_suffix = (PCB8_TOPOLOGY_REPLAY_STAGE,), 6, "069"
    elif mode == PCB8_LOCAL_TRIM_REPLAY_MODE:
        stages, path_count, mobile_suffix = (PCB8_LOCAL_TRIM_REPLAY_STAGE,), 6, "070"
    else:
        stages, path_count, mobile_suffix = ("mechanical-source-positive-065",), 6, "065"
    pinned = {GNSS_REPLAY_MODE: ("GNSS", GNSS_REPLAY_MANIFEST_SHA256),
              PCB8_REPLAY_MODE: ("PCB8", PCB8_REPLAY_MANIFEST_SHA256),
              PCB8_TOPOLOGY_REPLAY_MODE: ("PCB8 topology", PCB8_TOPOLOGY_REPLAY_MANIFEST_SHA256),
              PCB8_LOCAL_TRIM_REPLAY_MODE: ("PCB8 local trim", PCB8_LOCAL_TRIM_REPLAY_MANIFEST_SHA256)}.get(mode)
    if pinned:
        label, digest = pinned
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError(f"{label} replay manifest differs from the reviewed digest")
        manifest = json.loads(body)
    else:
        manifest = json.loads(path.read_text())
    if (not isinstance(manifest, dict)
            or manifest.get("mode") != mode
            or manifest.get("branch") != f"dispatch/mechanical-r2/{mode}"
            or manifest.get("request_path") != request_path(mode)
            or manifest.get("runner") != "github-hosted ubuntu-22.04 x86_64"
            or manifest.get("desktop_viewport") != {"width": 1440, "height": 1040}
            or manifest.get("mobile_overflow_only") != {"stage_suffix": mobile_suffix, "width": 390, "height": 844}):
        raise ValueError("Unexpected replay manifest metadata")
    for key, file in (("policy_reference", CONFIG / "capture056-attempt06-policy.json"),
                      ("chromium_reference", CHROMIUM_PIN)):
        if manifest.get(key) != {"path": file.relative_to(ROOT).as_posix(),
                                 "bytes": file.stat().st_size, "sha256": sha(file)}:
            raise ValueError(f"Unexpected replay manifest {key}")
    if mode == PCB8_TOPOLOGY_REPLAY_MODE and manifest.get("input_reference_commits") != {
        "native_marker": "f58cc9c0c091f7ac962f5ca289709ba86b14af4f",
        "native_source_parent": "b194bdd6373294b37d7e50dd21f618494fe625e7",
        "raw_evidence_source": "2954d370abeae7818fa3ea62092cc6dc867d9928",
        "display_source": "efbde146f6f4c305ae22b4979358a96285b4cdc1",
    }:
        raise ValueError("Unexpected PCB8 topology replay source references")
    if mode == PCB8_LOCAL_TRIM_REPLAY_MODE and manifest.get("input_reference_commits") != {
        "native_marker": "1c68f1ca086bceda62255f7249339a01ad04b3ee",
        "native_source_parent": "7e5938207ea12d3c9daca1c7dca22583501becae",
        "raw_evidence_source": "9e58ecc18aa3e9343e44ec21579bdc3746e5b613",
        "display_source": "bdd8926aee70a81a95927499b401881db18606b3",
    }:
        raise ValueError("Unexpected PCB8 local trim replay source references")
    proof = INTERACTIVE_REPLAY_PROOFS.get(mode)
    replays = manifest.get("replays")
    if not isinstance(replays, list) or len(replays) != len(stages):
        raise ValueError("Expected the complete selected static replay set")
    assets = {}
    references = 0
    for stage, replay in zip(stages, replays):
        suffix = stage.rsplit("-", 1)[1]
        if (not isinstance(replay, dict) or replay.get("stage") != stage
                or replay.get("desktop_png") != f"{suffix}-desktop.png"
                or type(replay.get("native_run")) is not int or not 0 < replay["native_run"] < 2**53
                or type(replay.get("expected_rows")) is not int or not 0 < replay["expected_rows"] < 2**53
                or not isinstance(replay.get("representative_filter"), str)
                or not replay["representative_filter"].strip()):
            raise ValueError(f"Unexpected replay metadata for {stage}")
        viewer, raw = replay.get("viewer_inputs"), replay.get("raw_fetch_inputs")
        if not isinstance(viewer, list) or len(viewer) != 3 or not isinstance(raw, list) or not raw:
            raise ValueError(f"Missing replay inputs for {stage}")
        if proof is None and "interactive_proof" in replay:
            raise ValueError("Interactive proof is restricted to the pinned PCB8 replay modes")
        for record in viewer + raw:
            if not isinstance(record, dict) or set(record) != {"path", "bytes", "sha256"}:
                raise ValueError(f"Malformed asset record for {stage}")
            name, size, digest = record["path"], record["bytes"], record["sha256"]
            proof_gzip = proof is not None and record is raw[0] and record == proof
            if (not isinstance(name, str)
                    or (not proof_gzip and not re.fullmatch(
                        r"research/evidence/(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)+"
                        r"[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:html|json|svg|brep)", name))
                    or type(size) is not int or not 0 < size <= 2 * 1024**2
                    or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
                raise ValueError(f"Invalid static asset for {stage}")
            if name in assets and assets[name] != record:
                raise ValueError(f"Conflicting static asset identity for {name}")
            assets[name] = record
            references += 1
        expected_viewer = {f"research/evidence/{stage}/visualization/{name}"
                           for name in ("replay.html", "data.json", "summary.svg")}
        if ({record["path"] for record in viewer} != expected_viewer
                or len({record["path"] for record in viewer + raw}) != len(viewer) + len(raw)):
            raise ValueError(f"Invalid viewer triple or duplicate replay input for {stage}")
        if mode in SINGLE_REPLAY_MODES:
            expected_raw = {f"research/evidence/{stage}/attempt01/{name}" for name in
                            ("manifest.json", "pcb8-positive-common.brep", "pcb8-positive-query-ready.json")}
            if ({record["path"] for record in raw} != expected_raw
                    or replay["native_run"] != 47820536880 or replay["expected_rows"] != 5
                    or replay["representative_filter"] != "Positive Common volume"):
                raise ValueError("Unexpected standalone source065 replay scope")
        if mode == GNSS_REPLAY_MODE:
            expected_raw = [f"research/evidence/{stage}/attempt01/{name}" for name in
                            ("manifest.json", "gnss-finish.json", "gnss-finish.brep")]
            if ([record["path"] for record in raw] != expected_raw
                    or replay["native_run"] != 47842641817 or replay["expected_rows"] != 5
                    or replay["representative_filter"] != "Euclidean extent error"):
                raise ValueError("Unexpected standalone GNSS067 replay scope")
        if mode == PCB8_REPLAY_MODE:
            expected_raw = [f"research/evidence/{stage}/attempt01/{name}" for name in
                            ("observations.json", "manifest.json", "result-index.json")]
            if ([record["path"] for record in raw] != expected_raw
                    or replay["native_run"] != 47874186326 or replay["expected_rows"] != 5
                    or replay["representative_filter"] != "Nominal guard stop"):
                raise ValueError("Unexpected standalone PCB8 relief068 replay scope")
        if mode == PCB8_TOPOLOGY_REPLAY_MODE:
            base = f"research/evidence/{stage}/attempt01"
            if ([record["path"] for record in raw] != [
                    PCB8_TOPOLOGY_REPLAY_PROOF["path"], f"{base}/manifest.json", f"{base}/result-index.json"]
                    or raw[0] != PCB8_TOPOLOGY_REPLAY_PROOF or replay.get("interactive_proof") != raw[0]
                    or replay["native_run"] != 47899067762 or replay["expected_rows"] != 7
                    or replay["representative_filter"] != "Failed E5 criterion"):
                raise ValueError("Unexpected standalone PCB8 topology069 replay scope")
        if mode == PCB8_LOCAL_TRIM_REPLAY_MODE:
            base = f"research/evidence/{stage}/attempt01"
            if ([record["path"] for record in raw] != [
                    PCB8_LOCAL_TRIM_REPLAY_PROOF["path"], f"{base}/manifest.json", f"{base}/result-index.json"]
                    or raw[0] != PCB8_LOCAL_TRIM_REPLAY_PROOF or replay.get("interactive_proof") != raw[0]
                    or replay["native_run"] != 47936545214 or replay["expected_rows"] != 8
                    or replay["representative_filter"] != "E6 exact UV closure"):
                raise ValueError("Unexpected standalone PCB8 local trim070 replay scope")
    sizes = [record["bytes"] for record in assets.values()]
    if (len(sizes) != path_count or manifest.get("distinct_paths") != len(sizes)
            or manifest.get("total_references") != references
            or manifest.get("distinct_bytes") != sum(sizes)
            or sum(sizes) > (8 * 1024**2 if mode == REPLAY_MODE else 1024**2)
            or (mode == GNSS_REPLAY_MODE and sum(sizes) != 38439)
            or (mode == PCB8_REPLAY_MODE and (sum(sizes) != 44687 or max(sizes) != 22255))
            or (mode == PCB8_TOPOLOGY_REPLAY_MODE and (sum(sizes) != 60170 or max(sizes) != 24395))
            or (mode == PCB8_LOCAL_TRIM_REPLAY_MODE and (sum(sizes) != 139618 or max(sizes) != 58890))
            or manifest.get("largest_file_bytes") != max(sizes)):
        raise ValueError("Unexpected static replay byte closure")
    if mode == SOURCE_POSITIVE_REPLAY_THIRD_MODE:
        prior = load_replay_manifest(SOURCE_POSITIVE_REPLAY_SECOND_MODE)
        if sum(sizes) != 496581 or any(manifest[key] != prior[key] for key in ("replays", "mobile_overflow_only")):
            raise ValueError("Capture attempt03 must preserve the reviewed 065 static evidence")
    return manifest


def gnss_environment():
    env = {key: value for key, value in os.environ.items()
           if key != HISTORY_TOKEN_ENV and not key.startswith("PYTHON")}
    return {**env, "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}


def hydrate_gnss067(head, parent, summary):
    hydrate_successor_native(GNSS_MODE, head, parent, summary)


def hydrate_pcb8_relief068(head, parent, summary):
    hydrate_successor_native(PCB8_RELIEF_MODE, head, parent, summary)


def hydrate_successor_native(mode, head, parent, summary):
    if mode == GNSS_MODE:
        label, pinset, pin_digest, module, current_count = (
            "GNSS", GNSS_PINSET, GNSS_PINSET_SHA256, GNSS_MODULE, 28)
    elif mode == PCB8_RELIEF_MODE:
        label, pinset, pin_digest, module, current_count = (
            "PCB8", PCB8_RELIEF_PINSET, PCB8_RELIEF_PINSET_SHA256, PCB8_RELIEF_MODULE, 38)
    else:
        raise ValueError("Unsupported native successor input closure")
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (head, parent)):
        raise ValueError(f"{label} hydration requires exact marker and source SHAs")
    body = pinset.read_bytes()
    if hashlib.sha256(body).hexdigest() != pin_digest:
        raise ValueError(f"{label} input pinset differs from the reviewed digest")
    pins = json.loads(body)
    frozen = pins["frozen_hashes"]
    supplements = pins["supplemental_current"]
    inherited = {}
    archived = {PRODUCER: [], PACKET: []}
    for key in frozen:
        revision, path = key.split(":", 1)
        archived[revision].append(path)
        if revision == PRODUCER and (path.startswith("experiments/") or path.endswith("/P126_3D.stp")):
            inherited[path] = frozen[key]
    if mode == PCB8_RELIEF_MODE and (len(inherited) != 23 or len(supplements) != 15
                                    or inherited.keys() & supplements.keys()
                                    or not PCB8_RELIEF_REPLACEMENTS.keys() <= inherited.keys()):
        raise ValueError("PCB8 inherited and supplemental paths differ from the reviewed closure")
    current = inherited.keys() | supplements.keys()
    if len(frozen) != 30 or len(current) != current_count or pins["mode"] != mode:
        raise ValueError(f"{label} input pinset differs from the 30/{current_count} closure")
    run("git", "-c", "gc.auto=0", "fetch", "--depth=1", "--no-tags",
        "--no-recurse-submodules", "--filter=blob:none", ORIGIN, PRODUCER, PACKET,
        env=gnss_environment())
    for revision, paths in archived.items():
        fetch_blob_paths(revision, paths)
    manifest_path = pinset.relative_to(ROOT).as_posix()
    fetch_blob_paths(head, sorted(current | {manifest_path}))
    sparse = (*BASE_PATHS, f"/{manifest_path}", *(f"/{path}" for path in sorted(current)))
    env = gnss_environment()
    subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                   input="\n".join(sparse) + "\n", text=True, cwd=ROOT, check=True, env=env)
    receipt = summary / "input-verification.json"
    with receipt.open("xb") as output:
        run(sys.executable, "-s", "-B", "-m", module, "--verify-inputs-only",
            "--pinset-sha256", pin_digest, "--source-commit", parent, env=env, stdout=output)
    result = json.loads(receipt.read_text())
    digests = result["executing_source_hashes"]
    if (result["status"] != "inputs-verified" or result["mode"] != mode
            or result["head_commit"] != head or result["source_commit"] != parent
            or result["pinset_sha256"] != pin_digest or result["eligible_final_verdict"] is not False
            or result["frozen_input_hashes"] != frozen or set(digests) != current
            or any(digests[path] != sha(ROOT / path) for path in current)):
        raise ValueError(f"{label} successor input receipt differs from the exact source closure")
    if mode == PCB8_RELIEF_MODE and digests != {**inherited, **supplements, **PCB8_RELIEF_REPLACEMENTS}:
        raise ValueError("PCB8 successor input receipt differs from the pinned executing digests")


def hydrate_pcb8_topology069(head, parent, summary):
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (head, parent)):
        raise ValueError("PCB8 topology hydration requires exact marker and parent SHAs")
    pinset = PCB8_TOPOLOGY_PINSET
    body = pinset.read_bytes()
    if hashlib.sha256(body).hexdigest() != PCB8_TOPOLOGY_PINSET_SHA256 or pinset.resolve() != pinset:
        raise ValueError("PCB8 topology input pinset differs from the reviewed digest")
    pins = json.loads(body)
    current = pins["executing_source_hashes"]
    # The literal pinset hash fixes the allowed path names before any fetch.
    if (set(pins) != {"schema_version", "mode", "executing_source_hashes"}
            or pins["schema_version"] != 1 or pins["mode"] != PCB8_TOPOLOGY_MODE
            or len(current) != 21 or PCB8_TOPOLOGY_SCOPE not in current):
        raise ValueError("Unexpected PCB8 topology input closure")
    pin_path = pinset.relative_to(ROOT).as_posix()
    fetch_blob_paths(head, sorted(current.keys() | {pin_path}))
    sparse = (*BASE_PATHS, f"/{pin_path}", *(f"/{path}" for path in sorted(current)))
    env = gnss_environment()
    subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                   input="\n".join(sparse) + "\n", text=True, cwd=ROOT, check=True, env=env)
    for path, expected in current.items():
        file = ROOT / path
        if file.resolve() != file or not file.is_file() or sha(file) != expected:
            raise ValueError(f"PCB8 topology input differs from its reviewed digest: {path}")
    scope = json.loads((ROOT / PCB8_TOPOLOGY_SCOPE).read_bytes())["inputs"]
    archived = scope["hashes"]
    members = {name: row["brep"]["sha256"] for name, row in scope["member_inputs"].items()}
    if len(archived) != 16 or len(members) != 2 or any(current.get(path) != digest
                                                     for path, digest in archived.items()):
        raise ValueError("Unexpected PCB8 topology archival closure")
    receipt = summary / "input-verification.json"
    with receipt.open("xb") as output:
        run(sys.executable, "-s", "-B", "-m", PCB8_TOPOLOGY_MODULE, "--verify-inputs-only",
            "--pinset-sha256", PCB8_TOPOLOGY_PINSET_SHA256, "--source-commit", parent, env=env, stdout=output)
    result = json.loads(receipt.read_bytes())
    if (not isinstance(result, dict) or result.get("status") != "inputs-verified"
            or result.get("mode") != PCB8_TOPOLOGY_MODE or result.get("head_commit") != head
            or result.get("source_commit") != parent or result.get("pinset_sha256") != PCB8_TOPOLOGY_PINSET_SHA256
            or result.get("eligible_final_verdict") is not False
            or result.get("executing_source_hashes") != current
            or result.get("archived_source_hashes") != archived or result.get("member_hashes") != members):
        raise ValueError("PCB8 topology verification receipt differs from the exact input closure")


def hydrate_pcb8_local_trim070(head, parent, summary):
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (head, parent)):
        raise ValueError("PCB8 local trim hydration requires exact marker and parent SHAs")
    pinset = PCB8_LOCAL_TRIM_PINSET
    body = pinset.read_bytes()
    if hashlib.sha256(body).hexdigest() != PCB8_LOCAL_TRIM_PINSET_SHA256 or pinset.resolve() != pinset:
        raise ValueError("PCB8 local trim input pinset differs from the reviewed digest")
    pins = json.loads(body)
    current = pins["executing_source_hashes"]
    # The literal pinset hash fixes the allowed path names before any fetch.
    if (set(pins) != {"schema_version", "mode", "executing_source_hashes"}
            or pins["schema_version"] != 1 or pins["mode"] != PCB8_LOCAL_TRIM_MODE
            or len(current) != 21
            or not {PCB8_LOCAL_TRIM_SCOPE, PCB8_LOCAL_TRIM_PROTOCOL}.issubset(current)):
        raise ValueError("Unexpected PCB8 local trim input closure")
    pin_path = pinset.relative_to(ROOT).as_posix()
    fetch_blob_paths(head, sorted(current.keys() | {pin_path}))
    sparse = (*BASE_PATHS, f"/{pin_path}", *(f"/{path}" for path in sorted(current)))
    env = gnss_environment()
    subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                   input="\n".join(sparse) + "\n", text=True, cwd=ROOT, check=True, env=env)
    for path, expected in current.items():
        file = ROOT / path
        if file.resolve() != file or not file.is_file() or sha(file) != expected:
            raise ValueError(f"PCB8 local trim input differs from its reviewed digest: {path}")
    prior = json.loads((ROOT / PCB8_LOCAL_TRIM_PROTOCOL).read_bytes())["comparison_069"]
    archived = prior["closure"]
    basename = Path(prior["input_member"]).name
    archived_member = f"research/evidence/mechanical-pcb8-topology-069/attempt01/{basename}"
    if (len(archived) != 17 or archived_member not in archived
            or any(current.get(path) != digest for path, digest in archived.items())):
        raise ValueError("Unexpected PCB8 local trim archival closure")
    receipt = summary / "input-verification.json"
    with receipt.open("xb") as output:
        run(sys.executable, "-s", "-B", "-m", PCB8_LOCAL_TRIM_MODULE, "--verify-inputs-only",
            "--pinset-sha256", PCB8_LOCAL_TRIM_PINSET_SHA256, "--source-commit", parent, env=env, stdout=output)
    result = json.loads(receipt.read_bytes())
    expected = {
        "status": "inputs-verified", "mode": PCB8_LOCAL_TRIM_MODE, "head_commit": head,
        "source_commit": parent, "pinset_sha256": PCB8_LOCAL_TRIM_PINSET_SHA256,
        "executing_source_hashes": current, "archived_source_hashes": archived,
        "member_hashes": {basename: archived[archived_member]},
        "comparison_069": [str(prior["run"]), prior["marker"], prior["source"]],
        "scope_sha256": current[PCB8_LOCAL_TRIM_SCOPE], "protocol_sha256": current[PCB8_LOCAL_TRIM_PROTOCOL],
    }
    if (not isinstance(result, dict) or result.get("eligible_final_verdict") is not False
            or any(result.get(key) != value for key, value in expected.items())):
        raise ValueError("PCB8 local trim verification receipt differs from the exact input closure")


def hydrate(mode, head, summary):
    if mode in REPLAY_MODES:
        assets = replay_asset_index(load_replay_manifest(mode))
        fetch_blob_paths(head, sorted(assets))
        sparse = (*BASE_PATHS, *(f"/{path}" for path in sorted(assets)))
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                       input="\n".join(sparse) + "\n", text=True, cwd=ROOT, check=True)
        hashes = {}
        for name, record in assets.items():
            path = ROOT / name
            if (path.resolve() != path or not path.is_file()
                    or path.stat().st_size != record["bytes"] or sha(path) != record["sha256"]):
                raise ValueError(f"Static replay input differs from manifest: {name}")
            hashes[name] = record["sha256"]
        json_write(summary / "input-verification.json", {
            "mode": mode, "head": head, "eligible_final_verdict": False, "hashes": hashes,
        })
    elif mode in (MODES[0], SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, SOURCE_POSITIVE_MODE):
        run("git", "-c", "gc.auto=0", "fetch", "--depth=1", "--no-tags",
            "--no-recurse-submodules", "--filter=blob:none", ORIGIN, PRODUCER, PACKET)
        paths = [f"{PACKET_DIR}/{name}" for name in
                 ("runtime.json", "native-properties.json", "design.json", "cases/nominal-selected.json",
                  "assembly.step.gz", "units/roof.step.gz")]
        fetch_blob_paths(PACKET, paths)
        runtime_path = f"{PACKET}:{PACKET_DIR}/runtime.json"
        runtime_bytes = subprocess.check_output(
            ["git", "cat-file", "blob", runtime_path], cwd=ROOT,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"})
        if hashlib.sha256(runtime_bytes).hexdigest() != PACKET_RUNTIME_SHA256:
            raise ValueError("Pinned packet runtime hash mismatch during input discovery")
        inputs = [item["path"] for item in json.loads(runtime_bytes)["inputs"]
                  if item["path"].startswith("experiments/")]
        fetch_blob_paths(PRODUCER, [*inputs, "configs/mechanical-r2/system-placement-056-freeze.json",
                                    "configs/solar/source-cad/P126_3D.stp"])
        sparse = (*BASE_PATHS, "/experiments/", "/configs/mechanical-r2/cad-requirements-lock.txt",
                  "/configs/solar/source-cad/P126_3D.stp")
        if mode == PAIR_LOCAL_MODE:
            fetch_blob_paths(head, list(ARCHIVED_GLOBAL_HASHES))
            sparse += tuple(f"/{path}" for path in ARCHIVED_GLOBAL_HASHES)
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                       input="\n".join(sparse) + "\n", text=True, cwd=ROOT, check=True)
        with (summary / "input-verification.json").open("xb") as output:
            run(sys.executable, "-B", "-m", "experiments.mechanical_r2_interface_probe",
                "--verify-inputs-only", stdout=output)
        result = json.loads((summary / "input-verification.json").read_text())
        if len(result["hashes"]) != 30 or result["eligible_final_verdict"] is not False:
            raise ValueError("Expected 30 verified input blobs and diagnostic-only scope")
        if mode in (SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, SOURCE_POSITIVE_MODE):
            json_write(summary / "current-source-inputs.json", {
                "mode": mode,
                "head": head,
                "eligible_final_verdict": False,
                "hashes": {path: sha(ROOT / path) for path in CURRENT_NATIVE_INPUTS[mode]},
            })
        if mode == PAIR_LOCAL_MODE:
            archived = {path: sha(ROOT / path) for path in ARCHIVED_GLOBAL_HASHES}
            if archived != ARCHIVED_GLOBAL_HASHES:
                raise ValueError("Pinned global result hash mismatch")
            json_write(summary / "archived-global-inputs.json", {
                "mode": mode,
                "head": head,
                "eligible_final_verdict": False,
                "hashes": archived,
            })
    elif mode in CURRENT_NATIVE_INPUTS:
        inputs = CURRENT_NATIVE_INPUTS[mode]
        sparse = (*BASE_PATHS, "/experiments/", f"/{CAD_LOCK}")
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                       input="\n".join(sparse) + "\n", text=True, cwd=ROOT, check=True)
        json_write(summary / "input-verification.json", {
            "mode": mode,
            "head": head,
            "eligible_final_verdict": False,
            "hashes": {path: sha(ROOT / path) for path in inputs},
        })
    else:
        paths = ["web/mechanical-r2", "web/solar/vendor", f"{PACKET_DIR}/cases"]
        paths.extend(f"{PACKET_DIR}/{name}" for name in (
            "report.json", "inventory.json", "cut-schedule.json", "unit-schedule.json",
            "manifest.json", "mesh.json.gz"))
        fetch_blob_paths(head, paths)
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "--stdin"],
                       input="\n".join((*BASE_PATHS, "/tools/capture_mechanical_r2_system.cjs")) + "\n",
                       text=True, cwd=ROOT, check=True)


def install(mode, tools, summary):
    clean_native = mode in (GNSS_MODE, PCB8_RELIEF_MODE, PCB8_TOPOLOGY_MODE, PCB8_LOCAL_TRIM_MODE)
    if mode == MODES[0] or clean_native or mode in CURRENT_NATIVE_INPUTS:
        env = gnss_environment() if clean_native else os.environ
        runtime, identity = native_python(env, tools, summary)
        json_write(summary / "native-python.json", {"executable": str(runtime), **identity})
        prefix = Path(identity["expected_prefix"])
        child_env = loader_environment(prefix, env)
        venv = tools / "venv"
        run(runtime, "-I", "-m", "venv", str(venv), env=child_env)
        python = venv / "bin/python"
        if runtime_identity(python, prefix, child_env, venv=venv)["pip"] is None:
            raise RuntimeError("Native venv lacks pip")
        lock = ROOT / CAD_LOCK
        run(str(python), "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
            "--only-binary=:all:", "--no-deps", "-r", str(lock), env=child_env)
        run(str(python), "-m", "pip", "check", env=child_env)
        run(str(python), "-B", __file__, "verify-python", str(lock), str(summary), str(venv),
            env=child_env)
    else:
        # Use the exact official node archive for this known recorded runtime.
        url = f"https://nodejs.org/dist/v{NODE}/"
        filename = f"node-v{NODE}-linux-x64.tar.xz"
        with urllib.request.urlopen(url + "SHASUMS256.txt", timeout=30) as response:
            hashes = {name: digest for digest, name in (line.split() for line in response.read().decode().splitlines())}
        archive = Path(os.environ["TMPDIR"]) / filename
        with (urllib.request.urlopen(url + filename, timeout=30) as response, archive.open("xb") as file):
            shutil.copyfileobj(response, file)
        if sha(archive) != hashes[filename]:
            raise ValueError("Node archive digest differs from upstream checksum")
        run("tar", "-xJf", str(archive), "-C", str(tools))
        runtime = tools / filename.removesuffix(".tar.xz") / "bin"
        archive.unlink()
        env = {**os.environ, "PATH": f"{runtime}:{os.environ['PATH']}",
               "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD": "1", "npm_config_cache": os.environ["TMPDIR"]}
        if subprocess.check_output([runtime / "node", "--version"], text=True).strip() != f"v{NODE}":
            raise ValueError("Node runtime differs from pin")
        run(str(runtime / "npm"), "--prefix", str(tools), "install", "--no-save", "--no-package-lock",
            "--ignore-scripts", "--no-fund", "--no-audit", f"playwright-core@{PLAYWRIGHT}", env=env)
        package = tools / "node_modules/playwright-core"
        if json.loads((package / "package.json").read_text())["version"] != PLAYWRIGHT:
            raise ValueError("Playwright runtime differs from pin")
        bundle_hash = sha(package / "lib/coreBundle.js")
        if bundle_hash != PLAYWRIGHT_BUNDLE_SHA256:
            raise ValueError("Installed Playwright launcher bytes differ from reviewed bundle")
        pin = json.loads(CHROMIUM_PIN.read_text())
        json_write(summary / "chromium-source.json", {**pin, "download_url": snapshot_url(pin),
                                                      "pin_sha256": sha(CHROMIUM_PIN)})
        browser, archive_sha256, browser_version = install_snapshot(
            pin, Path(os.environ["TMPDIR"]), tools, summary)
        json_write(summary / "toolchain.json", {"node": NODE, "node_archive_sha256": hashes[filename],
                                               "playwright": PLAYWRIGHT, "chromium": pin["version"],
                                               "playwright_core_bundle_sha256": bundle_hash,
                                               "owned_browser_group_sha256": sha(HERE / "owned_browser_group.cjs"),
                                               "chromium_snapshot": pin,
                                               "chromium_archive_sha256": archive_sha256,
                                               "chromium_version_output": browser_version,
                                               "chromium_executable_sha256": sha(browser),
                                               "browser": str(browser), "node_path": str(runtime / "node")})



def verify_python(lock, summary, venv):
    pinned = dict(line.split("==") for line in lock.read_text().splitlines() if line)
    installed = {name: metadata.version(name) for name in pinned}
    if platform.python_version() != PYTHON or installed != pinned:
        raise ValueError("Python/CAD runtime differs from the committed pin set")
    native = json.loads((summary / "native-python.json").read_text())
    identity = runtime_identity(sys.executable, Path(native["expected_prefix"]), os.environ, venv=venv)
    json_write(summary / "toolchain.json", {"python": PYTHON, "lock_sha256": sha(lock),
                                               "pins": installed, "native_runtime": native,
                                               "venv": identity})


def run_gnss_finish_native(tools, summary, output, parent):
    python, env = verified_native_child(tools, summary, gnss_environment())
    run(str(python), "-s", "-B", "-m", GNSS_MODULE, "--output", str(output),
        "--pinset-sha256", GNSS_PINSET_SHA256, "--source-commit", parent, env=env)


def run_pcb8_relief_native(tools, summary, output, parent):
    python, env = verified_native_child(tools, summary, gnss_environment())
    run(str(python), "-s", "-B", "-m", PCB8_RELIEF_MODULE, "--output", str(output),
        "--pinset-sha256", PCB8_RELIEF_PINSET_SHA256, "--source-commit", parent, env=env, timeout=240)


def run_pcb8_topology_native(tools, summary, output, parent):
    python, env = verified_native_child(tools, summary, gnss_environment())
    run(str(python), "-s", "-B", "-m", PCB8_TOPOLOGY_MODULE, "--output", str(output),
        "--pinset-sha256", PCB8_TOPOLOGY_PINSET_SHA256, "--source-commit", parent, env=env, timeout=240)


def run_pcb8_local_trim_native(tools, summary, output, parent):
    python, env = verified_native_child(tools, summary, gnss_environment())
    run(str(python), "-s", "-B", "-m", PCB8_LOCAL_TRIM_MODULE, "--out", str(output),
        "--pinset-sha256", PCB8_LOCAL_TRIM_PINSET_SHA256, "--source-commit", parent, env=env, timeout=240)


def verified_native_child(tools, summary, env):
    toolchain = json.loads((summary / "toolchain.json").read_text())
    native = toolchain["native_runtime"]
    prefix = Path(native["expected_prefix"])
    child_env = loader_environment(prefix, env)
    venv = tools / "venv"
    python = venv / "bin/python"
    identity = runtime_identity(python, prefix, child_env, venv=venv)
    if identity != toolchain["venv"] or identity["mapped_libpython"] != native["mapped_libpython"]:
        raise RuntimeError("Native runtime identity changed after install")
    return python, child_env


def run_native(tools, summary, output, *, module=PROBE_MODULE):
    python, env = verified_native_child(tools, summary, os.environ)
    run(str(python), "-B", "-m", module, "--output", str(output), env=env)


def stop_server(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)


def capture_temp_alias():
    # The outer controller survives dispatcher termination of the capture group.
    return tempfile.TemporaryDirectory(prefix="r2-", dir="/tmp")


def capture_browser_environment(env, alias_parent):
    scratch = Path(env["TMPDIR"])
    for directory in (scratch, alias_parent):
        info = directory.lstat()
        if (not directory.is_absolute() or not stat.S_ISDIR(info.st_mode)
                or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700):
            raise ValueError("Expected an absolute, owned private capture temporary directory")
    alias = alias_parent / "scratch"
    singleton = alias / "org.chromium.Chromium.XXXXXX" / "SingletonSocket"
    if len(os.fsencode(singleton)) >= 108:
        raise ValueError("Capture temporary alias exceeds Linux socket path capacity")
    # Only the alias lives in /tmp. The dispatcher owns and measures the target.
    alias.symlink_to(scratch, target_is_directory=True)
    return {**env, **dict.fromkeys(("TMPDIR", "TMP", "TEMP"), str(alias))}


def capture(head, tools, summary, alias_parent):
    pins = json.loads((summary / "toolchain.json").read_text())
    if CAPTURE.exists() or git("ls-tree", head, "--", CAPTURE.relative_to(ROOT).as_posix()):
        raise FileExistsError(CAPTURE)
    CAPTURE.parent.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{PORT}/web/mechanical-r2/index.html?run=056-run-01"
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1",
           "NODE_PATH": str(tools / "node_modules"),
           "MECHANICAL_R2_OWNED_BROWSER": pins["browser"]}
    browser_env = capture_browser_environment(env, alias_parent)
    server = subprocess.Popen([sys.executable, "-B", str(HERE / "serve_committed_tree.py"),
                               "--repo", str(ROOT), "--commit", head, "--port", str(PORT)],
                              cwd=ROOT, env=env)
    loopback = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for _ in range(40):
            if server.poll() is not None:
                raise RuntimeError("Commit-pinned loopback server exited during startup")
            try:
                with loopback.open(urllib.request.Request(url, method="HEAD"), timeout=1) as response:
                    if response.headers["X-Source-Commit"] != head:
                        raise RuntimeError("Loopback server returned a different Git source")
                    break
            except (OSError, urllib.error.URLError):
                time.sleep(0.25)
        else:
            raise RuntimeError("Loopback server did not become ready")
        run(pins["node_path"], "--require", str(HERE / "owned_browser_group.cjs"),
            "tools/capture_mechanical_r2_system.cjs", url,
            str(CAPTURE), pins["browser"], env=browser_env)
        result = json.loads((CAPTURE / "capture-audit.json").read_text())
        if (result["status"] != "passed" or result["source"]["commit"] != head
                or result["tools"]["browser"] != pins["chromium"] or len(result["captures"]) != 7
                or len(list(CAPTURE.glob("*.png"))) != 7):
            raise ValueError("Capture audit differs from expected source, browser or seven-image contract")
    finally:
        stop_server(server)


def verify_replay_capture(output, result, head, origin, manifest, pins):
    replays = manifest["replays"]
    viewport = manifest["desktop_viewport"]
    expected_tools = {"platform": "linux", "arch": "x64", "node": NODE,
                      "playwright": PLAYWRIGHT, "browser": pins["chromium"]}
    if (result["status"] != "passed" or result["source"]["commit"] != head
            or result["tools"] != expected_tools):
        raise ValueError("Replay capture source or toolchain differs from pins")
    proofs = result["verifiedAssets"]
    if len(proofs) != manifest["distinct_paths"] or {
            record["path"]: record for record in proofs} != replay_asset_index(manifest):
        raise ValueError("Replay capture asset proofs differ from approved manifest")
    names = [replay["desktop_png"] for replay in replays]
    captures = result["captures"]
    if ([item["path"] for item in captures] != names
            or {path.name for path in output.glob("*.png")} != set(names)):
        raise ValueError("Replay capture image set or order differs from approved manifest")
    for replay, item in zip(replays, captures):
        source_path = f'research/evidence/{replay["stage"]}/visualization/replay.html'
        image = output / replay["desktop_png"]
        if image.is_symlink() or not image.is_file():
            raise ValueError(f"Missing owned replay image: {image.name}")
        with image.open("rb") as file:
            header = file.read(33)
        width = int.from_bytes(header[16:20], "big")
        height = int.from_bytes(header[20:24], "big")
        if (len(header) != 33 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
                or width != viewport["width"] or not viewport["height"] <= height <= 16384
                or item["dimensions"] != {"width": width, "height": height}
                or item["viewport"] != viewport or item["stage"] != replay["stage"]
                or item["native_run"] != replay["native_run"] or item["source_path"] != source_path
                or item["url"] != f"{origin}/{source_path}" or item["bytes"] != image.stat().st_size
                or item["sha256"] != sha(image)):
            raise ValueError(f"Replay image proof differs from captured bytes: {image.name}")
    controls = [{"stage": replay["stage"], "viewport": viewport, "mobile": False,
                 "ready": True, "filter": replay["representative_filter"], "reset": True,
                 "native_run": replay["native_run"], "rows": replay["expected_rows"]}
                for replay in replays]
    proof = INTERACTIVE_REPLAY_PROOFS.get(manifest.get("mode"))
    if proof is not None:
        if replays[0].get("interactive_proof") != proof:
            raise ValueError("Unexpected approved PCB8 interactive proof")
        controls[0].update(reset_method="button", interactive_proof={
            **proof, "status": "verified", "verified_requests": 1,
        })
    mobile = manifest["mobile_overflow_only"]
    mobile_stage = next(item for item in controls
                        if item["stage"].endswith(f'-{mobile["stage_suffix"]}'))
    controls.append({**mobile_stage, "mobile": True,
                     "viewport": {key: mobile[key] for key in ("width", "height")}})
    if result["controls"] != controls:
        raise ValueError("Replay selection, reset, interactive proof or mobile controls differ from approved manifest")
    if proof is not None and any(
            type(row["interactive_proof"]["verified_requests"]) is not int for row in result["controls"]):
        raise ValueError("Interactive replay capture requires an integer verified-request count")


def capture_replays(head, tools, summary, output, alias_parent):
    mode = output.name
    manifest_path = replay_manifest_path(mode)
    evidence = Path(os.environ["DISPATCH_EVIDENCE"])
    stage = evidence / "stage"
    if (not evidence.is_absolute() or evidence.resolve() != evidence
            or output != stage / mode or tools != evidence / "toolchain"
            or summary != evidence / "summary"):
        raise ValueError("Unexpected replay capture destination")
    for directory in (evidence, stage, tools, summary):
        info = directory.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) & 0o022):
            raise ValueError(f"Replay capture requires an owned output directory: {directory}")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if not re.fullmatch(r"[0-9a-f]{40}", head) or head != os.environ.get("GITHUB_SHA"):
        raise ValueError("Replay capture source does not match the request SHA")
    manifest = load_replay_manifest(mode)
    assets = replay_asset_index(manifest)
    receipt = json.loads((summary / "input-verification.json").read_text())
    if receipt != {"mode": mode, "head": head, "eligible_final_verdict": False,
                   "hashes": {name: record["sha256"] for name, record in assets.items()}}:
        raise ValueError("Replay capture input receipt differs from the committed manifest")
    pins = json.loads((summary / "toolchain.json").read_text())
    chromium = json.loads(CHROMIUM_PIN.read_text())
    if (pins["node"] != NODE or pins["playwright"] != PLAYWRIGHT
            or pins["chromium"] != chromium["version"]
            or pins["playwright_core_bundle_sha256"] != PLAYWRIGHT_BUNDLE_SHA256
            or pins["owned_browser_group_sha256"] != sha(HERE / "owned_browser_group.cjs")):
        raise ValueError("Replay capture toolchain receipt differs from installed pins")
    origin = f"http://127.0.0.1:{PORT}"
    first_page = f'{origin}/research/evidence/{manifest["replays"][0]["stage"]}/visualization/replay.html'
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1",
           "NODE_PATH": str(tools / "node_modules"),
           "MECHANICAL_R2_OWNED_BROWSER": pins["browser"]}
    browser_env = capture_browser_environment(env, alias_parent)
    server = subprocess.Popen([sys.executable, "-B", str(HERE / "serve_committed_tree.py"),
                               "--repo", str(ROOT), "--commit", head, "--port", str(PORT)],
                              cwd=ROOT, env=env)
    loopback = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for _ in range(40):
            if server.poll() is not None:
                raise RuntimeError("Commit-pinned loopback server exited during startup")
            try:
                with loopback.open(urllib.request.Request(first_page, method="HEAD"), timeout=1) as response:
                    if response.headers["X-Source-Commit"] != head:
                        raise RuntimeError("Loopback server returned a different Git source")
                    break
            except (OSError, urllib.error.URLError):
                time.sleep(0.25)
        else:
            raise RuntimeError("Loopback server did not become ready")
        run(pins["node_path"], "--require", str(HERE / "owned_browser_group.cjs"),
            str(HERE / "replay_capture.cjs"), origin, str(output), pins["browser"],
            str(manifest_path), head, env=browser_env)
        audit = output / "capture-audit.json"
        result = json.loads(audit.read_text())
        verify_replay_capture(output, result, head, origin, manifest, pins)
        json_write(output / "manifest.json", {
            "status": "passed", "mode": mode, "source_commit": head,
            "eligible_final_verdict": False, "eligible_native_result": False,
            "capture_manifest_sha256": sha(manifest_path), "capture_audit_sha256": sha(audit),
            "captures": result["captures"], "controls": result["controls"],
            "verified_assets": result["verifiedAssets"],
        })
    finally:
        stop_server(server)


def dispatch(policy, phase, command, job_id, summary):
    cli = [sys.executable, "-B", str(VENDOR / "scripts/job_dispatch.py")]
    args = ["--workspace", str(ROOT), "--policy", str(policy)]
    with (summary / f"{phase}-admission.json").open("xb") as output:
        checked = subprocess.run([*cli, "check", *args], stdout=output)
    if checked.returncode:
        raise RuntimeError(f"Admission denied or unavailable for {phase}")
    status_path = summary / f"{phase}-status.json"
    with status_path.open("xb") as output:
        completed = subprocess.run([*cli, "run", *args, "--job-id", job_id, "--", *command], stdout=output)
    status = json.loads(status_path.read_text())
    if "checkpoint" in status:
        checkpoint = Path(status["checkpoint"])
        for name in ("checkpoint.json", "output.log"):
            source = checkpoint.with_name(name)
            if source.is_file():
                shutil.copyfile(source, summary / f"{phase}-{name}")
    if completed.returncode or status.get("status") != "succeeded":
        raise RuntimeError(f"Dispatcher did not complete {phase}: {status.get('status')}")


def summarize(path, summary, status, copy_diagnostics):
    files = []
    diagnostics = {"copied_bytes": 0, "omissions": []}
    if path is not None:
        for file in sorted(path.rglob("*")):
            if not file.is_file() or file.is_symlink():
                continue
            relative = file.relative_to(path)
            size = file.stat().st_size
            record = {"path": relative.as_posix(), "bytes": size, "sha256": sha(file)}
            files.append(record)
            if not copy_diagnostics or file.suffix != ".json":
                continue
            if size > DIAGNOSTIC_FILE_BYTES:
                diagnostics["omissions"].append({"path": record["path"], "reason": "file-limit"})
            elif size + diagnostics["copied_bytes"] > DIAGNOSTIC_TOTAL_BYTES:
                diagnostics["omissions"].append({"path": record["path"], "reason": "total-limit"})
            else:
                destination = summary / "diagnostics" / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with file.open("rb") as source, destination.open("xb") as target:
                    shutil.copyfileobj(source, target)
                diagnostics["copied_bytes"] += size
                record["summary_path"] = destination.relative_to(summary).as_posix()
    status["files"] = files
    if copy_diagnostics:
        status["diagnostics"] = diagnostics
    json_write(summary / "result-index.json", status)


def main():
    env = os.environ
    history_token = env.pop(HISTORY_TOKEN_ENV, None)
    artifacts = Path(env["DISPATCH_EVIDENCE"])
    artifacts.mkdir()
    summary = artifacts / "summary"
    summary.mkdir()
    stage = artifacts / "stage"
    stage.mkdir()
    output = None
    copy_diagnostics = False
    status = {"run_id": env["GITHUB_RUN_ID"], "head": env["GITHUB_SHA"],
              "run_attempt": env["GITHUB_RUN_ATTEMPT"], "eligible_final_verdict": False,
              "status": "failed"}
    tools = artifacts / "toolchain"
    try:
        event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text())
        mode = request_mode(env, event)
        head, *parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()
        request = json.loads(git("show", f"HEAD:{request_path(mode)}"))
        validate_marker(mode, env["GITHUB_EVENT_NAME"], env["GITHUB_SHA"], head, parents,
                        git("show", "-s", "--format=%B", head),
                        git("diff-tree", "--no-commit-id", "--name-status", "-r", head).splitlines(), request)
        if sys.version_info < (3, 11) or platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("Expected installed Python 3.11+ on GitHub-hosted x86_64 Linux")
        if mode == MODES[1] and (CAPTURE.exists() or git(
                "ls-tree", head, "--", CAPTURE.relative_to(ROOT).as_posix())):
            raise FileExistsError(CAPTURE)
        policy = CONFIG / f"{mode}-policy.json"
        if mode in AUTH_HISTORY_MODES:
            reference_mode = {GNSS_MODE: SOURCE_POSITIVE_MODE, PCB8_RELIEF_MODE: SOURCE_POSITIVE_MODE,
                              PCB8_TOPOLOGY_MODE: PCB8_RELIEF_MODE, PCB8_LOCAL_TRIM_MODE: PCB8_TOPOLOGY_MODE,
                              GNSS_REPLAY_MODE: SOURCE_POSITIVE_REPLAY_THIRD_MODE,
                              PCB8_REPLAY_MODE: SOURCE_POSITIVE_REPLAY_THIRD_MODE,
                              PCB8_TOPOLOGY_REPLAY_MODE: PCB8_REPLAY_MODE,
                              PCB8_LOCAL_TRIM_REPLAY_MODE: MODES[1]}.get(mode, MODES[1])
            if policy.read_bytes() != (CONFIG / f"{reference_mode}-policy.json").read_bytes():
                raise ValueError("Opt-in route policy differs from the existing resource limits")
        status.update(mode=mode, source_commit=parents[0], host=platform.platform(),
                      event=env["GITHUB_EVENT_NAME"], ref=env["GITHUB_REF"],
                      runner_image=runner_image(mode), image_version=env.get("ImageVersion"),
                      launcher_python=platform.python_version(), launcher_executable=sys.executable,
                      policy=check_policy(policy), policy_sha256=sha(policy),
                      dispatcher=verify_vendor())
        if mode in (MODES[1], *REPLAY_MODES):
            status["kernel_user_namespaces"] = kernel_namespace_context()
        json_write(summary / "host-context.json", status)
        status["phase"] = "workflow-history"
        history_args = (env["GITHUB_REF"].removeprefix("refs/heads/"), head,
                        int(env["GITHUB_RUN_ID"]), summary)
        if mode in AUTH_HISTORY_MODES:
            read_run_history(*history_args, token=history_token)
        else:
            read_run_history(*history_args)
        history_token = None
        tools.mkdir()
        copy_diagnostics = mode != MODES[1]
        output = stage / mode if copy_diagnostics else CAPTURE
        cli = [sys.executable, "-B", __file__]
        if mode == PCB8_TOPOLOGY_MODE:
            execution = [*cli, "run-pcb8-topology-native", str(tools), str(summary), str(output), parents[0]]
        elif mode == PCB8_LOCAL_TRIM_MODE:
            execution = [*cli, "run-pcb8-local-trim-native", str(tools), str(summary), str(output), parents[0]]
        elif mode == PCB8_RELIEF_MODE:
            execution = [*cli, "run-pcb8-relief-native", str(tools), str(summary), str(output), parents[0]]
        elif mode == GNSS_MODE:
            execution = [*cli, "run-gnss-finish-native", str(tools), str(summary), str(output), parents[0]]
        elif mode in REPLAY_MODES:
            execution = [*cli, "capture-replays", head, str(tools), str(summary), str(output)]
        elif copy_diagnostics:
            action = {
                CONTROLS_MODE: "run-controls-native",
                STATE_MODE: "run-state-native",
                OWNED_MODE: "run-owned-native",
                SOURCE_MODE: "run-source-native",
                PAIR_LOCAL_MODE: "run-pair-local-native",
                CORPUS_MODE: "run-interface-corpus-native",
                SOURCE_POSITIVE_MODE: "run-source-positive-native",
            }.get(mode, "run-native")
            execution = [*cli, action, str(tools), str(summary), str(output)]
        else:
            execution = [*cli, "capture", head, str(tools), str(summary)]
        successor_hydrator = {GNSS_MODE: "hydrate-gnss067", PCB8_RELIEF_MODE: "hydrate-pcb8-relief068",
                              PCB8_TOPOLOGY_MODE: "hydrate-pcb8-topology069",
                              PCB8_LOCAL_TRIM_MODE: "hydrate-pcb8-local-trim070"}.get(mode)
        inputs = ([*cli, successor_hydrator, head, parents[0], str(summary)] if successor_hydrator
                  else [*cli, "hydrate", mode, head, str(summary)])
        work = {
            "inputs": inputs,
            "install": [*cli, "install", mode, str(tools), str(summary)],
            "execution": execution,
        }
        for phase, command in work.items():
            status["phase"] = phase
            job_id = f"{mode}-{env['GITHUB_RUN_ID']}-{phase}"
            if mode in (MODES[1], *REPLAY_MODES) and phase == "execution":
                with capture_temp_alias() as alias_parent:
                    dispatch(policy, phase, [*command, alias_parent], job_id, summary)
            else:
                dispatch(policy, phase, command, job_id, summary)
        status["status"] = "diagnostic-completed" if copy_diagnostics else "capture-completed"
    except Exception as exc:
        status["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        summarize(output, summary, status, copy_diagnostics)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        action, *args = sys.argv[1:]
        if action == "hydrate-gnss067" and len(args) == 3:
            hydrate_gnss067(args[0], args[1], Path(args[2]))
        elif action == "run-gnss-finish-native" and len(args) == 4:
            run_gnss_finish_native(*(Path(arg) for arg in args[:3]), args[3])
        elif action == "hydrate-pcb8-relief068" and len(args) == 3:
            hydrate_pcb8_relief068(args[0], args[1], Path(args[2]))
        elif action == "run-pcb8-relief-native" and len(args) == 4:
            run_pcb8_relief_native(*(Path(arg) for arg in args[:3]), args[3])
        elif action == "hydrate-pcb8-topology069" and len(args) == 3:
            hydrate_pcb8_topology069(args[0], args[1], Path(args[2]))
        elif action == "run-pcb8-topology-native" and len(args) == 4:
            run_pcb8_topology_native(*(Path(arg) for arg in args[:3]), args[3])
        elif action == "hydrate-pcb8-local-trim070" and len(args) == 3:
            hydrate_pcb8_local_trim070(args[0], args[1], Path(args[2]))
        elif action == "run-pcb8-local-trim-native" and len(args) == 4:
            run_pcb8_local_trim_native(*(Path(arg) for arg in args[:3]), args[3])
        elif (action == "hydrate" and args[0] in MODES
              and args[0] not in (GNSS_MODE, PCB8_RELIEF_MODE, PCB8_TOPOLOGY_MODE, PCB8_LOCAL_TRIM_MODE)):
            hydrate(args[0], args[1], Path(args[2]))
        elif action == "install" and args[0] in MODES:
            install(args[0], Path(args[1]), Path(args[2]))
        elif action == "verify-python":
            verify_python(Path(args[0]), Path(args[1]), Path(args[2]))
        elif action == "run-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]))
        elif action == "run-controls-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=CONTROLS_MODULE)
        elif action == "run-state-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=STATE_MODULE)
        elif action == "run-owned-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=OWNED_MODULE)
        elif action == "run-source-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=SOURCE_MODULE)
        elif action == "run-pair-local-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=PAIR_LOCAL_MODULE)
        elif action == "run-interface-corpus-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=CORPUS_MODULE)
        elif action == "run-source-positive-native":
            run_native(Path(args[0]), Path(args[1]), Path(args[2]), module=SOURCE_POSITIVE_MODULE)
        elif action == "capture-replays" and len(args) == 5:
            capture_replays(args[0], *(Path(arg) for arg in args[1:]))
        elif action == "capture":
            capture(args[0], Path(args[1]), Path(args[2]), Path(args[3]))
        else:
            raise SystemExit("Unknown internal dispatcher phase")

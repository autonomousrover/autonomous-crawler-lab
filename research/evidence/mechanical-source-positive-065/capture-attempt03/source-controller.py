"""Prepare and submit one reviewed diagnostic marker once, preserving durable receipts."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlencode

MODE = 'capture-source065-attempt03'
STAGE = 'mechanical-source-positive-065'
REPO = "repos/pwdel/autonomous-crawler-lab"
BRANCH = f"dispatch/mechanical-r2/{MODE}"
REF = f"refs/heads/{BRANCH}"
REF_API = f"git/ref/heads/{BRANCH}"
REQUEST_PATH = f"configs/dispatch/{MODE}-request.json"
HISTORY = "actions/workflows/mechanical-r2-dispatch.yml/runs?" + urlencode(
    {"branch": BRANCH, "event": "push", "per_page": 50})
GATE = Path("/Users/patrick/.codex/worktrees/paused-status-publication/autonomous-crawler-docs"
            "/.tools/progress-replay-20261207/live-after/verification.json")
GATE_SHA = "e9dcf6c94479ea1ed656f99a0756dba1c918668b8b2015f5762ba53cafb4a404"
GATE_DOCS = "9dad7e7b019543994313461eb296a08590bf6bbe"


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def api(endpoint, payload=None, *, allow404=False):
    command = ["gh", "api", "--hostname", "github.com", f"{REPO}/{endpoint}"]
    if payload is not None:
        command.extend(["--method", "POST", "--input", "-"])
    result = subprocess.run(command, input=None if payload is None else json.dumps(payload).encode(),
                            capture_output=True, check=False, timeout=60)
    try:
        value = json.loads(result.stdout)
    except (UnicodeError, ValueError) as error:
        raise RuntimeError(f"Unparseable GitHub response for {endpoint}") from error
    require(isinstance(value, dict), f"Unexpected GitHub response for {endpoint}")
    if result.returncode:
        if allow404 and str(value.get("status")) == "404":
            return None
        raise RuntimeError(f"GitHub API {endpoint} failed: {value.get('message', result.returncode)}")
    return value


def sync_parent(path):
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save(path, receipt, *, initial=False):
    def write(file):
        json.dump(receipt, file, indent=2)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())

    if initial:
        with path.open("x", encoding="utf-8") as file:
            write(file)
    else:
        descriptor, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                write(file)
            os.replace(temp, path)
        finally:
            Path(temp).unlink(missing_ok=True)
    sync_parent(path)


def absent_ref_and_history():
    require(api(REF_API, allow404=True) is None, "Request ref already exists. Do not resubmit.")
    history = api(HISTORY)
    require(history["total_count"] == 0 and history["workflow_runs"] == [],
            "Prior request run exists. Do not resubmit.")
    return {"observed_at": now(), "branch_absent": True, "prior_run_count": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=[MODE])
    parser.parse_args()
    tools = Path.cwd() / ".tools"
    registration_path = tools / 'source-positive065-capture03-registration.json'
    registration_bytes = registration_path.read_bytes()
    require(hashlib.sha256(registration_bytes).hexdigest() == 'ef8fceec799bf672275eaab3cc8a9df0a083083a7d6590caf7a0d1dc45396854', "Frozen registration differs from review.")
    registration = json.loads(registration_bytes)
    require(registration["id"] == STAGE and registration["status"] == "hosted-validation-passed",
            "This exact stage requires the approved hosted-validation registration.")
    source, source_tree = (registration[k] for k in ("source_commit", "source_tree"))
    require(all(re.fullmatch(r"[a-f0-9]{40}", value) for value in (source, source_tree)),
            "Invalid registered source commit or tree.")
    gate_bytes = GATE.read_bytes()
    gate = json.loads(gate_bytes)
    require(hashlib.sha256(gate_bytes).hexdigest() == GATE_SHA and gate["source_commit"] == GATE_DOCS
            and gate["research_goal"] == "active"
            and all(gate["pages"][route]["managed_notice_exact"] is True for route in
                    ("engineering/solar-cad.html", "engineering/interconnect/index.html")),
            "Pinned live resumption proof failed.")
    fresh_path = Path(registration["fresh_live_proof"])
    fresh_bytes = fresh_path.read_bytes()
    require(hashlib.sha256(fresh_bytes).hexdigest() == registration["fresh_live_proof_sha256"],
            "Fresh live notice proof differs from registration.")
    fresh = json.loads(fresh_bytes)
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(fresh["observed_at"])).total_seconds()
    require(0 <= age <= 900 and fresh["source_commit"] == GATE_DOCS
            and all(page["status"] == 200 and page["exact_prior_live_bytes"] is True
                    and page["resumed_notice_present"] is True for page in fresh["pages"].values())
            and set(fresh["pages"]) == {"engineering/solar-cad.html", "engineering/interconnect/index.html"},
            "Fresh live resumed notices require bounded reverification before launch.")
    receipts = tools / "resumption-controller"
    receipts.mkdir(exist_ok=True)
    path = receipts / f"{MODE}.json"
    require(not path.exists(), f"Controller receipt already exists: {path}. Observe only.")
    commit = api(f"git/commits/{source}")
    require(commit["sha"] == source and commit["tree"]["sha"] == source_tree,
            "GitHub source tree differs from registration.")
    require(api(f"contents/{REQUEST_PATH}?ref={source}", allow404=True) is None,
            "Source already contains the one-shot request.")
    first = absent_ref_and_history()
    request = {"schema_version": 1, "mode": MODE, "event": "push", "source_commit": source}
    body = (json.dumps(request, indent=2) + "\n").encode()
    require(len(body) < 1024, "Request exceeds its bounded size.")
    receipt = {
        "phase": "source-verified; marker preparation claimed",
        "source_commit": source, "source_tree": source_tree, "branch": BRANCH,
        "request": request, "request_path": REQUEST_PATH, "request_sha256": hashlib.sha256(body).hexdigest(),
        "registration": registration, "registration_sha256": hashlib.sha256(registration_bytes).hexdigest(),
        "gate_proof": str(GATE), "gate_sha256": GATE_SHA, "before_preparation": first,
        "runner": "github-hosted ubuntu-22.04",
        "read_only_next": {
            "ref": f"https://api.github.com/{REPO}/{REF_API}",
            "runs": f"https://api.github.com/{REPO}/{HISTORY}",
        },
    }
    save(path, receipt, initial=True)
    expected_blob = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
    blob = api("git/blobs", {"encoding": "base64", "content": base64.b64encode(body).decode()})
    require(blob["sha"] == expected_blob, "GitHub blob differs from the prepared request.")
    tree = api("git/trees", {"base_tree": source_tree, "tree": [
        {"path": REQUEST_PATH, "type": "blob", "mode": "100644", "sha": expected_blob}]})
    message = f"Dispatch mechanical R2 {MODE}"
    created_commit = api("git/commits", {"message": message, "tree": tree["sha"], "parents": [source]})
    marker = created_commit["sha"]
    require([x["sha"] for x in created_commit["parents"]] == [source]
            and created_commit["tree"]["sha"] == tree["sha"] and created_commit["message"] == message,
            "Marker parent, tree or subject differs from the reviewed request.")
    comparison = api(f"compare/{source}...{marker}")
    files = comparison["files"]
    require(comparison["total_commits"] == comparison["ahead_by"] == 1
            and comparison["behind_by"] == 0 and len(files) == 1
            and files[0]["filename"] == REQUEST_PATH and files[0]["status"] == "added"
            and files[0]["sha"] == expected_blob, "Marker is not the single request addition.")
    content = api(f"contents/{REQUEST_PATH}?ref={marker}")
    require(content["sha"] == expected_blob and content["encoding"] == "base64"
            and base64.b64decode(content["content"]) == body, "Committed request bytes differ.")
    receipt.update(phase="marker-verified; no ref POST yet", marker=marker, marker_tree=tree["sha"],
                   request_blob=expected_blob, marker_response=created_commit)
    save(path, receipt)
    before_post = absent_ref_and_history()
    prepost_age = (datetime.now(timezone.utc) - datetime.fromisoformat(fresh["observed_at"])).total_seconds()
    require(0 <= prepost_age <= 900, "Live notice proof expired during marker preparation; no ref POST made.")
    receipt.update(immediate_before_creation=before_post,
                   fresh_notice_prepost_gate={"checked_at": now(), "age_seconds": prepost_age},
                   phase="sole create-ref POST starting; observe only if interrupted")
    save(path, receipt)
    try:
        created = api("git/refs", {"ref": REF, "sha": marker})
    except Exception as error:
        receipt.update(phase="create-ref POST outcome uncertain; observe only", post_error=str(error))
        save(path, receipt)
        raise
    receipt.update(phase="create-ref POST returned success; ref observation pending",
                   post_response_at=now(), create_ref_response=created)
    save(path, receipt)
    try:
        require(created.get("ref") == REF and created.get("object", {}).get("sha") == marker,
                "Create-ref response differed from the reviewed marker.")
        observed = api(REF_API)
        require(observed.get("ref") == REF and observed.get("object", {}).get("sha") == marker,
                "Follow-up ref observation differed from the successful POST.")
    except Exception as error:
        receipt.update(phase="create-ref POST succeeded; ref observation failed; do not resubmit",
                       observation_failed_at=now(), observation_error=str(error))
        save(path, receipt)
        raise
    receipt.update(phase="create-ref POST succeeded and ref verified; observe the exact run",
                   ref_observed_at=now(), ref_observation=observed)
    save(path, receipt)
    print(path)


if __name__ == "__main__":
    main()

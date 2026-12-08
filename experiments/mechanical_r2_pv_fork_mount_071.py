"""Pure source surgery and evidence bookkeeping for planned PV coupon071.

No CAD imports, constructors, native observations, continuous-sweep certificates
or physical qualification live here. Execution belongs to guarded hosted jobs.
"""
from copy import deepcopy
from fractions import Fraction
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import zlib

BASELINE_SHA256 = "6a734ad39a4118c799b2bcf0a7c9aa6ab534c2aeada9fcefffef0e00c77a836c"
RAW_SHA256 = (
    "639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0",
    "9fa98b2ddb1a23d902db9586552d776d8ca4072fb6f6261acdc574f2203a4d31",
)
FORK = "exterior/pv-plug-fork"
LID = "frame/lid"
STAGE = "mechanical-pv-fork-mount-071"
OWNER_SHA256 = {
    FORK: "468c953e1383b7568ba92f1598b3690843f67bbb6eef4b0218e96402955b4f56",
    LID: "2c8db568eb8eea811156f6e1e9f51d280fff1b261a5e953908f85bf1b325a820",
    "exterior/fork-0-screw": "10b56aab29bc685627de548de80e475b4605439ccb1ae49c513c25c0296eca6a",
    "exterior/fork-1-screw": "69e32c122ffe655beb931ed393087b74e7a914a49a1d29c0e3d65cac2dd03f2a",
    "exterior/fork-0-nut": "c8220e046f63aaa5babaedff1cddfc81f16d3cd8fd5142bac3b895d44e7a9508",
    "exterior/fork-1-nut": "98334e482e310eb0b09a51e554a7ca3031ec5822f4c2858b40d31c261a1dbb82",
}


def _sha(blob):
    return hashlib.sha256(blob).hexdigest()


def _json_values(value):
    """Reject implicit JSON key/type conversion and nonfinite scalars."""
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for child in value:
            _json_values(child)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for child in value.values():
            _json_values(child)
        return
    raise ValueError("Expected finite JSON values with string object keys")


def _json_bytes(value):
    _json_values(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def _digest(value):
    return _sha(_json_bytes(value))


def strict_json(blob):
    """Decode unambiguous UTF-8 JSON without duplicate or nonfinite values."""
    if type(blob) is not bytes:
        raise ValueError("JSON input must be bytes")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError("Nonfinite JSON constant: " + value)

    value = json.loads(blob.decode("utf-8"), object_pairs_hook=unique,
                       parse_constant=invalid_constant)
    _json_values(value)
    return value


def _source_check(design):
    if type(design) is not dict or _digest(design) != BASELINE_SHA256:
        raise ValueError("Full frozen source descriptor changed")
    for owner, expected in OWNER_SHA256.items():
        if _digest(design["instances"][owner]) != expected:
            raise ValueError("Frozen source owner changed: " + owner)
    lid = design["instances"][LID]
    fork = design["instances"][FORK]
    if (len(lid["union"]), len(lid["cuts"]),
            len(fork["union"]), len(fork["cuts"])) != (19, 40, 3, 6):
        raise ValueError("Complete source feature roster changed")


def verified_source(freeze_blob, emitted_blob):
    """Authenticate both historical byte serializations and their full content."""
    for blob, expected in zip((freeze_blob, emitted_blob), RAW_SHA256):
        if type(blob) is not bytes or _sha(blob) != expected:
            raise ValueError("Frozen raw source SHA-256 changed")
    frozen, emitted = strict_json(freeze_blob), strict_json(emitted_blob)
    if frozen != emitted:
        raise ValueError("Frozen and emitted descriptors disagree")
    _source_check(frozen)
    return frozen


def _paths():
    paths = [("instances", FORK)]
    paths.extend(("instances", f"exterior/fork-{i}-{kind}", "xyz")
                 for i in range(2) for kind in ("screw", "nut"))
    paths.extend(("instances", LID, "union", i, "xyz") for i in (8, 9))
    paths.extend(("instances", LID, "cuts", i, "xyz") for i in (15, 16, 17, 18))
    paths.extend(("mounts", i, "axis_mm") for i in (126, 127))
    paths.extend(("contacts", i, "region", "xyz") for i in range(1376, 1382))
    return paths


def _at(value, path):
    for item in path:
        value = value[item]
    return value


def _replace(value, path, replacement):
    _at(value, path[:-1])[path[-1]] = deepcopy(replacement)


def relocate(design):
    """Produce only the reviewed opt-in geometry recipe; no native fit result."""
    _source_check(design)
    candidate = deepcopy(design)
    fork = candidate["instances"][FORK]
    fork["xyz"] = [131, 139, 210]
    fork["size"] = [24, 16.5, 3]
    for member in fork["union"] + fork["cuts"][:4]:
        member["xyz"][0] += 4
    for index in (4, 5):
        fork["cuts"][index]["xyz"][1] = 10.25
    for path in _paths()[1:]:
        old = _at(design, path)
        _replace(candidate, path, [old[0] - 4, old[1] + 7.5, *old[2:]])
    changes = [{"path": list(path), "old": deepcopy(_at(design, path)),
                "new": deepcopy(_at(candidate, path))} for path in _paths()]
    receipt = {"schema_version": 1, "stage": STAGE,
               "source_sha256": BASELINE_SHA256,
               "candidate_sha256": _digest(candidate), "changes": changes,
               "whole_vehicle_qualified": False, "continuous_qualified": False}
    receipt["receipt_sha256"] = _digest(receipt)
    return candidate, receipt


def restore(candidate, receipt):
    """Restore saved exact values and reject drift in source, result or receipt."""
    if type(receipt) is not dict:
        raise ValueError("Invalid surgery receipt")
    checked = deepcopy(receipt)
    expected_receipt_sha = checked.pop("receipt_sha256", None)
    if expected_receipt_sha != _digest(checked):
        raise ValueError("Surgery receipt SHA-256 changed")
    if (receipt.get("source_sha256") != BASELINE_SHA256 or
            receipt.get("candidate_sha256") != _digest(candidate)):
        raise ValueError("Surgery source or candidate changed")
    changes = receipt.get("changes")
    if (type(changes) is not list or any(type(row) is not dict for row in changes) or
            [row.get("path") for row in changes] != [list(p) for p in _paths()]):
        raise ValueError("Surgery change boundary changed")
    restored = deepcopy(candidate)
    for row in changes:
        if set(row) != {"path", "old", "new"} or _at(candidate, row["path"]) != row["new"]:
            raise ValueError("Surgery subrecord changed")
        _replace(restored, row["path"], row["old"])
    _source_check(restored)
    approved, approved_receipt = relocate(restored)
    if _digest(approved) != _digest(candidate) or _digest(approved_receipt) != _digest(receipt):
        raise ValueError("Receipt is not the approved source transformation")
    return restored


def _fraction(value):
    if type(value) is int or isinstance(value, Fraction):
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction(str(value))
    raise ValueError("Expected a finite numeric coordinate")


def _travel(value):
    value = _fraction(value)
    if not 0 <= value <= 47:
        raise ValueError("Travel is outside the frozen 0..47 mm interval")
    return value


def guided_pose(arm, bolt, t):
    """Exact signed vertical fixture path; not a continuous native certificate."""
    if arm not in ("N", "P") or type(bolt) is not int or bolt not in (0, 1):
        raise ValueError("Unknown fixture arm or bolt")
    t = _travel(t)
    g = Fraction(0)
    if arm == "P":
        if t <= 4:
            g = Fraction(0)
        elif t <= 7:
            g = (t - 4) / 60
        elif t <= 10:
            g = Fraction(1, 20)
        elif t <= 11:
            g = Fraction(1, 20) + 11 * (t - 10) / 20
        else:
            g = Fraction(3, 5)
    x = Fraction(271 + 30 * bolt, 2)
    y = Fraction(151)
    nut_y = y - Fraction(1, 20) if arm == "P" else y
    return {"arm": arm, "bolt": bolt, "t": t, "g": g,
            "screw_xy": [x, nut_y - g], "nut_xy": [x, nut_y],
            "fork_xy": [x, y + (Fraction(1, 10) if arm == "P" else 0)],
            "lid_xy": [x, y], "shank_z": [203 + t, 213 + t],
            "tip_reached_plane": 203 + t >= 250, "continuous_qualified": False}


def _radial(first, second):
    squared = sum((a - b) ** 2 for a, b in zip(first, second))
    numerator, denominator = math.isqrt(squared.numerator), math.isqrt(squared.denominator)
    if numerator ** 2 == squared.numerator and denominator ** 2 == squared.denominator:
        distance = Fraction(numerator, denominator)
    else:
        try:
            distance = math.sqrt(squared)
        except (OverflowError, ValueError) as exc:
            raise ValueError("Unrepresentable radial distance") from exc
    return squared <= Fraction(1, 16), Fraction(1, 4) - distance


def guidance_check(pose, nut_height_mm=2.4):
    """Check supplied axes independently of masks, using exact active guides."""
    required = {"arm", "bolt", "t", "g", "screw_xy", "nut_xy", "fork_xy",
                "lid_xy", "shank_z", "tip_reached_plane", "continuous_qualified"}
    if type(pose) is not dict or set(pose) != required:
        raise ValueError("Unknown or incomplete guided-pose schema")
    expected = guided_pose(pose["arm"], pose["bolt"], pose["t"])
    if (pose["continuous_qualified"] is not False or
            type(pose["tip_reached_plane"]) is not bool or
            pose["tip_reached_plane"] != expected["tip_reached_plane"] or
            _fraction(pose["g"]) != expected["g"]):
        raise ValueError("Guided-pose path metadata changed")
    axes = {}
    for key in ("screw_xy", "nut_xy", "fork_xy", "lid_xy", "shank_z"):
        values = pose[key]
        if type(values) is not list or len(values) != 2:
            raise ValueError("Invalid guided-pose coordinate vector")
        axes[key] = [_fraction(value) for value in values]
    if axes["shank_z"] != expected["shank_z"]:
        raise ValueError("Guided-pose axial interval changed")
    t = expected["t"]
    height = _fraction(nut_height_mm)
    if not Fraction(215, 100) <= height <= Fraction(24, 10):
        raise ValueError("Nut height is outside the frozen supplier range")
    thread_active, lid_active, fork_active = t <= 4, t <= 7, t <= 10
    coincident = axes["screw_xy"] == axes["nut_xy"]
    lid_fits, lid_margin = _radial(axes["screw_xy"], axes["lid_xy"])
    fork_fits, fork_margin = _radial(axes["screw_xy"], axes["fork_xy"])
    initial = min(height, Fraction(4))
    projection = 4 - height
    return {"thread_active": thread_active, "lid_active": lid_active,
            "fork_active": fork_active, "thread_axis_coincident": coincident,
            "lid_radial_margin_mm": lid_margin, "fork_radial_margin_mm": fork_margin,
            "guidance_pass": ((not thread_active or coincident) and
                              (not lid_active or lid_fits) and
                              (not fork_active or fork_fits)),
            "initial_engagement_mm": initial,
            "initial_engagement_pass": initial >= Fraction(12, 5) - Fraction(1, 1000000),
            "projection_mm": projection, "projection_pass": projection > Fraction(1, 100),
            "engagement_mm": min(height, max(Fraction(0), 4 - t)),
            "whole_hardware_qualified": False, "continuous_qualified": False}


class BudgetExceeded(RuntimeError):
    """The next evidence operation was refused before writing its bytes."""


class Journal:
    """Bounded content-addressed JSON rows with a separately reserved terminal."""
    TERMINAL_RESERVE = 131072
    TERMINAL_TARGET = 8192
    SCIENCE_MAX = 8388608
    ROW_EXPANDED_MAX = 65536
    GZIP_MAX = 4194304
    CASE_EXPANDED_MAX = 33554432
    AGGREGATE_EXPANDED_MAX = 100663296
    TOTAL_SHARDS_MAX = 48
    CASE_SHARDS_MAX = 8

    def __init__(self, root, science_limit_bytes=8388608):
        if (type(science_limit_bytes) is not int or
                not self.TERMINAL_RESERVE < science_limit_bytes <= self.SCIENCE_MAX):
            raise ValueError("Science cap must preserve the fixed terminal reservation")
        root = Path(root)
        if root.is_symlink() or (root.exists() and (not root.is_dir() or any(root.iterdir()))):
            raise ValueError("Journal needs a new empty owned directory")
        root.mkdir(parents=True, exist_ok=True)
        self.root = root.resolve()
        self.limit = science_limit_bytes - self.TERMINAL_RESERVE
        self._records = []
        self._blobs = {}
        self._closed = False
        self._io_failed = False

    @staticmethod
    def _new(path, data):
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())

    def _open(self):
        if self._closed or self._io_failed:
            raise ValueError("Journal is closed or has an unresolved write failure")

    @staticmethod
    def _index(records, blobs):
        per_case = {}
        for case in sorted({row["case_id"] for row in records}):
            refs = {row["blob"]["expanded_sha256"]: row["blob"]["expanded_bytes"]
                    for row in records if row["case_id"] == case}
            per_case[case] = sum(refs.values())
        aggregate = {ref["expanded_sha256"]: ref["expanded_bytes"] for ref in blobs.values()}
        return {"schema_version": 1, "stage": STAGE, "records": records,
                "physical_blob_count": len(blobs), "logical_reference_count": len(records),
                "unique_compressed_bytes": sum(ref["compressed_bytes"] for ref in blobs.values()),
                "logical_expanded_bytes": sum(row["blob"]["expanded_bytes"] for row in records),
                "aggregate_unique_expanded_bytes": sum(aggregate.values()),
                "per_case_unique_expanded_bytes": per_case}

    def _check_index(self):
        path = self.root / "index.json"
        expected = _json_bytes(self._index(self._records, self._blobs))
        if self._records:
            if (path.is_symlink() or not path.is_file() or path.stat().st_size != len(expected) or
                    path.read_bytes() != expected):
                raise ValueError("Retained index changed")
        elif path.exists():
            raise ValueError("Unowned index already exists")
        if (self.root / ".index.json.tmp").exists() or (self.root / "manifest.json").exists():
            raise ValueError("Unresolved or unowned journal metadata exists")
        return len(expected) if self._records else 0

    def append(self, case_id, row):
        self._open()
        if type(case_id) is not str or case_id not in {f"C{i:02d}" for i in range(10)}:
            raise ValueError("Unknown case identity")
        if type(row) is not dict:
            raise ValueError("Operation row must be an object")
        raw = _json_bytes(row)
        if len(raw) > self.ROW_EXPANDED_MAX:
            raise BudgetExceeded("Expanded operation row exceeds64KiB")
        compressed = gzip.compress(raw, mtime=0)
        if len(compressed) > self.GZIP_MAX:
            raise BudgetExceeded("Compressed operation row exceeds4MiB")
        sha = _sha(compressed)
        ref = {"path": f"objects/{sha}.json.gz", "sha256": sha,
               "compressed_bytes": len(compressed), "expanded_sha256": _sha(raw),
               "expanded_bytes": len(raw)}
        if any(r["case_id"] == case_id and r["blob"]["expanded_sha256"] == ref["expanded_sha256"]
               for r in self._records):
            raise ValueError("Duplicate case/row identity")
        existing_index_bytes = self._check_index()
        records = self._records + [{"case_id": case_id,
                                  "row": sum(r["case_id"] == case_id for r in self._records),
                                  "blob": ref}]
        blobs = {**self._blobs, sha: ref}
        index = self._index(records, blobs)
        if (len(records) > self.TOTAL_SHARDS_MAX or
                sum(r["case_id"] == case_id for r in records) > self.CASE_SHARDS_MAX or
                index["per_case_unique_expanded_bytes"][case_id] > self.CASE_EXPANDED_MAX or
                index["aggregate_unique_expanded_bytes"] > self.AGGREGATE_EXPANDED_MAX):
            raise BudgetExceeded("Journal shard or expanded-byte cap exceeded")
        index_bytes = _json_bytes(index)
        # During atomic promotion both old and pending index bytes occupy disk.
        if index["unique_compressed_bytes"] + existing_index_bytes + len(index_bytes) > self.limit:
            raise BudgetExceeded("Scientific allowance exhausted with terminal reserve intact")
        objects = self.root / "objects"
        if objects.is_symlink():
            raise ValueError("Journal objects directory changed")
        objects.mkdir(exist_ok=True)
        destination = self.root / ref["path"]
        temporary = self.root / ".index.json.tmp"
        try:
            if sha in self._blobs:
                self._read_blob(self._blobs[sha])
            else:
                self._new(destination, compressed)
            self._new(temporary, index_bytes)
            os.replace(temporary, self.root / "index.json")
        except (OSError, ValueError):
            self._io_failed = True
            raise
        self._records, self._blobs = records, blobs
        return deepcopy(ref)

    def _read_blob(self, ref):
        fields = {"path", "sha256", "compressed_bytes", "expanded_sha256", "expanded_bytes"}
        if type(ref) is not dict or set(ref) != fields:
            raise ValueError("Invalid blob reference fields")
        for key in ("sha256", "expanded_sha256"):
            value = ref[key]
            if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError("Invalid blob SHA-256")
        if any(type(ref[key]) is not int for key in ("compressed_bytes", "expanded_bytes")):
            raise ValueError("Invalid blob byte counts")
        expected_path = "objects/" + ref["sha256"] + ".json.gz"
        if ref["path"] != expected_path:
            raise ValueError("Invalid content-addressed blob reference")
        path = self.root / expected_path
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError("Retained blob path changed")
        if not (0 < ref["expanded_bytes"] <= self.ROW_EXPANDED_MAX and
                0 < path.stat().st_size == ref["compressed_bytes"] <= self.GZIP_MAX):
            raise ValueError("Retained blob size changed")
        compressed = path.read_bytes()
        if _sha(compressed) != ref["sha256"]:
            raise ValueError("Retained compressed SHA-256 changed")
        decoder = zlib.decompressobj(31)
        try:
            raw = decoder.decompress(compressed, ref["expanded_bytes"] + 1)
        except zlib.error as exc:
            raise ValueError("Invalid retained gzip") from exc
        if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or
                len(raw) != ref["expanded_bytes"] or _sha(raw) != ref["expanded_sha256"]):
            raise ValueError("Retained expanded bytes changed")
        strict_json(raw)
        return raw

    def finish(self, status, reason):
        self._open()
        if status not in ("incomplete", "failed", "completed") or type(reason) is not str or not reason:
            raise ValueError("Explicit terminal status and reason required")
        self._check_index()
        for ref in self._blobs.values():
            self._read_blob(ref)
        index = _json_bytes(self._index(self._records, self._blobs))
        if sum(ref["compressed_bytes"] for ref in self._blobs.values()) + len(index) > self.limit:
            raise BudgetExceeded("Final index exceeds unreserved scientific allowance")
        manifest = {"schema_version": 1, "stage": STAGE, "status": status, "reason": reason,
                    "index": {"path": "index.json", "bytes": len(index), "sha256": _sha(index)},
                    "whole_hardware_qualified": False, "whole_vehicle_qualified": False,
                    "continuous_qualified": False,
                    "terminal_reservation_bytes": self.TERMINAL_RESERVE,
                    "terminal_target_bytes": self.TERMINAL_TARGET,
                    "science_limit_bytes": self.limit + self.TERMINAL_RESERVE}
        terminal = _json_bytes(manifest)
        if len(terminal) > self.TERMINAL_TARGET:
            raise BudgetExceeded("Compact terminal target exceeded")
        try:
            if not self._records:
                self._new(self.root / "index.json", index)
            self._new(self.root / "manifest.json", terminal)
        except OSError:
            self._io_failed = True
            raise
        self._closed = True
        return deepcopy(manifest)

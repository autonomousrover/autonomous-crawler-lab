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


# Evidence-store v2 is deliberately appended: the original pure/Journal contract
# above remains byte-for-byte unchanged. No native package is imported here.
import itertools as _pv071_itertools


def _pv071_json(value):
    """Finite JSON with explicit cycle detection before the legacy encoder."""
    active = set()

    def visit(item):
        if type(item) in (dict, list):
            identity = id(item)
            if identity in active:
                raise ValueError("Cyclic evidence JSON")
            active.add(identity)
            for child in (item.values() if type(item) is dict else item):
                visit(child)
            active.remove(identity)
    try:
        visit(value)
        return _json_bytes(value)
    except RecursionError as exc:
        raise ValueError("Evidence JSON nesting exceeds bounded decoder") from exc


def _pv071_sha(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _pv071_name(value):
    return (type(value) is str and 0 < len(value) <= 64 and
            all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in value))


def _pv071_gzip(raw, limit):
    """Fixed-mtime gzip; stop before accumulating output past its byte cap."""
    output = bytearray()

    def take(chunk):
        if len(output) + len(chunk) > limit:
            raise BudgetExceeded("Compressed evidence cap")
        output.extend(chunk)
    # RFC1952 header: no optional fields, MTIME0, level9, platform independent.
    take(b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff")
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    for start in range(0, len(raw), 65536):
        take(compressor.compress(raw[start:start + 65536]))
    take(compressor.flush())
    take((zlib.crc32(raw) & 0xffffffff).to_bytes(4, "little") +
         (len(raw) & 0xffffffff).to_bytes(4, "little"))
    return bytes(output)


class EvidenceStore:
    """Fixed071 storage, never native qualification or a job/admission service."""
    MAGIC = b"PV071OPS2\n"
    DEFAULTS = {"science_bytes": 8388608, "gzip_bytes": 4194304,
                "detail_expanded_bytes": 65536, "case_shards": 8,
                "total_shards": 48, "case_expanded_bytes": 33554432,
                "aggregate_expanded_bytes": 100663296}
    REF_FIELDS = {"kind", "path", "sha256", "compressed_bytes", "expanded_sha256", "expanded_bytes"}
    PUBLIC_KINDS = {"descriptor", "state", "diagnostic", "brep"}
    FRAME_FIELDS = {"schema_version", "stage_id", "source_sha256", "attempt_id", "case_id",
                    "shard_id", "frame_seq", "op_id", "phase", "previous_frame_sha256", "refs"}
    RESULT_HOLD = 16384

    @classmethod
    def _limits(cls, overrides):
        if overrides is None:
            overrides = {}
        if type(overrides) is not dict or set(overrides) - set(cls.DEFAULTS):
            raise ValueError("Unknown evidence limit")
        result = dict(cls.DEFAULTS)
        for key, value in overrides.items():
            if type(value) is not int or not 0 < value <= result[key]:
                raise ValueError("Evidence limits may only tighten")
            result[key] = value
        if result["science_bytes"] <= Journal.TERMINAL_RESERVE:
            raise ValueError("Evidence science cap must preserve terminal reserve")
        return result

    @staticmethod
    def _case(case):
        if type(case) is not str or case not in {f"C{i:02d}" for i in range(10)}:
            raise ValueError("Unknown071 case")

    def __init__(self, root, *, source_sha256, attempt_id, limits=None):
        limits = self._limits(limits)
        if source_sha256 != BASELINE_SHA256 or not _pv071_name(attempt_id):
            raise ValueError("Unknown071 source or attempt")
        root = Path(root)
        if root.is_symlink() or (root.exists() and (not root.is_dir() or any(root.iterdir()))):
            raise ValueError("Evidence store requires new empty owned directory")
        self.root = root.resolve()
        self.limits = limits
        self._closed = self._io_failed = False
        self._held = self._peak = self._peak_science = 0
        self._first_failure = None
        self._current = None
        self._index = {"schema_version": 2, "stage_id": STAGE, "source_sha256": source_sha256,
                       "attempt_id": attempt_id, "limits": limits, "generation": -1,
                       "blobs": {}, "references": [], "shards": [], "operations": {},
                       "journal_index": None}
        # Forecast initial state before even creating the directory.
        initial = deepcopy(self._index)
        initial["generation"] = 0
        if len(_pv071_json(initial)) + 4 > limits["science_bytes"] - Journal.TERMINAL_RESERVE:
            raise BudgetExceeded("No room for initial scientific metadata")
        root.mkdir(parents=True, exist_ok=True)
        self._journal = Journal(self.root / "rows")
        self._terminal("incomplete", "Initialized; no scientific qualification", False)
        self._persist(initial, None)

    def _path(self, relative):
        if type(relative) is not str:
            raise ValueError("Invalid evidence path")
        part = Path(relative)
        if part.is_absolute() or not part.parts or any(p in (".", "..") for p in part.parts):
            raise ValueError("Escaping evidence path")
        target = self.root
        for name in part.parts:
            target = target / name
            if target.is_symlink():
                raise ValueError("Symlink evidence path")
        if not target.resolve().is_relative_to(self.root):
            raise ValueError("Escaping evidence path")
        return target

    def _inventory(self):
        total = terminal = 0
        paths = set()
        for path in self.root.rglob("*"):
            if path.is_symlink():
                raise ValueError("Symlink in evidence inventory")
            if path.is_file():
                name = str(path.relative_to(self.root))
                paths.add(name)
                size = path.stat().st_size
                total += size
                if name in ("terminal.json", ".terminal.json.tmp"):
                    terminal += size
        return total, total - terminal, terminal, paths

    def _observe(self):
        total, science, terminal, _ = self._inventory()
        self._peak = max(self._peak, total)
        self._peak_science = max(self._peak_science, science)
        if (science > self.limits["science_bytes"] - Journal.TERMINAL_RESERVE or
                terminal > Journal.TERMINAL_RESERVE or total > self.limits["science_bytes"]):
            raise BudgetExceeded("Evidence physical budget exceeded")

    def _room(self, additional, held=None):
        total, science, terminal, _ = self._inventory()
        hold = self._held if held is None else held
        if (science + additional + hold > self.limits["science_bytes"] - Journal.TERMINAL_RESERVE or
                total + additional + hold > self.limits["science_bytes"]):
            raise BudgetExceeded("Scientific preflight refuses next write; terminal reserve intact")

    @staticmethod
    def _sync_dir(path):
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _new(self, relative, data):
        path = self._path(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x+b") as stream:
            if stream.write(data) != len(data):
                raise OSError("Short evidence write")
            stream.flush()
            self._observe()
            stream.seek(0)
            if stream.read(len(data) + 1) != data:
                raise OSError("Evidence same-descriptor readback changed")
            os.fsync(stream.fileno())
        self._sync_dir(path.parent)

    def _atomic(self, name, data):
        temporary = "." + name + ".tmp"
        self._new(temporary, data)
        os.replace(self._path(temporary), self._path(name))
        self._sync_dir(self.root)
        self._observe()

    def _persist(self, index, current, action=None, additional=0, held=None):
        ib, cb = _pv071_json(index), _pv071_json(current)
        backups = []
        for name in ("index.json", "current.json"):
            path = self._path(name)
            if path.exists():
                backups.append((".previous-" + name, path.read_bytes()))
        old_journal = self._index["journal_index"]
        if old_journal is not None and old_journal != index["journal_index"]:
            backups.append((".previous-rows-index.json", self._path(old_journal["path"]).read_bytes()))
        if any(self._path(name).exists() for name, _ in backups):
            raise ValueError("Unresolved prior metadata generation")
        self._room(additional + len(ib) + len(cb) + sum(len(data) for _, data in backups), held)
        try:
            # Retain the exact previous generation through BOTH promotions.
            # A crash keeps these bytes for independent reconciliation, never
            # automatic rollback/retry. All overlap is scientific allowance.
            for name, data in backups:
                self._new(name, data)
            if action is not None:
                action()
            self._atomic("index.json", ib)
            self._atomic("current.json", cb)
            for name, _ in backups:
                self._path(name).unlink()
            if backups:
                self._sync_dir(self.root)
                self._observe()
        except (OSError, ValueError, BudgetExceeded) as exc:
            self._io_failed = True
            if self._first_failure is None:
                self._first_failure = f"{type(exc).__name__}: {exc}"[:1024]
            raise
        self._index, self._current = index, current
        if held is not None:
            self._held = held

    def _next(self):
        index = deepcopy(self._index)
        index["generation"] += 1
        current = deepcopy(self._current)
        if current is not None:
            current["index_generation"] = index["generation"]
        return index, current

    def _open(self):
        if self._closed or self._io_failed:
            raise ValueError("Evidence store closed or write-failed")
        if (self._path("index.json").read_bytes() != _pv071_json(self._index) or
                self._path("current.json").read_bytes() != _pv071_json(self._current)):
            raise ValueError("Evidence metadata changed")
        if not self._verify(self._index, self._current, allow_tail=False)["storage_valid"]:
            raise ValueError("Unresolved evidence artifacts block new writes")

    @staticmethod
    def _id(ref):
        if (type(ref) is not dict or type(ref.get("kind")) is not str or
                not _pv071_sha(ref.get("expanded_sha256"))):
            raise ValueError("Invalid typed blob identity")
        return ref["kind"] + ":" + ref["expanded_sha256"]

    def _decode(self, ref):
        if type(ref) is not dict or set(ref) != self.REF_FIELDS:
            raise ValueError("Invalid blob reference schema")
        if (ref["kind"] not in self.PUBLIC_KINDS | {"operations", "summary", "external"} or
                not _pv071_sha(ref["sha256"]) or not _pv071_sha(ref["expanded_sha256"]) or
                type(ref["compressed_bytes"]) is not int or type(ref["expanded_bytes"]) is not int or
                not 0 < ref["compressed_bytes"] <= self.limits["gzip_bytes"] or
                not 0 < ref["expanded_bytes"] <= self.limits["case_expanded_bytes"]):
            raise ValueError("Invalid blob reference identity/size")
        path = self._path(ref["path"])
        if not path.is_file() or path.stat().st_size != ref["compressed_bytes"]:
            raise ValueError("Retained blob size changed")
        compressed = path.read_bytes()
        if _sha(compressed) != ref["sha256"]:
            raise ValueError("Retained compressed blob changed")
        decoder = zlib.decompressobj(31)
        try:
            raw = decoder.decompress(compressed, ref["expanded_bytes"] + 1)
        except zlib.error as exc:
            raise ValueError("Invalid retained gzip") from exc
        if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or
                len(raw) != ref["expanded_bytes"] or _sha(raw) != ref["expanded_sha256"]):
            raise ValueError("Retained raw bytes changed")
        return raw

    def read_blob(self, ref):
        if type(ref) is not dict or set(ref) != self.REF_FIELDS:
            raise ValueError("Invalid blob reference")
        node = self._index["blobs"].get(self._id(ref))
        if node is None or node["ref"] != ref:
            raise ValueError("Unknown blob reference")
        return self._decode(ref)

    def _refs(self, refs):
        if type(refs) not in (tuple, list) or len(refs) > 16:
            raise ValueError("Expected at most16 authenticated references")
        found = []
        for ref in refs:
            self.read_blob(ref)
            found.append(self._id(ref))
        if len(found) != len(set(found)):
            raise ValueError("Duplicate operation/link reference")
        return found

    def _blob(self, kind, raw):
        if type(raw) is not bytes or not raw:
            raise ValueError("Expected positive raw evidence bytes")
        if len(raw) > self.limits["case_expanded_bytes"]:
            raise BudgetExceeded("Raw evidence expansion cap")
        compressed = _pv071_gzip(raw, self.limits["gzip_bytes"])
        ref = {"kind": kind, "path": "objects/" + _sha(compressed) + ".gz",
               "sha256": _sha(compressed), "compressed_bytes": len(compressed),
               "expanded_sha256": _sha(raw), "expanded_bytes": len(raw)}
        return ref, compressed

    def _insert(self, index, ref, links=()):
        key = self._id(ref)
        node = {"ref": ref, "links": list(links)}
        if key in index["blobs"] and index["blobs"][key] != node:
            raise ValueError("Immutable blob metadata or cyclic link changed")
        if key in links:
            raise ValueError("Cyclic blob reference")
        index["blobs"][key] = node
        return key

    def _blob_action(self, ref, compressed):
        path = self._path(ref["path"])
        if path.exists():
            if path.read_bytes() != compressed:
                raise ValueError("Content-addressed bytes differ")
            return None, 0
        return lambda: self._new(ref["path"], compressed), len(compressed)

    def _expanded(self, index):
        payloads = []
        reachable = {}
        for row in index["references"]:
            ref = index["blobs"][row["blob_id"]]["ref"]
            payloads.append((row["case_id"], ref["expanded_sha256"], ref["expanded_bytes"]))
            reachable.setdefault(row["case_id"], set()).add(row["blob_id"])
        # Every reachable stored link is a logical use in that referencing case.
        # Traverse nodes once/case, not every possible DAG path exponentially.
        for case, roots in reachable.items():
            pending, visited = list(roots), set()
            while pending:
                key = pending.pop()
                if key in visited:
                    continue
                visited.add(key)
                node = index["blobs"][key]
                for child in node["links"]:
                    ref = index["blobs"][child]["ref"]
                    payloads.append((case, ref["expanded_sha256"], ref["expanded_bytes"]))
                    pending.append(child)
        for shard in index["shards"]:
            if shard["kind"] == "operations":
                payloads.append((shard["case_id"], shard["sha256"], shard["bytes"]))
        per_case, aggregate = {}, {}
        for case, digest, size in payloads:
            per_case.setdefault(case, {})[digest] = size
            aggregate[digest] = size
        return {"aggregate_unique_expanded_bytes": sum(aggregate.values()),
                "per_case_unique_expanded_bytes": {c: sum(v.values()) for c, v in per_case.items()},
                "logical_reference_count": len(payloads),
                "logical_expanded_bytes": sum(p[2] for p in payloads)}

    def _bounds(self, index):
        counts = {}
        for s in index["shards"]:
            self._case(s["case_id"])
            counts[s["case_id"]] = counts.get(s["case_id"], 0) + 1
            if s["bytes"] > self.limits["detail_expanded_bytes"]:
                raise BudgetExceeded("Detail shard exceeds expanded cap")
        expanded = self._expanded(index)
        if (len(index["shards"]) > self.limits["total_shards"] or
                any(n > self.limits["case_shards"] for n in counts.values()) or
                any(n > self.limits["case_expanded_bytes"]
                    for n in expanded["per_case_unique_expanded_bytes"].values()) or
                expanded["aggregate_unique_expanded_bytes"] > self.limits["aggregate_expanded_bytes"]):
            raise BudgetExceeded("Unified evidence shard/expansion cap")
        return counts, expanded

    def retain_blob(self, case_id, kind, raw_bytes, *, links=()):
        self._open()
        self._case(case_id)
        if type(kind) is not str or kind not in self.PUBLIC_KINDS:
            raise ValueError("Unknown public blob kind; operation details need counted shards")
        link_ids = self._refs(links)
        ref, compressed = self._blob(kind, raw_bytes)
        index, current = self._next()
        key = self._insert(index, ref, link_ids)
        index["references"].append({"case_id": case_id, "blob_id": key})
        self._bounds(index)
        action, size = self._blob_action(ref, compressed)
        self._persist(index, current, action, size)
        return deepcopy(ref)

    def _slot(self, index, case, kind):
        self._case(case)
        shard = {"case_id": case, "shard_id": f"{case}-{len(index['shards']):02d}",
                 "kind": kind, "state": "ACTIVE", "path": "", "bytes": 0,
                 "sha256": _sha(b""), "frame_count": 0,
                 "last_frame_sha256": "0" * 64, "ref": None}
        index["shards"].append(shard)
        self._bounds(index)
        return shard

    def _frame(self, shard, op_id, phase, refs):
        row = {"schema_version": 2, "stage_id": STAGE, "source_sha256": BASELINE_SHA256,
               "attempt_id": self._index["attempt_id"], "case_id": shard["case_id"],
               "shard_id": shard["shard_id"], "frame_seq": shard["frame_count"],
               "op_id": op_id, "phase": phase, "previous_frame_sha256": shard["last_frame_sha256"],
               "refs": refs}
        raw = _pv071_json(row)
        return len(raw).to_bytes(4, "big") + raw + hashlib.sha256(raw).digest()

    def _parse(self, raw, shard, index):
        if not raw.startswith(self.MAGIC) or len(raw) > self.limits["detail_expanded_bytes"]:
            raise ValueError("Invalid071 ledger header/size")
        cursor, previous, rows = len(self.MAGIC), "0" * 64, []
        while cursor < len(raw):
            start = cursor
            if len(raw) - cursor < 4:
                raise ValueError("Torn ledger prefix")
            size = int.from_bytes(raw[cursor:cursor + 4], "big")
            cursor += 4
            if size > len(raw) - cursor - 32:
                raise ValueError("Torn ledger payload")
            payload, digest = raw[cursor:cursor + size], raw[cursor + size:cursor + size + 32]
            cursor += size + 32
            row = strict_json(payload)
            if (type(row) is not dict or set(row) != self.FRAME_FIELDS or
                    _pv071_json(row) != payload or hashlib.sha256(payload).digest() != digest or
                    row["schema_version"] != 2 or row["stage_id"] != STAGE or
                    row["source_sha256"] != BASELINE_SHA256 or row["attempt_id"] != index["attempt_id"] or
                    row["case_id"] != shard["case_id"] or row["shard_id"] != shard["shard_id"] or
                    type(row["frame_seq"]) is not int or row["frame_seq"] != len(rows) or
                    row["previous_frame_sha256"] != previous or not _pv071_name(row["op_id"]) or
                    row["phase"] not in ("BEGIN", "RESULT") or type(row["refs"]) is not list or
                    (row["phase"] == "RESULT" and not row["refs"]) or
                    len(row["refs"]) > 16 or len(row["refs"]) != len(set(row["refs"])) or
                    any(k not in index["blobs"] for k in row["refs"])):
                raise ValueError("Ledger identity/frame/argument changed")
            previous = _sha(raw[start:cursor])
            rows.append((row, cursor, _sha(raw[:cursor])))
        return rows, previous

    def _append_operation(self, index, shard, op_id, phase, refs, held):
        frame = self._frame(shard, op_id, phase, refs)
        path = self._path(shard["path"])
        old = path.read_bytes() if path.exists() else self.MAGIC
        raw = old + frame
        shard.update(bytes=len(raw), sha256=_sha(raw), frame_count=shard["frame_count"] + 1,
                     last_frame_sha256=_sha(frame))
        for key in refs:
            index["references"].append({"case_id": shard["case_id"], "blob_id": key,
                                        "op_id": op_id, "phase": phase})
        self._bounds(index)
        receipt = {"state": "RUNNING" if phase == "BEGIN" else "COMMITTED",
                   "case_id": shard["case_id"], "shard_id": shard["shard_id"],
                   "op_id": op_id, "committed_bytes": len(raw), "prefix_sha256": _sha(raw),
                   "frame_seq": shard["frame_count"] - 1}
        index["operations"][op_id] = deepcopy(receipt)
        current = {**receipt, "index_generation": index["generation"]}

        def append():
            if not path.exists():
                self._new(shard["path"], raw)
            else:
                with path.open("a+b") as stream:
                    if stream.write(frame) != len(frame):
                        raise OSError("Short ledger append")
                    stream.flush()
                    self._observe()
                    stream.seek(0)
                    if stream.read(len(raw) + 1) != raw:
                        raise OSError("Ledger same-descriptor prefix readback changed")
                    os.fsync(stream.fileno())
        self._persist(index, current, append, len(raw) - (path.stat().st_size if path.exists() else 0), held)

    def begin_operation(self, case_id, op_id, operand_refs):
        self._open()
        self._case(case_id)
        if not _pv071_name(op_id) or op_id in self._index["operations"]:
            raise ValueError("Invalid/replayed operation ID")
        if self._current is not None and self._current["state"] == "RUNNING":
            raise ValueError("Prior operation lacks committed result")
        refs = self._refs(operand_refs)
        longest_id = max(len(kind) for kind in self.PUBLIC_KINDS | {"operations", "summary", "external"}) + 65
        probe = {"case_id": case_id, "shard_id": f"{case_id}-47", "frame_count": 0,
                 "last_frame_sha256": "0" * 64}
        first = self._frame(probe, op_id, "BEGIN", refs)
        probe.update(frame_count=1, last_frame_sha256=_sha(first))
        result = self._frame(probe, op_id, "RESULT", ["f" * longest_id] * 16)
        if len(self.MAGIC) + len(first) + len(result) > self.limits["detail_expanded_bytes"]:
            raise BudgetExceeded("BEGIN and maximum RESULT cannot fit one detail shard")
        active = [s for s in self._index["shards"] if s["case_id"] == case_id and
                  s["kind"] == "operations" and s["state"] == "ACTIVE"]
        if active:
            candidate = deepcopy(active[0])
            first = self._frame(candidate, op_id, "BEGIN", refs)
            candidate["frame_count"] += 1
            candidate["last_frame_sha256"] = _sha(first)
            worst = self._frame(candidate, op_id, "RESULT", ["f" * longest_id] * 16)
            if candidate["bytes"] + len(first) + len(worst) > self.limits["detail_expanded_bytes"]:
                # Check the next slot and a conservative combined seal/new-BEGIN
                # overlap BEFORE seal writes. This forecast only tightens admission.
                forecast = deepcopy(self._index)
                self._slot(forecast, case_id, "operations")
                raw = self._path(active[0]["path"]).read_bytes()
                _, compressed = self._blob("operations", raw)
                metadata = len(_pv071_json(forecast)) + 4096
                self._room(len(compressed) + 3 * metadata + len(self.MAGIC) + len(first),
                           held=self.RESULT_HOLD)
                self.seal(case_id)
                active = []
        index, _ = self._next()
        if active:
            shard = next(s for s in index["shards"] if s["shard_id"] == active[0]["shard_id"])
        else:
            shard = self._slot(index, case_id, "operations")
            shard["path"] = "ledgers/" + shard["shard_id"] + ".ops"
        # Same conservative completion reservation persists until RESULT; other
        # success writes cannot spend it. It is never terminal allowance.
        self._append_operation(index, shard, op_id, "BEGIN", refs, self.RESULT_HOLD)

    def commit_operation(self, op_id, result_refs):
        self._open()
        if self._current is None or self._current["state"] != "RUNNING" or self._current["op_id"] != op_id:
            raise ValueError("Unknown operation or duplicate RESULT")
        refs = self._refs(result_refs)
        if not refs:
            raise ValueError("RESULT requires retained authenticated result/diagnostic evidence")
        index, _ = self._next()
        shard = next(s for s in index["shards"] if s["shard_id"] == self._current["shard_id"])
        self._append_operation(index, shard, op_id, "RESULT", refs, 0)

    def require_committed(self, op_id):
        # Audit durable metadata as well as the cached references. This remains a
        # read-only gate after finish; an altered disk receipt cannot gain credit.
        report = self.audit()
        if self._io_failed or not report["storage_valid"]:
            raise ValueError("Unresolved storage cannot grant dependent credit")
        receipt = self._index["operations"].get(op_id)
        if receipt is None or receipt["state"] != "COMMITTED":
            raise ValueError("Operation not durably committed")
        return deepcopy(receipt)

    def seal(self, case_id):
        self._open()
        self._case(case_id)
        if self._current is not None and self._current["state"] == "RUNNING":
            raise ValueError("Cannot seal an incomplete operation")
        selected = [s for s in self._index["shards"] if s["case_id"] == case_id and
                    s["kind"] == "operations" and s["state"] == "ACTIVE"]
        if len(selected) != 1:
            raise ValueError("No unique active case ledger")
        original = selected[0]
        raw = self._path(original["path"]).read_bytes()
        self._parse(raw, original, self._index)
        ref, compressed = self._blob("operations", raw)
        index, current = self._next()
        shard = next(s for s in index["shards"] if s["shard_id"] == original["shard_id"])
        shard.update(state="SEALED", path=ref["path"], ref=ref)
        self._insert(index, ref)
        if current is not None and current["shard_id"] == shard["shard_id"]:
            current["state"] = "SEALED"
        temporary = "objects/.seal-" + original["shard_id"] + ".tmp"
        destination = self._path(ref["path"])
        if self._path(temporary).exists():
            raise ValueError("Unresolved seal temporary")

        def save():
            self._new(temporary, compressed)
            probe = {**ref, "path": temporary}
            if self._decode(probe) != raw:
                raise ValueError("Seal readback changed raw frame bytes")
            if destination.exists():
                if destination.read_bytes() != compressed:
                    raise ValueError("Seal content-address collision")
                self._path(temporary).unlink()
            else:
                os.replace(self._path(temporary), destination)
            self._sync_dir(destination.parent)
        self._bounds(index)
        self._persist(index, current, save, len(compressed))
        # Removal only after lossless readback, committed index/current and fsync.
        self._path(original["path"]).unlink()
        self._sync_dir(self._path(original["path"]).parent)
        self._observe()
        return deepcopy(ref)

    def append_detail(self, case_id, strict_json_bytes):
        self._open()
        self._case(case_id)
        if type(strict_json_bytes) is not bytes:
            raise ValueError("External detail must be strict JSON bytes")
        strict_json(strict_json_bytes)
        if len(strict_json_bytes) > self.limits["detail_expanded_bytes"]:
            raise BudgetExceeded("External detail expanded cap")
        ref, compressed = self._blob("external", strict_json_bytes)
        index, current = self._next()
        shard = self._slot(index, case_id, "external")
        shard.update(state="SEALED", path=ref["path"], bytes=len(strict_json_bytes),
                     sha256=ref["expanded_sha256"], ref=ref)
        key = self._insert(index, ref)
        index["references"].append({"case_id": case_id, "blob_id": key})
        self._bounds(index)
        action, size = self._blob_action(ref, compressed)
        self._persist(index, current, action, size)
        return deepcopy(ref)

    def append_summary(self, case_id, finite_json_object):
        self._open()
        self._case(case_id)
        if type(finite_json_object) is not dict:
            raise ValueError("Case summary must be an object")
        raw = _pv071_json(finite_json_object)
        if len(raw) > self.limits["detail_expanded_bytes"]:
            raise BudgetExceeded("Summary expanded cap")
        compressed = gzip.compress(raw, mtime=0)
        if len(compressed) > self.limits["gzip_bytes"]:
            raise BudgetExceeded("Summary gzip cap")
        jr = {"path": "objects/" + _sha(compressed) + ".json.gz", "sha256": _sha(compressed),
              "compressed_bytes": len(compressed), "expanded_sha256": _sha(raw), "expanded_bytes": len(raw)}
        records = self._journal._records + [{"case_id": case_id,
                   "row": sum(r["case_id"] == case_id for r in self._journal._records), "blob": jr}]
        blobs = {**self._journal._blobs, jr["sha256"]: jr}
        journal_index = _pv071_json(Journal._index(records, blobs))
        ref = {**jr, "path": "rows/" + jr["path"], "kind": "summary"}
        index, current = self._next()
        shard = self._slot(index, case_id, "summary")
        shard.update(state="SEALED", path=ref["path"], bytes=len(raw), sha256=_sha(raw), ref=ref)
        key = self._insert(index, ref)
        index["references"].append({"case_id": case_id, "blob_id": key})
        index["journal_index"] = {"path": "rows/index.json", "bytes": len(journal_index),
                                  "sha256": _sha(journal_index)}
        self._bounds(index)

        def save():
            if self._journal.append(case_id, finite_json_object) != jr:
                raise ValueError("Frozen Journal receipt changed")
            self._observe()
            self._sync_dir(self.root / "rows")
        size = len(journal_index) + (0 if self._path(ref["path"]).exists() else len(compressed))
        self._persist(index, current, save, size)
        return deepcopy(ref)

    def _verify(self, index, current, *, allow_tail):
        fields = {"schema_version", "stage_id", "source_sha256", "attempt_id", "limits", "generation",
                  "blobs", "references", "shards", "operations", "journal_index"}
        if (type(index) is not dict or set(index) != fields or index["schema_version"] != 2 or
                index["stage_id"] != STAGE or index["source_sha256"] != BASELINE_SHA256 or
                not _pv071_name(index["attempt_id"]) or self._limits(index["limits"]) != index["limits"] or
                type(index["generation"]) is not int or index["generation"] < 0):
            raise ValueError("Unknown evidence source/index schema")
        expected = {"index.json", "current.json", "terminal.json"}
        terminal_path = self._path("terminal.json")
        if not terminal_path.is_file() or terminal_path.stat().st_size > Journal.TERMINAL_TARGET:
            raise ValueError("Missing/oversized reserved terminal")
        terminal = strict_json(terminal_path.read_bytes())
        if (type(terminal) is not dict or terminal.get("stage_id") != STAGE or
                terminal.get("source_sha256") != BASELINE_SHA256 or
                terminal.get("attempt_id") != index["attempt_id"] or
                terminal.get("status") not in ("incomplete", "failed", "completed") or
                terminal.get("terminal_reservation_bytes") != Journal.TERMINAL_RESERVE or
                type(terminal.get("storage_valid")) is not bool or
                any(terminal.get(k) is not False for k in
                    ("native_qualified", "whole_hardware_qualified", "whole_vehicle_qualified", "continuous_qualified"))):
            raise ValueError("Reserved terminal identity/qualification changed")
        if terminal["status"] == "completed":
            if terminal["storage_valid"] is not True:
                raise ValueError("Completed terminal cannot carry invalid storage")
            ref = terminal.get("index", {})
            durable_index = self._path("index.json").read_bytes()
            if (ref.get("path") != "index.json" or ref.get("bytes") != len(durable_index) or
                    ref.get("sha256") != _sha(durable_index)):
                raise ValueError("Completed terminal index changed")
        visited, active, raw_blobs = set(), set(), {}

        for root_key in index["blobs"]:
            stack = [(root_key, False)]
            while stack:
                key, leaving = stack.pop()
                if leaving:
                    value = index["blobs"][key]
                    active.remove(key)
                    raw_blobs[key] = self._decode(value["ref"])
                    expected.add(value["ref"]["path"])
                    visited.add(key)
                    continue
                if key in active:
                    raise ValueError("Cyclic evidence references")
                if key in visited:
                    continue
                value = index["blobs"].get(key)
                if type(value) is not dict or set(value) != {"ref", "links"} or self._id(value["ref"]) != key:
                    raise ValueError("Unknown evidence graph node")
                if (type(value["links"]) is not list or len(value["links"]) > 16 or
                        any(type(link) is not str for link in value["links"]) or
                        len(value["links"]) != len(set(value["links"]))):
                    raise ValueError("Invalid evidence graph links")
                active.add(key)
                stack.append((key, True))
                stack.extend((link, False) for link in reversed(value["links"]))
        indexed_operation_refs = []
        for row in index["references"]:
            if (type(row) is not dict or set(row) not in ({"case_id", "blob_id"},
                    {"case_id", "blob_id", "op_id", "phase"}) or row["blob_id"] not in visited):
                raise ValueError("Invalid logical evidence reference")
            self._case(row["case_id"])
            if "op_id" in row:
                if not _pv071_name(row["op_id"]) or row["phase"] not in ("BEGIN", "RESULT"):
                    raise ValueError("Invalid operation-reference identity")
                indexed_operation_refs.append((row["case_id"], row["op_id"], row["phase"], row["blob_id"]))
        found_ops, shard_ids = {}, set()
        frame_operation_refs = []
        tail = {"classification": "none", "bytes": 0, "sha256": _sha(b"")}
        for shard in index["shards"]:
            if (shard["shard_id"] in shard_ids or shard["kind"] not in ("operations", "summary", "external") or
                    shard["state"] not in ("ACTIVE", "SEALED")):
                raise ValueError("Duplicate or unknown detail shard")
            shard_ids.add(shard["shard_id"])
            if shard["kind"] != "operations":
                if shard["state"] != "SEALED" or self._id(shard["ref"]) not in visited:
                    raise ValueError("Missing summary/external shard")
                continue
            if shard["state"] == "SEALED":
                raw = raw_blobs[self._id(shard["ref"])]
            else:
                expected.add(shard["path"])
                path = self._path(shard["path"])
                if not path.is_file() or path.stat().st_size > self.limits["detail_expanded_bytes"]:
                    raise ValueError("Missing or oversized active ledger")
                raw = path.read_bytes()
            if len(raw) < shard["bytes"] or _sha(raw[:shard["bytes"]]) != shard["sha256"]:
                raise ValueError("Committed ledger prefix changed")
            rows, last = self._parse(raw[:shard["bytes"]], shard, index)
            if len(rows) != shard["frame_count"] or last != shard["last_frame_sha256"]:
                raise ValueError("Committed ledger frame census changed")
            for row, end, prefix_hash in rows:
                frame_operation_refs.extend((row["case_id"], row["op_id"], row["phase"], key)
                                            for key in row["refs"])
                previous = found_ops.get(row["op_id"])
                if ((row["phase"] == "BEGIN" and previous is not None) or
                        (row["phase"] == "RESULT" and (previous is None or previous["state"] != "RUNNING" or
                         previous["shard_id"] != shard["shard_id"]))):
                    raise ValueError("Operation sequence/replay changed")
                found_ops[row["op_id"]] = {"state": "RUNNING" if row["phase"] == "BEGIN" else "COMMITTED",
                    "case_id": shard["case_id"], "shard_id": shard["shard_id"], "op_id": row["op_id"],
                    "committed_bytes": end, "prefix_sha256": prefix_hash, "frame_seq": row["frame_seq"]}
            extra = raw[shard["bytes"]:]
            if extra:
                if not allow_tail or current is None or current["shard_id"] != shard["shard_id"]:
                    raise ValueError("Unadvertised active ledger bytes")
                classification = "torn"
                try:
                    self._parse(raw, shard, index)
                    classification = "unadvertised"
                except (ValueError, KeyError, TypeError):
                    pass
                tail = {"classification": classification, "bytes": len(extra), "sha256": _sha(extra)}
        if found_ops != index["operations"]:
            raise ValueError("Operation index differs from exact ledger records")
        if sorted(frame_operation_refs) != sorted(indexed_operation_refs):
            raise ValueError("Operation references omitted or invented in logical index")
        if current is not None:
            if (type(current) is not dict or current.get("index_generation") != index["generation"] or
                    current.get("op_id") not in found_ops):
                raise ValueError("Current/index generation mismatch")
            bound = {k: v for k, v in current.items() if k != "index_generation"}
            if bound["state"] == "SEALED":
                bound["state"] = "COMMITTED"
            if bound != found_ops[current["op_id"]]:
                raise ValueError("Current receipt not bound to ledger prefix")
        if index["journal_index"] is not None:
            ref = index["journal_index"]
            path = self._path(ref["path"])
            if path.stat().st_size != ref["bytes"] or _sha(path.read_bytes()) != ref["sha256"]:
                previous = self._path(".previous-rows-index.json")
                if (not allow_tail or not previous.is_file() or previous.stat().st_size != ref["bytes"] or
                        _sha(previous.read_bytes()) != ref["sha256"]):
                    raise ValueError("Frozen Journal index changed")
                # Read-only recovery can authenticate the exact saved prior
                # generation; its unindexed backup still marks the run incomplete.
            expected.add(ref["path"])
        counts, expanded = self._bounds(index)
        total, science, terminal_bytes, paths = self._inventory()
        if science > self.limits["science_bytes"] - Journal.TERMINAL_RESERVE or terminal_bytes > Journal.TERMINAL_RESERVE:
            raise ValueError("Retained evidence budget exceeded")
        extras = sorted(paths - expected)
        incomplete = bool(extras or tail["bytes"] or any(s["state"] == "ACTIVE" for s in index["shards"]))
        if terminal["status"] == "completed" and incomplete:
            raise ValueError("Completed terminal has incomplete/unindexed evidence")
        compressed = {v["ref"]["path"]: v["ref"]["compressed_bytes"] for v in index["blobs"].values()}
        return {"storage_valid": not extras and not tail["bytes"], "native_qualified": False,
                "whole_hardware_qualified": False, "whole_vehicle_qualified": False,
                "shards": deepcopy(index["shards"]), "current": deepcopy(current),
                "detail_shards": len(index["shards"]), "per_case_shards": counts,
                "physical_bytes": total, "science_bytes": science, "terminal_physical_bytes": terminal_bytes,
                "peak_physical_bytes": max(self._peak, total),
                "peak_science_bytes": max(self._peak_science, science),
                "blob_count": len(index["blobs"]), "unique_compressed_bytes": sum(compressed.values()),
                **expanded, "committed_prefix_valid": True, "tail": tail, "unindexed_files": extras,
                "incomplete": incomplete, "auto_resume": False}

    def audit(self):
        if (self._path("index.json").read_bytes() != _pv071_json(self._index) or
                self._path("current.json").read_bytes() != _pv071_json(self._current)):
            raise ValueError("Evidence metadata changed")
        return self._verify(self._index, self._current, allow_tail=False)

    @classmethod
    def recover(cls, root, *, source_sha256):
        if source_sha256 != BASELINE_SHA256 or Path(root).is_symlink() or not Path(root).is_dir():
            raise ValueError("Unknown evidence recovery source/root")
        instance = cls.__new__(cls)
        instance.root = Path(root).resolve()
        ip, cp = instance._path("index.json"), instance._path("current.json")
        if not ip.is_file() or ip.stat().st_size > cls.DEFAULTS["science_bytes"]:
            raise ValueError("Missing/oversized recovery index")
        index = strict_json(ip.read_bytes())
        if type(index) is not dict:
            raise ValueError("Invalid recovery index object")
        instance.limits = cls._limits(index.get("limits"))
        if not cp.is_file() or cp.stat().st_size > cls.DEFAULTS["science_bytes"]:
            raise ValueError("Missing/oversized current receipt")
        current = strict_json(cp.read_bytes())
        instance._peak = instance._peak_science = 0
        try:
            return instance._verify(index, current, allow_tail=True)
        except (KeyError, TypeError, IndexError, RecursionError, BudgetExceeded) as exc:
            raise ValueError("Invalid evidence recovery schema/limits") from exc

    def _terminal(self, status, reason, storage_valid):
        if status == "completed" and storage_valid is not True:
            raise ValueError("Invalid storage cannot receive completed terminal")
        terminal = {"schema_version": 2, "stage_id": STAGE, "source_sha256": BASELINE_SHA256,
                    "attempt_id": self._index["attempt_id"], "status": status, "reason": reason,
                    "storage_valid": storage_valid, "terminal_reservation_bytes": Journal.TERMINAL_RESERVE,
                    "native_qualified": False, "whole_hardware_qualified": False,
                    "whole_vehicle_qualified": False, "continuous_qualified": False,
                    "first_failure": self._first_failure}
        path = self._path("index.json")
        if path.is_file():
            terminal["index"] = {"path": "index.json", "bytes": path.stat().st_size,
                                 "sha256": _sha(path.read_bytes())}
        raw = _pv071_json(terminal)
        if len(raw) > Journal.TERMINAL_TARGET:
            raise BudgetExceeded("Compact terminal exceeds8KiB")
        total, _, physical, _ = self._inventory()
        if physical + len(raw) > Journal.TERMINAL_RESERVE or total + len(raw) > self.limits["science_bytes"]:
            raise BudgetExceeded("Terminal replacement reserve exhausted")
        self._atomic("terminal.json", raw)
        return terminal

    def finish(self, status, reason):
        if self._closed or status not in ("incomplete", "failed", "completed") or type(reason) is not str or not reason:
            raise ValueError("Explicit storage terminal status/reason required")
        if status == "completed":
            if self._io_failed or (self._current is not None and self._current["state"] == "RUNNING"):
                raise ValueError("Cannot complete unresolved storage")
            for case in sorted({s["case_id"] for s in self._index["shards"] if s["state"] == "ACTIVE"}):
                self.seal(case)
        try:
            report = self.recover(self.root, source_sha256=BASELINE_SHA256)
            valid = report["storage_valid"] and not self._io_failed
            if status == "completed" and (not valid or report["incomplete"]):
                raise ValueError("Incomplete/unindexed storage cannot complete")
        except (ValueError, OSError, KeyError, TypeError) as exc:
            if status == "completed":
                raise ValueError("Unverified storage cannot complete") from exc
            valid = False
        result = self._terminal(status, reason, valid)
        self._closed = True
        return deepcopy(result)


def _pv071_feature_bounds(feature, parent):
    if (type(feature) is not dict or feature.get("kind") not in ("box", "cylinder", "hex") or
            set(feature) - {"kind", "xyz", "size"}):
        raise ValueError("Unhandled071 lid feature/schema")
    def exact(v):
        if type(v) not in (int, float) or not math.isfinite(v):
            raise ValueError("Nonfinite/unknown source coordinate")
        return Fraction.from_float(v) if type(v) is float else Fraction(v)
    if len(feature["xyz"]) != 3 or len(feature["size"]) != 3:
        raise ValueError("Invalid primitive vectors")
    low = [exact(a) + exact(b) for a, b in zip(parent, feature["xyz"])]
    size = [exact(v) for v in feature["size"]]
    if any(v <= 0 for v in size):
        raise ValueError("Nonpositive primitive")
    return [low, [a + b for a, b in zip(low, size)]]


def _pv071_roi(bounds):
    roi = [[126, 138, 201], [160, 158, 211]]
    witnesses = []
    for i, axis in enumerate("XYZ"):
        if bounds[1][i] < roi[0][i]:
            witnesses.append({"axis": axis, "feature_upper": str(bounds[1][i]),
                              "relation": "<", "roi_lower": str(roi[0][i])})
        if bounds[0][i] > roi[1][i]:
            witnesses.append({"axis": axis, "feature_lower": str(bounds[0][i]),
                              "relation": ">", "roi_upper": str(roi[1][i])})
    return not witnesses, witnesses


def _pv071_compile_case_plan(source, candidate, relocation_receipt):
    """Authenticate surgery and independently census the fixed local scope."""
    _source_check(source)
    if restore(candidate, relocation_receipt) != source:
        raise ValueError("Unknown071 candidate/source provenance")
    features = []
    old, new = source["instances"][LID], candidate["instances"][LID]
    if old.get("holes") or new.get("holes"):
        raise ValueError("Unexpected lid holes")
    for group, count in (("union", 19), ("cuts", 40)):
        if len(old[group]) != count or len(new[group]) != count:
            raise ValueError("Lid feature roster changed")
        for i, (a, b) in enumerate(zip(old[group], new[group])):
            ob, nb = _pv071_feature_bounds(a, old["xyz"]), _pv071_feature_bounds(b, new["xyz"])
            oi, ow = _pv071_roi(ob)
            ni, nw = _pv071_roi(nb)
            expected = i in ((8, 9) if group == "union" else (15, 16, 17, 18))
            if oi != expected or ni != expected:
                raise ValueError("Closed ROI feature inclusion changed")
            features.append({"group": group, "index": i, "source_sha256": _digest(a),
                "candidate_sha256": _digest(b), "original_bounds_rational": [[str(v) for v in r] for r in ob],
                "candidate_bounds_rational": [[str(v) for v in r] for r in nb],
                "included_original": oi, "included_candidate": ni,
                "original_exclusion_witnesses": ow, "candidate_exclusion_witnesses": nw})
    rows = []
    for arm, bolt, diameter, height, af, nut in _pv071_itertools.product(
            ("N", "P"), (0, 1), ("5.32", "5.50"), ("2.86", "3.00"),
            ("5.32", "5.50"), ("2.15", "2.40")):
        h = Fraction(nut)
        rows.append({"arm": arm, "bolt": bolt, "head_D_mm": diameter, "head_H_mm": height,
                     "nut_AF_mm": af, "nut_h_mm": nut, "engagement_mm": str(h),
                     "projection_mm": str(4 - h), "initial_engagement_pass": h >= Fraction(12, 5) - Fraction(1, 1000000)})
    plan = {"schema_version": 2, "stage_id": STAGE, "source_sha256": BASELINE_SHA256,
            "candidate_sha256": _digest(candidate), "owners": sorted(OWNER_SHA256),
            "changes": deepcopy(relocation_receipt["changes"]), "lid_features": features,
            "stack_rows": rows, "native_qualified": False, "whole_hardware_qualified": False,
            "whole_vehicle_qualified": False}
    plan["plan_sha256"] = _digest(plan)
    _pv071_check_coverage(plan)
    return plan


def _pv071_check_coverage(plan):
    """Structural integrity only; public validation also authenticates inputs."""
    raw = _pv071_json(plan)
    if len(raw) > 262144 or type(plan) is not dict:
        raise ValueError("Invalid071 coverage plan")
    checked = deepcopy(plan)
    digest = checked.pop("plan_sha256", None)
    if (digest != _digest(checked) or plan.get("schema_version") != 2 or plan.get("stage_id") != STAGE or
            plan.get("source_sha256") != BASELINE_SHA256 or not _pv071_sha(plan.get("candidate_sha256")) or
            plan.get("owners") != sorted(OWNER_SHA256) or
            any(plan.get(k) is not False for k in ("native_qualified", "whole_hardware_qualified", "whole_vehicle_qualified"))):
        raise ValueError("Unknown071 plan identity or integrity")
    if (type(plan.get("changes")) is not list or len(plan["changes"]) != 19 or
            [r.get("path") for r in plan["changes"]] != [list(p) for p in _paths()]):
        raise ValueError("Missing/duplicate surgery coverage")
    features = plan.get("lid_features")
    expected = [(g, i) for g, n in (("union", 19), ("cuts", 40)) for i in range(n)]
    if type(features) is not list or [(r.get("group"), r.get("index")) for r in features] != expected:
        raise ValueError("Missing/duplicate59-feature coverage")
    for row in features:
        include = row["index"] in ((8, 9) if row["group"] == "union" else (15, 16, 17, 18))
        for prefix in ("original", "candidate"):
            bounds = [[Fraction(v) for v in r] for r in row[prefix + "_bounds_rational"]]
            actual, witnesses = _pv071_roi(bounds)
            if (actual != include or row["included_" + prefix] is not include or
                    witnesses != row[prefix + "_exclusion_witnesses"]):
                raise ValueError("ROI exclusion certificate changed")
        if not _pv071_sha(row["source_sha256"]) or not _pv071_sha(row["candidate_sha256"]):
            raise ValueError("Feature identity missing")
    expected_corners = set(_pv071_itertools.product(("N", "P"), (0, 1),
        (Fraction("5.32"), Fraction("5.50")), (Fraction("2.86"), Fraction("3")),
        (Fraction("5.32"), Fraction("5.50")), (Fraction("2.15"), Fraction("2.4"))))
    rows = plan.get("stack_rows")
    if type(rows) is not list or len(rows) != 64:
        raise ValueError("Missing stack coverage")
    found = []
    for row in rows:
        key = (row["arm"], row["bolt"], *(Fraction(row[k]) for k in
               ("head_D_mm", "head_H_mm", "nut_AF_mm", "nut_h_mm")))
        found.append(key)
        h = key[-1]
        if (Fraction(row["engagement_mm"]) != h or Fraction(row["projection_mm"]) != 4 - h or
                row["initial_engagement_pass"] is not (h == Fraction("2.4"))):
            raise ValueError("Stack engineering discriminator changed")
    if len(set(found)) != 64 or set(found) != expected_corners:
        raise ValueError("Missing/duplicate Cartesian stack corners")
    return {"complete": True, "native_qualified": False}


def _pv071_validate_authenticated(plan):
    """Bind every field to the authenticated dual-input approved071 surgery.

    The unkeyed plan digest detects damage, not provenance. No caller-selected
    file, supplied feature hash or self-rehashed payload can supply authority.
    """
    _pv071_check_coverage(plan)
    root = Path(__file__).resolve().parents[1]
    selected = (("configs/mechanical-r2/system-placement-056-freeze.json", 15029673),
                ("results/mechanical-r2/056-run-01/design.json", 8048838))
    inputs = []
    for relative, expected_size in selected:
        path = root
        for name in Path(relative).parts:
            path = path / name
            if path.is_symlink():
                raise ValueError("Symlink in immutable071 coverage input")
        if not path.is_file() or path.stat().st_size != expected_size:
            raise ValueError("Missing/changed immutable071 coverage input")
        inputs.append(path.read_bytes())
    source = verified_source(*inputs)
    candidate, receipt = relocate(source)
    expected = compile_case_plan(source, candidate, receipt)
    if _pv071_json(plan) != _pv071_json(expected):
        raise ValueError("Unknown source/feature/change/candidate coverage payload")
    return {"complete": True, "native_qualified": False}


def compile_case_plan(source, candidate, relocation_receipt):
    """Pure authenticated071 coverage, with malformed input failing closed."""
    try:
        return _pv071_compile_case_plan(source, candidate, relocation_receipt)
    except (KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed071 source/candidate/surgery input") from exc


def validate_coverage(plan):
    """Authenticate the entire pure plan; storage is not native qualification."""
    try:
        return _pv071_validate_authenticated(plan)
    except (KeyError, TypeError, IndexError, AttributeError, RecursionError,
            OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Malformed071 coverage plan") from exc

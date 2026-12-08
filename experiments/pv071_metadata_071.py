"""Bounded PV071 raw metadata diagnostic; import is standard-library only.

This module does not qualify native operators, observer proofs, target cases or
hardware. Real native work requires the controller's authenticated capture child.
"""
from copy import deepcopy
from fractions import Fraction
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import zlib

_PROFILE = "configs/mechanical-r2/pv071-metadata-profile.json"
_PROFILE_SHA = "3d48153b678d66d34c1a19e15c01501ec45fd759308aabfcb84dbb9744341f97"
_PERSISTENCE_SHA = "46710a5031bd65c8a33d4d91a90205fb9628e13341643235f2c3b352f2a68951"
_FRAME = b"PV071MDIAG1\n"
_SCOPE_FILE_PIN={"path":"configs/mechanical-r2/pv071-observer-qualification-scope.json","bytes":65330,
                 "sha256":"0da5bcebd1ab790273b3e9a387f4fa0d84491ea7d2b351ab76cb38249c585dc0"}
# Exact 14-source recipe/frame projection of fixed scope 65330B/0da5bceb...;
# literals keep the packet validator pure instead of reading a caller's scope.
_SCOPE_RECIPES = {
    "A": ("R0", "IDENTITY"), "A2": ("R0", "IDENTITY"), "BIG": ("R1", "IDENTITY"),
    "BOVER": ("R6", "IDENTITY"), "BSEP": ("R9", "IDENTITY"), "BSEP2": ("R9", "IDENTITY"),
    "FACE": ("R2", "IDENTITY"), "FRAG": ("R3", "IDENTITY"), "HIGH": ("R4", "IDENTITY"),
    "LOW": ("R5", "IDENTITY"), "ROTA": ("R7", "ROTATED"), "ROTB": ("R8", "ROTATED"),
    "TINY": ("Ra", "IDENTITY"), "UNIT": ("Rb", "IDENTITY")}


class _CaptureHold(Exception):
    def __init__(self, details):
        super().__init__(details.get("reason", "Native metadata capture held"))
        self.details = details


class _RetentionFailure(Exception):
    """A writer/readback failure is never relabeled as a native getter error."""


class _DumpBuffer(io.BytesIO):
    """Retain a bounded prefix while hashing/counting every actual dump write."""
    def __init__(self):
        super().__init__()
        self.observed_bytes = 0
        self.digest = hashlib.sha256()

    def write(self, value):
        if not isinstance(value, (bytes, bytearray, memoryview)):
            raise TypeError("Native dump did not write bytes")
        self.observed_bytes += len(value)
        self.digest.update(value)
        available = max(0, 65536 - self.tell())
        if available:
            super().write(value[:available])
        return len(value)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _closed(value, fields, label):
    if type(value) is not dict or set(value) != set(fields):
        raise ValueError("Invalid closed " + label)
    return value


def _strict(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            if key in value:
                raise ValueError("Duplicate metadata JSON key")
            value[key] = item
        return value
    def bad(value):
        raise ValueError("Nonfinite metadata JSON literal: " + value)
    return json.loads(raw.decode(), object_pairs_hook=pairs, parse_constant=bad)


def _int(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("Invalid metadata integer")
    return value


def _number(value):
    if type(value) is str:
        number = float.fromhex(value)
        if not math.isfinite(number) or number.hex() != value:
            raise ValueError("Native finite binary64 must retain canonical hex")
    else:
        _closed(value, ("ieee754_be", "reason"), "nonfinite binary64")
        if type(value["ieee754_be"]) is not str or not re.fullmatch("[0-9a-f]{16}",value["ieee754_be"]) or type(value["reason"]) is not str or not value["reason"]:
            raise ValueError("Missing actual nonfinite bits/reason")
        if math.isfinite(struct.unpack(">d",bytes.fromhex(value["ieee754_be"]))[0]):
            raise ValueError("Finite value mislabeled nonfinite")


def _nonfinite(value):
    if type(value) is dict:
        return "ieee754_be" in value or any(_nonfinite(v) for v in value.values())
    return type(value) is list and any(_nonfinite(v) for v in value)


def _numbers(value):
    if type(value) is list:
        for item in value:_numbers(item)
    else:_number(value)


def _native_sections(record):
    geometry,properties=record["geometry"],record["properties"]
    if geometry is not None:
        for name in ("vertices","edges","faces","adjacency","unsupported"):
            if type(geometry[name]) is not list:raise ValueError("Native geometry section is not an ordered list")
        def numeric_fields(value):
            if type(value) is dict:
                for key,item in value.items():
                    if key.endswith("_hex") and item is not None:_numbers(item)
                    else:numeric_fields(item)
            elif type(value) is list:
                for item in value:numeric_fields(item)
        numeric_fields(geometry)
    if properties is not None:
        for key,item in properties.items():
            if key.endswith("_hex") and item is not None:_numbers(item)
        if properties["bounds_void"] is not None and type(properties["bounds_void"]) is not bool:
            raise ValueError("Native bounds availability is not bool/null")
        if type(properties["errors"]) is not list:raise ValueError("Native property errors unavailable")


def _credit(value, profile):
    if _canonical(value) != _canonical(profile["credit"]) or any(v is not False for v in value.values()):
        raise ValueError("Metadata cannot carry qualification credit")


def _path(relative):
    if (type(relative) is not str or not relative or Path(relative).is_absolute() or
            any(p in ("", ".", "..") for p in relative.split("/")) or "\\" in relative):
        raise ValueError("Invalid owned metadata path")
    return relative


def _file_ref(ref):
    _closed(ref, ("path", "bytes", "sha256"), "FileRef")
    _path(ref["path"]); _int(ref["bytes"], 1)
    if type(ref["sha256"]) is not str or not re.fullmatch("[0-9a-f]{64}", ref["sha256"]):
        raise ValueError("Invalid metadata SHA")


def _object_ref(ref):
    _closed(ref, ("path", "bytes", "sha256", "raw_bytes", "raw_sha256"), "ObjectRef")
    _file_ref({k: ref[k] for k in ("path", "bytes", "sha256")})
    _int(ref["raw_bytes"], 1)
    if type(ref["raw_sha256"]) is not str or not re.fullmatch("[0-9a-f]{64}", ref["raw_sha256"]):
        raise ValueError("Invalid raw metadata SHA")
    if ref["path"] != "objects/" + ref["sha256"] + ".gz":
        raise ValueError("Object path differs from actual gzip hash")


def _expand_topology(topology):
    value = topology["occurrences"]
    if type(value) is list:
        rows = value
    else:
        _closed(value, ("dictionary", "indices", "count"), "occurrence codec")
        _int(value["count"])
        if type(value["dictionary"]) is not list or type(value["indices"]) is not list or len(value["indices"]) != value["count"]:
            raise ValueError("Invalid lossless occurrence sequence")
        rows = []
        for index in value["indices"]:
            _int(index)
            if index >= len(value["dictionary"]):
                raise ValueError("Occurrence dictionary index escapes")
            rows.append(value["dictionary"][index])
    if len(rows) > 4096 or _sha(_canonical(rows)) != topology["occurrences_sha256"]:
        raise ValueError("Full native occurrence hash/count changed")
    for row in rows:
        fields = {"type", "orientation", "placement", "flags"}
        if row["type"] in ("TopAbs_FACE","TopAbs_EDGE","TopAbs_VERTEX"):
            fields.add("tolerance_mm_hex")
        _closed(row, fields, "native occurrence")
        if type(row["type"]) is not str or not row["type"].startswith("TopAbs_") or type(row["orientation"]) is not str:
            raise ValueError("Invalid native occurrence enum readout")
        if type(row["flags"]) is not list or len(row["flags"]) != 7 or any(type(v) is not bool for v in row["flags"]):
            raise ValueError("Native flags must be seven booleans")
        if type(row["placement"]) is not list or len(row["placement"]) != 3 or any(type(r) is not list or len(r) != 4 for r in row["placement"]):
            raise ValueError("Native placement must be3x4")
        for r in row["placement"]:
            for number in r:_number(number)
        if "tolerance_mm_hex" in row:_number(row["tolerance_mm_hex"])
    ids = topology["identity_class_ids"]
    if type(ids) is not list or len(ids) != len(rows):
        raise ValueError("Missing actual native identity classes")
    for value in ids:
        _int(value)
        if value >= len(rows):
            raise ValueError("Native identity class escapes capture")
    solids = sum(row["type"] == "TopAbs_SOLID" for row in rows)
    unique = len({i for row, i in zip(rows, ids) if row["type"] == "TopAbs_SOLID"})
    if type(topology["solid_occurrences"]) is not int or type(topology["unique_solids"]) is not int or (solids, unique) != (topology["solid_occurrences"], topology["unique_solids"]):
        raise ValueError("Actual SOLID occurrence/identity counts were collapsed")
    return rows


def _validate_packet(packet, profile):
    """Pure hashes, wire and lineage validation; never native attestation."""
    if _sha(_canonical(profile)) != _PROFILE_SHA:
        raise ValueError("Metadata profile source changed")
    _closed(packet, profile["packet_fields"], "metadata packet")
    if type(packet["schema_version"]) is not int or packet["schema_version"] != 1:
        raise ValueError("Wrong metadata packet version")
    _credit(packet["credit"], profile)
    _file_ref(packet["profile_ref"])
    if packet["profile_ref"] != {"path": _PROFILE, "bytes": len(_canonical(profile)), "sha256": _PROFILE_SHA}:
        raise ValueError("Packet is bound to another profile")
    objects = packet["objects"]
    if type(objects) not in (dict, _ObjectBuffers) or len(objects) > 151:
        raise ValueError("Invalid bounded object inventory")
    used = set()
    def resolve(ref, category):
        _object_ref(ref)
        caps = {"metadata": (65536, 66560), "brep": (32768, 33792),
                "diagnostic-stream": (65553, 67584), "operation-status": (4096, 5120), "context": (32768, 33792)}
        raw_cap, stored_cap = caps[category]
        if ref["raw_bytes"] > raw_cap or ref["bytes"] > stored_cap or ref["path"] not in objects:
            raise ValueError("Metadata object exceeds its counted category")
        data = objects[ref["path"]]
        _closed(data, profile["object_buffer_fields"], "actual object buffers")
        raw, stored = data["raw"], data["stored"]
        if (type(raw) is not bytes or type(stored) is not bytes or len(raw) != ref["raw_bytes"] or
                len(stored) != ref["bytes"] or _sha(raw) != ref["raw_sha256"] or _sha(stored) != ref["sha256"]):
            raise ValueError("Actual retained object bytes/hash changed")
        decoder = zlib.decompressobj(31)
        restored = decoder.decompress(stored, raw_cap + 1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or restored != raw:
            raise ValueError("Incomplete/corrupt metadata gzip")
        used.add(ref["path"])
        return raw
    source_raw = resolve(packet["source_ref"], "context")
    _strict(source_raw)
    source_file = {k: packet["source_ref"][k] for k in ("path", "bytes", "sha256")}
    parser = {"path": "runtime/build123d/persistence.py", "bytes": 4610, "sha256": _PERSISTENCE_SHA}
    scope_pin = profile["fixed_inputs"]["configs/mechanical-r2/pv071-observer-qualification-scope.json"]
    if scope_pin!=_SCOPE_FILE_PIN:raise ValueError("Fixed source recipe/frame projection has another scope pin")
    if type(packet["captures"]) is not list or len(packet["captures"]) != 66:
        raise ValueError("Missing/replayed metadata capture")
    captures, available, expected_recipes = {}, [], {}
    for wrapper, slot in zip(packet["captures"], profile["capture_roster"]):
        _closed(wrapper, profile["packet_wrapper_fields"], "capture wrapper")
        record = wrapper["record"]
        _closed(record, profile["wire_fields"]["capture"], "capture")
        if resolve(wrapper["ref"], "metadata") != _canonical(record):
            raise ValueError("Capture record is not actual retained bytes")
        if type(record["schema_version"]) is not int or record["schema_version"] != 1 or record["capture_id"] != slot["id"] or record["kind"] != slot["kind"]:
            raise ValueError("Capture roster/order identity changed")
        cid = record["capture_id"]
        if cid in captures:
            raise ValueError("Replayed capture identity")
        _credit(record["credit"], profile)
        for name in ("source_recipe", "lineage", "readback"):
            _closed(record[name], profile["nested_fields"][name], name)
        if record["source_recipe"]["scope_ref"] != scope_pin or record["lineage"]["source_receipt_ref"] != source_file:
            raise ValueError("Capture has another source/scope receipt")
        parent = slot.get("parent")
        oid = slot.get("operation_id")
        if parent:
            expected_recipe = expected_recipes[parent]
        elif slot["kind"]=="operation-result":
            expected_recipe = (None,"IDENTITY")
        else:
            operand=slot.get("source_operand",slot.get("operand"))
            expected_recipe=expected_recipes[operand] if operand.endswith(".result") else _SCOPE_RECIPES[operand]
        if tuple(record["source_recipe"][k] for k in ("recipe_id","frame_id"))!=expected_recipe:
            raise ValueError("Capture recipe/frame differs from the authenticated fixed scope")
        expected_recipes[cid]=expected_recipe
        expected_inputs = []
        if parent:
            expected_inputs = [parent]
            oid = captures[parent]["lineage"]["operation_id"]
            parent_ref = captures[parent]["brep_ref"]
            if (record["readback"] != {"parent_capture_id": parent, "parent_brep_sha256": None if parent_ref is None else parent_ref["raw_sha256"], "parser_ref": parser} or
                    record["lineage"]["parent_brep_ref"] != parent_ref or record["lineage"]["parser_ref"] != parser):
                raise ValueError("Readback is not bound to actual retained parent/parser")
        elif slot["kind"] == "operation-input":
            origin = slot["operand"] if slot["operand"].endswith(".result") else "source." + slot["operand"]
            expected_inputs = [origin if slot["when"] == "before" else oid + "." + slot["slot"] + ".before"]
        elif slot["kind"] == "operation-result":
            expected_inputs = [oid + ".argument.before", oid + ".tool.before"]
        if (record["lineage"]["input_capture_ids"] != expected_inputs or record["lineage"]["operation_id"] != oid or
                record["lineage"]["slot"] != slot.get("slot") or record["lineage"]["when"] != slot.get("when")):
            raise ValueError("Ordered capture lineage changed")
        if expected_inputs and slot["kind"]!="operation-result":
            source_recipe=captures[expected_inputs[0]]["source_recipe"]
            if any(record["source_recipe"][k]!=source_recipe[k] for k in ("recipe_id","frame_id")):
                raise ValueError("Readback/input recipe or placed frame differs from actual parent")
        if not parent and (record["readback"] != {"parent_capture_id": None, "parent_brep_sha256": None, "parser_ref": None} or record["lineage"]["parent_brep_ref"] is not None or record["lineage"]["parser_ref"] is not None):
            raise ValueError("Invented readback lineage")
        if record["availability"] not in ("available", "unavailable", "partial") or type(record["observation_errors"]) is not list:
            raise ValueError("Unknown native availability")
        if record["availability"] == "available":
            if (record["unavailable_reason"] is not None or type(record["native_validity"]) is not bool or
                    any(record[n] is None for n in ("brep_ref","topology","geometry","properties"))):
                raise ValueError("Available native shape has missing validity/reason")
        elif not isinstance(record["unavailable_reason"], str) or not record["unavailable_reason"]:
            raise ValueError("Missing explicit native unavailable/partial reason")
        if record["brep_ref"] is not None:
            resolve(record["brep_ref"], "brep")
        if record["availability"] == "unavailable":
            if any(record[n] is not None for n in ("brep_ref", "topology", "geometry", "properties", "native_validity")):
                raise ValueError("Unavailable shape invents native data")
        else:
            for name in ("topology", "geometry", "properties"):
                if record[name] is not None:
                    _closed(record[name], profile["nested_fields"][name], name)
            if record["topology"] is not None:
                _expand_topology(record["topology"])
            _native_sections(record)
        captures[cid] = record
        if parent and captures[parent]["availability"] == "unavailable" and record["availability"] != "unavailable":
            raise ValueError("Readback invented an available unavailable parent")
        if slot["kind"] == "operation-input" and slot["when"] == "before" and record["brep_ref"] is not None:
            origin = captures[expected_inputs[0]]
            if origin["brep_ref"] is None or record["brep_ref"]["raw_sha256"] != origin["brep_ref"]["raw_sha256"]:
                raise ValueError("Operation input is not the immutable actual source/seed")
        if record["availability"] != "available":
            available.append(cid)
    if type(packet["streams"]) is not list or len(packet["streams"]) != 12:
        raise ValueError("Missing owning diagnostic stream")
    streams = {}
    for stream, (oid, kind) in zip(packet["streams"], [(op["operation_id"], kind) for op in profile["operations"] for kind in ("errors", "warnings")]):
        _closed(stream, profile["stream_record_fields"], "diagnostic stream")
        if (stream["stream_id"] != oid + "." + kind or stream["operation_id"] != oid or stream["kind"] != kind or
                stream["state"] not in ("complete", "partial", "unavailable")):
            raise ValueError("Diagnostic owner/order mismatch")
        raw = resolve(stream["ref"], "diagnostic-stream")
        state = {"unavailable": 0, "complete": 1, "partial": 2}[stream["state"]]
        _int(stream["payload_bytes"])
        if (len(raw) < 17 or raw[:12] != _FRAME or raw[12] != state or
                int.from_bytes(raw[13:17], "big") != len(raw) - 17 or
                stream["payload_bytes"] != len(raw) - 17 or stream["payload_sha256"] != _sha(raw[17:]) or len(raw) - 17 > 65536):
            raise ValueError("Full diagnostic frame/hash mismatch")
        if stream["state"] == "complete" and (stream["dump_return_is_none"] is not True or stream["dump_error"] is not None):
            raise ValueError("Complete stream lacks actual dump completion")
        if (stream["dump_return_is_none"] is not None and type(stream["dump_return_is_none"]) is not bool) or (stream["dump_error"] is not None and type(stream["dump_error"]) is not dict):
            raise ValueError("Dump return/error facts have invalid actual types")
        if stream["state"] != "complete" and not stream["dump_error"]:
            raise ValueError("Unavailable stream lacks actual failure reason")
        streams[(oid, kind)] = stream
    if type(packet["operations"]) is not list or len(packet["operations"]) != 6:
        raise ValueError("Wrong native owning operation roster")
    warnings = []
    for wrapper, expected in zip(packet["operations"], profile["operations"]):
        _closed(wrapper, profile["packet_wrapper_fields"], "operation wrapper")
        op = wrapper["record"]
        _closed(op, profile["wire_fields"]["operation_status"], "operation status")
        if resolve(wrapper["ref"], "operation-status") != _canonical(op):
            raise ValueError("Operation status differs from actual stored bytes")
        oid = expected["operation_id"]
        if type(op["schema_version"]) is not int or op["schema_version"] != 1 or (op["operation_id"], op["operation"], op["ordered_input_ids"]) != (oid, expected["operation"], expected["ordered_operands"]):
            raise ValueError("Operation identity/order changed")
        _credit(op["credit"], profile)
        for name in ("configuration", "perform", "mutation"):
            _closed(op[name], profile["nested_fields"][name], name)
        if (type(op["perform"]["called"]) is not bool or
                (op["perform"]["returned_none"] is not None and type(op["perform"]["returned_none"]) is not bool) or
                (op["perform"]["exception"] is not None and type(op["perform"]["exception"]) is not dict)):
            raise ValueError("Perform facts have invalid actual types")
        for flag in ("non_destructive","run_parallel"):
            if op["configuration"][flag] is not None and type(op["configuration"][flag]) is not bool:
                raise ValueError("Native configuration flag is not bool/null")
        if op["dependency_state"] not in ("available","unreached"):
            raise ValueError("Unknown operation dependency state")
        for name in ("has_errors", "has_warnings"):
            if op[name] is not None and type(op[name]) is not bool:
                raise ValueError("Native status must retain bool/null")
        if op["has_warnings"] is True:
            warnings.append(oid)
        if op["error_stream"] != streams[(oid, "errors")]["ref"] or op["warning_stream"] != streams[(oid, "warnings")]["ref"]:
            raise ValueError("Status uses another native owner's stream")
        provenance=captures[oid+".result"]["source_recipe"]["construction"]
        _closed(provenance,("method","shape_access_reason","shape_access","stream_records"),"mandatory owning result provenance")
        if provenance["method"] not in ("actual-owning-Shape","synthetic-owning-Shape-fixture"):
            raise ValueError("Unknown owning-result provenance method")
        access=provenance["shape_access"]
        _closed(access,("called","returned_none","exception"),"owning Shape access")
        if (type(access["called"]) is not bool or
                (access["returned_none"] is not None and type(access["returned_none"]) is not bool) or
                (access["exception"] is not None and type(access["exception"]) is not dict)):
            raise ValueError("Owning Shape-access facts have invalid types")
        if ((not access["called"] and (access["returned_none"] is not None or access["exception"] is not None)) or
                (access["called"] and access["exception"] is None and type(access["returned_none"]) is not bool) or
                (access["exception"] is not None and access["returned_none"] is not None)):
            raise ValueError("Owning Shape call/return/exception facts contradict")
        result=captures[oid+".result"]
        reason=provenance["shape_access_reason"]
        if reason is not None and (type(reason) is not str or not reason):
            raise ValueError("Missing actual Shape access reason")
        if not access["called"] or access["returned_none"] is True or access["exception"] is not None:
            if result["availability"]!="unavailable" or reason is None or result["unavailable_reason"]!=reason:
                raise ValueError("Unavailable Shape getter facts contradict availability/reason")
            if not access["called"] and reason!="actual owning Shape unavailable":
                raise ValueError("Uncalled Shape getter reason contradicts actual unavailable owner")
            if access["returned_none"] is True and reason!="actual owner Shape returned None":
                raise ValueError("Python None Shape result is distinct from a native null wrapper")
            if access["exception"] is not None:
                _closed(access["exception"],("stage","type","message"),"Shape getter exception")
                exception=access["exception"]
                if exception["stage"]!="Shape" or type(exception["type"]) is not str or type(exception["message"]) is not str:
                    raise ValueError("Shape exception is not an actual method fact")
                expected_reason=(exception["type"]+": "+exception["message"][:256]) if provenance["method"]=="actual-owning-Shape" else exception["message"]
                if reason!=expected_reason:raise ValueError("Shape exception reason changed")
        elif result["availability"]=="unavailable":
            null_fact={"stage":"IsNull","type":"NativeNullShape","message":"actual IsNull() returned True for non-None Shape wrapper"}
            if reason!="actual native Shape is null" or result["unavailable_reason"]!=reason or null_fact not in result["observation_errors"]:
                raise ValueError("Non-None unavailable Shape lacks actual null-wrapper evidence")
        elif reason is not None:
            raise ValueError("Accessible non-null Shape has an invented getter failure reason")
        if provenance["stream_records"] != [streams[(oid,k)] for k in ("errors","warnings")]:
            raise ValueError("Retained owning result stream facts differ from packet")
        if op["input_before"] != [oid + ".argument.before", oid + ".tool.before"] or op["input_after"] != [oid + ".argument.after", oid + ".tool.after"] or op["result_capture"] != oid + ".result" or op["readback_capture"] != oid + ".result.readback":
            raise ValueError("Operation before/after/result owner mismatch")
        if type(op["mutation"]["changed"]) is not bool or op["completion"] not in ("clean", "flagged", "failed", "unreached"):
            raise ValueError("Invalid owning completion/mutation")
        drift = False
        for before, after in zip(op["input_before"], op["input_after"]):
            a, b = captures[before], captures[after]
            drift |= any(_canonical(a[k])!=_canonical(b[k]) for k in ("brep_ref","topology","geometry","properties","native_validity"))
        if drift and op["mutation"]["changed"] is not True:
            raise ValueError("Rehashed native input drift hidden by false mutation status")
        if op["completion"] == "clean" and (op["has_errors"] is not False or op["has_warnings"] is not False or
                op["perform"] != {"called": True, "returned_none": True, "exception": None} or
                any(streams[(oid, k)]["state"] != "complete" or streams[(oid, k)]["payload_bytes"] != 0 for k in ("errors", "warnings")) or op["mutation"]["changed"]):
            raise ValueError("Flagged/failed owner cannot be called clean")
    if set(objects) != used:
        raise ValueError("Unindexed/unreferenced extra metadata objects")
    return {"schema_valid": True, "capture_ids": list(captures), "operation_ids": [x["operation_id"] for x in profile["operations"]],
            "warning_owners": warnings, "unavailable_capture_ids": available, "credit": deepcopy(profile["credit"])}


def _validate_metadata_packet(packet,profile):
    try:
        return _validate_packet(packet,profile)
    except ValueError:
        raise
    except (KeyError,TypeError,IndexError,RecursionError,OverflowError,zlib.error) as exc:
        raise ValueError("Malformed metadata packet: "+str(exc)) from exc


def _require_complete_diagnostics(packet,profile):
    """Pure production readiness over actual retained in-memory byte buffers.

    Schema-valid failed and SYNTHETIC packets remain legitimate evidence, but
    cannot satisfy this separate predicate. This is integrity/readiness under
    the externally authenticated producer/runtime gate, never native attestation.
    """
    if type(packet) is not dict or type(packet.get("objects")) is not dict:
        raise ValueError("Readiness requires actual in-memory retained byte buffers")
    validated=_validate_metadata_packet(packet,profile)
    def numeric_array(value,dimensions):
        if not dimensions:
            _number(value)
            return
        if type(value) is not list or len(value)!=dimensions[0]:
            raise ValueError("Complete native numeric observation has wrong dimensions")
        for item in value:numeric_array(item,dimensions[1:])
    captures={item["record"]["capture_id"]:item["record"] for item in packet["captures"]}
    for cid,record in captures.items():
        if (record["availability"]!="available" or record["native_validity"] is not True or record["observation_errors"] or
                _nonfinite(record) or any(record[name] is None for name in ("brep_ref","topology","geometry","properties")) or
                record["geometry"]["unsupported"] or record["properties"]["errors"]):
            raise ValueError("Native capture is incomplete, invalid, nonfinite or unsupported: "+cid)
        properties=record["properties"]
        if any(properties[k] is None for k in ("volume_mm3_hex","area_mm2_hex","length_mm_hex")) or type(properties["bounds_void"]) is not bool:
            raise ValueError("Native measures/bounds were not completely observed: "+cid)
        for key in ("volume_mm3_hex","area_mm2_hex","length_mm_hex"):_number(properties[key])
        if ((properties["bounds_void"] and properties["bounds_mm_hex"] is not None) or
                (not properties["bounds_void"] and (type(properties["bounds_mm_hex"]) is not list or len(properties["bounds_mm_hex"])!=6)) or
                ((properties["com_mm_hex"] is None)!=(properties["inertia_hex"] is None))):
            raise ValueError("Native defined/void property facts contradict: "+cid)
        if properties["bounds_mm_hex"] is not None:numeric_array(properties["bounds_mm_hex"],(6,))
        if properties["com_mm_hex"] is not None:
            numeric_array(properties["com_mm_hex"],(3,));numeric_array(properties["inertia_hex"],(3,3))
        rows=_expand_topology(record["topology"])
        classes=record["topology"]["identity_class_ids"]
        kinds={}
        for row,identity in zip(rows,classes):
            if identity in kinds and kinds[identity]!=row["type"]:
                raise ValueError("Native identity class changes topology type: "+cid)
            kinds[identity]=row["type"]
        selected_mass=(properties["volume_mm3_hex"] if "TopAbs_SOLID" in kinds.values() else
                       properties["area_mm2_hex"] if "TopAbs_FACE" in kinds.values() else
                       properties["length_mm_hex"] if "TopAbs_EDGE" in kinds.values() else None)
        if selected_mass is not None and float.fromhex(selected_mass)!=0 and (properties["com_mm_hex"] is None or properties["inertia_hex"] is None):
            raise ValueError("Selected actual nonzero native mass requires defined COM and inertia: "+cid)
        geometry=record["geometry"]
        for section,kind in (("vertices","TopAbs_VERTEX"),("edges","TopAbs_EDGE"),("faces","TopAbs_FACE")):
            ids=[r.get("entity_id") if type(r) is dict else None for r in geometry[section]]
            if any(type(identity) is not int for identity in ids) or len(set(ids))!=len(ids) or set(ids)!={i for i,t in kinds.items() if t==kind}:
                raise ValueError("Native geometry does not cover every unique entity: "+cid+"."+section)
        for row in geometry["vertices"]:
            _closed(row,("entity_id","point_mm_hex","tolerance_mm_hex"),"complete native vertex")
            numeric_array(row["point_mm_hex"],(3,));_number(row["tolerance_mm_hex"])
        for row in geometry["edges"]:
            _closed(row,("entity_id","curve_type","parameter_hex","endpoints_mm_hex","adaptor_transform_hex","line","tolerance_mm_hex"),"complete native edge")
            if type(row["curve_type"]) is not str or not row["curve_type"]:raise ValueError("Actual native curve type unavailable")
            numeric_array(row["parameter_hex"],(2,));numeric_array(row["endpoints_mm_hex"],(2,3))
            numeric_array(row["adaptor_transform_hex"],(3,4));_number(row["tolerance_mm_hex"])
            _closed(row["line"],("location_mm_hex","direction_hex"),"complete native supporting line")
            numeric_array(row["line"]["location_mm_hex"],(3,));numeric_array(row["line"]["direction_hex"],(3,))
        for row in geometry["faces"]:
            _closed(row,("entity_id","surface_type","orientation","parameter_hex","adaptor_transform_hex","plane","tolerance_mm_hex"),"complete native face")
            if type(row["surface_type"]) is not str or not row["surface_type"] or type(row["orientation"]) is not str:
                raise ValueError("Actual native surface type/orientation unavailable")
            numeric_array(row["parameter_hex"],(4,));numeric_array(row["adaptor_transform_hex"],(3,4));_number(row["tolerance_mm_hex"])
            _closed(row["plane"],("location_mm_hex","normal_hex","coefficients_hex"),"complete native supporting plane")
            numeric_array(row["plane"]["location_mm_hex"],(3,));numeric_array(row["plane"]["normal_hex"],(3,))
            numeric_array(row["plane"]["coefficients_hex"],(4,))
        adjacency=geometry["adjacency"]
        ids=[r.get("entity_id") if type(r) is dict else None for r in adjacency]
        if any(type(identity) is not int for identity in ids) or len(set(ids))!=len(ids) or set(ids)!=set(kinds):
            raise ValueError("Native incidence does not cover every unique entity: "+cid)
        for row in adjacency:
            _closed(row,("entity_id","type","children"),"complete native incidence")
            if row.get("type")!=kinds[row["entity_id"]] or type(row.get("children")) is not list:
                raise ValueError("Native incidence identity/type unavailable: "+cid)
            for child in row["children"]:
                _closed(child,("entity_id","orientation"),"complete native child incidence")
                if (type(child) is not dict or type(child.get("entity_id")) is not int or
                        child["entity_id"] not in kinds or type(child.get("orientation")) is not str):
                    raise ValueError("Native incidence child identity/orientation unavailable: "+cid)
        # Reconstruct the full ordered occurrence inventory from the actual
        # direct-child observations, including repeated references/subtrees.
        # An empty compound legitimately expands to just its root occurrence.
        incidence={row["entity_id"]:row["children"] for row in adjacency}
        if not classes:raise ValueError("Available native shape has no root occurrence: "+cid)
        stack=[(classes[0],(),None)];expanded=[];represented=set()
        while stack:
            identity,ancestors,expected_orientation=stack.pop()
            position=len(expanded)
            if identity in ancestors or position>=len(classes) or classes[position]!=identity:
                raise ValueError("Direct-child incidence is cyclic or differs from retained full occurrences: "+cid)
            if expected_orientation is not None and rows[position]["orientation"]!=expected_orientation:
                raise ValueError("Actual representative child orientation differs from retained occurrence: "+cid)
            expanded.append(identity)
            first=identity not in represented;represented.add(identity)
            for child in reversed(incidence[identity]):
                stack.append((child["entity_id"],ancestors+(identity,),child["orientation"] if first else None))
        if expanded!=classes:
            raise ValueError("Direct-child incidence omits retained full native occurrences: "+cid)
    duplicate=captures["DUP_UNIT"]
    construction=duplicate["source_recipe"]["construction"]
    _closed(construction,("method","additions_attempted","child_raw_sha_before","child_flags_before",
                          "actual_child_IsSame","direct_child_class_ids","child_flags_after","child_raw_sha_after"),
            "complete actual DUP_UNIT construction")
    if construction["method"]!="BRep_Builder.MakeCompound/Add" or type(construction["additions_attempted"]) is not int or construction["additions_attempted"]!=2:
        raise ValueError("DUP_UNIT lacks two actual Add attempts through the fixed construction method")
    for name in ("child_raw_sha_before","child_raw_sha_after"):
        if type(construction[name]) is not str or re.fullmatch("[0-9a-f]{64}",construction[name]) is None:
            raise ValueError("DUP_UNIT lacks an actual observed bounded child serialization hash")
    for name in ("child_flags_before","child_flags_after"):
        if type(construction[name]) is not list or len(construction[name])!=7 or any(type(v) is not bool for v in construction[name]):
            raise ValueError("DUP_UNIT lacks complete typed actual before/after child flags")
    duplicate_rows=_expand_topology(duplicate["topology"])
    duplicate_classes=duplicate["topology"]["identity_class_ids"]
    root=duplicate_classes[0]
    representatives={}
    for row,identity in zip(duplicate_rows,duplicate_classes):representatives.setdefault(identity,row)
    if representatives[root]["type"]!="TopAbs_COMPOUND":raise ValueError("Actual DUP_UNIT root is not the constructed compound")
    actual_children=next(row["children"] for row in duplicate["geometry"]["adjacency"] if row["entity_id"]==root)
    child_ids=construction["direct_child_class_ids"];same=construction["actual_child_IsSame"]
    if (type(child_ids) is not list or any(type(v) is not int for v in child_ids) or
            child_ids!=[row["entity_id"] for row in actual_children] or type(same) is not list or
            len(same)!=len(child_ids) or any(type(value) is not bool for value in same)):
        raise ValueError("DUP_UNIT IsSame observations are not bound to every actual ordered direct child")
    for identity,is_same in zip(child_ids,same):
        if is_same and representatives[identity]["flags"]!=construction["child_flags_after"]:
            raise ValueError("DUP_UNIT actual shared child postflags differ from its retained class root")
    # These are readiness conditions for the intended repeated-child specimen,
    # not assumptions about what Add actually does. Other observed outcomes
    # remain retained schema-valid diagnostic-HOLD evidence with no credit.
    if (len(child_ids)!=2 or not all(same) or len(set(child_ids))!=1 or
            any(representatives[identity]["type"]!="TopAbs_SOLID" for identity in child_ids)):
        raise ValueError("DUP_UNIT actual insertion/dedup/sharing outcome differs from the intended repeated-solid specimen; diagnostic evidence retained")
    streams={(s["operation_id"],s["kind"]):s for s in packet["streams"]}
    for wrapper in packet["operations"]:
        op=wrapper["record"];oid=op["operation_id"]
        result=captures[oid+".result"]["source_recipe"]["construction"]
        if (result["method"]!="actual-owning-Shape" or result["shape_access_reason"] is not None or
                result["shape_access"]!={"called":True,"returned_none":False,"exception":None}):
            raise ValueError("Production readiness requires actual successful owning Shape provenance: "+oid)
        config=op["configuration"]
        if (op["perform"]!={"called":True,"returned_none":True,"exception":None} or
                op["mutation"]!={"changed":False,"reason":None} or op["dependency_state"]!="available" or
                config["algorithm"]!="BOPAlgo_BOP" or config["operation_enum"]!="BOPAlgo_"+op["operation"] or
                config["non_destructive"] is not True or config["run_parallel"] is not False or
                type(config["list_binding"]) is not str or not config["list_binding"].startswith("OCP.") or
                type(op["report_type"]) is not str or not op["report_type"].startswith("OCP.") or not op["report_type"].endswith(".Message_Report")):
            raise ValueError("Owning Perform/configuration/report/mutation is incomplete: "+oid)
        payloads={}
        for kind in ("errors","warnings"):
            stream=streams[(oid,kind)]
            if stream["state"]!="complete" or stream["dump_return_is_none"] is not True or stream["dump_error"] is not None:
                raise ValueError("Owning diagnostic stream is incomplete: "+oid+"."+kind)
            payloads[kind]=packet["objects"][stream["ref"]["path"]]["raw"][17:]
        if oid=="QEMPTY":
            if (op["completion"]!="flagged" or op["has_errors"] is not False or op["has_warnings"] is not True or
                    payloads["errors"]!=b"" or re.fullmatch(rb"[ \t\r\n\v\f]*BOPAlgo_AlertEmptyShape[ \t\r\n\v\f]*",payloads["warnings"]) is None):
                raise ValueError("Unexpected QEMPTY owning flags/diagnostic set; full streams retained")
        elif op["completion"]!="clean" or op["has_errors"] is not False or op["has_warnings"] is not False or any(payloads.values()):
            raise ValueError("Unexpected owning status/diagnostics: "+oid)
    return {"status":"diagnostics-recorded","capture_ids":validated["capture_ids"],"operation_ids":validated["operation_ids"],
            "stream_ids":[s["stream_id"] for s in packet["streams"]],"credit":deepcopy(profile["credit"])}


class _ObjectBuffers:
    """Read one already-indexed raw/gzip pair at a time; no aggregate spool."""
    def __init__(self, out, refs):
        self.out, self.refs = out, refs
    def __len__(self):
        return len(self.refs)
    def __iter__(self):
        return iter(self.refs)
    def __contains__(self, key):
        return key in self.refs
    def __getitem__(self, key):
        ref = self.refs[key]
        path = self.out / _path(key)
        if path.is_symlink() or not path.is_file() or path.stat().st_size != ref["bytes"] or ref["bytes"] > 67584:
            raise ValueError("Actual bounded object path/size changed")
        stored = path.read_bytes()
        decoder = zlib.decompressobj(31)
        raw = decoder.decompress(stored, ref["raw_bytes"] + 1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(raw) != ref["raw_bytes"]:
            raise ValueError("Actual object gzip incomplete")
        return {"raw": raw, "stored": stored}


def _float(value):
    """Lossless native binary64, including signed zero/nonfinite diagnostics."""
    value = float(value)
    if math.isfinite(value):
        return value.hex()
    return {"ieee754_be": struct.pack(">d", value).hex(), "reason": "nonfinite native binary64"}


def _error(stage, exc):
    return {"stage": stage, "type": type(exc).__name__, "message": str(exc)[:512]}


def _xyz(point):
    return [_float(getattr(point, name)()) for name in ("X", "Y", "Z")]


def _matrix(transform):
    return [[_float(transform.Value(i, j)) for j in range(1, 5)] for i in range(1, 4)]


def _load_fixed(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _runtime_import_paths():
    """Inspect fixed private paths without importing a native parent package."""
    from importlib.machinery import PathFinder
    from importlib import metadata
    if any(name=="OCP" or name.startswith("OCP.") or name=="build123d" or name.startswith("build123d.")
           for name in sys.modules):
        raise ValueError("Metadata native entry requires a fresh unimported private child")
    site=Path(sys.prefix).resolve()/"lib/python3.11/site-packages"
    paths={}
    for name,distribution in (("OCP","cadquery-ocp-novtk"),("build123d","build123d")):
        path=Path(metadata.distribution(distribution).locate_file(name+"/__init__.py")).resolve()
        if not path.is_relative_to(site) or not path.is_file() or path.is_symlink():
            raise ValueError("Native package is outside the authenticated private site")
        fixed=PathFinder.find_spec(name,list(sys.path))
        selected=importlib.util.find_spec(name)  # top-level only: no parent import
        if any(spec is None or spec.origin is None or Path(spec.origin).resolve()!=path for spec in (fixed,selected)):
            raise ValueError("Active native package resolution differs from private distribution")
        paths[name]=path
    extension=PathFinder.find_spec("OCP.OCP",[str(paths["OCP"].parent)])
    if extension is None or extension.origin is None:
        raise ValueError("Exact private OCP extension is unavailable")
    paths["OCP.OCP"]=Path(extension.origin).resolve()
    paths["build123d.persistence"]=paths["build123d"].parent/"persistence.py"
    for path in paths.values():
        if not path.is_relative_to(site) or path.is_symlink() or not path.is_file():
            raise ValueError("Native import path escapes private distribution")
    return site,paths


def _failure_storage(writer,out):
    """Actual bounded candidate/index observations; never invent saved bytes."""
    result={"audit":writer.audit(),"files":[]}
    paths=["index.json"]
    pending=result["audit"]["pending_path"]
    if pending is not None:paths.extend((pending,pending+".candidate"))
    for relative in dict.fromkeys(paths):
        path=out/_path(relative)
        fact={"path":relative,"exists":path.exists(),"bytes":None,"sha256":None,"hash_state":"unavailable"}
        if path.exists():
            if path.is_symlink() or not path.is_file():
                fact["hash_state"]="unowned-path-refused"
            else:
                fact["bytes"]=path.stat().st_size
                if fact["bytes"]<=98304:
                    raw=path.read_bytes()
                    if len(raw)==fact["bytes"]:
                        fact.update(sha256=_sha(raw),hash_state="actual-complete-file")
                else:fact["hash_state"]="actual-size-only-over-bound"
        result["files"].append(fact)
    return result


class _Recorder:
    def __init__(self, root, out, profile, source, runtime, writer, kernel, bindings):
        self.root, self.out, self.profile = root, out, profile
        self.writer, self.kernel, self.b = writer, kernel, bindings
        scope_raw=(root/_SCOPE_FILE_PIN["path"]).read_bytes()
        if len(scope_raw)!=_SCOPE_FILE_PIN["bytes"] or _sha(scope_raw)!=_SCOPE_FILE_PIN["sha256"]:
            raise ValueError("Actual fixed scope changed before native source construction")
        self.scope = _strict(scope_raw)
        if {name:(self.scope["operands"][name]["recipe_id"],self.scope["recipes"][self.scope["operands"][name]["recipe_id"]]["frame_id"])
                for name in self.profile["source_operand_ids"]}!=_SCOPE_RECIPES:
            raise ValueError("Actual fixed scope recipe/frame projection differs from reviewed literal")
        self.refs, self.rows, self.captures, self.by_id, self.operations, self.streams = {}, [], [], {}, [], []
        self.shapes, self.stopped = {}, False
        source_raw = (out / "reports/source.json").read_bytes()
        if _canonical(source) != source_raw:
            raise ValueError("Actual retained source receipt canonical bytes changed")
        self.source_ref = self.object(source_raw, "context", None)
        self.source_file = {k: self.source_ref[k] for k in ("path", "bytes", "sha256")}
        self.profile_ref = {"path": _PROFILE, "bytes": len((root / _PROFILE).read_bytes()), "sha256": _PROFILE_SHA}
        runtime_raw = (out / "reports/runtime.json").read_bytes()
        if _canonical(_strict(runtime_raw)) != _canonical(runtime):
            raise ValueError("Actual retained runtime receipt changed")
        self.runtime_ref = {"path": "reports/runtime.json", "bytes": len(runtime_raw), "sha256": _sha(runtime_raw)}
        self.parser_ref = {"path": "runtime/build123d/persistence.py", "bytes": 4610, "sha256": _PERSISTENCE_SHA}

    def control(self, name, raw):
        try:
            prepared=self.writer.prepare(name, raw, category="capture-control")
            return self.writer.commit() if prepared["path"].endswith(".candidate") else prepared
        except Exception as exc:
            raise _RetentionFailure("Control retention failed for "+name+": "+str(exc)) from exc

    def object(self, raw, kind, capture_id):
        try:
            return self._object(raw,kind,capture_id)
        except Exception as exc:
            raise _RetentionFailure("Scientific retention failed for "+kind+": "+str(exc)) from exc

    def _object(self, raw, kind, capture_id):
        caps = {"metadata": (65536, 66560), "brep": (32768, 33792), "diagnostic-stream": (65553, 67584),
                "operation-status": (4096, 5120), "context": (32768, 33792)}
        rcap, gcap = caps[kind]
        if type(raw) is not bytes or not raw or len(raw) > rcap:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: complete " + kind)
        stored = gzip.compress(raw, mtime=0)
        if len(stored) > gcap:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: prepared gzip " + kind)
        path = "objects/" + _sha(stored) + ".gz"
        ref = {"path": path, "bytes": len(stored), "sha256": _sha(stored), "raw_bytes": len(raw), "raw_sha256": _sha(raw)}
        if path not in self.refs:
            if len(self.rows) >= 151:
                raise ValueError("Metadata immutable object slot limit")
            prepared=self.writer.prepare(path, stored, category=kind)
            actual=self.writer.commit() if prepared["path"].endswith(".candidate") else prepared
            if actual != {k: ref[k] for k in ("path", "bytes", "sha256")}:
                raise ValueError("Actual scientific object commit differs")
            self.refs[path] = ref
            row = {"object_id": Path(path).stem, "kind": kind, "path": path,
                   "gzip_bytes": len(stored), "gzip_sha256": ref["sha256"], "raw_bytes": len(raw),
                   "raw_sha256": ref["raw_sha256"], "capture_id": capture_id}
            if len(_canonical(row)) > 512:
                raise ValueError("Metadata index row exceeds512 bytes")
            self.rows.append(row)
            index = _canonical({"schema_version": 1, "objects": self.rows})
            if len(index) > 98304:
                raise ValueError("Metadata index exceeds96KiB")
            self.control("index.json", index)
        elif self.refs[path] != ref:
            raise ValueError("Content-addressed metadata object changed")
        return deepcopy(ref)

    def read(self, ref):
        try:
            _object_ref(ref)
            if self.refs.get(ref["path"]) != ref:
                raise ValueError("Readback stream is not actual committed reader input")
            data = _ObjectBuffers(self.out, self.refs)[ref["path"]]
            if _sha(data["raw"]) != ref["raw_sha256"] or _sha(data["stored"]) != ref["sha256"]:
                raise ValueError("Retained native stream changed before parse")
            return data["raw"]
        except Exception as exc:
            self.stopped=True
            raise _RetentionFailure("Actual committed readback failed: "+str(exc)) from exc

    def status(self, capture_id, state):
        self.control("status.json", _canonical({"schema_version": 1, "capture_id": capture_id,
            "state": state, "capture_count": len(self.captures), "operation_count": len(self.operations),
            "index_ref": {"path": "index.json", "bytes": (self.out / "index.json").stat().st_size,
                          "sha256": _sha((self.out / "index.json").read_bytes())}, "credit": self.profile["credit"]}))

    def children(self, shape):
        iterator = self.b["TopoDS_Iterator"](shape, True, True)
        nodes = []
        while iterator.More():
            nodes.append(iterator.Value()); iterator.Next()
        return nodes

    def topology(self, shape):
        nodes = []
        for node in self.kernel._walk(shape):
            nodes.append(node)
            if len(nodes)>4096:
                raise ValueError("Complete native occurrence stream exceeds accepted bound; no truncated topology claimed")
        # Full old observation seam is retained. If a property fails, the raw
        # BREP is already durable; this capture becomes explicitly partial.
        try:
            rows = self.kernel._topology(shape)
            for row in rows:
                row["placement"] = [[_float(x) for x in r] for r in row["placement"]]
        except Exception:
            # Diagnostic readout deliberately preserves the values the positive
            # constructor seam rejects (nonfinite/negative native gauges).
            # These are the same existing getters, never a fallback geometry.
            rows=[]
            for node in nodes:
                flags=[getattr(node,n)() for n in ("Free","Modified","Checked","Orientable","Closed","Infinite","Convex")]
                if any(type(v) is not bool for v in flags):raise ValueError("Native flag getter is not actualbool")
                row={"type":node.ShapeType().name,"orientation":str(node.Orientation()),
                     "placement":_matrix(node.Location().Transformation()),"flags":flags}
                if row["type"] in ("TopAbs_FACE","TopAbs_EDGE","TopAbs_VERTEX"):
                    row["tolerance_mm_hex"]=_float(node.TShape().Tolerance())
                rows.append(row)
        unique, classes = [], []
        for node in nodes:
            matches = [i for i, existing in enumerate(unique) if node.IsSame(existing)]
            if matches:
                classes.append(matches[0])
            else:
                classes.append(len(unique)); unique.append(node)
        dictionary, indices, lookup = [], [], {}
        for row in rows:
            raw = _canonical(row)
            if raw not in lookup:
                lookup[raw] = len(dictionary); dictionary.append(row)
            indices.append(lookup[raw])
        top = {"occurrences": {"dictionary": dictionary, "indices": indices, "count": len(rows)},
               "occurrences_sha256": _sha(_canonical(rows)), "identity_class_ids": classes,
               "solid_occurrences": sum(r["type"] == "TopAbs_SOLID" for r in rows),
               "unique_solids": len({i for r, i in zip(rows, classes) if r["type"] == "TopAbs_SOLID"})}
        return top, unique, rows

    def geometry(self, unique):
        result = {"vertices": [], "edges": [], "faces": [], "adjacency": [], "unsupported": []}
        def identity(node):
            return next(i for i, item in enumerate(unique) if node.IsSame(item))
        for i, node in enumerate(unique):
            kind = node.ShapeType().name
            try:
                children = self.children(node)
                result["adjacency"].append({"entity_id": i, "type": kind,
                    "children": [{"entity_id": identity(x), "orientation": str(x.Orientation())} for x in children]})
                if kind == "TopAbs_VERTEX":
                    cast = self.b["TopoDS"].Vertex(node)
                    result["vertices"].append({"entity_id": i, "point_mm_hex": _xyz(self.b["BRep_Tool"].Pnt_s(cast)),
                                              "tolerance_mm_hex": _float(self.b["BRep_Tool"].Tolerance_s(cast))})
                elif kind == "TopAbs_EDGE":
                    cast = self.b["TopoDS"].Edge(node); curve = self.b["BRepAdaptor_Curve"](cast)
                    first, last = curve.FirstParameter(), curve.LastParameter()
                    row = {"entity_id": i, "curve_type": str(curve.GetType()), "parameter_hex": [_float(first), _float(last)],
                           "endpoints_mm_hex": [_xyz(curve.Value(first)), _xyz(curve.Value(last))],
                           "adaptor_transform_hex": _matrix(curve.Trsf()), "line": None,
                           "tolerance_mm_hex": _float(self.b["BRep_Tool"].Tolerance_s(cast))}
                    if curve.GetType() == self.b["GeomAbs_CurveType"].GeomAbs_Line:
                        line = curve.Line(); row["line"] = {"location_mm_hex": _xyz(line.Location()), "direction_hex": _xyz(line.Direction())}
                    else:
                        result["unsupported"].append({"entity_id": i, "reason": "native curve is not a straight line", "type": str(curve.GetType())})
                    result["edges"].append(row)
                elif kind == "TopAbs_FACE":
                    cast = self.b["TopoDS"].Face(node); surface = self.b["BRepAdaptor_Surface"](cast, True)
                    row = {"entity_id": i, "surface_type": str(surface.GetType()), "orientation": str(node.Orientation()),
                           "parameter_hex": [_float(getattr(surface, name)()) for name in
                                             ("FirstUParameter", "LastUParameter", "FirstVParameter", "LastVParameter")],
                           "adaptor_transform_hex": _matrix(surface.Trsf()), "plane": None,
                           "tolerance_mm_hex": _float(self.b["BRep_Tool"].Tolerance_s(cast))}
                    if surface.GetType() == self.b["GeomAbs_SurfaceType"].GeomAbs_Plane:
                        plane = surface.Plane(); row["plane"] = {"location_mm_hex": _xyz(plane.Location()),
                            "normal_hex": _xyz(plane.Axis().Direction()), "coefficients_hex": [_float(x) for x in plane.Coefficients()]}
                    else:
                        result["unsupported"].append({"entity_id": i, "reason": "native surface is not planar", "type": str(surface.GetType())})
                    result["faces"].append(row)
            except Exception as exc:
                result["unsupported"].append(_error("native-entity-" + str(i), exc))
        return result

    def properties(self, shape):
        result = {name: None for name in self.profile["nested_fields"]["properties"]}
        result["errors"] = []
        kinds = {node.ShapeType().name for node in self.kernel._walk(shape)}
        selected = "volume" if "TopAbs_SOLID" in kinds else "area" if "TopAbs_FACE" in kinds else "length" if "TopAbs_EDGE" in kinds else None
        for dimension, method in (("volume", "VolumeProperties_s"), ("area", "SurfaceProperties_s"), ("length", "LinearProperties_s")):
            try:
                props = self.b["GProp_GProps"](); getattr(self.b["BRepGProp"], method)(shape, props)
                result[dimension + ("_mm3_hex" if dimension == "volume" else "_mm2_hex" if dimension == "area" else "_mm_hex")] = _float(props.Mass())
                if dimension == selected and math.isfinite(float(props.Mass())) and props.Mass() != 0:
                    result["com_mm_hex"] = _xyz(props.CentreOfMass())
                    tensor = props.MatrixOfInertia()
                    result["inertia_hex"] = [[_float(tensor.Value(i, j)) for j in (1, 2, 3)] for i in (1, 2, 3)]
            except Exception as exc:
                result["errors"].append(_error(method, exc))
        try:
            bounds = self.b["Bnd_Box"](); self.b["BRepBndLib"].Add_s(shape, bounds, False)
            result["bounds_void"] = bounds.IsVoid()
            if not result["bounds_void"]:
                result["bounds_mm_hex"] = _xyz(bounds.CornerMin()) + _xyz(bounds.CornerMax())
        except Exception as exc:
            result["errors"].append(_error("native-bounds", exc))
        return result

    def capture(self, slot, shape, reason=None, construction=None):
        cid = slot["id"]; parent = slot.get("parent"); oid = slot.get("operation_id")
        operand = slot.get("source_operand", slot.get("operand"))
        recipe = self.scope["operands"].get(operand, {}).get("recipe_id")
        frame = self.scope["recipes"].get(recipe, {}).get("frame_id", "IDENTITY")
        parents = []
        if parent:
            prior = self.by_id[parent]["record"]
            oid = prior["lineage"]["operation_id"]
            recipe, frame = prior["source_recipe"]["recipe_id"], prior["source_recipe"]["frame_id"]
            parents = [parent]
        elif slot["kind"] == "operation-input":
            origin = operand if operand.endswith(".result") else "source." + operand
            parents = [origin if slot["when"] == "before" else oid + "." + slot["slot"] + ".before"]
        elif slot["kind"] == "operation-result":
            parents = [oid + ".argument.before", oid + ".tool.before"]
        parent_ref = self.by_id[parent]["record"]["brep_ref"] if parent else None
        record = {"schema_version": 1, "capture_id": cid, "kind": slot["kind"],
                  "source_recipe": {"scope_ref": self.profile["fixed_inputs"]["configs/mechanical-r2/pv071-observer-qualification-scope.json"],
                                    "recipe_id": recipe, "frame_id": frame, "construction": deepcopy(construction) if construction is not None else slot["kind"]},
                  "lineage": {"source_receipt_ref": self.source_file, "input_capture_ids": parents,
                              "operation_id": oid, "slot": slot.get("slot"), "when": slot.get("when"),
                              "parent_brep_ref": parent_ref, "parser_ref": self.parser_ref if parent else None},
                  "availability": "unavailable", "unavailable_reason": reason or "actual native shape unavailable",
                  "brep_ref": None, "topology": None, "geometry": None, "properties": None, "native_validity": None,
                  "readback": {"parent_capture_id": parent, "parent_brep_sha256": None if parent_ref is None else parent_ref["raw_sha256"],
                               "parser_ref": self.parser_ref if parent else None}, "observation_errors": [], "credit": self.profile["credit"]}
        native_null=False
        if shape is not None:
            try:
                try:
                    null=shape.IsNull()
                    if type(null) is not bool:raise ValueError("actual IsNull getter is not bool")
                except Exception as exc:
                    null=False
                    record["observation_errors"].append(_error("IsNull-unavailable",exc))
                if null:
                    native_null=True
                    record["observation_errors"].append({"stage":"IsNull","type":"NativeNullShape","message":"actual IsNull() returned True for non-None Shape wrapper"})
                    raise ValueError("actual native Shape is null")
                record["availability"], record["unavailable_reason"] = "available", None
                if reason is not None:
                    record["observation_errors"].append({"stage":"native-construction","type":"PartialConstruction","message":reason})
                try:
                    raw = self.b["serialize_shape"](shape)
                    if type(raw) is not bytes or not raw:
                        raise ValueError("serializer returned no actual BREP bytes")
                    if len(raw) > 32768:
                        record["observation_errors"].append({"stage": "serialize-shape", "type": "ComponentOverflow",
                            "message": "explicit partial BREP prefix, never parse/claim full", "observed_bytes": len(raw),
                            "observed_sha256": _sha(raw), "retained_prefix_bytes": 32768})
                        raw = raw[:32768]; self.stopped = True
                    record["brep_ref"] = self.object(raw, "brep", cid)
                except (OSError,_RetentionFailure):
                    raise
                except Exception as exc:
                    record["observation_errors"].append(_error("serialize-shape", exc))
                try:
                    top, unique, rows = self.topology(shape)
                    record["topology"], record["geometry"] = top, self.geometry(unique)
                except Exception as exc:
                    record["observation_errors"].append(_error("full-native-topology", exc))
                try:
                    record["native_validity"] = self.b["BRepCheck_Analyzer"](shape).IsValid()
                    if type(record["native_validity"]) is not bool:
                        raise ValueError("native validity is not an exact bool")
                except Exception as exc:
                    record["native_validity"] = None
                    record["observation_errors"].append(_error("native-validity", exc))
                try:
                    record["properties"] = self.properties(shape)
                except Exception as exc:
                    record["observation_errors"].append(_error("native-properties", exc))
                if record["properties"] is not None and record["properties"]["errors"]:
                    record["observation_errors"].append({"stage":"native-properties","type":"PartialNativeReadout","message":"exact failed methods retained in properties.errors"})
                if record["geometry"] is not None and record["geometry"]["unsupported"]:
                    record["observation_errors"].append({"stage":"native-geometry","type":"UnsupportedOrFailedReadout","message":"exact native types/method failures retained in geometry.unsupported"})
                if record["brep_ref"] is not None:
                    try:
                        after_raw = self.b["serialize_shape"](shape)
                        if type(after_raw) is not bytes or not after_raw or len(after_raw)>32768 or after_raw!=raw:
                            self.stopped=True
                            record["observation_errors"].append({"stage":"capture-stability","type":"UnstableOrInvalidSerialization",
                                "message":"second serialization must be nonempty exact bytes within32768 and identical to first",
                                "observed_type":type(after_raw).__name__,"observed_bytes":len(after_raw) if type(after_raw) is bytes else None,
                                "observed_sha256":_sha(after_raw) if type(after_raw) is bytes else None})
                    except Exception as exc:
                        self.stopped=True
                        record["observation_errors"].append(_error("capture-stability", exc))
                if (record["observation_errors"] or record["brep_ref"] is None or record["topology"] is None or
                        record["geometry"] is None or record["properties"] is None or record["native_validity"] is None):
                    record["availability"], record["unavailable_reason"] = "partial", "actual native observation incomplete; retained errors identify exact methods"
            except (OSError,_RetentionFailure):
                raise
            except Exception as exc:
                record["observation_errors"].append(_error("Shape-access", exc))
                record["unavailable_reason"] = "actual native Shape is null" if native_null else type(exc).__name__ + ": " + str(exc)[:256]
                construction_fact=record["source_recipe"]["construction"]
                if native_null and type(construction_fact) is dict and construction_fact.get("method")=="actual-owning-Shape":
                    construction_fact["shape_access_reason"]=record["unavailable_reason"]
        raw_record = _canonical(record)
        if len(raw_record) > 65536:
            total, digest = len(raw_record), _sha(raw_record)
            record.update(availability="partial", unavailable_reason="complete native metadata exceeds64KiB; no complete record claimed",
                          topology=None, geometry=None, properties=None)
            record["observation_errors"] = [{"stage": "metadata-serialization", "type": "ComponentOverflow",
                "message": "complete native sections omitted on explicit HOLD", "observed_bytes": total, "observed_sha256": digest}]
            self.stopped = True
        wrapper = {"ref": self.object(_canonical(record), "metadata", cid), "record": record}
        self.captures.append(wrapper); self.by_id[cid] = wrapper
        self.shapes[cid] = shape
        self.status(cid, record["availability"])
        return record

    def readback(self, slot):
        parent = self.by_id[slot["parent"]]["record"]
        shape, reason = None, "actual retained parent stream unavailable"
        if not self.stopped and parent["brep_ref"] is not None and not any(e.get("type") == "ComponentOverflow" and e.get("stage") == "serialize-shape" for e in parent["observation_errors"]):
            try:
                shape = self.b["deserialize_shape"](self.read(parent["brep_ref"]))
                reason = None if shape is not None else "actual native parser returned None"
            except _RetentionFailure:
                raise
            except Exception as exc:
                reason = "actual retained-stream parser: " + type(exc).__name__ + ": " + str(exc)[:256]
        return self.capture(slot, shape, reason)

    def box(self, operand):
        spec = self.scope["operands"][operand]
        recipe = self.scope["recipes"][spec["recipe_id"]]
        matrix = [[Fraction(x) for x in row] for row in self.scope["frames"][recipe["frame_id"]]["world_transform"]]
        low, high = [[Fraction(x) for x in recipe[k]] for k in ("low_mm", "high_mm")]
        origin = [sum(row[i] * low[i] for i in range(3)) + row[3] for row in matrix]
        axis = self.b["gp_Ax2"](self.b["gp_Pnt"](*map(float, origin)),
            self.b["gp_Dir"](*(float(matrix[i][2]) for i in range(3))),
            self.b["gp_Dir"](*(float(matrix[i][0]) for i in range(3))))
        maker = self.b["BRepPrimAPI_MakeBox"](axis, *(float(b-a) for a,b in zip(low, high)))
        result = maker.Shape()
        if maker.IsDone() is not True:
            raise ValueError("Actual fixed-source MakeBox did not complete")
        return result

    def stream(self, owner, oid, kind):
        state, payload, returned_none, failure = "unavailable", b"", None, None
        output = _DumpBuffer()
        try:
            if owner is None:
                raise ValueError("actual owning Boolean was not constructed")
            returned = getattr(owner, "Dump" + kind.title())(output)
            payload = output.getvalue(); returned_none = returned is None
            if output.observed_bytes > 65536:
                failure = {"stage": "Dump" + kind.title(), "type": "ComponentOverflow", "message": "actual full dump exceeds64KiB; explicit retained partial prefix",
                           "observed_bytes": output.observed_bytes, "observed_sha256": output.digest.hexdigest()}
                payload, state, self.stopped = payload[:65536], "partial", True
            elif returned_none:
                state = "complete"
            else:
                failure = {"stage": "Dump" + kind.title(), "type": "NonNoneReturn", "message": "actual dump returned nonNone"}
                state = "partial"
        except Exception as exc:
            failure = _error("Dump" + kind.title(), exc)
            payload = output.getvalue()
            state = "partial" if output.observed_bytes else "unavailable"
            failure.update(observed_bytes=output.observed_bytes,observed_sha256=output.digest.hexdigest(),
                           observation_complete=False,retained_prefix_bytes=len(payload))
            if output.observed_bytes>65536:self.stopped=True
        frame = _FRAME + bytes([{"unavailable":0,"complete":1,"partial":2}[state]]) + len(payload).to_bytes(4,"big") + payload
        record = {"stream_id": oid + "." + kind, "operation_id": oid, "kind": kind, "state": state,
                  "payload_bytes": len(payload), "payload_sha256": _sha(payload), "ref": self.object(frame,"diagnostic-stream",None),
                  "dump_return_is_none": returned_none, "dump_error": failure}
        self.streams.append(record)
        return record

    def seed_ok(self):
        if not self.operations:
            return False
        op = self.operations[0]["record"]
        record = self.by_id.get("QSEP.result", {}).get("record")
        if not record or op["completion"] != "clean" or record["availability"] != "available" or record["native_validity"] is not True:
            return False
        rows = _expand_topology(record["topology"])
        if len(rows) != 1 or rows[0]["type"] != "TopAbs_COMPOUND" or record["properties"]["volume_mm3_hex"] != 0.0.hex():
            return False
        # Independent actual conservative source bounds, no assumed empty label.
        a = self.by_id["QSEP.argument.before"]["record"]["properties"]["bounds_mm_hex"]
        b = self.by_id["QSEP.tool.before"]["record"]["properties"]["bounds_mm_hex"]
        return (type(a) is list and type(b) is list and len(a)==len(b)==6 and
                Fraction.from_float(float.fromhex(a[3])) < Fraction.from_float(float.fromhex(b[0])))

    def before_guard(self, slots, operands, stage):
        """Recheck actual source/seed identity before owner creation and Perform."""
        for slot,shape in zip(slots,operands):
            before=self.by_id[slot["id"]]["record"]
            origin_id=before["lineage"]["input_capture_ids"][0]
            origin=self.by_id[origin_id]["record"]
            facts={"stage":stage,"capture_id":slot["id"],"source_capture_id":origin_id,
                   "source_metadata_ref":self.by_id[origin_id]["ref"],"before_metadata_ref":self.by_id[slot["id"]]["ref"],
                   "observed_bytes":None,"observed_sha256":None,"fresh_state_bytes":None,"fresh_state_sha256":None}
            try:
                for record in (origin,before):
                    if (record["availability"]!="available" or record["native_validity"] is not True or record["observation_errors"] or
                            _nonfinite(record) or any(record[k] is None for k in ("brep_ref","topology","geometry","properties")) or
                            record["geometry"]["unsupported"] or record["properties"]["errors"]):
                        raise ValueError("actual before/source observation is changed, invalid, nonfinite or incomplete")
                source_raw=self.read(origin["brep_ref"]);before_raw=self.read(before["brep_ref"])
                if before_raw!=source_raw:
                    raise ValueError("actual before BREP differs from authoritative earlier source/seed bytes")
                fields=("topology","geometry","properties","native_validity")
                if any(_canonical(before[k])!=_canonical(origin[k]) for k in fields):
                    raise ValueError("actual before native state differs from authoritative earlier source/seed")
                current=self.b["serialize_shape"](shape)
                if type(current) is bytes:
                    facts.update(observed_bytes=len(current),observed_sha256=_sha(current))
                if type(current) is not bytes or not current or len(current)>32768 or current!=source_raw:
                    raise ValueError("fresh actual serialization differs from authoritative source/seed or cap/type")
                topology,unique,_=self.topology(shape)
                fresh={"topology":topology,"geometry":self.geometry(unique),"properties":self.properties(shape),
                       "native_validity":self.b["BRepCheck_Analyzer"](shape).IsValid()}
                encoded=_canonical(fresh)
                facts.update(fresh_state_bytes=len(encoded),fresh_state_sha256=_sha(encoded))
                if (len(encoded)>65536 or _nonfinite(fresh) or fresh["native_validity"] is not True or
                        fresh["geometry"]["unsupported"] or fresh["properties"]["errors"] or
                        any(_canonical(fresh[k])!=_canonical(before[k]) for k in fields)):
                    raise ValueError("fresh actual state is changed, invalid, nonfinite, incomplete or over cap")
                final=self.b["serialize_shape"](shape)
                if type(final) is not bytes or not final or len(final)>32768 or final!=current:
                    if type(final) is bytes:facts.update(observed_bytes=len(final),observed_sha256=_sha(final))
                    raise ValueError("fresh state observation changed its actual serialized operand")
            except _RetentionFailure:
                raise
            except Exception as exc:
                self.stopped=True
                facts.update(reason=type(exc).__name__+": "+str(exc)[:512])
                raise _CaptureHold(facts) from exc

    def operation(self, spec, slots):
        oid = spec["operation_id"]; owner = None; errors = []; before_failed=False
        operands = [self.shapes.get(x if x.endswith(".result") else "source."+x) for x in spec["ordered_operands"]]
        dependent = not self.stopped and all(x is not None for x in operands) and (oid != "QEMPTY" or self.seed_ok())
        for slot in slots[:2]:
            index = 0 if slot["slot"] == "argument" else 1
            self.capture(slot, operands[index], "actual source/seed unavailable" if operands[index] is None else None)
        config = {"algorithm": None, "list_binding": None, "operation_enum": None, "non_destructive": None, "run_parallel": None}
        perform = {"called": False, "returned_none": None, "exception": None}
        if dependent:
            try:self.before_guard(slots[:2],operands,"before-owner-creation")
            except _CaptureHold as exc:
                errors.append(exc.details);dependent=False;before_failed=True
        if dependent:
            try:
                owner = self.b["BOPAlgo_BOP"](); args, tools = self.b["List_TopoDS_Shape"](), self.b["List_TopoDS_Shape"]()
                args.Append(operands[0]); tools.Append(operands[1])
                selected = getattr(self.b["BOPAlgo_Operation"], "BOPAlgo_"+spec["operation"])
                owner.SetArguments(args); owner.SetTools(tools); owner.SetOperation(selected)
                owner.SetNonDestructive(True); owner.SetRunParallel(False)
                config.update(algorithm=type(owner).__name__, list_binding=type(args).__module__+"."+type(args).__name__,
                              operation_enum=owner.Operation().name, non_destructive=owner.NonDestructive(), run_parallel=owner.RunParallel())
                if config["non_destructive"] is not True or config["run_parallel"] is not False or owner.Operation()!=selected:
                    raise ValueError("actual owning Boolean configuration not retained")
                self.before_guard(slots[:2],operands,"immediately-before-Perform")
                perform["called"] = True
                returned = owner.Perform(); perform["returned_none"] = returned is None
            except Exception as exc:
                if isinstance(exc,_RetentionFailure):raise
                if perform["called"]:
                    perform["exception"] = _error("Perform",exc)
                else:
                    errors.append(exc.details if isinstance(exc,_CaptureHold) else _error("owning-configuration",exc))
                    before_failed|=isinstance(exc,_CaptureHold)
        def flag(method):
            if owner is None:
                return None
            try:
                if owner is None:raise ValueError("actual owner unavailable")
                value=getattr(owner,method)()
                if type(value) is not bool:raise ValueError("native flag is not exactbool")
                return value
            except Exception as exc:
                errors.append(_error(method,exc));return None
        has_errors,has_warnings=flag("HasErrors"),flag("HasWarnings")
        report_type=None
        if owner is not None:
            try:
                report=owner.GetReport();report_type=type(report).__module__+"."+type(report).__name__
                if report is None:raise ValueError("actual report unavailable")
            except Exception as exc:errors.append(_error("GetReport",exc))
        streams=[self.stream(owner,oid,k) for k in ("errors","warnings")]
        for slot in slots[2:4]:
            source_shape=operands[0 if slot["slot"]=="argument" else 1]
            self.capture(slot,source_shape,"actual source/seed unavailable" if source_shape is None else None)
        actual_result=None;reason="actual owning Shape unavailable"
        shape_access={"called":False,"returned_none":None,"exception":None}
        if owner is not None:
            try:
                shape_access["called"]=True
                actual_result=owner.Shape()
                shape_access["returned_none"]=actual_result is None
                if actual_result is None:reason="actual owner Shape returned None"
            except Exception as exc:
                actual_result=None;reason=type(exc).__name__+": "+str(exc)[:256]
                shape_access["exception"]=_error("Shape",exc)
        self.capture(slots[4],actual_result,None if actual_result is not None else reason,
                     {"method":"actual-owning-Shape","shape_access_reason":None if actual_result is not None else reason,
                      "shape_access":shape_access,"stream_records":streams})
        self.readback(slots[5])
        changed=False
        for slot0,slot1 in zip(slots[:2],slots[2:4]):
            a,b=[self.by_id[s["id"]]["record"] for s in (slot0,slot1)]
            fields=("brep_ref","topology","geometry","properties","native_validity")
            if any(_canonical(a[f])!=_canonical(b[f]) for f in fields):changed=True
        if changed:self.stopped=True
        completion="unreached" if not dependent else "failed" if errors or perform["exception"] is not None or perform["returned_none"] is not True or changed or any(s["state"]!="complete" for s in streams) else "flagged" if has_errors or has_warnings or any(s["payload_bytes"] for s in streams) else "clean"
        record={"schema_version":1,"operation_id":oid,"operation":spec["operation"],"ordered_input_ids":spec["ordered_operands"],
                "configuration":config,"perform":perform,"has_errors":has_errors,"has_warnings":has_warnings,"report_type":report_type,
                "error_stream":streams[0]["ref"],"warning_stream":streams[1]["ref"],
                "input_before":[s["id"] for s in slots[:2]],"input_after":[s["id"] for s in slots[2:4]],
                "result_capture":slots[4]["id"],"readback_capture":slots[5]["id"],
                "mutation":{"changed":changed,"reason":"actual native source readout changed" if changed else None},
                "dependency_state":"available" if dependent else "unreached","completion":completion,"credit":self.profile["credit"]}
        errors.extend(s["dump_error"] for s in streams if s["state"]!="complete")
        if errors and (dependent or before_failed):
            raise _CaptureHold({"stage":"actual-input-preflight" if before_failed else "owning-native-method","operation_id":oid,
                "reason":"actual source/seed recheck failed; Perform withheld and operation-status not committed" if before_failed else "required actual configuration/status/report unavailable; operation-status not committed",
                "method_errors":errors,"known_actual_facts":record,"stream_records":streams,
                "retained_capture_refs":[self.by_id[s["id"]]["ref"] for s in slots],"credit":self.profile["credit"]})
        self.operations.append({"ref":self.object(_canonical(record),"operation-status",None),"record":record})

    def run(self):
        roster = self.profile["capture_roster"]
        for slot in roster[:28]:
            if slot["kind"] == "retained-readback":
                self.readback(slot)
            else:
                shape,reason=None,"capture stopped after a component overflow"
                if not self.stopped:
                    try:shape=self.box(slot["source_operand"]);reason=None
                    except Exception as exc:reason=type(exc).__name__+": "+str(exc)[:256]
                self.capture(slot,shape,reason)
        for spec in self.profile["operations"]:
            slots = [s for s in roster if s.get("operation_id") == spec["operation_id"]]
            # readback slot inherits operation identity from its actual parent.
            slots.append(next(s for s in roster if s.get("parent") == spec["operation_id"]+".result"))
            self.operation(spec,slots)
        duplicate = next(s for s in roster if s["id"]=="DUP_UNIT")
        compound,construction,reason=None,{"method":"BRep_Builder.MakeCompound/Add","additions_attempted":0},"capture stopped"
        if not self.stopped:
            try:
                child=self.box("UNIT")
                child_raw=self.b["serialize_shape"](child)
                if type(child_raw) is not bytes or not child_raw or len(child_raw)>32768:
                    raise ValueError("actual fresh child before serialization is not nonempty bytes within32768; observedtype="+type(child_raw).__name__+"; observedbytes="+str(len(child_raw) if type(child_raw) is bytes else None))
                construction["child_raw_sha_before"]=_sha(child_raw)
                construction["child_flags_before"]=[getattr(child,n)() for n in ("Free","Modified","Checked","Orientable","Closed","Infinite","Convex")]
                if any(type(flag) is not bool for flag in construction["child_flags_before"]):raise ValueError("actual before child flags are not seven bools")
                builder=self.b["BRep_Builder"]();compound=self.b["TopoDS_Compound"]();builder.MakeCompound(compound)
                for _ in range(2):
                    construction["additions_attempted"]+=1;builder.Add(compound,child)
                direct_children=self.children(compound)
                construction["actual_child_IsSame"]=[node.IsSame(child) for node in direct_children]
                _,unique,_=self.topology(compound)
                construction["direct_child_class_ids"]=[next(i for i,node in enumerate(unique) if direct.IsSame(node)) for direct in direct_children]
                construction["child_flags_after"]=[getattr(child,n)() for n in ("Free","Modified","Checked","Orientable","Closed","Infinite","Convex")]
                if any(type(flag) is not bool for flag in construction["child_flags_after"]):raise ValueError("actual after child flags are not seven bools")
                child_raw=self.b["serialize_shape"](child)
                if type(child_raw) is not bytes or not child_raw or len(child_raw)>32768:
                    raise ValueError("actual fresh child after serialization is not nonempty bytes within32768; observedtype="+type(child_raw).__name__+"; observedbytes="+str(len(child_raw) if type(child_raw) is bytes else None))
                construction["child_raw_sha_after"]=_sha(child_raw);reason=None
            except Exception as exc:
                reason=type(exc).__name__+": "+str(exc)[:256];construction["exception"]=_error("duplicate-construction",exc)
        self.capture(duplicate,compound,reason,construction)
        self.readback(next(s for s in roster if s["id"]=="DUP_UNIT.readback"))
        packet={"schema_version":1,"profile_ref":self.profile_ref,"source_ref":self.source_ref,
                "captures":self.captures,"operations":self.operations,"streams":self.streams,
                "objects":_ObjectBuffers(self.out,self.refs),"credit":self.profile["credit"]}
        validated=_validate_metadata_packet(packet,self.profile)
        # Bounded in-memory hydration makes the shared readiness predicate pure.
        # No aggregate file or raw stream copy is written to disk.
        ready_packet={**packet,"objects":{path:packet["objects"][path] for path in packet["objects"]}}
        try:
            ready=_require_complete_diagnostics(ready_packet,self.profile)
        except ValueError as exc:
            raise _CaptureHold({"stage":"metadata-readiness","reason":str(exc),"schema_valid":True,
                               "capture_ids":validated["capture_ids"],"operation_ids":validated["operation_ids"]}) from exc
        return self.receipt(ready["status"],validated)

    def receipt(self,status,validated=None):
        index=(self.out/"index.json").read_bytes()
        validated=validated or {"capture_ids":[x["record"]["capture_id"] for x in self.captures],
            "operation_ids":[x["record"]["operation_id"] for x in self.operations],
            "warning_owners":[x["record"]["operation_id"] for x in self.operations if x["record"]["has_warnings"] is True],
            "unavailable_capture_ids":[x["record"]["capture_id"] for x in self.captures if x["record"]["availability"]!="available"]}
        source=(self.out/"reports/source.json").read_bytes()
        result={"schema_version":1,"status":status,"profile_ref":self.profile_ref,
            "source_ref":{"path":"reports/source.json","bytes":len(source),"sha256":_sha(source)},
            "context_ref":self.source_ref,"runtime_ref":self.runtime_ref,
            "index_ref":{"path":"index.json","bytes":len(index),"sha256":_sha(index)},
            "capture_ids":validated["capture_ids"],"operation_ids":validated["operation_ids"],
            "stream_ids":[s["stream_id"] for s in self.streams],"warning_owners":validated["warning_owners"],
            "unavailable_capture_ids":validated["unavailable_capture_ids"],"credit":self.profile["credit"]}
        self.control("reports/metadata.json",_canonical(result))
        return result


def capture_metadata(root,out,producer_receipt):
    """Capture only inside the actual authenticated private-runtime reservation."""
    root,out=Path(root).resolve(),Path(out).resolve()
    if root!=Path(__file__).resolve().parents[1] or not out.is_relative_to(root/".tools"):
        raise ValueError("Metadata root/output differs from authenticated reader checkout")
    if Path(producer_receipt).resolve()!=out/"reports/source.json":
        raise ValueError("Metadata source receipt must be the actual parent report")
    profile_raw=(root/_PROFILE).read_bytes()
    if _sha(profile_raw)!=_PROFILE_SHA:
        raise ValueError("Fixed metadata profile source changed")
    profile=_strict(profile_raw)
    controller_path=root/"tools/pv071_metadata_ci.py"
    if controller_path.is_symlink() or not controller_path.is_file():
        raise ValueError("Fixed metadata controller missing/linked")
    controller=_load_fixed(controller_path,"_pv071_metadata_controller_gate")
    # Reconstruct actual Git/event/provider-cached bodies/shared checkpoint and
    # private interpreter/58pins/parser-origin/source from retained parent bytes.
    # This gate performs no HTTP refetch and accepts no caller verified flag.
    checked,source,runtime=controller._authenticate_child(root,out,dict(os.environ),"metadata-capture")
    if _canonical(checked)!=_canonical(profile):
        raise ValueError("Actual child gate returned another profile")
    if _canonical(source)!=(out/"reports/source.json").read_bytes():
        raise ValueError("Actual source receipt differs from retained parent bytes")
    writer=controller._MetadataWriter(out,profile=profile)
    audit=writer.audit()
    if audit["state"]!="OPEN" or audit["pending_path"] is not None or audit["owned_bytes"]+audit["reserved_bytes"]>8388608:
        raise ValueError("Actual metadata storage is not eligible before native import")
    # Exact helper FilePin is from the source-checked profile, before its lazy
    # native loader. Nothing in this module imports OCP at module import time.
    helper_path=root/"experiments/mechanical_r2_pv_fork_mount_native_071.py"
    pin=profile["fixed_inputs"][str(helper_path.relative_to(root))]
    raw=helper_path.read_bytes()
    if helper_path.is_symlink() or len(raw)!=pin["bytes"] or _sha(raw)!=pin["sha256"]:
        raise ValueError("Actual immutable native helper source changed")
    helper=_load_fixed(helper_path,"_pv071_metadata_native_source")
    site,import_paths=_runtime_import_paths()
    helper._obs_native_origins({k:v for k,v in import_paths.items() if k not in ("OCP","build123d")},site)
    kernel=helper.load_native(root/"configs/mechanical-r2/pv071-native-ci-closure.json")
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRepAdaptor import BRepAdaptor_Curve,BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_CurveType,GeomAbs_SurfaceType
    from build123d.persistence import deserialize_shape
    helper._obs_native_origins({k:v for k,v in import_paths.items() if k not in ("OCP","build123d")},site)
    parser_module=sys.modules["build123d.persistence"]
    parser_raw=Path(parser_module.__file__).read_bytes()
    if len(parser_raw)!=4610 or _sha(parser_raw)!=_PERSISTENCE_SHA:
        raise ValueError("Actually imported parser differs from private source gate")
    bindings=dict(kernel._b)
    bindings.update(BRep_Builder=BRep_Builder,TopoDS_Compound=TopoDS_Compound,
        BRepAdaptor_Curve=BRepAdaptor_Curve,BRepAdaptor_Surface=BRepAdaptor_Surface,
        GeomAbs_CurveType=GeomAbs_CurveType,GeomAbs_SurfaceType=GeomAbs_SurfaceType,deserialize_shape=deserialize_shape)
    recorder=None
    try:
        recorder=_Recorder(root,out,profile,source,runtime,writer,kernel,bindings)
        return recorder.run()
    except Exception as exc:
        details=exc.details if isinstance(exc,_CaptureHold) else {"stage":"metadata-capture","reason":type(exc).__name__+": "+str(exc)[:512]}
        details.update(schema_version=1,status="diagnostic-HOLD",credit=profile["credit"])
        try:details["actual_storage"]=_failure_storage(writer,out)
        except Exception as storage_exc:details["storage_observation_error"]=_error("failure-storage-observation",storage_exc)
        if recorder is not None:
            details["capture_ids"]=[x["record"]["capture_id"] for x in recorder.captures]
            details["operation_ids"]=[x["record"]["operation_id"] for x in recorder.operations]
            details["stream_records"]=deepcopy(recorder.streams)
        writer.write_terminal(_canonical(details))
        if recorder is not None and not isinstance(exc,_RetentionFailure) and writer.audit()["state"]!="POISONED":
            return recorder.receipt("diagnostic-HOLD")
        raise


def main(argv=None):
    parser=argparse.ArgumentParser(description="Source-gated finite native metadata diagnostic")
    parser.add_argument("command",choices=["capture"])
    parser.add_argument("--root",required=True);parser.add_argument("--out",required=True);parser.add_argument("--source-receipt",required=True)
    args=parser.parse_args(argv)
    try:
        result=capture_metadata(args.root,args.out,args.source_receipt)
        print(_canonical({"status":result["status"],"captures":len(result["capture_ids"]),"operations":len(result["operation_ids"]),"credit":result["credit"]}).decode(),end="")
        return 0 if result["status"]=="diagnostics-recorded" else 2
    except Exception as exc:
        print(_canonical({"status":"diagnostic-HOLD","error":type(exc).__name__,"message":str(exc)[:512]}).decode(),end="")
        return 2


if __name__=="__main__":
    raise SystemExit(main())

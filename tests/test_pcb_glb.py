"""Check actual KiCad GLB export provenance, binary integrity, and geometry."""
from pathlib import Path
import hashlib
import copy
import importlib.util
import json
import struct
import pytest

ROOT = Path(__file__).resolve().parents[1]


def helper():
    spec = importlib.util.spec_from_file_location("export_glb", ROOT / "pcb/export_glb.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_parser_rejects_truncated_or_wrong_magic_binary():
    for invalid in (b"", b"not a glb", struct.pack("<4sII", b"glTF", 2, 100)):
        with pytest.raises(ValueError):
            helper().parse_glb(invalid)


def test_actual_export_is_self_contained_and_has_expected_board_size():
    data = (ROOT / "pcb/carrier.glb").read_bytes()
    doc, binary = helper().parse_glb(data)
    metadata = helper().inspect_glb(doc, binary)
    assert metadata["self_contained"]
    assert metadata["mesh_count"] > 0
    assert metadata["triangle_count"] > 100
    assert sorted(metadata["world_bounds"]["size_m"])[-2:] == pytest.approx([.100, .165], abs=.0002)
    assert len(data) < 20_000_000
    assert metadata["geometry_bounds_verified_from_binary"]


def test_metadata_matches_current_source_and_export_bytes():
    metadata = json.loads((ROOT / "pcb/glb-metadata.json").read_text())
    assert metadata["source_pcb_sha256"] == hashlib.sha256((ROOT / "pcb/crawler-carrier.kicad_pcb").read_bytes()).hexdigest()
    assert metadata["glb_sha256"] == hashlib.sha256((ROOT / "pcb/carrier.glb").read_bytes()).hexdigest()
    assert metadata["tool_version"] == "10.0.8"
    assert metadata["source_board_size_mm"] == [165, 100]
    assert "--board-only" in metadata["command"]
    assert "--include-silkscreen" in metadata["command"]


def test_audit_rejects_external_data_or_false_geometry_bounds():
    module = helper()
    doc, binary = module.parse_glb((ROOT / "pcb/carrier.glb").read_bytes())
    external = copy.deepcopy(doc)
    external["buffers"][0]["uri"] = "missing.bin"
    with pytest.raises(ValueError, match="external"):
        module.inspect_glb(external, binary)
    false_bounds = copy.deepcopy(doc)
    position_index = false_bounds["meshes"][0]["primitives"][0]["attributes"]["POSITION"]
    false_bounds["accessors"][position_index]["min"][0] += 1
    with pytest.raises(ValueError, match="bounds"):
        module.inspect_glb(false_bounds, binary)
    out_of_range = copy.deepcopy(doc)
    out_of_range["bufferViews"][0]["byteLength"] = len(binary)+1000
    with pytest.raises(ValueError, match="exceeds"):
        module.inspect_glb(out_of_range, binary)

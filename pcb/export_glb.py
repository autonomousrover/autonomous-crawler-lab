"""Export the native KiCad carrier and audit the resulting self-contained GLB.

The helper only uses the Python standard library. Geometry comes from KiCad;
this program neither synthesizes replacement meshes nor invents components.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def parse_glb(data):
    if len(data) < 20:
        raise ValueError("Truncated GLB header")
    magic, version, size = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2 or size != len(data):
        raise ValueError("Invalid GLB magic/version/declared length")
    chunks = []
    cursor = 12
    while cursor < size:
        if cursor + 8 > size:
            raise ValueError("Truncated GLB chunk header")
        length, kind = struct.unpack_from("<II", data, cursor)
        cursor += 8
        if length % 4 or cursor + length > size:
            raise ValueError("Invalid GLB chunk length")
        chunks.append((kind, data[cursor:cursor+length]))
        cursor += length
    if len(chunks) != 2 or [c[0] for c in chunks] != [0x4E4F534A, 0x004E4942]:
        raise ValueError("Expected JSON then BIN chunks")
    return json.loads(chunks[0][1]), chunks[1][1]


def accessor_values(doc, binary, index):
    accessor = doc["accessors"][index]
    if "sparse" in accessor:
        raise ValueError("Sparse accessors are outside this audit's scope")
    view = doc["bufferViews"][accessor["bufferView"]]
    if view.get("buffer", 0) != 0:
        raise ValueError("Unexpected external buffer")
    formats = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}
    components = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    fmt = "<" + formats[accessor["componentType"]]*components[accessor["type"]]
    width = struct.calcsize(fmt)
    stride = view.get("byteStride", width)
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    end = offset + (accessor["count"]-1)*stride + width
    if stride < width or end > view.get("byteOffset", 0) + view["byteLength"] or end > len(binary):
        raise ValueError("Accessor exceeds declared binary buffer bounds")
    values = [struct.unpack_from(fmt, binary, offset+i*stride) for i in range(accessor["count"])]
    if not all(math.isfinite(v) for row in values for v in row):
        raise ValueError("Nonfinite geometry")
    return values


def multiply(a, b):
    return [[sum(a[r][k]*b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def node_matrix(node):
    if "matrix" in node:
        return [[node["matrix"][c*4+r] for c in range(4)] for r in range(4)]
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = node.get("scale", [1, 1, 1])
    tx, ty, tz = node.get("translation", [0, 0, 0])
    return [[(1-2*y*y-2*z*z)*sx, (2*x*y-2*z*w)*sy, (2*x*z+2*y*w)*sz, tx],
            [(2*x*y+2*z*w)*sx, (1-2*x*x-2*z*z)*sy, (2*y*z-2*x*w)*sz, ty],
            [(2*x*z-2*y*w)*sx, (2*y*z+2*x*w)*sy, (1-2*x*x-2*y*y)*sz, tz],
            [0, 0, 0, 1]]


def inspect_glb(doc, binary):
    if doc.get("asset", {}).get("version") != "2.0":
        raise ValueError("Expected glTF 2.0")
    buffers = doc.get("buffers", [])
    self_contained = len(buffers) == 1 and "uri" not in buffers[0]
    self_contained = self_contained and all("uri" not in image for image in doc.get("images", []))
    if not self_contained or buffers[0]["byteLength"] > len(binary):
        raise ValueError("GLB references external or missing data")
    for view in doc.get("bufferViews", []):
        if view.get("buffer", 0) != 0 or view.get("byteOffset", 0)+view["byteLength"] > buffers[0]["byteLength"]:
            raise ValueError("Buffer view exceeds declared buffer")
    cache = {}
    triangles = 0
    primitives = 0
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            if primitive.get("mode", 4) != 4:
                raise ValueError("Expected triangle primitives")
            ai = primitive["attributes"]["POSITION"]
            if ai not in cache:
                positions = accessor_values(doc, binary, ai)
                if any(len(p) != 3 for p in positions):
                    raise ValueError("Expected 3D positions")
                actual_min = [min(p[i] for p in positions) for i in range(3)]
                actual_max = [max(p[i] for p in positions) for i in range(3)]
                declared = doc["accessors"][ai]
                for label, actual in (("min", actual_min), ("max", actual_max)):
                    if any(abs(a-b) > 2e-7 for a, b in zip(actual, declared[label])):
                        raise ValueError("Declared position bounds differ from binary geometry")
                cache[ai] = positions
            count = len(cache[ai])
            if "indices" in primitive:
                indices = accessor_values(doc, binary, primitive["indices"])
                if any(p[0] >= count for p in indices):
                    raise ValueError("Index outside position accessor")
                count = len(indices)
            if count % 3:
                raise ValueError("Triangle index count is not divisible by three")
            triangles += count//3
            primitives += 1
    low = [math.inf]*3
    high = [-math.inf]*3
    identity = [[int(i == j) for j in range(4)] for i in range(4)]

    def walk(index, parent, ancestors):
        if index in ancestors:
            raise ValueError("Cyclic scene graph")
        node = doc["nodes"][index]
        matrix = multiply(parent, node_matrix(node))
        if "mesh" in node:
            for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                for p in cache[primitive["attributes"]["POSITION"]]:
                    for i in range(3):
                        value = sum(matrix[i][j]*p[j] for j in range(3))+matrix[i][3]
                        low[i] = min(low[i], value)
                        high[i] = max(high[i], value)
        for child in node.get("children", []):
            walk(child, matrix, ancestors | {index})

    for node in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(node, identity, set())
    if not all(math.isfinite(v) for v in low+high):
        raise ValueError("Scene contains no finite geometry")
    return {"self_contained": True, "mesh_count": len(doc["meshes"]),
            "node_count": len(doc["nodes"]), "material_count": len(doc.get("materials", [])),
            "primitive_count": primitives, "triangle_count": triangles,
            "position_vertex_count": sum(len(p) for p in cache.values()),
            "geometry_bounds_verified_from_binary": True,
            "world_bounds": {"min_m": low, "max_m": high,
                             "size_m": [b-a for a, b in zip(low, high)],
                             "center_m": [(a+b)/2 for a, b in zip(low, high)]}}


def export():
    exe = ROOT / ".tools/KiCad.app/Contents/MacOS/kicad-cli"
    source = ROOT / "pcb/crawler-carrier.kicad_pcb"
    output = ROOT / "pcb/carrier.glb"
    command = [str(exe.relative_to(ROOT)), "pcb", "export", "glb", "--board-only",
               "--include-tracks", "--include-pads", "--include-silkscreen",
               "--include-soldermask", "-f", "-o", "pcb/carrier.glb", "pcb/crawler-carrier.kicad_pcb"]
    env = dict(os.environ, KICAD_CONFIG_HOME="/private/tmp/crawler-kicad-config")
    version = subprocess.run([str(exe), "version"], env=env, text=True, capture_output=True, check=True).stdout.strip()
    result = subprocess.run(command, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (ROOT / "pcb/export-glb.log").write_text("Command: " + " ".join(command) + "\nKiCad: " + version + "\n" + result.stdout)
    result.check_returncode()
    data = output.read_bytes()
    doc, binary = parse_glb(data)
    metadata = inspect_glb(doc, binary)
    metadata.update({"tool_version": version, "command": command,
                     "source_pcb": str(source.relative_to(ROOT)),
                     "source_pcb_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                     "source_board_size_mm": [165, 100],
                     "glb_sha256": hashlib.sha256(data).hexdigest(), "file_size_bytes": len(data),
                     "asset": doc["asset"], "units": "metres",
                     "axes": {"board_width": "+X", "board_height": "+Z", "board_normal": "+Y"},
                     "assembled_component_models": False,
                     "warnings": [line for line in result.stdout.splitlines() if "warning" in line.lower() or "error" in line.lower()],
                     "limitations": ["connector-only carrier; modules are off board", "not fabrication ready", "native CAD face primitives may produce many draw calls"]})
    (ROOT / "pcb/glb-metadata.json").write_text(json.dumps(metadata, indent=2)+"\n")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    export()

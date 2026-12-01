"""Scientific 3D poster from actual KiCad GLB triangles and material colours.

Matplotlib supplies a painter-sorted projection, not a photorealistic/PBR or
per-pixel depth renderer. No board/component meshes are synthesized here.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import tempfile
import numpy as np

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "crawler-matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "crawler-cache"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

BASE = Path(__file__).resolve().parent


def load_actual_triangles():
    spec = importlib.util.spec_from_file_location("export_glb", BASE / "export_glb.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    data = (BASE / "carrier.glb").read_bytes()
    doc, binary = audit.parse_glb(data)
    verified = audit.inspect_glb(doc, binary)
    cache = {}
    all_triangles = []
    all_materials = []

    def values(index):
        if index not in cache:
            cache[index] = np.array(audit.accessor_values(doc, binary, index))
        return cache[index]

    def walk(index, parent):
        node = doc["nodes"][index]
        matrix = parent @ np.array(audit.node_matrix(node))
        if "mesh" in node:
            for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                vertices = values(primitive["attributes"]["POSITION"])
                vertices = vertices @ matrix[:3, :3].T + matrix[:3, 3]
                indices = values(primitive["indices"]).astype(int).ravel() if "indices" in primitive else np.arange(len(vertices))
                triangles = vertices[indices.reshape(-1, 3)]
                all_triangles.append(triangles)
                all_materials.append(np.full(len(triangles), primitive.get("material", 0), dtype=int))
        for child in node.get("children", []):
            walk(child, matrix)

    for index in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(index, np.eye(4))
    triangles = np.concatenate(all_triangles)
    materials = np.concatenate(all_materials)
    if len(triangles) != verified["triangle_count"]:
        raise ValueError("Poster mesh count differs from audited native export")
    return data, doc, verified, triangles, materials


def render():
    data, doc, verified, triangles, material_indices = load_actual_triangles()
    center = np.array(verified["world_bounds"]["center_m"])
    # Matplotlib's vertical coordinate is Z. Convert glTF Y-up to plot Z-up;
    # preserve handedness: native board-coordinate +Y (glTF Z) becomes plot -Y.
    triangles = (triangles-center)[..., [0, 2, 1]] * np.array([1000, -1000, 1000])
    materials = np.array([m["pbrMetallicRoughness"]["baseColorFactor"] for m in doc["materials"]])
    colors = materials[material_indices].copy()
    # Explicit inspection view: reveal the native routing through the mask.
    colors[np.isin(material_indices, [3, 4]), 3] = .35
    normals = np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    normals = normals / np.maximum(lengths[:, None], 1e-30)
    light = np.array([-.35, -.45, .82]); light /= np.linalg.norm(light)
    # Double-sided CAD faces: a modest diffuse cue leaves native colours intact.
    shade = .67 + .33*np.abs(normals @ light)
    colors[:, :3] *= shade[:, None]

    fig = plt.figure(figsize=(16, 10), dpi=100, facecolor="#eef2f0")
    ax = fig.add_axes([.015, .12, .97, .76], projection="3d", computed_zorder=False)
    ax.set_facecolor("#eef2f0")
    # CAD board surfaces are parallel layers: group by actual plane height so
    # large soldermask/substrate triangles cannot painter-sort across the
    # opposite board face. Vertical walls use their real average height.
    elevations = triangles[:, :, 2]
    flat = np.ptp(elevations, axis=1) < 1e-5
    level = np.round(elevations.mean(axis=1), 5)
    elevation = np.deg2rad(43); azimuth = np.deg2rad(-62)
    view = np.array([np.cos(elevation)*np.cos(azimuth), np.cos(elevation)*np.sin(azimuth), np.sin(elevation)])
    # The X,-Z,Y mapping is a proper rotation and preserves face winding.
    visible = flat | (normals @ view > 0)
    for order, height in enumerate(sorted(set(level[visible]))):
        selected = visible & (level == height)
        collection = Poly3DCollection(triangles[selected], facecolors=colors[selected], edgecolors="none", linewidths=0, zsort="average", antialiased=False, zorder=10+order)
        collection.set_clip_on(False)
        ax.add_collection3d(collection)
    ax.set_xlim(-90, 90); ax.set_ylim(-59, 59); ax.set_zlim(-8, 8)
    ax.set_box_aspect((180, 118, 16), zoom=1.45)
    ax.set_proj_type("persp", focal_length=1.2)
    ax.view_init(elev=43, azim=-62, roll=0)
    ax.set_axis_off()

    # Dimension construction lines are annotations outside the actual mesh.
    dim_color = "#5b6d65"
    width = verified["world_bounds"]["size_m"][0]*1000
    height = verified["world_bounds"]["size_m"][2]*1000
    left, right = -width/2, width/2
    front, back = -height/2, height/2
    ax.plot([left, right], [front-5, front-5], [-1, -1], color=dim_color, linewidth=.8)
    for x in (left, right):
        ax.plot([x, x], [front-7, front-2], [-1, -1], color=dim_color, linewidth=.8)
    ax.text(0, front-9, -1, "165 mm", color=dim_color, fontsize=11, ha="center", va="top")
    ax.plot([right+5, right+5], [front, back], [-1, -1], color=dim_color, linewidth=.8)
    for y in (front, back):
        ax.plot([right+2, right+7], [y, y], [-1, -1], color=dim_color, linewidth=.8)
    ax.text(right+9, 0, -1, "100 mm", color=dim_color, fontsize=11, ha="left")

    for line in ax.lines:
        line.set_clip_on(False)

    fig.text(.055, .935, "CRAWLER / V1 CARRIER", fontsize=27, color="#183a2e", weight="bold", family="sans-serif")
    fig.text(.056, .894, "Native KiCad geometry  ·  inspection view with translucent soldermask", fontsize=13, color="#536b60")
    fig.text(.056, .088, "165 × 100 mm    /    2 copper layers    /    actual 75,123-triangle CAD export", fontsize=12, color="#294d3c", weight="normal")
    fig.text(.056, .057, "Connector integration prototype. ESP32, GNSS, Raspberry Pi, power switching and motor interlocks remain off board.", fontsize=11, color="#536b60")
    fig.text(.056, .031, "Scientific 3D rendition. Mask opacity reduced to 35% for routing visibility. No assembled components. Not fabrication ready.", fontsize=10, color="#536b60")
    output = BASE / "carrier-3d.png"
    fig.savefig(output, dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)
    metadata = {
        "source_glb": "pcb/carrier.glb", "source_glb_sha256": hashlib.sha256(data).hexdigest(),
        "native_pcb_sha256": hashlib.sha256((BASE / "crawler-carrier.kicad_pcb").read_bytes()).hexdigest(),
        "rendered_image": "pcb/carrier-3d.png", "rendered_image_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "renderer": "Matplotlib Poly3DCollection with actual-height CAD layer ordering", "renderer_version": matplotlib.__version__,
        "image_size_px": [1600, 1000], "triangle_count": len(triangles),
        "glb_world_bounds_m": verified["world_bounds"], "native_material_count": len(materials),
        "materials": doc["materials"],
        "model_transform": "subtract GLB world center; rotate XYZ to X,-Z,Y; multiply by1000 for millimetres; no thickness exaggeration",
        "camera": {"projection": "perspective", "elevation_deg": 43, "azimuth_deg": -62, "roll_deg": 0, "focal_length": 1.2, "box_aspect_mm": [180, 118, 16], "zoom": 1.45},
        "lighting": {"model": "ambient plus absolute diffuse face-normal cue", "ambient": .67, "diffuse": .33, "direction_plot_xyz": light.tolist()},
        "annotations": "dimension lines and editorial text outside actual board mesh",
        "assembled_component_meshes_added": False,
        "display_overrides": {"soldermask_material_indices": [3, 4], "soldermask_display_opacity": .35, "reason": "inspection view reveals real routing beneath native mask surfaces"},
        "limitations": ["scientific rendition, not photograph or physically based renderer", "Matplotlib painter sorting can differ from per-pixel depth for translucent soldermask", "native material base colours retained; mask display opacity35%; metallic/roughness BRDF is not simulated", "connector-only carrier; active modules remain off board; not fabrication ready"]}
    (BASE / "poster-metadata.json").write_text(json.dumps(metadata, indent=2)+"\n")
    print(json.dumps({"image": str(output), "triangles": len(triangles), "size_bytes": output.stat().st_size}, indent=2))


if __name__ == "__main__":
    render()

"""Derive the 069 replay inputs and a to-scale elevation from retained native observations."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import platform
import re
from xml.etree import ElementTree

OUT = Path(__file__).resolve().parent
STAGE = OUT.parent
RAW = STAGE / "attempt01"
REPO = "https://github.com/pwdel/autonomous-crawler-lab"
FOLDER = "research/evidence/mechanical-pcb8-topology-069"
OWNERS = {"P": "band-0-entire-tray-intersection", "O": "band-0-oracle"}
FIXED = {
    "attempt01/result-index.json": "51ec2c312fbcdbcd69d453549692f857d23fbd16641389fd13dfd3707f8a1c9b",
    "attempt01/manifest.json": "18258a7098f1b8fc811f0d7315d026f5f3ece8fa32ac10f5611feeda9e0dad9b",
    "attempt01/verified-terminal.json": "985d66f346a10c0adf333a6cf0cadae2f31c2b69816f36e33eb57c2f7188ff6c",
    "preregistration/protocol-v2.json": "581cee822482c60481e426cbd092fda8f6d11910a0d1eef1789e6749d5003118",
    "analysis/seam-incidence.json": "8d11a5cb3c9204772bf5bf6cfe19b4a2519e54b3f54533aa8b767b81b674562a",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def receipt(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def pointer(value):
    return value.replace("~", "~0").replace("/", "~1")


def ref(path, field=""):
    return {"path": path, "pointer": field}


def load_records():
    records, sources = {}, {}
    for path, digest in FIXED.items():
        raw = (STAGE / path).read_bytes()
        sources[path] = receipt(raw)
        check(sources[path]["sha256"] == digest, path)
        records[path] = json.loads(raw)
    index = records["attempt01/result-index.json"]
    terminal = records["attempt01/verified-terminal.json"]
    check(len(index["files"]) == terminal["all_index_files_verified"] == 11, "incomplete index")
    expanded_records = {r["path"]: r for r in terminal["expanded_reports"]}
    check(len(expanded_records) == 4, "missing expanded source receipts")
    for row in index["files"]:
        name = row["path"]
        check(Path(name).name == name, "invalid member name")
        path = "attempt01/" + name
        raw = (STAGE / path).read_bytes()
        observed = sources[path] = receipt(raw)
        check(all(row[key] == observed[key] for key in observed), name)
        if name.endswith(".gz"):
            expanded = gzip.decompress(raw)
            er = receipt(expanded)
            check((er["sha256"], er["bytes"]) ==
                  (expanded_records[name]["expanded_sha256"], expanded_records[name]["expanded_bytes"]), path)
            observed.update(expanded_sha256=er["sha256"], expanded_bytes=er["bytes"])
            records[path] = json.loads(expanded)
    return records, sources


def derive(raw_commit):
    records, sources = load_records()
    manifest = records["attempt01/manifest.json"]
    terminal = records["attempt01/verified-terminal.json"]
    audit = records["analysis/seam-incidence.json"]
    check(manifest["status"] == "failed" and manifest["error"] == audit["result"]
          and not manifest["body_operations"] and not manifest["qualified_controls"]
          and manifest["historical_first_vertex_xyz_mm"] is None
          and manifest["historical_boolean_ancestry"] is None, "unexpected failure boundary")
    check(int(manifest["provenance"]["github_run_id"]) == terminal["run"] == audit["run"]
          and manifest["provenance"]["head_commit"] == terminal["marker"] == audit["marker"]
          and manifest["provenance"]["source_commit"] == terminal["source"] == audit["source"],
          "inconsistent run provenance")
    doc = {"run": terminal["run"], "job": terminal["job"], "native_source": terminal["source"],
           "marker": terminal["marker"], "raw_commit": raw_commit, "status": manifest["status"],
           "error": manifest["error"], "owners": {}, "vertices": [], "edges": [],
           "runtime": terminal["runtime"], "execution": terminal["phases"]["execution"],
           "continuity_qualified": manifest["continuity_qualified"],
           "historical_interpretation": manifest["historical_interpretation"],
           "historical_first_vertex_xyz_mm": None, "historical_boolean_ancestry": None,
           "body_operations": manifest["body_operations"], "qualified_controls": manifest["qualified_controls"],
           "eligible_final_verdict": manifest["eligible_final_verdict"], "sources": sources,
           "terminal_sources": [ref("attempt01/manifest.json", "/" + field) for field in
                                ("error", "status", "readback", "body_operations", "qualified_controls",
                                 "historical_first_vertex_xyz_mm", "historical_boolean_ancestry",
                                 "historical_interpretation", "continuity_qualified", "eligible_final_verdict")],
           "runtime_source": ref("attempt01/verified-terminal.json", "/runtime"),
           "execution_source": ref("attempt01/verified-terminal.json", "/phases/execution"),
           "run_source": ref("attempt01/manifest.json", "/provenance"),
           "job_source": ref("attempt01/verified-terminal.json", "/job")}
    for role, name in OWNERS.items():
        path = f"attempt01/{name}-census.json.gz"
        readpath = f"attempt01/{name}-readback.json.gz"
        c, r = records[path], records[readpath]
        counts = dict(Counter(node["shape_type"] for node in c["occurrences"]))
        check(counts == r["readback"]["state"]["shape_counts"] and not c["errors"]
              and c["before"] == c["after"] == r["readback"]
              and c["before"]["state"]["observation_stable"] is True, "invalid owned census")
        check(r["proof"] == manifest["readback"][name] and r["proof"]["historically_comparable"]
              and r["proof"]["strict_properties"], "readback proof differs")
        verts = {k: v for k, v in c["vertices"].items() if 138. + 1e-6 < v[2] < 141.1 - 1e-6}
        doc["owners"][role] = {"census": path, "readback": readpath, "proof": r["proof"],
                               "stable": c["before"] == c["after"], "counts": counts,
                               "edge_groups": len(c["edges"]), "vertex_groups": len(c["vertices"]),
                               "interior_vertex_groups": list(verts),
                               "sources": [ref(path, "/" + k) for k in
                                           ("occurrences", "edges", "vertices", "errors", "before", "after")]
                                          + [ref(readpath, "/proof"), ref(readpath, "/readback/state/shape_counts")]}
        if role == "O":
            check(not verts, "unexpected oracle interior vertices")
            continue
        check(verts == audit["internal_vertices_mm"], "interior vertices disagree")
        matches = set()
        for key, e in c["edges"].items():
            if not set(e["endpoints"]) <= verts.keys():
                continue
            faces = []
            for i, f in enumerate(c["faces"]):
                for j, use in enumerate(f["edge_uses"]):
                    if use["edge"] == key:
                        fields = ("id", "path", "outward_normal", "plane_offset_mm", "z_span_mm",
                                  "outer_loop_xyz_mm", "inner_loops_xyz_mm", "surface_type")
                        faces.append({**{k: f[k] for k in fields}, "direction": use["direction"],
                                      "use": ref(path, f"/faces/{i}/edge_uses/{j}"),
                                      "source": ref(path, f"/faces/{i}")})
            check(len(faces) == 2 and all(not f["inner_loops_xyz_mm"] for f in faces),
                  "unexpected face membership or interior loop")
            spans = sorted(f["z_span_mm"] for f in faces)
            residual = abs(spans[1][0] - 141.)
            predicates = {"distinct_faces": faces[0]["id"] != faces[1]["id"],
                          "shared_signed_edge": faces[0]["direction"] == -faces[1]["direction"],
                          "same_signed_plane": faces[0]["outward_normal"] == faces[1]["outward_normal"]
                          and abs(faces[0]["plane_offset_mm"] - faces[1]["plane_offset_mm"]) <= 1e-6,
                          "positive_line": e["curve_type"] == "GeomAbs_Line" and e["length_mm"] > 0,
                          "starts_below": spans[0][0] < 141. - 1e-6,
                          "lower_ends_at_datum": abs(spans[0][1] - 141.) <= 1e-6,
                          "upper_starts_at_datum": residual <= 1e-6, "upper_ends_above": spans[1][1] > 141. + 1e-6}
            check(not e["degenerated"] and all(f["surface_type"] == "GeomAbs_Plane" for f in faces)
                  and predicates == audit["edge_candidates"][key]["frozen_predicates"]
                  and audit["edge_candidates"][key]["upper_start_residual_mm"] == residual, key)
            if all(predicates.values()):
                matches.update(e["endpoints"])
            doc["edges"].append({"id": key, "owner": role, "endpoints": e["endpoints"],
                                 "xyz_mm": e["curve_endpoints_mm"], "length_mm": e["length_mm"],
                                 "faces": faces, "conditions": predicates, "matches": all(predicates.values()),
                                 "upper_start_residual_mm": residual, "source": ref(path, "/edges/" + pointer(key)),
                                 "predicate_source": ref("analysis/seam-incidence.json", "/edge_candidates/" + pointer(key))})
        check(matches == set(audit["matched"]) and verts.keys() - matches == set(audit["unmatched"]), "matches")
        doc["vertices"] = [{"id": k, "xyz_mm": v, "matched": k in matches,
                            "source": ref(path, "/vertices/" + pointer(k))} for k, v in verts.items()]
    doc["edges"].sort(key=lambda e: e["id"])
    check([e["id"] for e in doc["edges"]] == ["P/TopAbs_EDGE/5", "P/TopAbs_EDGE/6"], "unexpected candidates")
    doc["raw_proof"] = {"path": doc["owners"]["P"]["census"], **sources[doc["owners"]["P"]["census"]]}
    doc.update(stage=STAGE.name, native_run=doc["run"], native_job=doc["job"],
               raw_base_url=f"{REPO}/blob/{raw_commit}/{FOLDER}/",
               threshold_source=ref("preregistration/protocol-v2.json", "/reviewed_protocol_v2/numerics/axial_distance_max_mm"),
               predicate_code_url=f"{REPO}/blob/{doc['native_source']}/experiments/mechanical_r2_pcb8_topology_069.py#L646-L655")
    check(records["preregistration/protocol-v2.json"]["reviewed_protocol_v2"]["numerics"]["axial_distance_max_mm"] == 1e-6, "unexpected axial threshold")
    raw_files = [(doc["raw_proof"]["path"], "Clip occurrence census (gzip)"),
                 ("attempt01/manifest.json", "Original native manifest"),
                 ("attempt01/result-index.json", "Hosted result index")]
    doc["raw_sources"] = [{"label": label, "href": "../" + path, "bytes": sources[path]["bytes"],
                           "sha256": sources[path]["sha256"]} for path, label in raw_files]
    rows = []
    scopes = {}
    def row(unit, state, finding, owner, edge, refs):
        rows.append({"unit": unit, "state": state, "finding": finding})
        scopes[unit] = {"owner": owner, "edge": edge, "sources": refs}
    for role, title in (("P","Clip readback"),("O","Oracle readback")):
        info = doc["owners"][role]
        row(title, "Passed", f"Exact archive readback and strict properties passed. Stable census: "
            f"{info['counts']['TopAbs_FACE']} faces, {info['counts']['TopAbs_EDGE']} coedge uses, "
            f"{info['counts']['TopAbs_VERTEX']} vertex occurrences; {len(info['interior_vertex_groups'])} interior vertex groups.",
            role, None, info["sources"])
    e5, e6 = doc["edges"]
    row("Failed E5 criterion", "Failed", f"Face 0 reaches Z = 138 mm elsewhere on the X = 22 mm wall. "
        f"Whole-face start residual {e5['upper_start_residual_mm']:g} mm exceeds 0.000001 mm. V5 remained unmatched.",
        "P", "E5", [e5["source"], e5["predicate_source"], *(f["source"] for f in e5["faces"])])
    row("E6 edge criterion", "Met", f"On Y = 193.25 mm, faces 6 and 1 meet at Z = 141 mm. E6 matched V0 and V6. "
        f"Whole-face start residual {e6['upper_start_residual_mm']:g} mm.", "P", "E6",
        [e6["source"], e6["predicate_source"], *(f["source"] for f in e6["faces"])])
    row("Seam classifier", "Failed", "The clip has three interior vertex groups. V0 and V6 matched; V5 did not. "
        "The native run stopped here.", "P", None, [ref("attempt01/manifest.json","/error"),
        ref("analysis/seam-incidence.json","/unmatched")])
    row("Parent, leaf and cap checks", "Unreached", "No body operations or qualified native cap controls were recorded. "
        "The fixed leaves, cap coverage and continuity remain unverified.", None, None,
        [ref("attempt01/manifest.json","/body_operations"), ref("attempt01/manifest.json","/qualified_controls"),
         ref("attempt01/manifest.json","/continuity_qualified")])
    row("Historical origin", "Inconclusive", "The retained 069 XYZ observations do not identify the first historical vertex "
        "or its originating Boolean operation.", None, None, [ref("attempt01/manifest.json","/historical_first_vertex_xyz_mm"),
        ref("attempt01/manifest.json","/historical_boolean_ancestry")])
    doc.update(rows=rows, row_evidence=scopes)
    return doc

def diagram(doc):
    e5, e6 = doc["edges"]
    faces = e5["faces"]
    points = [p for f in faces for p in f["outer_loop_xyz_mm"]]
    x_plane = points[0][0]
    check(all(p[0] == x_plane for p in points), "projection is not on one x plane")
    ymin = min(p[1] for p in points)
    zmin = min(p[2] for p in points)
    def pos(p):
        return 92 + (p[1] - ymin) * 72., 465 - (p[2] - zmin) * 72.
    def poly(f):
        pts = " ".join(f"{x:.3f},{y:.3f}" for x, y in map(pos, f["outer_loop_xyz_mm"]))
        fill = "#cde2ec" if f["id"].endswith(".0") else "#f8deb0"
        return f'<polygon points="{pts}" fill="{fill}" stroke="#183e50" stroke-width="2"/>'
    def line(x, y, endx, endy, attr):
        return f'<line x1="{x:g}" y1="{y:g}" x2="{endx:g}" y2="{endy:g}" {attr}/>'
    def label(x, y, s, size=16, attr=""):
        return f'<text x="{x:g}" y="{y:g}" font-size="{size}" {attr}>{escape(str(s))}</text>'
    a, b = [pos(p) for p in e5["xyz_mm"]]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1140 700" width="1140" height="700" role="img" aria-labelledby="title description">',
             '<title id="title">PCB8 topology 069. One retained vertex missed the seam criterion.</title>',
             '<desc id="description">Measured Y–Z outlines of clip faces 0 and 5 at X=22 mm. Edge 5 ends at unmatched vertex 5. The incident L-shaped face also descends to 138 mm. Edge 6, in a different plane, matched the other two vertices. Leaf and cap checks were unreached.</desc>',
             '<rect width="1140" height="700" fill="#faf9f5"/>',
             '<g font-family="system-ui, sans-serif" fill="#153542">',
             label(40, 42, "MECHANICAL R2  /  PCB8 TOPOLOGY 069", 14, 'letter-spacing="1.4" font-weight="700"'),
             label(40, 87, "One of three seam vertices was unmatched", 36, 'font-weight="700"'),
             label(40, 123, "The classifier required each candidate to belong to an edge whose two whole-face Z spans meet at 141 mm.", 17),
             line(40, 148, 1100, 148, 'stroke="#bec9cb"'),
             label(40, 182, f"Clip wall at X = {x_plane:g} mm", 22, 'font-weight="700"'),
             label(40, 208, "Installed Y–Z elevation · equal axis scale · measured outer trim loops", 15),
             label(729, 182, "Edge-level findings", 22, 'font-weight="700"')]
    for z in (138, 139, 140, 141):
        _, y = pos([x_plane, ymin, z])
        parts += [line(86, y, 92, y, 'stroke="#435a61"'),
                  label(77, y+5, z, 13, 'text-anchor="end"')]
    for f in faces:
        parts.append(poly(f))
    parts += [line(*a, *b, 'stroke="#ac3a19" stroke-width="4"'),
              label(370, 398, "Face 0", 20, 'font-weight="700"'),
              label(370, 423, "Whole-face Z 138–141.1 mm", 15),
              label(128, 382, "Face 5", 15, 'text-anchor="middle" font-weight="700"'),
              label(29, 348, "Z (mm)", 13, 'transform="rotate(-90 29 348)"'),
              label(386, 514, "Y (mm)", 15, 'text-anchor="middle"')]
    for yval in (ymin, ymin+1, ymin+4, ymin+8):
        x, y = pos([x_plane, yval, zmin])
        parts += [line(x, y+2, x, y+8, 'stroke="#435a61"'), label(x, y+26, f"{yval:g}", 13, 'text-anchor="middle"')]
    for k, (x, y) in enumerate((a, b)):
        name = "V" + e5["endpoints"][k].split("/")[-1]
        parts += [f'<circle cx="{x:g}" cy="{y:g}" r="4.5" fill="#ac3a19" stroke="#fff"/>',
                  line(x, y-6, x, y-17, 'stroke="#ac3a19"'),
                  label(x, y-22, name, 14, 'text-anchor="middle" font-weight="700" fill="#902f15"')]
    parts += [label(727, 218, "E5  ·  upper-face start missed", 20, 'font-weight="700" fill="#902f15"'),
              label(727, 248, f"Length {e5['length_mm']:g} mm  ·  V0 → V5  ·  wall X = 22", 15),
              label(727, 276, "Face 0 lies above E5 along the 1 mm edge,", 15),
              label(727, 299, "then descends to 138 mm beyond V5.", 15),
              label(727, 328, f"Residual {e5['upper_start_residual_mm']:g} mm   /   limit 0.000001 mm", 16, 'font-weight="700"'),
              line(727, 348, 1096, 348, 'stroke="#bec9cb"'),
              label(727, 380, "E6  ·  edge criterion met", 20, 'font-weight="700" fill="#17634e"'),
              label(727, 409, f"Length {e6['length_mm']:g} mm  ·  V0 → V6  ·  wall Y = 193.25", 15),
              label(727, 436, "Faces 6 and 1 meet at Z = 141 mm.", 15),
              label(727, 462, "V6 lies at X = 26.1 mm, outside this elevation.", 15),
              line(40, 541, 1100, 541, 'stroke="#bec9cb"'),
              label(40, 575, "Native result", 17, 'font-weight="700"'),
              label(196, 575, "FAILED at seam classification. Both archived bodies passed readback; both restored censuses were stable.", 16),
              label(40, 609, "Unreached", 17, 'font-weight="700"'),
              label(196, 609, "Whole-parent differences, fixed leaves, four native cap controls and actual cap coverage.", 16),
              label(40, 643, "Scope", 17, 'font-weight="700"'),
              label(196, 643, "069 readback coordinates only. Historical first-vertex XYZ and Boolean ancestry remain unknown.", 16),
              label(40, 679, f"Native run {doc['run']}   ·   Clip census {doc['raw_proof']['sha256'][:16]}…   ·   Dimensions in millimetres", 13, 'fill="#475f68"'),
              '</g></svg>']
    return ("\n".join(parts) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-commit", required=True)
    args = parser.parse_args()
    check(args.raw_commit == "2954d370abeae7818fa3ea62092cc6dc867d9928", "unexpected raw publication")
    doc = derive(args.raw_commit)
    data, svg = encoded(doc), diagram(doc)
    ElementTree.fromstring(svg)
    html = (OUT / "replay.html").read_text()
    html, substitutions = re.subn(r'const DATA_SHA = "[a-f0-9]{64}";',
                                  f'const DATA_SHA = "{receipt(data)["sha256"]}";', html)
    check(substitutions == 1, "replay data hash binding")
    outputs = {"data.json": data, "summary.svg": svg, "replay.html": html.encode()}
    provenance = {"experiment": STAGE.name, "native_run": doc["run"], "native_job": doc["job"],
                  "native_source_commit": doc["native_source"], "native_marker_commit": doc["marker"],
                  "repository": REPO, "raw_publication_commit": args.raw_commit,
                  "raw_source_tree_url": f"{REPO}/tree/{args.raw_commit}/{FOLDER}",
                  "source_paths_relative_to": FOLDER, "inputs": doc["sources"],
                  "generator": {"path": FOLDER + "/visualization/derive.py", **receipt(Path(__file__).read_bytes()),
                                "python": platform.python_version(), "implementation": platform.python_implementation(),
                                "command": f"python3 {FOLDER}/visualization/derive.py --raw-commit {args.raw_commit}"},
                  "svg": "Standard-library vector derivation in installed Y and Z at 72 SVG user units/mm on each axis.",
                  "outputs": {name: receipt(blob) for name, blob in outputs.items()},
                  "replay": {"path": "replay.html", **receipt(outputs["replay.html"])},
                  "capture": None}
    outputs["provenance.json"] = encoded(provenance)
    for name, blob in outputs.items():
        (OUT / name).write_bytes(blob)


if __name__ == "__main__":
    main()

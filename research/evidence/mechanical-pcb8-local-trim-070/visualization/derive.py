#!/usr/bin/env python3
"""Derive the 070 replay from its published raw bytes, with no native imports."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import gzip
import io
import json
import platform
import struct
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
STAGE = "mechanical-pcb8-local-trim-070"
RAW = HERE.parent / "attempt01"
REPO = "https://github.com/pwdel/autonomous-crawler-lab"
COMMIT = "9e58ecc18aa3e9343e44ec21579bdc3746e5b613"
TREE = "470f06ab0bffa9138c1bda5a6e3e5122b4b3052b"
BASE = f"{REPO}/blob/{COMMIT}/research/evidence/{STAGE}/"
PREFIX = "_temp/mechanical-r2-dispatch/stage/native-pcb8-local-trim070-attempt01/"
PINS = {
    "provider-stage.zip": (611835, "c4f7084af459d18c6c00598eafde0542948def633693f461c3d578581a0a1c4a"),
    "attempted-manifest.json.gz": (47775, "4aab7a1d26886ce8cb11a9528a702addddf0a178a1510e2c9f751b1511ef4760"),
    "manifest.json": (447, "9f37eeaaf3b206f5272cd7d63a954c581c8d13d64f2bc427de10e632b91a51fc"),
    "result-index.json": (58890, "f432dc4b4dae0657a37da89b572fcb10696eefaf200e283cc54f1e695c2d57d4"),
}
ACQUISITION_SHA = "0483db61c6a907ad0450e118cf9ec14bbbee900177ca54828a09d3df19acfc45"
LABELS = ("Attempted scientific manifest (gzip)", "Final terminal manifest", "Hosted result index")


def digest(raw):
    return sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raw_file(name, expected_size=None, expected_digest=None):
    path = RAW / name
    size = path.stat().st_size
    require(size <= 700_000 and (expected_size is None or size == expected_size), name)
    raw = path.read_bytes()
    require(digest(raw) == expected_digest, name)
    return raw


def unpack(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        data = stream.read(600_001)
    require(len(data) <= 600_000, "Oversize observation")
    return data


def vector(rows):
    return tuple(Fraction(*r) for r in rows)


def native(record):
    value = struct.unpack(">d", bytes.fromhex(record["bits"]))[0]
    exact = Fraction(value)
    require(value.hex() == record["hex"] and exact == Fraction(*record["ratio"]), "Scalar mismatch")
    return exact


def pointer_token(value):
    return value.replace("~", "~0").replace("/", "~1")


def collect():
    pinned = {name: raw_file(name, *pin) for name, pin in PINS.items()}
    acquisition = json.loads(raw_file("acquisition.json", expected_digest=ACQUISITION_SHA))
    info, = [a for a in acquisition["artifacts"] if a["kind"] == "stage"]
    acquired = {m["path"]: m for m in info["members"]}
    index = json.loads(pinned["result-index.json"])
    indexed = {r["path"]: r for r in index["files"]}
    require(len(indexed) == len(index["files"]) == len(acquired) == len(info["members"]) == 347,
            "Incomplete or duplicate roster")
    member_meta = {}
    archive = ZipFile(io.BytesIO(pinned["provider-stage.zip"]))
    entries = archive.infolist()
    require(len(entries) == 347 and set(archive.namelist()) == set(acquired) == {PREFIX+k for k in indexed},
            "ZIP membership differs")
    for entry in entries:
        row = indexed[entry.filename[len(PREFIX):]]
        require(entry.file_size == row["bytes"] == acquired[entry.filename]["bytes"]
                and row["sha256"] == acquired[entry.filename]["sha256"], "Source index mismatch")

    def observation(name):
        member = PREFIX + name
        raw = archive.read(member)  # zipfile verifies the original member CRC.
        require(len(raw) == indexed[name]["bytes"] and digest(raw) == indexed[name]["sha256"], name)
        if name in pinned:
            require(raw == pinned[name], "Loose mirror differs from ZIP")
        expanded = unpack(raw) if name.endswith(".gz") else raw
        member_meta[name] = dict(path="attempt01/provider-stage.zip", member=member, bytes=len(raw),
                                 sha256=digest(raw), expanded_bytes=len(expanded), expanded_sha256=digest(expanded))
        return json.loads(expanded)

    def source(name, pointer):
        return {**member_meta[name], "pointer": pointer}

    attempt = observation("attempted-manifest.json.gz")
    final = observation("manifest.json")
    rows, evidence = [], {}
    def add(unit, state, finding, fields):
        rows.append(dict(unit=unit, state=state, finding=finding))
        evidence[unit] = fields

    controls = ("stepped", "notch", "overlap", "off-plane", "reversed")
    require(tuple(attempt["qualified_controls"]) == controls and attempt["qualified_edges"] == []
            and not attempt["eligible_final_verdict"] and not attempt["local_trim_qualified"], "Terminal scope")
    for name in controls:
        file = name + "-outcome.json.gz"
        result = observation(file)
        require(result["qualified"], name)
        if name == "stepped":
            require(result["strip_qualified"] and result["native_query_count"] == 4, name)
            finding = "Both local strips qualified on the stepped control; four native seed classifications."
            key = "/strip_qualified"
        elif name in ("notch", "overlap"):
            expected = ["OUT","OUT"] if name == "notch" else ["IN","IN"]
            require(result["substrip_witness_states"] == expected and not result["strip_qualified"], name)
            finding = ("The off-center notch" if name == "notch" else "The wraparound arm")
            finding += " produced " + "/".join(expected) + f" at the discriminator. {len(result['crossing_segments'])} crossing records."
            key = "/substrip_witness_states"
        else:
            codes = {"off-plane":["offset-support","different-shared-edge"],
                     "reversed":["opposite-normal","same-directed-use"]}[name]
            require(result["rejection_codes"] == codes and result["native_query_count"] == 0, name)
            finding = ("Offset support and distinct edges were detected." if name=="off-plane" else
                       "The flipped upper face had the opposite normal and the same directed edge use.")
            key = "/rejection_codes"
        fields = [source(file,ptr) for ptr in dict.fromkeys(("/qualified",key,"/native_query_count","/crossing_segments")
                  if name in ("stepped","notch","overlap") else ("/qualified",key,"/native_query_count"))]
        add(name.capitalize()+" control", "Qualified", finding, fields)

    e5 = observation("E5-strip-intersections.json.gz")
    require(len(e5["checks"]) == 20 and not e5["crossings"], "E5 strip records")
    e5refs = [source("E5-strip-intersections.json.gz","/checks"), source("E5-strip-intersections.json.gz","/crossings")]
    states = []
    for side in ("lower","upper"):
        for cell in ("lower","upper"):
            name = f"E5-{side}-{cell}-seed.json.gz"
            r = observation(name)
            states.append(r["observation"]["state"])
            e5refs.append(source(name,"/observation/state"))
    require(states == ["IN","OUT","OUT","IN"], "Unexpected E5 states")
    e5refs.append(source("attempted-manifest.json.gz","/qualified_edges"))
    add("E5 local strips","Partial","20 segment/strip checks, zero crossings. Lower-face seeds IN/OUT; upper-face seeds OUT/IN. No project-edge verdict.",e5refs)

    face_file = "P-043-face.json.gz"
    face = observation(face_file)["face"]
    affine_name = "E6.upper-affine.json.gz"
    affine = observation(affine_name)
    require(affine["face"] == face["path"] == "P/face/0.0.1", "Wrong E6 face")
    origin, u_axis, v_axis = [tuple(map(native,face["chart"][k])) for k in ("origin","u_axis","v_axis")]
    require(origin==(22,Fraction(773,4),141) and u_axis==(0,0,1) and v_axis==(1,0,0), "Unexpected wall chart")
    edges, faults = [], []
    for e in face["coedges"]:
        proof = affine["coedges"][e["path"]]
        a,b = (vector(proof[k]) for k in ("start_uv","end_uv"))
        c = e["curve2d"]
        loc, direction = [tuple(map(native,c[k])) for k in ("origin","direction")]
        ends = [tuple(x+t*d for x,d in zip(loc,direction)) for t in map(native,c["directed_bounds"])]
        require(ends == [a,b], "Affine receipt disagrees with raw pcurve")
        edges.append((e,a,b))
    for (e,a,b),(n,na,nb) in zip(edges,edges[1:]+edges[:1]):
        if b != na:
            require(e["vertices"][1]["identity"]==n["vertices"][0]["identity"], "Vertex identity differs")
            faults.append((e,n,b,na))
    require(len(faults)==1 and len(edges)==4, "Unexpected E6 boundary")
    e,n,b,na=faults[0]
    delta=b[0]-na[0]
    require(e["identity"]=="P/TopAbs_EDGE/7" and n["identity"]=="P/TopAbs_EDGE/8"
            and delta==Fraction(13,2**50) and b[1]==na[1], "Unexpected retained UV join")
    dr = [source(affine_name,"/coedges/"+pointer_token(z["path"])+"/"+field)
          for z,field in ((e,"end_uv"),(n,"start_uv"))]
    for name, edge, idx in (("P-038-coedge.json.gz",e,0),("P-040-coedge.json.gz",n,1)):
        require(observation(name)["coedge"]==edge, "Linked coedge mismatch")
        dr.append(source(name,"/coedge/curve2d/values/"+str(idx)))
    dr.extend([source(face_file,"/face/chart"),source("attempted-manifest.json.gz","/error")])
    require(attempt["error"]=="ValueError: Exact UV wire closure failed" and
            "P-outcome.json.gz" not in indexed and "E6-strip-intersections.json.gz" not in indexed
            and not any(name.startswith("E6-") and "seed" in name for name in indexed), "Gate evidence differs")
    dr.append(dict(path="attempt01/result-index.json",bytes=PINS["result-index.json"][0],sha256=PINS["result-index.json"][1],pointer="/files"))
    add("E6 exact UV closure","Failed","At V7, E7 ends 13/2⁵⁰ mm above the start of E8 in the face chart. E6 strip and seed checks were unreached.",dr)
    require(final["error"]=="Manifest overflow" and final["attempted_bytes"]==len(unpack(pinned["attempted-manifest.json.gz"]))
            and final["attempted_sha256"]==member_meta["attempted-manifest.json.gz"]["expanded_sha256"],"Overflow linkage")
    add("Terminal manifest","Overflow",f"The {final['attempted_bytes']:,}-byte scientific manifest exceeded the 131,072-byte reserve. The 447-byte final manifest points to the retained attempt.",
        [source("manifest.json","/attempted_bytes"),source("manifest.json","/attempted_manifest"),source("attempted-manifest.json.gz","/error"),
         dict(path="preregistration/protocol-v3.json",pointer="/admission/terminal_reserve_KiB",sha256="6b3d14f08cb35c31948ddadfce1f9c3b04c2cbbf7edca6131d91804209b1cc40")])
    protocol = (HERE.parent / "preregistration/protocol-v3.json").read_bytes()
    require(digest(protocol) == "6b3d14f08cb35c31948ddadfce1f9c3b04c2cbbf7edca6131d91804209b1cc40"
            and json.loads(protocol)["admission"]["terminal_reserve_KiB"] == 128, "Terminal reserve source")
    raw_sources = [dict(label=label,href="../attempt01/"+k,bytes=PINS[k][0],sha256=PINS[k][1])
                   for k,label in zip(("attempted-manifest.json.gz","manifest.json","result-index.json"),LABELS)]
    archive.close()
    return dict(stage=STAGE,native_run=int(index["run_id"]),native_job=147038601642,native_source=index["source_commit"],
                marker=index["head"],raw_commit=COMMIT,raw_tree=TREE,raw_base_url=BASE,status="failed",
                local_trim_qualified=attempt["local_trim_qualified"],eligible_final_verdict=attempt["eligible_final_verdict"],
                historical_first_vertex_xyz_mm=attempt["historical_first_vertex_xyz_mm"],historical_boolean_ancestry=attempt["historical_boolean_ancestry"],
                rows=rows,row_evidence=evidence,raw_sources=raw_sources,zip_source=dict(path="attempt01/provider-stage.zip",
                bytes=info["bytes"],sha256=info["sha256"],id=info["id"],indexed_members=len(indexed)),
                E6=dict(face=face["path"],vertex=e["vertices"][1]["identity"],delta_mm=str(delta),
                e7_end_uv_mm=list(map(str,b)),e8_start_uv_mm=list(map(str,na)),segments=[dict(edge=z["identity"],path=z["path"],
                start_x_t_mm=[str(origin[0]+a[1]),str(a[0])],end_x_t_mm=[str(origin[0]+y[1]),str(y[0])]) for z,a,y in edges]),
                E5=dict(checks=len(e5["checks"]),crossings=len(e5["crossings"]),states=states),
                attempted_bytes=final["attempted_bytes"],terminal_bytes=len(pinned["manifest.json"]),qualified_controls=attempt["qualified_controls"],
                qualified_edges=attempt["qualified_edges"],comparison_069=attempt["comparison_069"])

def figure(data):
    """Two scales: the measured wall outline and a displacement ruler at V7."""
    seg = data["E6"]["segments"]
    xmin = min(Fraction(s[k][0]) for s in seg for k in ("start_x_t_mm","end_x_t_mm"))
    xmax = max(Fraction(s[k][0]) for s in seg for k in ("start_x_t_mm","end_x_t_mm"))
    def xy(p):
        x,t = map(Fraction,p)
        return 115 + 340*float((x-xmin)/(xmax-xmin)), 303-1280*float(t)
    paths = []
    for s in seg:
        a,b = xy(s["start_x_t_mm"]),xy(s["end_x_t_mm"])
        paths.append(f'<path d="M{a[0]:.4f} {a[1]:.4f} L{b[0]:.4f} {b[1]:.4f}" stroke="#165e6b" stroke-width="3" fill="none"/>')
    vertex = xy(seg[1]["end_x_t_mm"])
    E8, E7 = 596, 596+20*float(Fraction(data["E6"]["delta_mm"])*2**50)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 500" role="img" aria-labelledby="title desc">
<title id="title">E6 upper face fails exact UV closure at shared vertex V7</title>
<desc id="desc">Native geometry from run {data['native_run']}. Both endpoint surface values round to the same world coordinates. In exact face coordinates E7 ends 13 units of 2 to the minus 50 millimetres above E8. Five controls qualified; E5 had four measured seeds; no project edges qualified.</desc>
<style>text{{font-family:system-ui,sans-serif;fill:#1a3441}}.tag{{font-size:14px;letter-spacing:1px;font-weight:700;fill:#09665d}}.head{{font-size:29px;font-weight:700}}.sub{{font-size:15px;fill:#344f5b}}.h2{{font-size:19px;font-weight:700}}.small{{font-size:13px}}.tick{{font-size:13px;fill:#455d68}}.major{{font-size:22px;font-weight:700;fill:#9c391e}}.grid{{stroke:#99afb7;stroke-width:1;stroke-dasharray:4 4}}</style>
<rect width="1000" height="500" fill="#fbfcfa"/><path d="M0 0H1000" stroke="#0b6462" stroke-width="8"/>
<text x="30" y="33" class="tag">PCB8 COUPON · NATIVE EXPERIMENT 070</text>
<text x="30" y="72" class="head">Two UV endpoint values at one shared vertex</text>
<text x="30" y="99" class="sub">The upper E6 ring fails exact closure. Its individual coedges passed bounded 3D corroboration.</text>
<rect x="24" y="121" width="476" height="297" rx="6" fill="white" stroke="#c7d4d5"/>
<text x="43" y="149" class="h2">E6 upper trim in the wall plane</text>
<text x="43" y="170" class="small">t = world Z − 141 mm</text>
<rect x="115" y="239" width="340" height="128" fill="#eaf2ee"/>
<path class="grid" d="M98 239H470 M98 303H470 M98 367H470"/>
<path d="M101 171V371 H465" stroke="#536874" fill="none"/>
<text x="92" y="180" class="tick" text-anchor="end">+0.10</text>
<text x="92" y="243" class="tick" text-anchor="end">+0.05</text>
<text x="92" y="307" class="tick" text-anchor="end">0</text>
<text x="92" y="371" class="tick" text-anchor="end">−0.05</text>
{''.join(paths)}
<circle cx="{vertex[0]:.4f}" cy="{vertex[1]:.4f}" r="5" fill="#a04021"/><text x="420" y="165" class="small">V7</text>
<text x="117" y="390" class="tick" text-anchor="middle">{float(xmin):g}</text><text x="454" y="390" class="tick" text-anchor="middle">{float(xmax):g}</text>
<text x="283" y="390" class="tick" text-anchor="middle">World X (mm)</text>
<text x="131" y="328" class="small">Shaded: registered open strips.</text><text x="131" y="347" class="small">E6 classification was unreached.</text>
<text x="43" y="410" class="small">Y = 193.25 mm. Horizontal and vertical scales differ.</text>
<rect x="513" y="121" width="463" height="297" rx="6" fill="white" stroke="#c7d4d5"/>
<text x="534" y="150" class="h2">Endpoint offset at V7</text>
<text x="534" y="180" class="sub">Displacement along face u (world +Z), relative to E8.</text>
<text x="534" y="213" class="major">13 / 2⁵⁰ mm</text>
<text x="534" y="236" class="small">E7 end minus E8 start ≈ 1.155 × 10⁻¹⁴ mm</text>
<path d="M570 280H913" stroke="#728794" stroke-width="1.5"/>
<path d="M{E8} 268V292" stroke="#165e6b" stroke-width="4"/>
<circle cx="{E7:.1f}" cy="280" r="6" fill="#a04021"/>
<text x="{E8}" y="262" text-anchor="middle" class="small">E8 start</text>
<text x="{E7:.1f}" y="262" text-anchor="middle" class="small">E7 end</text>
<text x="{E8}" y="311" text-anchor="middle" class="tick">0</text>
<text x="{E7:.1f}" y="311" text-anchor="middle" class="tick">13</text><text x="717" y="338" text-anchor="middle" class="small">Offset in units of 2⁻⁵⁰ mm</text>
<text x="534" y="371" class="small">Both native surface endpoints and the owned vertex round</text><text x="534" y="391" class="small">to the same world XYZ. Physical clearance is unmeasured.</text>
<rect x="24" y="431" width="952" height="51" rx="5" fill="#e9eff0"/>
<text x="42" y="452" class="small">{len(data['qualified_controls'])} method controls qualified · E5 had {data['E5']['checks']} strip checks and {len(data['E5']['states'])} seed results · No project edges qualified.</text>
<text x="42" y="472" class="small">Terminal storage: {data['attempted_bytes']:,} bytes exceeded the 131,072-byte manifest reserve. The scientific error was retained.</text>
</svg>'''
    ElementTree.fromstring(svg)
    return (svg+"\n").encode()


HTML = "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n<title>PCB8 local trim · experiment 070</title>\n<style>\n:root{color-scheme:light;font:16px/1.5 system-ui,sans-serif;color:#192d3b;background:#f3f6f6}*{box-sizing:border-box}body{max-width:1080px;margin:0 auto;padding:24px clamp(12px,4vw,50px) 48px}header{border-top:5px solid #155b58;padding-top:12px}a{color:#07586b;text-underline-offset:3px}h1{font-size:clamp(1.65rem,4vw,2.6rem);line-height:1.14;margin:.4em 0 .18em}h2{margin:1.25em 0 .35em;font-size:1.25rem}header p{margin:.35em 0}.frame{background:white;border:1px solid #b6c7c9}figure{margin:.65em 0}img{display:block;width:100%;height:auto}figcaption{padding:.45rem .8rem;font-size:.9rem}.controls{display:flex;align-items:end;gap:.6em;flex-wrap:wrap;margin:.65em 0}label{display:grid;gap:.2em}select,button{font:inherit;background:white;color:#153d48;border:1px solid #66878a;border-radius:4px;padding:.36em .55em}button{cursor:pointer}button:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #96712a}table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:.92rem}td,th{padding:.45em .55em;text-align:left;vertical-align:top;overflow-wrap:anywhere;border-bottom:1px solid #d5dfe0}thead{background:#193b48;color:white}table th:first-child{width:24%}table th:nth-child(2){width:18%}tbody th{font-weight:650}details{padding:.55em 0}summary{cursor:pointer;font-weight:600}code,#proof-status,#pointers{overflow-wrap:anywhere;white-space:normal}li{margin:.35em 0}#sources code{font-size:.78em}#status{font-weight:650;color:#235b49;margin:.45em 0}#proof-status{display:block;margin:.5em 0}@media(max-width:550px){body{padding:12px}table{font-size:.82rem}td,th{padding:.35em .25em}table th:first-child{width:25%}#sources,#pointers{padding-left:1.25rem}}\n</style></head><body>\n<header><a href=\"https://github.com/pwdel/autonomous-crawler-lab/actions/runs/47936545214\">Native run 47936545214</a>\n<h1>PCB8 local trim at the retained wall seam</h1><p>Experiment 070 · Recorded native geometry in millimetres · Failed exact closure</p></header>\n<p id=\"status\" role=\"status\">Checking replay data and source bytes…</p>\n<section id=\"results\" hidden aria-label=\"Verified native observations\"><figure class=\"frame\"><img src=\"summary.svg\" width=\"1000\" height=\"500\" alt=\"E6 upper trim in wall coordinates and a magnified comparison of two distinct UV endpoint values at shared vertex V7.\"><figcaption><a href=\"summary.svg\">Open the full-size figure</a> · Derived from the native E6 face and coedge receipts.</figcaption></figure>\n<h2>Recorded observations</h2><div class=\"controls\"><label>Observation<select id=\"observation\"><option value=\"\">All observations</option></select></label><button type=\"button\" id=\"reset\">Reset</button></div>\n<table><thead><tr><th scope=\"col\">Observation</th><th scope=\"col\">State</th><th scope=\"col\">Finding</th></tr></thead><tbody id=\"rows\"></tbody></table>\n<details><summary>Evidence for the displayed rows</summary><p>Paths following the ZIP link identify members inside the original provider archive. JSON pointers refer to the expanded record.</p><ul id=\"pointers\"></ul></details>\n<h2>Source bytes</h2><ul id=\"sources\"></ul><button type=\"button\" id=\"verify-proof\">Verify original attempted-manifest gzip</button><output id=\"proof-status\" data-state=\"idle\" aria-live=\"polite\">Ready to re-fetch the original gzip.</output>\n<p><a id=\"analysis\">Published closure diagnosis</a> · The earlier 069 classifier failed its whole-face predicate. Vehicle fit and physical clearance remain unqualified.</p></section>\n<script type=\"module\">\nconst id=k=>document.getElementById(k), el=(tag,s)=>{const n=document.createElement(tag);n.textContent=s;return n;};\nasync function get(url){const r=await fetch(url,{cache:'no-store',redirect:'error'});if(!r.ok)throw Error('HTTP '+r.status);return r.arrayBuffer();}\nasync function hash(b){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),c=>c.toString(16).padStart(2,'0')).join('');}\nasync function verify(s){const bytes=await get(s.href),digest=await hash(bytes);if(bytes.byteLength!==s.bytes||digest!==s.sha256)throw Error('Raw evidence integrity mismatch');return {size:bytes.byteLength,digest};}\ntry{\n const payload=await get('data.json');if(await hash(payload)!=='__DATA_SHA__')throw Error('Replay data integrity mismatch');\n const data=JSON.parse(new TextDecoder().decode(payload)), wanted=['../attempt01/attempted-manifest.json.gz','../attempt01/manifest.json','../attempt01/result-index.json'];\n if(data.stage!=='mechanical-pcb8-local-trim-070'||data.native_run!==47936545214||data.eligible_final_verdict!==false||data.rows.length!==8||data.raw_sources.length!==3||!data.raw_sources.every((r,i)=>r.href===wanted[i]))throw Error('Unexpected replay identity');\n for(const s of data.raw_sources){await verify(s);const li=el('li',''),a=el('a',s.label);a.href=s.href;li.append(a,' · SHA-256 ',el('code',s.sha256));id('sources').append(li);}\n id('analysis').href=data.raw_base_url+'analysis/closure-diagnosis.md';\n const select=id('observation');for(const r of data.rows)select.add(new Option(r.unit,r.unit));\n function show(){const rs=data.rows.filter(r=>!select.value||select.value===r.unit);id('rows').replaceChildren();id('pointers').replaceChildren();\n for(const r of rs){const tr=el('tr',''),th=el('th',r.unit);th.scope='row';tr.append(th,el('td',r.state),el('td',r.finding));id('rows').append(tr);\n for(const s of data.row_evidence[r.unit]){const li=el('li',r.unit+' · '),a=el('a',s.member?'Provider stage ZIP':s.path.split('/').at(-1));a.href=data.raw_base_url+s.path;li.append(a,' ',el('code',(s.member||'')+'#'+s.pointer),' · SHA-256 ',el('code',s.sha256));id('pointers').append(li);}}\n id('status').textContent='Verified replay data · '+rs.length+' of '+data.rows.length+' observations';}\n select.addEventListener('change',show);const btn=id('verify-proof'),out=id('proof-status');let serial=0;\n function proof(state,text,item){out.dataset.state=state;delete out.dataset.bytes;delete out.dataset.sha256;if(item){out.dataset.bytes=String(item.size);out.dataset.sha256=item.digest;}out.textContent=text;}\n id('reset').addEventListener('click',()=>{select.value='';show();select.focus();serial++;btn.disabled=false;proof('idle','Ready to re-fetch the original gzip.');});\n btn.addEventListener('click',async()=>{const n=++serial;btn.disabled=true;proof('verifying','Fetching original attempted-manifest gzip…');\n try{const got=await verify(data.raw_sources[0]);if(n===serial)proof('verified','Verified original attempted manifest · '+got.size+' bytes · SHA-256 '+got.digest,got);}\n catch(e){if(n===serial)proof('failed','Proof failed · '+e.message);}finally{if(n===serial)btn.disabled=false;}});\n show();id('results').hidden=false;\n}catch(e){id('status').textContent='Unable to display replay · '+e.message;}\n</script></body></html>\n"


def main():
    data = collect()
    data_bytes = encode(data)
    figure_bytes = figure(data)
    viewer_bytes = HTML.replace("__DATA_SHA__",digest(data_bytes)).encode()
    outputs = {"data.json":data_bytes, "summary.svg":figure_bytes, "replay.html":viewer_bytes}
    provenance = dict(stage=STAGE, native_run=data["native_run"], native_job=data["native_job"],
        producing_source=data["native_source"], dispatch_marker=data["marker"], raw_publication=COMMIT,
        raw_tree=TREE, raw_base_url=BASE, command="python3 research/evidence/"+STAGE+"/visualization/derive.py",
        generator=dict(path="derive.py",sha256=digest(Path(__file__).read_bytes()),python=platform.python_version(),
                       implementation=platform.python_implementation(),dependencies="Python standard library"),
        native_runtime_reference=BASE+"attempt01/toolchain.json", measured_geometry="Replay of native output only",
        verification="Fixed digests for raw mirrors, result index and original provider stage ZIP; unique roster and sizes matched to index and acquisition. Each consumed member verified by CRC, SHA-256 and size. Used native UV scalars and independently checked their agreement with exact affine proof endpoints.",
        fixed_inputs={k:dict(bytes=v[0],sha256=v[1]) for k,v in PINS.items()},
        acquisition_sha256=ACQUISITION_SHA, representative_filter="E6 exact UV closure",
        evidence_catalog="data.json#/row_evidence", assets={k:dict(bytes=len(v),sha256=digest(v)) for k,v in outputs.items()},
        capture=dict(status="pending",browser=None,captured_at=None,display_commit=None,
                     reason="A separate hosted capture must bind the immutable display revision."),
        source_boundary="The plotted wall uses only the four retained upper coedges. Shading indicates the registered bands. The offset ruler magnifies the native UV discrepancy; it is not a physical gap measurement.")
    for name, contents in {**outputs,"provenance.json":encode(provenance)}.items():
        (HERE / name).write_bytes(contents)


if __name__ == "__main__":
    main()

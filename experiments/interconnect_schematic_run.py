"""Export KiCad sheets and reconcile both native pin graphs against the frozen model."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from .interconnect_candidate import BASE,ROOT
from .interconnect_data import validate_model, variant_components
from .interconnect_economics import variant_report
from .interconnect_wiring import physical_rows, native_mates

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n")

def spreadsheet(path,rows,names):
    with path.open("w",newline="") as s:
        writer=csv.DictWriter(s,fieldnames=names)
        writer.writeheader();writer.writerows(rows)

def container(path):
    return "/work/"+str(path.relative_to(ROOT))


def compare_xml(path,parts):
    doc=ET.parse(path)
    refs={c.get("ref") for c in doc.findall("./components/comp")}
    physical={p["reference"] for p in parts if p["pins"]}
    nets={}
    for net in doc.findall("./nets/net"):
        name=net.get("name")
        for node in net.findall("node"):
            nets[node.get("ref"),node.get("pin")]=name
    expected={(p["reference"],pin):v["net"] for p in parts for pin,v in p["pins"].items()}
    differences=[]
    for pair in sorted(set(expected)|set(nets)):
        before=expected.get(pair);after=nets.get(pair)
        if pair not in expected or (before!=after and not(before is None and after and after.startswith("unconnected-"))):
            differences.append({"reference":pair[0],"pin":pair[1],"canonical":before,"native":after})
    return {"expected_references":len(physical),"native_references":len(refs),"missing":sorted(physical-refs),
            "unexpected":sorted(refs-physical),"connected_pins":sum(v is not None for v in expected.values()),
            "intentional_nc_pins":sum(v is None for v in expected.values()),"differences":differences}


def bom_rows(parts):
    return [{"reference":p["reference"],"quantity":p["quantity"],"assembly":p["assembly"],"mpn":p["mpn"],
             "value":p["value"],"footprint":p["footprint"],"included_in":p.get("included_in",""),
             "mass_nominal_g_each":p.get("mass_g",{}).get("nominal","included"),
             "mass_basis":p.get("mass_g",{}).get("source_kind","included"),"source":p["source"]} for p in parts]


def schedule(model,parts):
    refs={p["reference"]:p for p in parts};rows=[]
    for i in model["interfaces"]:
        for path in i.get("paths",[]):
            pins=[p for p in path["pins"] if p["reference"] in refs]
            if not pins:continue
            trail=[(p["reference"],p["pin"],refs[p["reference"]]["pins"][p["pin"]]["net"]) for p in pins]
            rows.append({"interface":i["id"],"conductor":path["id"],"from_pin":".".join(trail[0][:2]),
                         "to_pin":".".join(trail[-1][:2]),"native_segments":" > ".join(dict.fromkeys(t[2] for t in trail)),
                         "populated_route":" > ".join(".".join(t[:2]) for t in trail)})
    return rows


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    model=json.loads((BASE/"model.json").read_text());market=json.loads((BASE/"market.json").read_text())
    req=json.loads((BASE/"requirements.json").read_text()); summary=validate_model(model,req)
    runtime=json.loads((ROOT/".tools/interconnect-runtime.json").read_text())
    cli=runtime["kicad"]["cli"];commands=[]
    def execute(args):
        result=subprocess.run(cli+args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        commands.append({"argv":cli+args,"exit":result.returncode,"text":result.stdout})
        if result.returncode:raise RuntimeError(result.stdout)
        return result.stdout.strip()
    started=datetime.now(timezone.utc).isoformat()
    version=execute(["version"])
    results={}
    for variant in model["variants"]:
        destination=out/variant;destination.mkdir(exist_ok=True)
        schematic=ROOT/"pcb/interconnect"/variant/("rover-"+variant+".kicad_sch")
        for action,fmt,filename in (("netlist","kicadxml","netlist.xml"),("pdf",None,"schematic.pdf"),("svg",None,"svg")):
            args=["sch","export",action]
            if fmt:args.extend(["--format",fmt])
            execute(args+["-o",container(destination/filename),container(schematic)])
        execute(["sch","erc","--format","json","-o",container(destination/"erc.json"),container(schematic)])
        parts=variant_components(model,variant)
        checks=compare_xml(destination/"netlist.xml",parts)
        save(destination/"pin-net-equivalence.json",checks)
        rows=bom_rows(parts);spreadsheet(destination/"installed-bom.csv",rows,list(rows[0]))
        cuts,mates=physical_rows(parts,json.loads((BASE/"construction.json").read_text()),variant)
        mates.extend(native_mates(parts))
        spreadsheet(destination/"wire-cut-list.csv",cuts,list(cuts[0]))
        spreadsheet(destination/"mating-schedule.csv",mates,list(mates[0]))
        rows=schedule(model,parts)
        net_domains={n["id"]:n["domain"] for n in model["nets"]}
        for row in rows:
            names=row["native_segments"].split(" > ")
            row["voltage_domains"]=" > ".join(dict.fromkeys(net_domains[n] for n in names))
            row["wire_cut_pieces"]=" ".join(sorted({w["piece"] for w in cuts if w["net"] in names}))
            row["mating_cavities"]=" ".join(m["end_a"]+"/"+m["end_b"] for m in mates if m["net"] in names)
        spreadsheet(destination/"interface-schedule.csv",rows,list(rows[0]))
        for count in (1,5):save(destination/f"economics-{count}.json",variant_report(model,market,variant,count))
        erc=json.loads((destination/"erc.json").read_text())
        errors=[v for s in erc["sheets"] for v in s["violations"]]
        results[variant]={"sheets":len(erc["sheets"]),"rule_findings":dict(Counter(v["type"] for v in errors)),
                          "severity":dict(Counter(v["severity"] for v in errors)),"equivalence":checks}
    sources=sorted(list(BASE.glob("*"))+[p for p in (ROOT/"pcb/interconnect").rglob("*") if p.is_file() and (".kicad_" in p.name or p.name.endswith("-lib-table"))]
                   +list((ROOT/"experiments").glob("interconnect*.py"))+[ROOT/"tests/test_interconnect_schematic.py"])
    manifest={"start_utc":started,"finish_utc":datetime.now(timezone.utc).isoformat(),
              "commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
              "kicad_version":version,"runtime":runtime["kicad"],"python":sys.version,"summary":summary,"native":results,"commands":commands,
              "sources_sha256":{str(p.relative_to(ROOT)):digest(p) for p in sources if p.is_file()},
              "outputs_sha256":{str(p.relative_to(out)):digest(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="manifest.json"}}
    save(out/"manifest.json",manifest)
    for v,r in results.items():print(v, r["sheets"],r["rule_findings"],"pin mismatches:",len(r["equivalence"]["differences"]))
    if any(r["rule_findings"] or any(r["equivalence"][k] for k in ("differences","missing","unexpected")) for r in results.values()):
        return 1
    return 0

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,required=True)
    sys.exit(run(a.parse_args().out.resolve()))

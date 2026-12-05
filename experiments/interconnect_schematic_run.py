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
from .interconnect_schematic import uid, printed_value
from .interconnect_routes import PhysicalRoutes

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
    by_ref={p["reference"]:p for p in parts}
    physical={p["reference"] for p in parts if p["pins"]}
    components={c.get("ref"):c for c in doc.findall("./components/comp")}
    differences=[]
    for ref,count in Counter(c.get("ref") for c in doc.findall("./components/comp")).items():
        if count!=1:differences.append({"reference":ref,"duplicate_components":count})
    for part in parts:
        ref=part["reference"]
        if ref not in components:continue
        c=components[ref]
        for field,expected,actual in (
            ("mpn",part["mpn"],c.findtext('./fields/field[@name="MPN"]')),
            ("mpn_property",part["mpn"],next((prop.get("value") for prop in c.findall("property") if prop.get("name")=="MPN"),None)),
            ("footprint",part["footprint"],c.findtext("footprint") or ""),
            ("value",printed_value(part),c.findtext("value") or ""),
            ("package_pins",sorted(part["pins"]),sorted(p.get("num") for p in c.findall("./units/unit/pins/pin")))):
            if expected!=actual:differences.append({"reference":ref,"field":field,"canonical":expected,"native":actual})
    nets={}
    for net in doc.findall("./nets/net"):
        name=net.get("name")
        for node in net.findall("node"):
            pair=(node.get("ref"),node.get("pin"))
            if pair in nets:differences.append({"duplicate_node":pair})
            nets[pair]=(name,node.get("pintype",""))
    expected={(p["reference"],pin):v["net"] for p in parts for pin,v in p["pins"].items()}
    native_nc=0
    for pair in sorted(set(expected)|set(nets)):
        before=expected.get(pair);after,typ=nets.get(pair,(None,""))
        nc=after is not None and after.startswith("unconnected-") and "+no_connect" in typ
        if pair in expected and pair in nets:
            expected_type=by_ref[pair[0]]["pins"][pair[1]]["type"]
            if typ.split("+",1)[0]!=expected_type:
                differences.append({"reference":pair[0],"pin":pair[1],"expected_type":expected_type,"native_type":typ})
        if nc:
            native_nc+=1
            if pair in expected:
                pin_name=by_ref[pair[0]]["pins"][pair[1]]["name"]
                name="" if pin_name==pair[1] else pin_name+"-"
                proper=f"unconnected-({pair[0]}-{name}Pad{pair[1]})"
                if after!=proper:differences.append({"reference":pair[0],"pin":pair[1],"expected_open_name":proper,"native":after})
        if pair not in expected or pair not in nets or (before is None and not nc) or (before is not None and (before!=after or nc)):
            differences.append({"reference":pair[0],"pin":pair[1],"canonical":before,"native":after,"native_type":typ})
    return {"expected_references":len(physical),"native_references":len(refs),"missing":sorted(physical-refs),
            "unexpected":sorted(refs-physical),"connected_pins":sum(v is not None for v in expected.values()),
            "intentional_nc_pins":native_nc,"differences":differences}


def bom_rows(parts):
    def evidence(p):
        sources=[p.get("source_detail"),p.get("bought_assembly",{}).get("source"),p["source"],
                 p.get("cost",{}).get("source"),p.get("mass_g",{}).get("source")]
        return " | ".join(dict.fromkeys(value for value in sources if value))

    return [{"reference":p["reference"],"quantity":p["quantity"],"assembly":p["assembly"],"mpn":p["mpn"],
             "value":p["value"],"footprint":p["footprint"],"included_in":p.get("included_in",""),
             "mass_nominal_g_each":p.get("mass_g",{}).get("nominal","included"),
             "mass_basis":p.get("mass_g",{}).get("source_kind","included"),"source":evidence(p)} for p in parts]


def schedule(model,parts,cuts,mates):
    physical=PhysicalRoutes(parts,cuts,mates)
    refs={p["reference"]:p for p in parts};rows=[]
    for i in model["interfaces"]:
        for path in i.get("paths",[]):
            pins=[p for p in path["pins"] if p["reference"] in refs]
            if not pins:continue
            trail=[(p["reference"],p["pin"],refs[p["reference"]]["pins"][p["pin"]]["net"]) for p in pins]
            rows.append({**physical.route(i["id"],path["id"],[t[:2] for t in trail]),"interface":i["id"],"conductor":path["id"],"from_pin":".".join(trail[0][:2]),
                         "to_pin":".".join(trail[-1][:2]),"native_segments":" > ".join(dict.fromkeys(t[2] for t in trail)),
                         "populated_route":" > ".join(".".join(t[:2]) for t in trail)})
    return rows


def review_erc(report,model,variant):
    protocol=json.loads((BASE/"protocol.json").read_text())
    parts={p["reference"]:p for p in variant_components(model,variant)}
    project="rover-"+variant
    def path(title):
        filename=re.sub("[^a-z0-9]+","-",title.lower()).strip("-")+".kicad_sch"
        return "/"+uid(project,"root")+"/"+uid(project,filename)
    expected={}
    for row in protocol["reviewed_erc_pairs"]:
        ref,pin,net=row["reference"],row["pin"],row["net"]
        anchor,anchor_pin=row["source_anchor"]
        if variant not in row["variant_scope"] or parts[ref]["pins"][pin]["net"]!=net:
            continue
        for i,(rail,source,pad,_) in enumerate(model["source_annotations"],1):
            if (rail,source,pad)!=(net,anchor,anchor_pin) or parts[anchor]["pins"][pad]["net"]!=net:
                continue
            where=path(parts[ref]["sheet"])
            pin_uuid=uid(project,where,ref,pin)
            flag_uuid=uid(uid(project,path(parts[anchor]["sheet"]),f"#FLG{i:04}"),"1")
            expected[(where,row["rule"],row["severity"],frozenset([pin_uuid,flag_uuid]))]=row
    reviewed=[];unexplained=[]
    for sheet in report["sheets"]:
        for failure in sheet["violations"]:
            ids=[i["uuid"] for i in failure["items"]]
            token=(sheet["uuid_path"],failure["type"],failure["severity"],frozenset(ids))
            accepted=expected.pop(token,None) if len(ids)==2 else None
            if accepted:
                reviewed.append({**accepted,"native_pin_uuids":ids})
            else:
                unexplained.append({"sheet":sheet["path"],"finding":failure})
    return {"reviewed":reviewed,"unexplained":unexplained,"expected_but_absent":list(expected.values())}


def source_inventory():
    """Inventory tracked canonical, native and execution sources, excluding editor state."""
    scope=["configs/interconnect","pcb/interconnect","experiments/interconnect*.py",
           "tests/test_interconnect*.py"]
    tracked=subprocess.check_output(["git","ls-files","-z","--",*scope],cwd=ROOT)
    return sorted(ROOT/item.decode() for item in tracked.split(b"\0") if item)


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    model=json.loads((BASE/"model.json").read_text());market=json.loads((BASE/"market.json").read_text())
    req=json.loads((BASE/"requirements.json").read_text()); summary=validate_model(model,req)
    runtime=json.loads((ROOT/".tools/interconnect-runtime.json").read_text())
    cli=runtime["kicad"]["cli"];commands=[]
    def execute(args,accepted=(0,),prefix=cli):
        result=subprocess.run(prefix+args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        commands.append({"argv":prefix+args,"exit":result.returncode,"text":result.stdout})
        if result.returncode not in accepted:raise RuntimeError(result.stdout)
        return result.stdout.strip()
    started=datetime.now(timezone.utc).isoformat()
    version=execute(["version"])
    execute([container(ROOT/"experiments/interconnect_kicad_pads.py"),container(BASE/"model.json"),
             container(ROOT/"pcb/interconnect"),container(out/"footprint-pad-reconciliation.json")],
            prefix=runtime["kicad"]["python"])
    results={}
    for variant in model["variants"]:
        destination=out/variant;destination.mkdir(exist_ok=True)
        schematic=ROOT/"pcb/interconnect"/variant/("rover-"+variant+".kicad_sch")
        for action,fmt,filename in (("netlist","kicadxml","netlist.xml"),("pdf",None,"schematic.pdf"),("svg",None,"svg")):
            args=["sch","export",action]
            if fmt:args.extend(["--format",fmt])
            execute(args+["-o",container(destination/filename),container(schematic)])
        execute(["sch","erc","--exit-code-violations","--format","json","-o",container(destination/"erc.json"),container(schematic)],accepted=(0,5))
        parts=variant_components(model,variant)
        checks=compare_xml(destination/"netlist.xml",parts)
        save(destination/"pin-net-equivalence.json",checks)
        rows=bom_rows(parts);spreadsheet(destination/"installed-bom.csv",rows,list(rows[0]))
        cuts,mates=physical_rows(parts,json.loads((BASE/"construction.json").read_text()),variant)
        mates.extend(native_mates(parts))
        spreadsheet(destination/"wire-cut-list.csv",cuts,list(cuts[0]))
        spreadsheet(destination/"mating-schedule.csv",mates,list(mates[0]))
        injection=PhysicalRoutes(parts,cuts,mates).service_injection()
        if any(not r["assembled_backfeeds"] or r["isolated_backfeeds"] for r in injection):
            raise ValueError("Unexpected service source path in assembled or manually isolated configuration")
        save(destination/"service-source-injection.json",injection)
        rows=schedule(model,parts,cuts,mates)
        net_domains={n["id"]:n["domain"] for n in model["nets"]}
        for row in rows:
            names=row["native_segments"].split(" > ")
            row["voltage_domains"]=" > ".join(dict.fromkeys(net_domains[n] for n in names))
        spreadsheet(destination/"interface-schedule.csv",rows,list(rows[0]))
        for count in (1,5):save(destination/f"economics-{count}.json",variant_report(model,market,variant,count))
        erc=json.loads((destination/"erc.json").read_text())
        errors=[v for s in erc["sheets"] for v in s["violations"]]
        disposition=review_erc(erc,model,variant)
        save(destination/"erc-disposition.json",disposition)
        results[variant]={"reviewed_findings":len(disposition["reviewed"]),"unexplained_findings":len(disposition["unexplained"]),
                          "missing_expected_findings":len(disposition["expected_but_absent"]),"sheets":len(erc["sheets"]),"rule_findings":dict(Counter(v["type"] for v in errors)),
                          "severity":dict(Counter(v["severity"] for v in errors)),"equivalence":checks}
    sources=source_inventory()
    manifest={"start_utc":started,"finish_utc":datetime.now(timezone.utc).isoformat(),
              "commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
              "kicad_version":version,"runtime":runtime["kicad"],"python":sys.version,"summary":summary,"native":results,"commands":commands,
              "sources_sha256":{str(p.relative_to(ROOT)):digest(p) for p in sources if p.is_file()},
              "outputs_sha256":{str(p.relative_to(out)):digest(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="manifest.json"}}
    save(out/"manifest.json",manifest)
    for v,r in results.items():print(v, r["sheets"],r["rule_findings"],"pin mismatches:",len(r["equivalence"]["differences"]))
    if any(r["unexplained_findings"] or r["missing_expected_findings"] or any(r["equivalence"][k] for k in ("differences","missing","unexpected")) for r in results.values()):
        return 1
    return 0

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,required=True)
    sys.exit(run(a.parse_args().out.resolve()))

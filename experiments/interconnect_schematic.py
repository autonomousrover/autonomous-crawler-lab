"""Write deterministic native KiCad 10 hierarchy, using the frozen component model."""
import argparse
import hashlib
import json
import math
import re
import uuid
from collections import defaultdict
from pathlib import Path
from .interconnect_footprints import write_library

ROOT=Path(__file__).resolve().parents[1]
NS=uuid.UUID("0006fc41-b609-43d4-965d-dd59c45fe494")
def uid(*fields):
    return str(uuid.uuid5(NS,"/".join(map(str,fields))))

def q(value):
    return json.dumps(str(value),ensure_ascii=False)

def number(x):
    return f"{x:.3f}".rstrip("0").rstrip(".") or "0"

def font(size=1.27,extras=""):
    return f"(effects (font (size {size} {size})) {extras})"

def prop(name,value,x,y,visible=True):
    return f'(property {q(name)} {q(value)} (at {number(x)} {number(y)} 0) {font(1.27,"" if visible else "(hide yes)")})'

def drawing_line(points,width=.254):
    xy=" ".join(f"(xy {number(x)} {number(y)})" for x,y in points)
    return f"(polyline (pts {xy}) (stroke (width {width}) (type default)) (fill (type none)))"

def box(x1,y1,x2,y2):
    return f"(rectangle (start {number(x1)} {number(y1)}) (end {number(x2)} {number(y2)}) (stroke (width 0.254) (type default)) (fill (type background)))"

def symbol_id(part):
    pin_spec=[(n,p["name"],p["type"]) for n,p in part["pins"].items()]
    key=re.sub(r"[^A-Za-z0-9_.-]+","_",part["mpn"])
    return key+"_"+hashlib.sha256(json.dumps(pin_spec).encode()).hexdigest()[:8]


def geometry(part):
    pins=list(part["pins"].items());kind=part["kind"]
    two=len(pins)==2 and kind in {"resistor","shunt","capacitor","supercapacitor","fuse","thermistor","inductor","diode","switch"}
    if two:
        positions=[(-7.62,0,0), (7.62,0,180)]
        if kind in {"capacitor","supercapacitor"}:
            artwork=[drawing_line([(-3.81,0),(-.635,0)]),drawing_line([(.635,0),(3.81,0)]),
                     drawing_line([(-.635,-2.54),(-.635,2.54)]),drawing_line([(.635,-2.54),(.635,2.54)])]
            if kind=="supercapacitor":artwork.extend([drawing_line([(-3.17,2.54),(-1.9,2.54)]),drawing_line([(-2.54,1.90),(-2.54,3.17)])])
        elif kind=="switch":
            artwork=[drawing_line([(-3.81,0),(-2.54,0),(2.54,2.54)]),drawing_line([(2.54,0),(3.81,0)])]
        elif kind=="diode":
            artwork=[drawing_line([(-3.81,0),(-1.27,0)]),drawing_line([(-1.27,1.91),(-1.27,-1.91)]),
                     drawing_line([(-1.27,0),(1.91,1.91),(1.91,-1.91),(-1.27,0)]),drawing_line([(1.91,0),(3.81,0)])]
        elif kind=="inductor":
            # IEC rectangular inductor symbol, narrowed interior core stripe.
            artwork=[box(-3.81,1.27,3.81,-1.27),drawing_line([(-3.81,.64),(3.81,.64)])]
        else:
            artwork=[box(-3.81,1.27,3.81,-1.27)]
            if kind=="fuse":artwork.append(drawing_line([(-3.81,0),(3.81,0)]))
            if kind=="thermistor":artwork.append(drawing_line([(-2.54,-2.54),(-1.9,-2.54),(2.54,2.54)]))
        return positions,artwork,15.24,True
    half=math.ceil(len(pins)/2)
    # Accommodate longer module pin names without colliding across the body.
    width=43.18 if len(pins)>15 else 27.94
    x=width/2; pitch=3.81
    positions=[]
    for i in range(len(pins)):
        right=i>=half;row=i-half if right else i
        positions.append((x+3.81 if right else -x-3.81,-row*pitch,180 if right else 0))
    height=(half-1)*pitch
    return positions,[box(-x,1.905,x,-height-1.905)],height+19.05,False


def symbol(part,external=False):
    name=symbol_id(part); positions,art,height,two=geometry(part)
    libid=name if external else "Rover:"+name
    prefix=re.match(r"[A-Za-z]+",part["reference"])[0]
    s=[f'(symbol {q(libid)}',
       '(pin_names (offset 0.6)'+(' (hide yes)' if two else '')+')',
       '(exclude_from_sim no) (in_bom yes) (on_board yes)',
       prop("Reference",prefix,0,5.08),prop("Value",part["mpn"],0,2.54),
       prop("Footprint",part["footprint"],0,0,False),prop("Datasheet","",0,0,False),
       f'(symbol {q(name+"_0_1")} '+ " ".join(art)+")",
       f'(symbol {q(name+"_1_1")}']
    for (num,data),(x,y,a) in zip(part["pins"].items(),positions):
        s.append(f'(pin {data["type"]} line (at {number(x)} {number(y)} {a}) (length 3.81) '
                 f'(name {q(data["name"])} {font(1.016)}) (number {q(num)} {font(1.016)}))')
    return "\n".join(s)+"))"


def header(title,page_uuid,libs):
    return [f'(kicad_sch (version 20250114) (generator "rover_interconnect") (generator_version "1.0") (uuid {page_uuid})',
            '(paper "A2")',
            f'(title_block (title {q(title)}) (rev "044") (company "Autonomous Crawler Lab") (comment 1 "Candidate topology. See protocol and open qualifications."))',
            '(lib_symbols '+ "\n".join(libs)+')']


def label(net,x,y,degrees,k):
    physical=f"{number(x)} {number(y)} {degrees}"
    # Direction is determined by the attachment angle in the native editor.
    return f'(global_label {q(net)} (shape bidirectional) (at {physical}) {font(1.016,"(justify "+("left" if degrees==0 else "right")+")")} (uuid {uid(k,"label")}))'


def power_flag(x,y,reference,reason,project,path):
    key=uid(project,path,reference)
    return (f'(symbol (lib_id "power:PWR_FLAG") (at {number(x)} {number(y)} 0) (unit 1) '
            f'(in_bom yes) (on_board yes) (dnp no) (uuid {key}) '
            + prop("Reference", reference, x, y, False)
            + prop("Value", "PWR_FLAG", x, y, False)
            + prop("Source basis", reason, x, y, False)
            + f'(pin "1" (uuid {uid(key,"1")})) '
            + f'(instances (project {q(project)} (path {q(path)} (reference {q(reference)}) (unit 1)))))')


def printed_value(part):
    value=part["value"]
    if part["kind"] in {"ic","mosfet","transistor","connector","module","antenna","diode","switch"}:
        value = part["mpn"] + (" | " + value if part["mpn"] != value else "")
    if len(value)>68:value=value[:66]+"…"
    return value


def draw_part(part,x,y,project,path,flags):
    ref=part["reference"]; lib="Rover:"+symbol_id(part)
    positions,_,height,two=geometry(part)
    key=(project,path,ref); s=[f'(symbol (lib_id {q(lib)}) (at {number(x)} {number(y)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {uid(*key)})']
    value=printed_value(part)
    s.extend([prop("Reference",ref,x,y-6.35),prop("Value",value,x,y-3.81),
              prop("Footprint",part["footprint"],x,y,False),prop("Datasheet","",x,y,False),
              prop("MPN",part["mpn"],x,y,False),prop("Assembly",part["assembly"],x,y,False)])
    for pin in part["pins"]:s.append(f'(pin {q(pin)} (uuid {uid(*key,pin)}))')
    s.append(f'(instances (project {q(project)} (path {q(path)} (reference {q(ref)}) (unit 1)))))')
    for (pin,data),(dx,dy,a) in zip(part["pins"].items(),positions):
        px=x+dx;py=y-dy
        k=uid(*key,pin)
        if data["net"] is None:
            s.append(f'(no_connect (at {number(px)} {number(py)}) (uuid {uid(k,"nc")}))')
        else:
            offset=2.54 if a==180 else -2.54
            end=px+offset
            s.append(f'(wire (pts (xy {number(px)} {number(py)}) (xy {number(end)} {number(py)})) (stroke (width 0) (type default)) (uuid {uid(k,"wire")}))')
            s.append(label(data["net"],end,py,0 if a==180 else 180,k))
            if (ref,pin) in flags:
                flag_ref,reason=flags[ref,pin]
                s.append(power_flag(end,py,flag_ref,reason,project,path))
    return s


def paginate(parts):
    columns=[[],[],[]]; heights=[0,0,0];pages=[]
    for p in parts:
        h=geometry(p)[2]
        col=min(range(3),key=lambda i:heights[i])
        if heights[col]+h>337:
            pages.append(columns);columns=[[],[],[]];heights=[0,0,0];col=0
        columns[col].append((p,heights[col]));heights[col]+=h
    pages.append(columns)
    return pages


def make_project(model,base,variant):
    project="rover-"+variant
    folder=base/variant;folder.mkdir(parents=True,exist_ok=True)
    root_id=uid(project,"root"); sheets=defaultdict(list)
    for p in model["components"]:
        if p["pins"] and variant in p["variants"]:sheets[p["sheet"]].append(p)
    flags={(ref,pin):(f"#FLG{i:04}",reason) for i,(_,ref,pin,reason)
           in enumerate(model.get("source_annotations",[]),1)}
    stock_flag=(ROOT/"pcb/interconnect/library/PWR_FLAG.kicad_sym_fragment").read_text().replace(
        '(symbol "PWR_FLAG"', '(symbol "power:PWR_FLAG"', 1)
    pages=[]
    for title,parts in sheets.items():
        splits=paginate(parts)
        for i,columns in enumerate(splits,1):
            label_title=title if len(splits)==1 else f"{title} ({i})"
            fn=re.sub("[^a-z0-9]+","-",label_title.lower()).strip("-")+".kicad_sch"
            pages.append((label_title,fn,columns))
    s=header("Solar rover / "+variant,root_id,[])
    s.append(f'(text {q("Solar rover | "+variant+" interconnect")} (at 27.94 22.86 0) {font(3.81,"(justify left)")} (uuid {uid(project,"main-title")}))')
    s.append(f'(text {q("Open a sheet to inspect package pins, named nets and support circuitry. Native camera and RF links keep their dedicated cables.")} (at 27.94 34.29 0) {font(1.905,"(justify left)")} (uuid {uid(project,"main-note")}))')
    for idx,(title,fn,cols) in enumerate(pages):
        sheet_id=uid(project,fn);x=27.94+(idx%3)*181.61;y=54.61+(idx//3)*31.75
        s.append(f'(sheet (at {number(x)} {number(y)}) (size 157.48 17.78) (stroke (width 0.254) (type solid)) (fill (color 0 0 0 0)) (uuid {sheet_id}) '
                 f'{prop("Sheetname",title,x+78.74,y-2.54)} {prop("Sheetfile",fn,x+78.74,y+20.32)} '
                 f'(instances (project {q(project)} (path {q("/"+root_id)} (page {q(idx+2)})))))')
        referenced={symbol_id(p):p for col in cols for p,_ in col}
        library=[symbol(p) for p in referenced.values()]
        if any((p["reference"],pin) in flags for col in cols for p,_ in col for pin in p["pins"]):
            library.append(stock_flag)
        child=header(title,uid(project,fn,"doc"),library)
        child.append(f'(text {q(title)} (at 24.13 17.78 0) {font(3.175,"(justify left)")} (uuid {uid(project,fn,"title")}))')
        path="/"+root_id+"/"+sheet_id
        for col_idx,col in enumerate(cols):
            for p,offset in col:child.extend(draw_part(p,100.33+col_idx*190.50,35.56+offset,project,path,flags))
        (folder/fn).write_text("\n".join(child+['(embedded_fonts no))'])+"\n")
    s.extend(['(sheet_instances (path "/" (page "1")))','(embedded_fonts no))'])
    (folder/(project+".kicad_sch")).write_text("\n".join(s)+"\n")
    (folder/(project+".kicad_pro")).write_text(json.dumps({"meta":{"filename":project+".kicad_pro","version":1}},indent=2)+"\n")
    (folder/"sym-lib-table").write_text('(sym_lib_table (version 7) (lib (name "Rover") (type "KiCad") (uri "${KIPRJMOD}/../Rover.kicad_sym") (options "") (descr "Rover physical components")) (lib (name "power") (type "KiCad") (uri "${KICAD10_SYMBOL_DIR}/power.kicad_sym") (options "") (descr "")))\n')
    libraries=sorted({p["footprint"].split(":")[0] for p in model["components"] if p["footprint"]})
    lib_lines=[]
    for lib in libraries:
        uri="${KIPRJMOD}/../Rover.pretty" if lib=="Rover" else "${KICAD10_FOOTPRINT_DIR}/"+lib+".pretty"
        lib_lines.append(f'(lib (name {q(lib)}) (type "KiCad") (uri {q(uri)}) (options "") (descr ""))')
    (folder/"fp-lib-table").write_text('(fp_lib_table (version 7)\n'+"\n".join(lib_lines)+')\n')
    return len(pages)+1


def generate(model,folder):
    folder.mkdir(parents=True,exist_ok=True)
    unique={symbol_id(p):p for p in model["components"] if p["pins"]}
    syms=[symbol(p,True) for p in unique.values()]
    (folder/"Rover.kicad_sym").write_text('(kicad_symbol_lib (version 20241209) (generator "rover_interconnect")\n'+"\n".join(syms)+')\n')
    write_library(folder/"Rover.pretty",next((p["pins"] for p in model["components"] if p["reference"]=="PCB11"),()))
    return {v:make_project(model,folder,v) for v in model["variants"]}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",type=Path,default=ROOT/"configs/interconnect/model.json")
    parser.add_argument("--out",type=Path,default=ROOT/"pcb/interconnect")
    args=parser.parse_args()
    print(generate(json.loads(args.model.read_text()),args.out))

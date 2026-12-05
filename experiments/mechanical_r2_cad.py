"""Stage 048. Deterministic station-local design in mm, native execution opt-in.

No project cases at import. All rectangular descriptors use the minimum corner.
Cut and union primitive coordinates are offsets from the base primitive minimum.
"""
from collections import defaultdict, Counter
from copy import deepcopy
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import re

SRC = Path("research/sources/mechanical-r2-2026-12-05")
CFG = Path("configs/mechanical-r2")
CUTS = Path("results/junction-carrier/run-05/harness/wire-cut-list.csv")
EPS = 1e-6
ASSUMED = "engineering envelope, supplier maximum unresolved"
PRINT = "custom R2 PETG, solid extrusion model; print and material qualification pending"


def footprint(text):
    """Read pads and Fab/CrtYd features in the frozen KiCad files."""
    stack=[[]]
    for t in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+',text):
        if t=='(':
            child=[]
            stack[-1].append(child)
            stack.append(child)
        elif t==')':
            stack.pop()
        else:
            stack[-1].append(t.strip('"'))
    if len(stack)!=1:
        raise ValueError("unbalanced footprint")
    points=defaultdict(list)
    lands=[]
    for f in stack[0][0]:
        if not isinstance(f,list):continue
        attrs={v[0]:v[1:] for v in f[1:] if isinstance(v,list)}
        layer=attrs.get('layer',[''])[0]
        xy=lambda k: tuple(map(float, attrs[k][:2]))
        if f[0]=='pad':
            x,y=xy('at')
            a=math.radians(float(attrs['at'][2]) if len(attrs['at'])>2 else 0)
            w,h=xy("size")
            dx=(abs(w*math.cos(a))+abs(h*math.sin(a)))/2
            dy=(abs(w*math.sin(a))+abs(h*math.cos(a)))/2
            points['pads'] += [(x-dx,y-dy),(x+dx,y+dy)]
            lands.append(dict(number=f[1],type=f[2],shape=f[3],xy=[x,y],size=[w,h],
                              rotation_deg=math.degrees(a),drill=attrs.get('drill',[])))
            if f[3]=='custom':
                lands[-1]['primitives']=attrs['primitives']
                for poly in attrs['primitives']:
                    if poly[0]!='gr_poly': raise ValueError(poly[0])
                    fields={t[0]:t[1:] for t in poly[1:] if isinstance(t,list)}
                    r=float(fields.get('width',[0])[0])/2
                    for _,px,py in fields['pts']:
                        cx=x+float(px)*math.cos(a)+float(py)*math.sin(a)
                        cy=y-float(px)*math.sin(a)+float(py)*math.cos(a)
                        points["pads"] += [(cx-r,cy-r),(cx+r,cy+r)]
        elif layer in ("F.CrtYd","F.Fab","B.CrtYd","B.Fab"):
            if f[0] in ("fp_line","fp_rect"):
                points[layer] += [xy('start'),xy('end')]
            elif f[0]=="fp_poly":
                points[layer].extend(tuple(map(float,p[1:])) for p in attrs['pts'])
            elif f[0] in ("fp_circle","fp_arc"):
                if f[0]=='fp_circle':
                    x,y=xy('center')
                    r=math.dist((x,y),xy('end'))
                else:
                    # Full circumscribed circle bounds the arc conservatively.
                    p,q,t=xy('start'),xy('mid'),xy('end')
                    u,v=q[0]-p[0],q[1]-p[1]
                    s,h=t[0]-p[0],t[1]-p[1]
                    den=2*(u*h-v*s)
                    x=p[0]+((u*u+v*v)*h-(s*s+h*h)*v)/den
                    y=p[1]+((s*s+h*h)*u-(u*u+v*v)*s)/den
                    r=math.dist((x,y),p)
                points[layer] += [(x-r,y-r),(x+r,y+r)]
    if not lands: raise ValueError("footprint without lands")
    def bounds(p):
        x,y=zip(*p)
        return [min(x),min(y),max(x),max(y)]
    return dict(lands=lands,bounds=bounds(sum(points.values(),[])),
                layers={k:bounds(p) for k,p in points.items()})


def library(root):
    manifest=json.loads((root/SRC/'footprint-source-manifest.json').read_text())
    result={}
    for record in manifest['files']:
        data=(root/record['path']).read_bytes()
        if hashlib.sha256(data).hexdigest()!=record['sha256']:
            raise ValueError(record['path'])
        fp=footprint(data.decode())
        result[record['footprint_id']]=dict(fp,sha256=record['sha256'],path=record['path'])
    return result


def shelf(sizes, width, margin, gap):
    """First-fit decreasing-height shelves with an inter-part routing aisle."""
    xy={}
    rows=[]
    y=margin
    width=max(width,max((a+margin*2 for a,b in sizes.values()),default=0))
    for k,(a,b) in sorted(sizes.items(),key=lambda p:(-p[1][1],-p[1][0],p[0])):
        row=next((row for row in rows if row[0]+a<=width-margin),None)
        if row is None:
            row=[margin,y]
            rows.append(row)
            y+=b+gap
        xy[k]=row.copy()
        row[0]+=a+gap
    return [math.ceil(width),math.ceil(y-gap+margin)],xy


def terminations(wires,stations):
    result=defaultdict(list)
    for w in wires:
        for key in ['from_pin','to_pin']:
            ref=w[key].split('.')[0]
            if ref in stations:
                result[stations[ref]].append(dict(pin=w[key],end=key,segment_id=w['segment_id'],
                                                  awg=w['awg'],net=w.get('net')))
    return result


def station(name,group):
    return dict(id=name,group=group,instances={},mounts=[],contacts=[],sweeps=[],
                endpoints=[],interfaces=[],limitations=[])


def primitive(xyz,size,kind="box",**kw):
    if len(size)!=3 or len(xyz)!=3 or min(size)<=0 or not all(math.isfinite(v) for v in [*size,*xyz]):
        raise ValueError((xyz,size))
    return dict(xyz=list(xyz),size=list(size),kind=kind,**kw)


def round_at(x,y,z,d,h,kind="cylinder"):
    return primitive([x-d/2,y-d/2,z],[d,d,h],kind)


def add(u,key,xyz,size,reference=None,role="component",source=ASSUMED,**kw):
    if key in u['instances']:raise ValueError(key)
    p=primitive(xyz,size,id=key,reference=reference,role=role,source=PRINT if role=='printed' else source,**kw)
    u['instances'][key]=p
    return p


def insert(u,key,p,**kw):
    return add(u,key,**p,**kw)


def contact(u,a,b,xyz,size,reason):
    u['contacts'].append(dict(pair=[a,b],region=primitive(xyz,size),reason=reason))


def access(u,name,xyz,size,removed=(),operation="static keepout"):
    u['sweeps'].append(dict(name=name,region=primitive(xyz,size),removed=list(removed),operation=operation))


def coverage(units,required,refs):
    names=[p['reference'] for u in units.values() for p in u['instances'].values() if p['reference']]
    missing=sorted(set(required)-set(units))
    absent=sorted(set(refs)-set(names))
    return {'pass':not (missing or absent),'missing_stations':missing,'absent_references':absent}


def corners(l,w,m=3.5,d=2.9):
    return [[x,y,d] for x in [m,l-m] for y in [m,w-m]]


# ISO nominal hardware proxies. Nut and shank use a clearance bore in lieu
# of helical threads. The engagement check uses actual axial overlap.
def bolt(u,x,y,seat,nut_z,key,length=10):
    shank=round_at(x,y,seat-length,2.5,length)
    shank['union']=[round_at(1.25,1.25,length,4.5,2.5)]
    screw=key+'-screw'
    nut=key+'-nut'
    insert(u,screw,shank,role='fastener',mpn=f'ISO4762-M2.5x{length}-A2')
    n=round_at(x,y,nut_z,5/math.cos(math.pi/6),2,'hex')
    n['holes']=[[n['size'][0]/2,n['size'][1]/2,2.5]]
    insert(u,nut,n,role='fastener',mpn='ISO4032-M2.5-A2')
    contact(u,screw,nut,[x-1.25,y-1.25,nut_z],[2.5,2.5,2],"thread interface represented by cylinders")
    engagement=max(0,min(2,nut_z+2-seat+length))
    u['mounts'].append(dict(axis_mm=[x,y],seat_mm=seat,tip_mm=seat-length,nut_bottom_mm=nut_z,
                            engagement_mm=engagement,minimum_mm=2,pass_engagement=engagement>=2-EPS,
                            screw=screw,nut=nut,tip_projection_mm=nut_z-(seat-length)))
    access(u,screw+'-driver',[x-2,y-2,seat+2.5],[4,4,30],operation="axial driver approach")
    return screw,nut


def mount(u,board,size,axes,thickness=1.6,source="custom FR4 capacity board, unrouted"):
    l,w=size
    z=10-thickness
    tray=u['id']+'-tray'
    # Extended end flanges for subsequent attachment; external bolts in 049.
    base=add(u,tray,[-9,-2,0],[l+18,w+4,3],role='printed',union=[],cuts=[])
    pcb=add(u,board,[0,0,z],[l,w,thickness],role='board',reference=board,holes=deepcopy(axes),source=source)
    for i,(x,y,d) in enumerate(axes):
        a,b=x+9,y+2
        base['union'].append(round_at(a,b,3,6,z-3))
        base['cuts'] += [round_at(a,b,-.1,3.6,z+.2),round_at(a,b,-.1,6.35,2.5,'hex')]
        s,n=bolt(u,x,y,10,.4,tray+str(i))
        contact(u,s,board,[x-2.25,y-2.25,9.99],[4.5,4.5,.02],"head seats on board")
        contact(u,n,tray,[x-3,y-3,2.39],[6,6,.02],"nut bears against recessed ceiling")
        contact(u,tray,board,[x-3,y-3,z-.01],[6,6,.02],"boss bearing at copper-free mounting ring")
    for x in [-5,l+5]:
        base['cuts'].append(round_at(x+9,w/2+2,-.1,4.2,3.2))
        u['interfaces'].append(dict(name="frame mount",axis_mm=[x,w/2],bore_mm=4.2,seat_mm=3))
    return z


def cradle(nominal,tolerance):
    """Padded stopped carrier. Bridges through-bolt to short outboard ears."""
    u=station("battery","battery-cradle")
    dims=[a+b for a,b in zip(nominal,tolerance)]
    l,w,h=dims
    u.update(pocket_mm=[l+4,w+4,h+4],nominal_mm=nominal,tolerance_mm=tolerance)
    body=add(u,'BT1',[5,5,5],dims,reference='BT1',source="supplier nominal plus axis tolerance")
    floor=add(u,'battery-tray',[0,0,0],[l+10,w+10,3],role="printed",union=[],cuts=[])
    bearing=add(u,'battery-pad',[5,5,3],[l,w,2],role="padding",source="die-cut insulating foam 2 mm installed allowance")
    for y in (0,w+7):
        floor['union'].append(primitive([0,y,3],[l+10,3,h+4]))
    for x in (0,l+7):
        floor['union'].append(primitive([x,3,3],[3,w+4,4]))
    for name,xyz,size in [('left',[5,3,5],[l,2,h]),('right',[5,w+5,5],[l,2,h]),
                          ('front',[3,5,5],[2,w,2]),('rear',[l+5,5,5],[2,w,2])]:
        add(u,name+'-pad',xyz,size,role="padding")
    removed=['BT1']
    for i,x in enumerate((5+l/4,5+3*l/4)):
        key='battery-bridge'+str(i)
        lid=add(u,key,[x-5,-9,h+7],[10,w+28,3],role='printed',holes=[])
        add(u,key+'-pad',[x-5,5,h+5],[10,w,2],role='padding')
        removed.extend([key,key+'-pad'])
        for j,y in enumerate((-4.5,w+14.5)):
            floor['union'].append(primitive([x-5,y-4.5,h+1],[10,9,6]))
            floor['cuts'] += [round_at(x,y,h+.9,3.6,6.2),round_at(x,y,h+.9,6.35,2.5,'hex')]
            lid['holes'].append([5,y+9,3.6])
            s,n=bolt(u,x,y,h+10,h+1.4,key+str(j))
            removed.append(s)
    for x in (-5,l+15):
        floor['union'].append(primitive([x-5,w/2,0],[10,10,3]))
        floor['cuts'].append(round_at(x,w/2+5,-.1,4.2,3.2))
        u['interfaces'].append(dict(name="frame mount",axis_mm=[x,w/2+5],bore_mm=4.2,seat_mm=3))
    access(u,"pack extraction",body['xyz'],[l,w,2*h+25],removed,"detach plugs and both bridges, lift vertically")
    u['limitations'].append("Foam must be fitted to delivered dimensions. Compression, swelling, lead exit and latch geometry unresolved.")
    return u


def native(record):
    import build123d as b
    l,w,h=record['size']
    kind=record.get('kind','box')
    if kind=="cylinder":
        p=b.Solid.make_cylinder(l/2,h).translate((l/2,l/2,0))
    elif kind=="hex":
        p=b.extrude(b.RegularPolygon(l/2,6),amount=h).translate((l/2,l/2,0))
    elif kind=="box":
        p=b.Solid.make_box(l,w,h)
    else:
        raise ValueError(kind)
    unions=[native(v) for v in record.get('union',[])]
    if unions:p=p.fuse(*unions)
    cuts=[native(round_at(a,c,-.1,d,h+.2)) for a,c,d in record.get('holes',[])]
    cuts.extend(native(v) for v in record.get('cuts',[]))
    if cuts:p=p.cut(*cuts)
    if len(p.solids())!=1:raise ValueError("Expected one connected solid for "+str(record.get("id")))
    p=p.solids()[0].translate(tuple(record['xyz']))
    p.label=record.get('id','')
    rgb=dict(printed=(.18,.43,.67),board=(.12,.52,.4),fastener=(.65,.68,.72),
             padding=(.42,.4,.43),cell=(.18,.22,.27),connector=(.82,.55,.19),bus=(.82,.40,.16))
    p.color=b.Color(*rgb.get(record.get('role'),(.29,.32,.37)))
    return p


def intersection(a,b):
    c=a & b
    return 0.0 if c is None else float(c.volume)


def bounds(p):
    lo=p['xyz']
    hi=[x+d for x,d in zip(lo,p['size'])]
    sub=[bounds(q) for q in p.get('union',[])]
    return [[min([lo[i]]+[s[0][i]+lo[i] for s in sub]) for i in range(3)],
            [max([hi[i]]+[s[1][i]+lo[i] for s in sub]) for i in range(3)]]


def envelope(u,service=False):
    bb=[bounds(p) for p in u['instances'].values()]
    if service:bb.extend(bounds(s['region']) for s in u['sweeps'])
    return [[min(b[0][i] for b in bb) for i in range(3)],
            [max(b[1][i] for b in bb) for i in range(3)]]


def intersects(a,b):
    return all(min(a[1][i],b[1][i])-max(a[0][i],b[0][i])>1e-9 for i in range(3))


def inspect(u):
    import build123d as b
    shapes={k:native(v) for k,v in u['instances'].items()}
    bb={k:bounds(v) for k,v in u['instances'].items()}
    invalid=[k for k,s in shapes.items() if not s.is_valid or s.volume<=EPS]
    allowed=defaultdict(list)
    for c in u['contacts']:
        if not set(c['pair'])<=shapes.keys():raise ValueError(c)
        allowed[frozenset(c['pair'])].append(c['region'])
    collisions=[]
    intentional=[]
    tested=0
    for i,j in itertools.combinations(shapes,2):
        if not intersects(bb[i],bb[j]):continue
        tested+=1
        common=shapes[i] & shapes[j]
        if common is None or common.volume<=EPS:continue
        regs=allowed[frozenset((i,j))]
        if regs:
            intentional.append(dict(pair=[i,j],gross_mm3=float(common.volume)))
            common=common.cut(*(native(r) for r in regs))
        if common is not None and common.volume>EPS:
            collisions.append(dict(pair=[i,j],outside_mm3=float(common.volume)))
    checks=[]
    for sweep in u['sweeps']:
        region=sweep['region']
        sweep_shape=native(region)
        failures=[]
        for k,p in shapes.items():
            if k in sweep['removed'] or not intersects(bb[k],bounds(region)):continue
            v=intersection(p,sweep_shape)
            if v>EPS:failures.append(dict(id=k,volume_mm3=v))
        checks.append(dict(name=sweep['name'],obstacles=failures))
    net={k:dict(volume_mm3=float(p.volume),com_mm=list(p.center()),bounds_mm=bb[k]) for k,p in shapes.items()}
    assembly=b.Compound(children=list(shapes.values()))
    assembly.label=u['id']
    report=dict(station=u['id'],pair_count=len(shapes)*(len(shapes)-1)//2,native_pair_count=tested,
                solids=net,invalid=invalid,collisions=collisions,allowed= intentional,
                local_intersection_pass=not invalid and not collisions,
                service=checks,service_pass=all(not c['obstacles'] for c in checks),
                fasteners_pass=all(m['pass_engagement'] for m in u['mounts']),
                bounds_mm=envelope(u),service_bounds_mm=envelope(u,True),
                physical_acceptance=False,limitations=u['limitations'])
    return dict(shapes=shapes,assembly=assembly,report=report)


def build_subassemblies(design):
    units={k:inspect(u) for k,u in design['stations'].items()}
    return dict(design=design,units=units)


def drawing(u):
    """Plan of the station envelope, component keepouts, bores and wire lands."""
    from xml.sax.saxutils import escape
    lo,hi=envelope(u)
    l,w,h=[b-a for a,b in zip(lo,hi)]
    size=max(l,95)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lo[0]-5} {lo[1]-16} {size+10} {w+25}" role="img">',
         f'<title>{escape(u["id"])} station footprint</title>',
         f'<rect x="{lo[0]-5}" y="{lo[1]-16}" width="{size+10}" height="{w+25}" fill="#f4f2ec"/>',
         f'<g font-family="sans-serif" fill="#13273b"><text x="{lo[0]}" y="{lo[1]-8}" font-size="4">{escape(u["id"])}  /  {l:.1f} × {w:.1f} × {h:.1f} mm</text>',
         f'<text x="{lo[0]}" y="{lo[1]-3}" font-size="2.4">Plan envelopes · local +x right, +y down · hover for ID</text></g>']
    for k,p in sorted(u['instances'].items(),key=lambda item:item[1]['xyz'][2]):
        x,y,_=p['xyz']
        a,c,_=p['size']
        fill=dict(printed='#6089af',board='#418a77',fastener='#c4c5cf',connector='#d79c50').get(p['role'],'#233343')
        out.append(f'<g><title>{escape(k)}</title><rect x="{x}" y="{y}" width="{a}" height="{c}" fill="{fill}"/>')
        for dx,dy,d in p.get('holes',[]):
            out.append(f'<circle cx="{x+dx}" cy="{y+dy}" r="{d/2}" fill="#faf5ea"/>')
        if a>4 and c>2 and p['reference']:
            label=escape(k)
            out.append(f'<text x="{x+a/2}" y="{y+c/2}" font-family="sans-serif" font-size="{min(c*.4,a/len(k)*1.25,2.7)}" text-anchor="middle" fill="white">{label}</text>')
        out.append('</g>')
    return ''.join(out)+'</svg>'


def export_subassemblies(result,path):
    import build123d as b
    path=Path(path)
    path.mkdir(parents=True,exist_ok=False)
    def dump(p,data):p.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
    dump(path/'design.json',result['design'])
    reports={}
    for name,unit in result['units'].items():
        u=result['design']['stations'][name]
        dest=path/name
        dest.mkdir()
        if not b.export_step(unit['assembly'],dest/'assembly.step'):raise ValueError(name)
        r=unit['report']
        loaded=b.import_step(dest/'assembly.step')
        expected=sum(s.volume for s in unit['shapes'].values())
        r['roundtrip']=dict(valid=loaded.is_valid,solid_count=len(loaded.solids()),volume_mm3=loaded.volume,
                            expected_count=len(unit['shapes']),expected_volume_mm3=expected)
        r['roundtrip_pass']=bool(loaded.is_valid and len(loaded.solids())==len(unit['shapes'])
                                 and math.isclose(loaded.volume,expected,rel_tol=1e-7))
        for k,shape in unit['shapes'].items():
            if u['instances'][k]['role'] in ('printed','board'):
                s=deepcopy(shape)
                s.parent=None
                if not b.export_step(s,dest/f'{k}.step'):raise ValueError(k)
                if u['instances'][k]['role']=='printed':
                    if not b.export_stl(s,dest/f'{k}.stl',tolerance=.12,angular_tolerance=.35):raise ValueError(k)
        if not b.export_gltf(unit['assembly'],dest/'assembly.glb',binary=True,
                             linear_deflection=.12,angular_deflection=.35):raise ValueError(name)
        (dest/'plan.svg').write_text(drawing(u))
        dump(dest/'report.json',r)
        reports[name]={k:v for k,v in r.items() if k not in ('solids','service')}
    coverage_report=result['design'].get('coverage')
    report=dict(stations=reports,coverage=coverage_report,
                station_screen_pass=bool(reports and (coverage_report or {}).get('pass') and
                    all(all(r[key] for key in ('roundtrip_pass','local_intersection_pass','service_pass','fasteners_pass')) for r in reports.values())),
                limitations=result['design'].get('limitations',[]),physical_acceptance=False)
    dump(path/'report.json',report)
    return report


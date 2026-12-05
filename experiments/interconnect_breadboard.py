"""Build the harness population as editable Fritzing parts, native buses and wires."""
from collections import defaultdict
import csv
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'breadboard/interconnect'
RUN = ROOT / 'results/interconnect-schematic/run-09/harness'
S = ET.SubElement
VIEWS = {'breadboardView': 'breadboard','schematicView':'schematic','pcbView':'copper1'}
GROUPS = {
    'PV1':'PANEL','J1101':'PANEL','BT1':'PACK','J1103':'PACK',
    'J1102':'PV_SWITCH','J1201':'GNSS','J1202':'COAX','J1203':'COAX','W1201':'COAX',
    'MOD4':'CAMERA','W1301':'CSI','J1301':'PI_FANOUT','J1302':'PI',
    'J1401':'ESP','J1402':'ESP','J1403':'PI','D1401':'ESP','D1407':'ESP',
    'J1110':'ESC','J1112':'ESC','J1115':'ESC','W1115':'RX_CABLE','J1118':'SERVO',
    'J1410':'PCB11','J1411':'PCB11','PCB11':'PCB11','J1105':'MID_ADAPTER'}
LABELS = {'PANEL':'P126 panel + factory M3511','PACK':'One Gens 2S pack • XT60 + midpoint','PCB1':'Solar charger / PV path',
          'PCB2':'Gauge, FETs and pack protection','PCB3':'Reserve charger / LTC3350','PCB4':'Temperature + group guards',
          'PCB5':'Held converter, Pi switch + lifecycle','PCB6':'5 V AON, stop + monitoring','PCB11':'ESP socket fanout',
          'PI_FANOUT':'Pi socket + soldered fanout','BANK':'Eight capacitors, 2S4P','BANK_SENSOR':'Remote temperature PCB7',
          'SPLIT':'PCB10 JR splitter','ESP':'ESP32-S3 DevKitC / Wi-Fi','GNSS':'MAX-M10S + SMA','PI':'Pi Zero 2 W + microSD',
          'CAMERA':'Camera Module 3','CSI':'500 mm 22-to-15 FPC','COAX':'200 mm SMA coax','STOP':'Maintained two-pole operator'}
# Trace taps terminate in free sockets for high-impedance observations. No clips on fine-pitch IC pins.
TAPS = [('BB1','PCB11.3','pin2A'),('BB1','PCB11.4','pin5A'),('BB1','PCB11.5','pin8A'),
        ('BB1','PCB11.2','pin3W'),('BB2','PCB11.15','pin2A'),('BB2','PCB11.16','pin5A'),
        ('BB2','PCB11.17','pin8A'),('BB2','PCB11.21','pin3W')]
# Fit temporary insulated tails to the exposed solder lands on a bench copy of PCB11.
# A 100 mil solid male tail plugs into the named hole; all fixture leads end open.
def rows(file):
    with (RUN/(file+'.csv')).open() as f:
        return list(csv.DictReader(f))


def write_csv(path, records):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def xml(node):
    return ET.tostring(node,encoding='utf-8',xml_declaration=True)


def add(parent, tag, **attrs):
    return S(parent,tag,{k:str(v) for k,v in attrs.items()})


def text(parent,tag,string,**attrs):
    el=add(parent,tag,**attrs)
    el.text=string
    return el


def board_holes():
    svg=ET.parse(OUT/'library/Half_breadboard56a.svg')
    coords={}
    def visit(el,x,y):
        t=el.get('transform','')
        if t:
            m=re.fullmatch(r'translate\(([^, ]+)[, ]+([^, ]+)\)',t)
            if m:
                x+=float(m[1]); y+=float(m[2])
        id_=el.get('id','')
        if re.fullmatch('pin[0-9]+[A-Z]',id_):
            c=el.find('{*}circle')
            coords[id_]=x+float(c.get('cx')),y+float(c.get('cy'))
        for ch in el:
            visit(ch,x,y)
    visit(svg.getroot(),0,0)
    return coords


def plan():
    model=json.loads((ROOT/'configs/interconnect/model.json').read_text())
    parts={c['reference']:c for c in model['components'] if 'harness' in c['variants']}
    net_map={n.get('ref')+'.'+n.get('pin'):g.get('name') for g in ET.parse(RUN/'netlist.xml').findall('nets/net') for n in g.findall('node')}
    groups=defaultdict(dict)
    def expose(endpoint):
        ref,pin=endpoint.split('.',1)
        part=parts[ref]
        group=GROUPS.get(ref,part.get('physical_station',ref))
        node=part['pins'][pin]
        groups[group][endpoint]=(net_map[endpoint],node['name'])
    edges=[]
    for prefix,file,a,b in [('cut','wire-cut-list','from_pin','to_pin'),('mate','mating-schedule','end_a','end_b')]:
        for i,r in enumerate(rows(file),1):
            for key in [a,b]:
                expose(r[key])
            edges.append(dict(id=f'{prefix}-{i:03d}',a=r[a],b=r[b],net=r['net'],type=prefix,
                              medium=r.get('termination') or r['physical_medium'],limit_a=r['current_limit_a']))
    # The negative conductor of the purchased 305 mm pigtail lands on the charger ground.
    # It is supplied with J1102, so the cut list correctly does not count a purchased wire.
    expose('U201.27')
    edges.append(dict(id='pigtail-return',a='J1102.S',b='U201.27',net='GND',type='factory',
                      medium='305 mm fitted J1102 negative pigtail to PCB1 charger return land',limit_a='0.5'))
    # Modules, cables, loose mates, operator and service ports include all pins including unused positions.
    for ref,p in parts.items():
        if (p['kind'] in ('module','connector','panel','battery','cable','antenna','motor','servo','thermistor','supercapacitor')
                or ref in ['SW701','SW704','SW702','SW703','SW1101','PCB10','PCB11','JP201']):
            for pin in p['pins']:
                expose(ref+'.'+pin)
    for i,(board,a,hole) in enumerate(TAPS,1):
        edges.append(dict(id=f'fixture-{i:02d}',a=a,b=f'{board}.{hole}',net=net_map[a],type='fixture',
                          medium='Bench PCB11 numbered fanout land to insulated lead with 2.54 mm male tail',limit_a='observation only'))
    for i,(board,a,hole) in enumerate(TAPS,1):
        # Fan out to a second dedicated row. Rails already have distributed observation holes.
        if hole=='pin3W':continue
        row=int(hole[3:-1])
        edges.append(dict(id=f'fixture-jumper-{i:02d}',a=f'{board}.pin{row}B',b=f'{board}.pin{row+12}A',net=net_map[a],
                          type='fixture',medium='Insulated solid jumper; probe free holes B–E in destination row',limit_a='observation only'))
    return model,parts,groups,edges


# Local copper groups for the unpowered, unlinked bench assemblies. Only the fitted
# AWG20 leads specified in construction.json bridge these lands to the parent island.
ISOLATED_POWER_LANDS={'F1103.1':'PCB1 reserve fuse input',
                      'R801.1':'PCB5 compute shunt input',
                      'U802.8':'PCB5 eFuse / Pi PWR IN return'}
COAX_CENTER={'J1202.C','W1201.P.C','W1201.J.C','J1203.C'}


def local_conductor(group,name,net):
    """Identify the bare assembly conductor before installing any external wire."""
    if group=='COAX' and name in COAX_CENTER:
        return 'W1201 continuous coax center'
    return ISOLATED_POWER_LANDS.get(name,net)


def part_def(group,pins,parts):
    mid='afton045_'+group
    label=LABELS.get(group,parts.get(group,{}).get('value',group))
    module=ET.Element('module',{'moduleId':mid,'fritzingVersion':'1.0.1'})
    for tag,value in [('version','1'),('author','Autonomous Crawler Lab'),('title',group+' '+label),('label',group),('date','2026-12-05'),
                      ('description','Offboard connector review; pin labels cross-reference the accepted KiCad harness. Candidate termination drawing, not a dimensioned installation pattern. CC BY-SA 3.0.')]:
        text(module,tag,value)
    relevant_sheets=sorted({parts[n.split('.',1)[0]]['sheet'] for n in pins})
    text(module,'url','https://github.com/pwdel/autonomous-crawler-lab/tree/1bad75fd1d3c325ec945092d500d7b6dd06c1e3c/pcb/interconnect/harness')
    props=add(module,'properties')
    text(props,'property',', '.join(relevant_sheets),name='KiCad sheet')
    text(props,'property','Candidate custom assemblies require PCB layout and validation. Exact pad and pin IDs refer to the cited schematic.',name='construction')
    text(props,'property','Rover 045 '+group,name='family')
    views=add(module,'views')
    for v,layer in {**VIEWS,'iconView':'icon'}.items():
        add(add(add(views,v),'layers',image=('pcb' if v=='pcbView' else layer)+'/'+mid+'_'+layer+'.svg'),'layer',layerId=layer)
    ports=add(module,'connectors')
    buses=defaultdict(list)
    positions={}
    # Two facing edge columns, each pin legible at native zoom.
    width=370
    half=(len(pins)+1)//2
    height=max(70,58+half*14)
    svg=ET.Element('svg',dict(xmlns='http://www.w3.org/2000/svg',width=f'{width/90}in',height=f'{height/90}in',viewBox=f'0 0 {width} {height}'))
    drawing=add(svg,'g',id='breadboard')
    add(drawing,'rect',x=2,y=2,width=width-4,height=height-4,rx=6,fill='#eef3f3',stroke='#263d4e')
    add(drawing,'rect',x=2,y=2,width=width-4,height=26,rx=6,fill='#23516a')
    def label_text(x,y,value,size,fill,anchor='start'):
        text(drawing,'text',value,x=x,y=y,fill=fill,**{'font-family':'sans-serif','font-size':size,'text-anchor':anchor})
    label_text(10,19,group+'  '+label[:40],12,'#ffffff')
    def natural(name):
        return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)',name)]
    def columns():
        keys=sorted(pins,key=natural)
        if group in ('ESP','PI','PI_FANOUT','PCB11'):
            if group=='ESP':
                left=[k for k in keys if k.startswith('MOD1.J1.')]
                right=[k for k in keys if k.startswith('MOD1.J3.')]
            elif group=='PCB11':
                left=[k for k in keys if k.startswith('J1410.')]
                right=[k for k in keys if k.startswith('J1411.')]
            else:
                header='MOD3.J8.' if group=='PI' else 'J1301.'
                left=[k for k in keys if k.startswith(header) and int(k.split('.')[-1])%2==1]
                right=[k for k in keys if k.startswith(header) and int(k.split('.')[-1])%2==0]
            others=[k for k in keys if k not in left+right]
            return left+others[:half-len(left)]+right+others[half-len(left):]
        return keys
    for i,name in enumerate(columns()):
        net,desc=pins[name]
        cid=f'connector{i}'
        left=i<half
        x,y=(6 if left else width-6),48+(i%half)*14
        positions[name]=(cid,x,y)
        connector=add(ports,'connector',id=cid,name=name,type='female')
        island=local_conductor(group,name,net)
        text(connector,'description',name+' | '+desc+' | KiCad '+net+' | local conductor '+island)
        cv=add(connector,'views')
        for v,layer in VIEWS.items():
            add(add(cv,v),'p',layer=layer,svgId=cid+'pin')
        # RG174 is passive copper between differently labelled ports at opposite
        # ends of the one supplied cable. Preserve each connector's own label.
        buses[island].append(cid)
        add(drawing,'circle',id=cid+'pin',cx=x,cy=y,r=3.2,fill='#b89147',stroke='#55401f')
        label_text(x+(6 if left else -6),y+3,name+' '+desc[:12],8,'#172b38','start' if left else 'end')
    native_buses=add(module,'buses')
    for i,ids in enumerate(buses.values()):
        if len(ids)>1:
            bus=add(native_buses,'bus',id='copper'+str(i))
            for id_ in ids:
                add(bus,'nodeMember',connectorId=id_)
    assets={'part.'+mid+'.fzp':xml(module)}
    for layer in ('breadboard','schematic','copper1','icon'):
        drawing.set('id',layer)
        assets[f"svg.{'pcb' if layer=='copper1' else layer}.{mid}_{layer}.svg"]=xml(svg)
    return mid,assets,positions,width,height


def build():
    model,parts,groups,edges=plan()
    sketch=ET.Element('module',{'fritzingVersion':'1.0.1'})
    views=add(sketch,'views')
    for v in VIEWS:
        add(views,'view',name=v,backgroundColor='#ffffff',gridSize='0.1in',showGrid='0',alignToGrid='1')
    instances=add(sketch,'instances')
    assets={}
    points={}
    pin_records=[]
    # Ordered zones bring front and rear harness pairs together. Schedule IDs give endpoints at any zoom.
    zones=[['PANEL','PV_SWITCH','PCB1','PACK','J1104','MID_ADAPTER','PCB2','BMS_NTC','SOL_NTC'],
           ['BANK','BANK_NTC','BANK_SENSOR','PCB3','PCB4','PCB5','PI_FANOUT','PI','J1303','CSI','CAMERA'],
           ['STOP','PCB6','J1111','ESC','J1113','J1114','MOTOR','RX_CABLE','SPLIT','SERVO'],
           ['GNSS','COAX','AE1','PCB11','ESP']]
    names=[g for zone in zones for g in zone if g in groups]
    names+=sorted(set(groups)-set(names))
    layout=[]
    def instance(mid,i,title,x,y,layer):
        inst=add(instances,'instance',moduleIdRef=mid,modelIndex=i)
        text(inst,'title',title)
        v=add(add(inst,'views'),'breadboardView',layer=layer)
        add(v,'geometry',x=x,y=y,z=1 if layer=='breadboardbreadboard' else 2)
        return add(v,'connectors')
    def endpoint(name,index,cid,x,y,absolute,cons,layer):
        points[name]=(index,cid,absolute,cons,layer,x,y)
    for zone_i,zone in enumerate(zones+[sorted(set(groups)-set(g for z in zones for g in z))]):
        y=20
        for j,g in enumerate(zone):
            if g not in groups:continue
            idx=100+names.index(g)
            mid,extra,positions,w,h=part_def(g,groups[g],parts)
            if zone_i==4:
                x=1850+(j//7)*430
                if j%7==0:y=20
            else:
                x=20+zone_i*450
            cons=instance(mid,idx,g,x,y,'breadboard')
            assets.update(extra)
            for n,(cid,dx,dy) in positions.items():
                endpoint(n,idx,cid,dx,dy,(x+dx,y+dy),cons,'breadboard')
                ref,pin=n.split('.',1)
                p=parts[ref]
                pin_records.append(dict(assembly=g,endpoint=n,pin_label=p['pins'][pin]['name'],net=groups[g][n][0],bench_island=local_conductor(g,n,groups[g][n][0]),mpn=p['mpn'],native_sheet=p['sheet']))
            layout.append(dict(group=g,x=x,y=y,width=w,height=h))
            y+=h+65
    bb=ET.parse(OUT/'library/Half_breadboard.fzp').getroot()
    holes=board_holes()
    board_y=max(area['y']+area['height'] for area in layout if area['x']>=1370)+100
    for i,b in enumerate(('BB1','BB2')):
        x,y=1450+i*380, board_y
        c=instance(bb.get('moduleId'),20+i,b,x,y,'breadboardbreadboard')
        layout.append(dict(group=b,x=x,y=y,width=293,height=189))
        for h,(dx,dy) in holes.items():
            endpoint(b+'.'+h,20+i,h,dx,dy,(x+dx,y+dy),c,'breadboardbreadboard')
    pin_connect={}
    for i,e in enumerate(edges,1000):
        a,b=[points[e[k]] for k in ['a','b']]
        inst=add(instances,'instance',moduleIdRef='WireModuleID',modelIndex=i)
        text(inst,'title',e['id'])
        wire=add(add(inst,'views'),'breadboardView',layer='breadboardWire')
        (x,y),(xx,yy)=a[2],b[2]
        add(wire,'geometry',x=x,y=y,z=3,x1=0,y1=0,x2=xx-x,y2=yy-y,wireFlags=64)
        color=('#b23d25' if float(e['limit_a'])>=1 else '#526f93') if e['type']!='fixture' else '#00816b'
        if e['net']=='GND':color='#303940'
        add(wire,'wireExtras',mils=12,color=color,opacity=1,banded=0)
        wc=add(wire,'connectors')
        for end,(ix,cid,_,cons,layer,dx,dy) in enumerate((a,b)):
            wc_id='connector'+str(end)
            cp=add(wc,'connector',connectorId=wc_id,layer='breadboardWire')
            add(cp,'geometry',x=0,y=0)
            add(add(cp,'connects'),'connect',connectorId=cid,modelIndex=ix,layer=layer)
            if (ix,cid) not in pin_connect:
                cp=add(cons,'connector',connectorId=cid,layer=layer)
                add(cp,'geometry',x=dx,y=dy)
                pin_connect[ix,cid]=add(cp,'connects')
            add(pin_connect[ix,cid],'connect',connectorId=wc_id,modelIndex=i,layer='breadboardWire')
    assets['rover.fz']=xml(sketch)
    with ZipFile(OUT/'rover.fzz','w') as z:
        for name,data in sorted(assets.items()):
            z.writestr(ZipInfo(name,(2026,12,4,0,0,0)),data,compress_type=ZIP_DEFLATED)
    write_csv(OUT/'pin-index.csv',pin_records)
    write_csv(OUT/'connections.csv',edges)
    (OUT/'layout.json').write_text(json.dumps(layout,indent=2)+'\n')
    return len(groups),len(points),len(edges)


if __name__=='__main__':
    print(build())

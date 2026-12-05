"""Independent retained population and fabrication procurement records."""
from collections import defaultdict
from pathlib import Path
import json
import math
from experiments import mechanical_r2_material_plan as mfg

POPULATION='configs/mechanical-r2/retention-population.json'
MATERIALS='research/sources/mechanical-r2-materials-2026-12-05/materials.json'

def read(path):
    return json.loads(Path(path).read_text())

def stock_groups(plan):
    grouped=defaultdict(list)
    for label,spec in plan['parts'].items():
        code=spec['stock']
        if code not in plan['stocks']:raise ValueError('Unknown source material '+code)
        grouped[code].append(label)
    if set(grouped)!=set(plan['stocks']):raise ValueError('Unused stock selection')
    return grouped

def apply_materials(root,d):
    path=Path(root)/MATERIALS
    plan=mfg.finished_plan(read(path))
    mfg.splice_revision(d)
    stock_groups(plan)
    d['materials']=plan
    d['source_paths'].extend([mfg.MODULE,MATERIALS,*plan['sources']])
    for key,p in plan['parts'].items():
        r=d['instances'][key]
        q=plan['stocks'][p['stock']]
        r.update(stock_part=p,stock_ref='stock/'+p['stock'],
                 source_geometry=r['source'],source='053 fabrication candidate from '+q['material']+'. Inspect dimensions in the installed cut schedule.')

def apply_inventory(plan,rows):
    grouped=stock_groups(plan)
    for key,row in rows.items():
        members=set(row['instances'])
        selected=members & plan['parts'].keys()
        if not selected:continue
        if members!=selected:raise ValueError('Mixed material in physical row '+key)
        codes={plan['parts'][k]['stock'] for k in members}
        if len(codes)!=1:raise ValueError('Mixed material in physical row '+key)
        code=codes.pop()
        stock=plan['stocks'][code]
        row.update(stock_ref='stock/'+code,material=stock['material'],stock_mpn=stock['mpn'],
                   vendor_url=stock['vendor_url'],manual_url=stock['manual_url'],
                   density_g_cm3=stock.get('density_g_cm3'),quantity_unit='finished part',
                   procurement_quantity=0,procurement_unit='covered by stock',cost=None,price_basis=None,
                   reason='Purchase grouped stock for mechanical prototypes. Fabrication process and production cost remain open.',
                   source='053 stock selection, '+stock['manual_url'],physical_qualification=False)
    for code,labels in grouped.items():
        v=plan['stocks'][code];ref='stock/'+code
        rows[ref]=dict(v,reference=ref,quantity=0,quantity_unit='separately installed blanks',
                       instances=[],supplies=sorted(labels),description=v['material'],source=v['manual_url'],
                       disposition='stock for fabrication',mass=None,installed_mass_g=0,
                       reason='Used in the listed cuts. Unused material stays off vehicle.')

def contract(root):
    # Frozen prior labels and independently approved associations. The caller
    # supplies only its actual inventory and geometry, never a required list.
    root=Path(root)
    prior=read(root/POPULATION)
    rows=prior['inventory']
    material=root/MATERIALS
    apply_inventory(mfg.finished_plan(read(material)),rows)
    return prior['parents'],rows

def functional_errors(root,d,rows,shapes):
    parents,expected=contract(root)
    labels=set(parents)
    issues=[]
    required_plan=mfg.finished_plan(read(Path(root)/MATERIALS))
    if required_plan!=d.get('materials'):issues.append(dict(error='wrong_material_plan'))
    for label,material in required_plan['parts'].items():
        key='stock/'+material['stock']
        p=d['instances'].get(label,{})
        if p.get('stock_ref')!=key or p.get('stock_part')!=material:
            issues.append(dict(error='wrong_material_cut',part=label,required=key))
    physical=defaultdict(set)
    associated=set()
    for ref,required in expected.items():
        items=required['instances']
        labels.update(items)
        if not ref.startswith(('custom/','stock/')):
            for k in items:physical[k].add(ref)
        actual=rows.get(ref)
        if actual is None:
            issues.append(dict(error='missing_row',ref=ref,members=items))
            continue
        for field in ['quantity','quantity_unit','procurement_quantity','procurement_unit','mpn','included_in','instances','stock_ref','supplies']:
            value=required.get(field)
            v=actual.get(field)
            # Original nominal quantities for wire stock are independently
            # reconciled against the complete segment multiset in the caller.
            if isinstance(value,(float,int)) and isinstance(v,(float,int)):ok=math.isclose(v,value,rel_tol=0,abs_tol=1e-7)
            elif isinstance(value,list) and isinstance(v,list):ok=sorted(v)==sorted(value)
            else:ok=value==v
            if not ok:issues.append(dict(error='wrong_'+field,ref=ref,expected=value,actual=v))
        associated.update(actual['instances'])
    parts=d['instances']
    for k,p in parts.items():
        refs=set(p.get('references',[]))
        if p.get('reference'):refs.add(p['reference'])
        if refs!=physical[k]:issues.append(dict(error='wrong_physical_identity',id=k,actual=sorted(refs),expected=sorted(physical[k])))
    for ref in sorted(rows.keys()-expected.keys()):issues.append(dict(error='unregistered_row',ref=ref))
    for key in sorted(labels-(parts.keys()&shapes.keys())):issues.append(dict(error='missing_part',id=key))
    for key in sorted((parts.keys()|shapes.keys())-labels):issues.append(dict(error='unexpected_part',id=key))
    for key,par in parents.items():
        if parts.get(key,{}).get('parent')!=par:issues.append(dict(error='parent_mismatch',id=key,parent=par))
    routes=d.get('routing',{}).get('routes',{})
    def accountable(k,chain):
        if k in associated:return True
        if k not in parts or k in chain:return False
        p=parts[k].get('parent')
        if p is None:return False
        if p in rows:return rows[p]['quantity']>0
        if p in routes:p=routes[p]['shape']
        if p not in parts:p=k.split('/')[0]+'/'+p
        return accountable(p,chain|{k})
    for key in sorted(parts.keys()-associated):
        if not accountable(key,set()):issues.append(dict(error='unowned_part',id=key))
    return issues


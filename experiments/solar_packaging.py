"""Frozen solar assembly study. Only run() executes registered project cases.

Electronics are explicit assembly envelopes; panels retain supplier native STEP.
Inventory masses are ROW TOTALS, never multiplied by informational quantities.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import sys

from experiments import packaging_cad as base

ROOT=base.ROOT
DEFAULT_PROTOCOL=ROOT/'configs/solar/cad-protocol.json'


def resolve_cases(protocol, groups, inventory):
    """Assign every payload row once to a placed group; base/excluded stay out."""
    allocations={g['id']:g for g in groups['groups']}
    if len(allocations)!=len(groups['groups']):
        raise ValueError('Duplicate assembly group')
    payload=[r for r in inventory['components'] if r['scope']=='payload']
    if len({r['id'] for r in inventory['components']})!=len(inventory['components']):
        raise ValueError('Duplicate inventory component')
    for row in payload:
        if row['group'] not in allocations:
            raise ValueError(f"Unplaced payload inventory: {row['id']}")
        masses=[row[k] for k in ('mass_low_g','mass_nominal_g','mass_high_g')]
        if any(not math.isfinite(m) or m<0 for m in masses) or masses!=sorted(masses):
            raise ValueError(f"Invalid mass range: {row['id']}")
    cases=[]
    for frozen in protocol['cases']:
        case=deepcopy(frozen)
        selected=payload[:]
        for group,row_id in case.get('inventory_group_overrides',{}).items():
            candidates=[r for r in inventory['components'] if r['id']==row_id and r['group']==group]
            if len(candidates)!=1 or group not in allocations:
                raise ValueError('Invalid frozen inventory group replacement')
            selected=[r for r in selected if r['group']!=group]+candidates
        poses={p['id']:p for p in case.pop('placements',[])}
        if set(poses)-set(allocations):
            raise ValueError('Placement has unknown group')
        components=[]
        for name,allocation in allocations.items():
            rows=[r for r in selected if r['group']==name]
            c=deepcopy(allocation);c.update(poses.get(name,{}))
            for key,target in [('mass_nominal_g','mass_g'),('mass_low_g','mass_low_g'),
                               ('mass_high_g','mass_high_g')]:
                c[target]=sum(r[key] for r in rows)
            c['inventory_ids']=[r['id'] for r in rows]
            c['mass_basis']='Sum of inventory row totals; quantity informational; no volume density for electronics/panel'
            if c.get('subparts'):
                subparts=c.pop('subparts')
                if not math.isclose(sum(s['mass_fraction'] for s in subparts),1):
                    raise ValueError('Subpart mass fractions must sum to one')
                for sub in subparts:
                    item=deepcopy(c);item.update(sub)
                    item['min']=[c['min'][i]+sub['offset_mm'][i] for i in range(3)]
                    item['assembly_group']=name
                    for mass in ('mass_g','mass_low_g','mass_high_g'):
                        item[mass]=c[mass]*sub['mass_fraction']
                    components.append(item)
            else:
                components.append(c)
        case['components']=components
        case['mass_inventory_ids']=[r['id'] for r in selected]
        cases.append(case)
    return cases


def aggregate_mass(entries):
    """Weighted CG and cuboid + parallel-axis inertia; mm,g input, SI tensor."""
    if not entries:
        raise ValueError('Assembly requires mass entries')
    for row in entries:
        for key in ('mass_g','mass_low_g','mass_high_g'):
            value=row.get(key,row['mass_g'])
            if not math.isfinite(value) or value<0:
                raise ValueError('Mass must be finite and nonnegative')
        if not row.get('mass_low_g',row['mass_g'])<=row['mass_g']<=row.get('mass_high_g',row['mass_g']):
            raise ValueError('Mass range must contain nominal')
        if len(row['com_mm'])!=3 or not all(math.isfinite(x) for x in row['com_mm']):
            raise ValueError('Invalid center')
    result={'entries':entries,'inertia_basis':'Approximate uniform group AABB cuboids, native printed COM, parallel-axis aggregation; no measured internal inertia'}
    for label,key in [('nominal','mass_g'),('conservative','mass_high_g'),('low','mass_low_g')]:
        masses=[r.get(key,r['mass_g']) for r in entries]
        total=sum(masses)
        if total<=0: raise ValueError('Positive total required')
        cg=[sum(m*r['com_mm'][i] for m,r in zip(masses,entries))/total for i in range(3)]
        tensor=[[0.]*3 for _ in range(3)]
        for m,r in zip(masses,entries):
            kg=m/1000; d=[(r['com_mm'][i]-cg[i])/1000 for i in range(3)]
            size=[v/1000 for v in r['size_mm']]
            for i in range(3):
                for j in range(3):
                    tensor[i][j]+=kg*((sum(q*q for q in d) if i==j else 0)-d[i]*d[j])
                tensor[i][i]+=kg*sum(size[j]**2 for j in range(3) if j!=i)/12
        result[f'{label}_mass_g']=total
        result[f'{label}_com_mm']=cg
        result[f'{label}_inertia_kg_m2']=tensor
    return result


def _printed(case):
    parts=base._printed(case)
    for index,row in enumerate(case.get('panel_supports',[])):
        parts[f'panel-support-{index+1}']=base._box(row['size'],row['min'])
    for index,row in enumerate(case.get('mounts',[])):
        shape=base._box(row['size'],row['min'])
        for slot in row.get('slots',[]): shape-=base._box(slot['size'],slot['min'])
        parts[f'chassis-mount-{index+1}']=shape
    return parts


def collision_boxes(case):
    """Separate walls/floor/lid, tray and parts; excludes enclosure airspace."""
    l,w,h=case['outer_mm'];t=case['wall_mm'];f=case['floor_mm'];lid=case['lid_mm']
    boxes=[{'id':'floor','min':[0,0,0],'size':[l,w,f]},
           {'id':'wall-x0','min':[0,0,f],'size':[t,w,h-lid-f]},
           {'id':'wall-x1','min':[l-t,0,f],'size':[t,w,h-lid-f]},
           {'id':'wall-y0','min':[t,0,f],'size':[l-2*t,t,h-lid-f]},
           {'id':'wall-y1','min':[t,w-t,f],'size':[l-2*t,t,h-lid-f]},
           {'id':'lid','min':[0,0,h-lid],'size':[l,w,lid]}]
    if case.get('tray_z_mm') is not None:
        boxes.append({'id':'tray','min':[t+.5,t+.5,case['tray_z_mm']],
                      'size':[l-2*t-1,w-2*t-1,case['tray_mm']]})
        for index,x in enumerate((t,l-t-2)):
            boxes.append({'id':f'tray-ledge-{index}','min':[x,t,case['tray_z_mm']-3],
                          'size':[2,w-2*t,3]})
    if case.get('flanges'):
        for index,x in enumerate((-12,l-1)):
            boxes.append({'id':f'flange-{index}','min':[x,10,0],'size':[13,max(12,w-20),3]})
    if case.get('roof_shelf'):
        boxes.append({'id':'roof-shelf',**case['roof_shelf']})
    for kind in ('panel_supports','mounts','components'):
        for index,row in enumerate(case.get(kind,[])):
            if row.get('native_collision_boxes'):
                boxes.extend(row['native_collision_boxes'])
            else:
                boxes.append({'id':row.get('id',f'{kind}-{index}'),'min':row['min'],'size':row['size']})
    return boxes


def build_case(case, material_density_g_cm3=1.27):
    """Build one explicit assembly; failed fits remain reports, never filtered."""
    if not math.isfinite(material_density_g_cm3) or material_density_g_cm3<=0:
        raise ValueError('Positive finite print material density required')
    b=base._cad();case=deepcopy(case)
    printed=_printed(case)
    # Reuse material/keepout checking with exact native print parts below.
    solids=dict(printed);source_checks=[]
    for c in case['components']:
        if c.get('native_step_path'):
            path=Path(c['native_step_path'])
            if not path.is_absolute(): path=ROOT/path
            shape=b.import_step(path)
            raw=base._bounds(shape)
            if c.get('native_rotation_deg'):
                for axis,angle in zip((b.Axis.X,b.Axis.Y,b.Axis.Z),c['native_rotation_deg']):
                    if angle: shape=shape.rotate(axis,angle)
            oriented=base._bounds(shape)
            shape=shape.translate(tuple(c['min'][i]-oriented['min'][i] for i in range(3)))
            declared=c.get('datasheet_size_mm',c['size'])
            source_checks.append({'id':c['id'],'source_path':str(path),
                                  'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                                  'raw_bounds_mm':raw,'native_size_mm':oriented['size'],
                                  'datasheet_size_mm':declared,
                                  'matches_datasheet_within_0_1_mm':all(abs(x-y)<=.1 for x,y in zip(oriented['size'],declared)),
                                  'policy':'Native STEP is never scaled; datasheet mass is independent of homogeneous STEP volume'})
            if 'native_body_solid_index' in c:
                body=base._bounds(shape.solids()[c['native_body_solid_index']])
                source_checks[-1]['native_body_solid_bounds_mm']=body
                source_checks[-1]['native_body_note']='One laminate/backplate solid only; full body thickness may span multiple source solids'
            # Use the union envelope for containment/clearance/collision, preserve discrepancy.
            c['size']=[max(c['size'][i],oriented['size'][i]) for i in range(3)]
            c['native_collision_boxes']=[{'id':f"{c['id']}-solid-{index}",**base._bounds(s)}
                                          for index,s in enumerate(shape.solids())]
        else:
            shape=base._box(c['size'],c['min'])
        shape.label=c['id'];solids[c['id']]=shape
    cavity={'min':[case['wall_mm'],case['wall_mm'],case['floor_mm']],
            'size':[case['outer_mm'][0]-2*case['wall_mm'],case['outer_mm'][1]-2*case['wall_mm'],
                    case['outer_mm'][2]-case['lid_mm']-case['floor_mm']]}
    import itertools
    clearance=case.get('hard_clearance_mm',2)
    containment=[{'id':c['id'],'inside_with_margin':base.contained(c,cavity,clearance)}
                 for c in case['components'] if not c.get('external')]
    pairs=[{'a':a['id'],'b':c['id'],'gap_mm':base.signed_gap(a,c),
            'pass':base.signed_gap(a,c)>=clearance-1e-8}
           for a,c in itertools.combinations(case['components'],2)]
    checks=[];keepout_checks=[]
    for c in case['components']:
        for name,shape in printed.items():
            common=solids[c['id']] & shape;volume=0 if common is None else float(common.volume)
            checks.append({'component':c['id'],'printed_part':name,'intersection_mm3':volume,'pass':volume<1e-6})
    for k in case.get('keepouts',[]):
        for c in case['components']:
            if c['id']==k.get('owner'):continue
            gap=base.signed_gap(k,c)
            keepout_checks.append({'keepout':k['id'],'kind':k['kind'],'obstacle':c['id'],'gap_mm':gap,'pass':gap>=-1e-8})
        ks=base._box(k['size'],k['min'])
        for name,shape in printed.items():
            common=ks & shape;volume=0 if common is None else float(common.volume)
            keepout_checks.append({'keepout':k['id'],'kind':k['kind'],'obstacle':name,
                                   'intersection_mm3':volume,'pass':volume<1e-6})
    mass_entries=[]
    for name,shape in printed.items():
        volume=float(shape.volume);mass=volume*material_density_g_cm3/1000
        mass_entries.append({'name':name,'mass_g':mass,'mass_low_g':mass,'mass_high_g':mass,
                             'com_mm':base._center(shape),'size_mm':base._bounds(shape)['size'],
                             'volume_mm3':volume,'basis':'native material volume times declared density exactly once'})
        if not shape.is_valid or volume<=0:raise RuntimeError(f'Invalid printed solid {name}')
    for c in case['components']:
        mass_entries.append({'name':c['id'],'mass_g':c['mass_g'],
                             'mass_low_g':c.get('mass_low_g',c['mass_g']),
                             'mass_high_g':c.get('mass_high_g',c['mass_g']),
                             'com_mm':[c['min'][i]+c.get('mass_com_offset_mm',[x/2 for x in c['size']])[i] for i in range(3)],
                             'size_mm':c.get('mass_size_mm',c['size']),'inventory_ids':c.get('inventory_ids',[]),
                             'basis':c.get('mass_basis','Declared synthetic component mass'),
                             'mass_position_basis':c.get('mass_position_basis','Uniform allocated group envelope; internal mass distribution unmeasured')})
    for name,shape in solids.items():
        shape.label=name
        shape.color=b.Color(*((.55,.61,.68) if name in printed else (.1,.45,.3)))
        if 'panel'==name or 'pv-panel'==name:shape.color=b.Color(.12,.18,.31)
    assembly=b.Compound(children=list(solids.values()));assembly.label=case['id']
    report={'case_id':case['id'],'status':'executed_model_geometry',
            'component_representation':'Supplier native panel STEP; other groups are labeled installed-envelope allocations',
            'native_source_checks':source_checks,'hard_clearance_mm':clearance,
            'containment_checks':containment,'component_pair_checks':pairs,
            'printed_material_checks':checks,'keepout_checks':keepout_checks,
            'hard_envelope_pass':all(x['inside_with_margin'] for x in containment) and all(x['pass'] for x in pairs+checks),
            'represented_keepouts_pass':all(x['pass'] for x in keepout_checks),
            'printed_solids_valid':True,'assembly_bounds_mm':base._bounds(assembly),
            'mass_properties':aggregate_mass(mass_entries),'collision_boxes_mm':collision_boxes(case),
            'collision_policy':'Separate conservative wall/floor/lid/tray/group boxes; wall ports and slots remain filled in collision approximation; no full assembly airspace cube',
            'full_installation_pass':False,'stock_box_fit':'indeterminate_unmeasured',
            'unknown_gates':case.get('unknown_gates',[]),
            'interpretation':'Envelope/keepout results are geometry evidence only. Chassis attachment, thermal, RF, wiring and load ratings remain unvalidated.'}
    return {'case':case,'report':report,'printed_shapes':printed,'all_shapes':solids,'assembly':assembly}


def export_case(result, output_dir):
    files=base.export_case(result,Path(output_dir))
    path=Path(output_dir)/'export-coordinates.json'
    data=json.loads(path.read_text())
    data['component_models']='Supplier native panel STEP, other labeled envelope proxies; no unmeasured electronics detailed CAD claim'
    data['physics_collision_policy']=result['report']['collision_policy']
    path.write_text(json.dumps(data,indent=2)+'\n')
    path=Path(output_dir)/'assembly-meshes.json';data=json.loads(path.read_text())
    native={c['id'] for c in result['case']['components'] if c.get('native_step_path')}
    for row in data['objects']:
        if row['name'] in native:row['representation']='supplier-native-step'
    path.write_text(json.dumps(data,separators=(',',':'))+'\n')
    return files


def physics_payload(result, protocol, provenance):
    case=result['case'];report=result['report'];mass=report['mass_properties']
    origin=protocol['chassis_origin_in_cad_mm']
    def point(v):return [(v[i]-origin[i])/1000 for i in range(3)]
    boxes=[]
    for row in report['collision_boxes_mm']:
        boxes.append({'id':row['id'],'size_m':[x/1000 for x in row['size']],
                      'center_chassis_m':point([row['min'][i]+row['size'][i]/2 for i in range(3)])})
    return {'case_id':case['id'],'nominal_payload_kg':mass['nominal_mass_g']/1000,
            'conservative_payload_kg':mass['conservative_mass_g']/1000,
            'payload_com_chassis_m':point(mass['nominal_com_mm']),
            'conservative_payload_com_chassis_m':point(mass['conservative_com_mm']),
            'nominal_inertia_kg_m2':mass['nominal_inertia_kg_m2'],
            'conservative_inertia_kg_m2':mass['conservative_inertia_kg_m2'],
            'inertia_basis':mass['inertia_basis'],'collision_boxes':boxes,
            'group_mass_properties':mass['entries'],'coordinates':{
                'cad_axes':'+X forward,+Y left,+Z up','chassis_origin_in_cad_mm':origin,
                'mounting_pose':'Assumed shell center and deck height, unmeasured actual vehicle'},
            'hard_envelope_pass':report['hard_envelope_pass'],
            'represented_keepouts_pass':report['represented_keepouts_pass'],
            'installation_status':'indeterminate_real_vehicle','provenance':provenance}


def run(output_dir,protocol_path=DEFAULT_PROTOCOL):
    """Only committed preregistered inputs, pinned tools, and a fresh directory."""
    output_dir=Path(output_dir);base.require_fresh_output(output_dir)
    protocol=json.loads(Path(protocol_path).read_text())
    snapshot=base.committed_snapshot(ROOT,protocol['commit_required_paths'])
    versions={'python':platform.python_version(),'build123d':base._cad().__version__,
              'cadquery-ocp-novtk':importlib.metadata.version('cadquery-ocp-novtk')}
    for key,value in protocol['expected_tools'].items():
        if versions.get(key)!=value:raise RuntimeError(f'CAD tool mismatch: {key}')
    groups=json.loads((ROOT/protocol['groups_path']).read_text())
    inventory=json.loads((ROOT/protocol['inventory_path']).read_text())
    cases=resolve_cases(protocol,groups,inventory)
    output_dir.mkdir(parents=True)
    reports=[]
    for case in cases:
        result=build_case(case,protocol['material_density_g_cm3'])
        export_case(result,output_dir/case['id']);reports.append(result['report'])
        payload=physics_payload(result,protocol,{'study_id':protocol['study_id'],**snapshot})
        (output_dir/case['id']/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
        if case['id']==protocol['physics_payload_case']:
            (output_dir/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
    summary={'study_id':protocol['study_id'],'tools':versions,'source_snapshot':snapshot,
             'timestamp_utc':datetime.now(timezone.utc).isoformat(),'cases':reports}
    (output_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    outputs=[{'path':str(p.relative_to(output_dir)),'bytes':p.stat().st_size,
              'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(output_dir.rglob('*')) if p.is_file()]
    (output_dir/'run-manifest.json').write_text(json.dumps({'study_id':protocol['study_id'],
        'tools':versions,'source_snapshot':snapshot,'outputs':outputs,'command':sys.argv},indent=2)+'\n')
    return summary


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python -m experiments.solar_packaging NEW_OUTPUT_DIRECTORY')
    run(Path(sys.argv[1]))

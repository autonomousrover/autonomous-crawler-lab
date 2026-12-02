"""Preregistered enclosure geometry study; proxies are not supplier component CAD.

Only run() executes the registered project cases. Synthetic helper tests can use
build_case()/export_case() without reading the project configuration or registry.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import itertools
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROTOCOL = ROOT / 'configs/packaging/cad-protocol.json'


def _cad():
    import build123d
    return build123d


def _box(size, origin=(0, 0, 0)):
    if len(size) != 3 or any(not math.isfinite(float(x)) or x <= 0 for x in size):
        raise ValueError('Box dimensions must be finite and positive')
    b = _cad()
    return b.Box(*size, align=(b.Align.MIN,)*3).translate(tuple(origin))


def _bounds(shape):
    bb = shape.bounding_box()
    low = [float(v) for v in bb.min]
    high = [float(v) for v in bb.max]
    return {'min': low, 'size': [high[i]-low[i] for i in range(3)]}


def _center(shape):
    return list(map(float, shape.center(_cad().CenterOf.MASS)))


def signed_gap(a, b):
    """AABB distance; negative minimum penetration if all three axes overlap."""
    low = [max(a['min'][i], b['min'][i]) for i in range(3)]
    high = [min(a['min'][i]+a['size'][i], b['min'][i]+b['size'][i]) for i in range(3)]
    overlaps = [high[i]-low[i] for i in range(3)]
    if all(x >= 0 for x in overlaps):
        return -min(overlaps)
    return math.sqrt(sum(min(0., x)**2 for x in overlaps))


def contained(item, cavity, margin=0):
    return all(item['min'][i] >= cavity['min'][i]+margin-1e-8 and
               item['min'][i]+item['size'][i] <=
               cavity['min'][i]+cavity['size'][i]-margin+1e-8 for i in range(3))


def open_shell(size, wall=2, floor=2):
    """Native closed solid of an open container, all dimensions in millimetres."""
    l, w, h = size
    if min(l, w) <= 2*wall or h <= floor or min(wall, floor) <= 0:
        raise ValueError('Shell walls/cavity must have positive dimensions')
    return _box(size) - _box([l-2*wall, w-2*wall, h], [wall, wall, floor])


def mass_properties(entries, contingency_fraction):
    if contingency_fraction < 0:
        raise ValueError('Contingency cannot be negative')
    for row in entries:
        if not math.isfinite(row['mass_g']) or row['mass_g'] < 0:
            raise ValueError('Mass must be finite and nonnegative')
        if len(row['com_mm']) != 3 or not all(math.isfinite(v) for v in row['com_mm']):
            raise ValueError('Mass centre must have three finite coordinates')
    total = sum(row['mass_g'] for row in entries)
    if total <= 0:
        raise ValueError('Assembly mass must be positive')
    com = [sum(row['mass_g']*row['com_mm'][i] for row in entries)/total for i in range(3)]
    return {'nominal_mass_g': total,
            'conservative_mass_g': total*(1+contingency_fraction),
            'nominal_com_mm': com, 'conservative_com_mm': com,
            'contingency_fraction': contingency_fraction,
            'contingency_com_assumption': 'Proportional mass added at nominal assembly CG; high/offset CG is a separate physics sensitivity.',
            'entries': entries}


def physics_payload(mass, bounds, shell_size, deck_ground_mm, chassis_ground_mm, provenance):
    cg = mass['nominal_com_mm']
    return {'nominal_payload_kg': mass['nominal_mass_g']/1000,
            'conservative_payload_kg': mass['conservative_mass_g']/1000,
            'payload_size_m': [x/1000 for x in bounds['size']],
            'payload_box_center_chassis_m': [
                (bounds['min'][0]+bounds['size'][0]/2-shell_size[0]/2)/1000,
                (bounds['min'][1]+bounds['size'][1]/2-shell_size[1]/2)/1000,
                (bounds['min'][2]+bounds['size'][2]/2+deck_ground_mm-chassis_ground_mm)/1000],
            'payload_box_representation': 'FullassemblyAABBcollisionproxy; geometriccentre differs from weightedmassCOM. This box fills internal airspace and is not a measured chassis attachment.',
            'payload_com_chassis_m': [(cg[0]-shell_size[0]/2)/1000,
                                      (cg[1]-shell_size[1]/2)/1000,
                                      (cg[2]+deck_ground_mm-chassis_ground_mm)/1000],
            'coordinate_assumptions': {'cad_origin': 'shell lower-left-bottom',
                                       'cad_axes': '+X forward, +Y left, +Z up',
                                       'deck_ground_mm': deck_ground_mm,
                                       'chassis_origin_ground_mm': chassis_ground_mm,
                                       'vehicle_xy_origin': 'shell footprint centre; unmeasured mounting pose'},
            'provenance': provenance}


def _printed(case):
    """Three printable native solids; no electronics are emitted as print parts."""
    l, w, h = case['outer_mm']
    wall, floor, lid_t = case['wall_mm'], case['floor_mm'], case['lid_mm']
    base = open_shell([l, w, h-lid_t], wall, floor)
    if case.get('flanges'):
        for x in (-12, l-1):
            lug = _box([13, max(12, w-20), 3], [x, 10, 0])
            for y in (14, w-19):
                lug -= _box([7, 3, 5], [x+3, y, -1])
            base += lug
    tray_z = case.get('tray_z_mm')
    if tray_z is not None:
        # Ledges support tray at its edge; they avoid lower parts by height.
        for x in (wall, l-wall-2):
            base += _box([2, w-2*wall, 3], [x, wall, tray_z-3])
    # Service openings apply to the complete base, including added ledges.
    for port in case.get('ports', []):
        base -= _box(port['size'], port['min'])
    lid = _box([l, w, lid_t], [0, 0, h-lid_t])
    if case.get('roof_shelf'):
        shelf=case['roof_shelf']
        lid += _box(shelf['size'], shelf['min'])
    parts = {'base': base, 'lid': lid}
    if tray_z is not None:
        # Side clearances allow removal; wiring uses a dedicated rear notch.
        tray = _box([l-2*wall-1, w-2*wall-1, case['tray_mm']],
                    [wall+.5, wall+.5, tray_z])
        for cut in case.get('tray_notches', []):
            tray -= _box(cut['size'], cut['min'])
        parts['tray'] = tray
    for name, shape in parts.items():
        shape.label = name
        if not shape.is_valid or shape.volume <= 0:
            raise RuntimeError(f'Invalid printable solid: {name}')
    return parts


def build_case(case, material_density_g_cm3=1.27, contingency_fraction=.25):
    """Evaluate one explicit case; callers retain both passing and failed reports."""
    b = _cad()
    printed = _printed(case)
    components = case.get('components', [])
    keepouts = case.get('keepouts', [])
    clearance = case.get('hard_clearance_mm', 2)
    cavity = {'min':[case['wall_mm'], case['wall_mm'], case['floor_mm']],
              'size':[case['outer_mm'][0]-2*case['wall_mm'],
                      case['outer_mm'][1]-2*case['wall_mm'],
                      case['outer_mm'][2]-case['lid_mm']-case['floor_mm']]}
    containment=[]
    for c in components:
        if not c.get('external'):
            containment.append({'id':c['id'], 'inside_with_margin':contained(c,cavity,clearance)})
    pair_checks=[{'a':a['id'],'b':c['id'],'gap_mm':signed_gap(a,c),
                  'pass':signed_gap(a,c)>=clearance-1e-8}
                 for a,c in itertools.combinations(components,2)]
    solids = {**printed}
    for c in components:
        s = _box(c['size'], c['min']); s.label=c['id']; solids[c['id']]=s
    # Native material intersection avoids pretending hollow shell AABBs are solid.
    material_checks=[]
    for c in components:
        for name, shape in printed.items():
            common = solids[c['id']] & shape
            volume = 0. if common is None else float(common.volume)
            material_checks.append({'component':c['id'],'printed_part':name,
                                    'intersection_mm3':volume,'pass':volume<1e-6})
    keepout_checks=[]
    for k in keepouts:
        for c in components:
            if c['id'] == k.get('owner'):
                continue
            gap=signed_gap(k,c)
            keepout_checks.append({'keepout':k['id'],'obstacle':c['id'],
                                   'kind':k['kind'],'gap_mm':gap,'pass':gap>=-1e-8})
        ks=_box(k['size'],k['min'])
        for name,shape in printed.items():
            common=ks & shape
            volume=0. if common is None else float(common.volume)
            keepout_checks.append({'keepout':k['id'],'obstacle':name,
                                   'kind':k['kind'],'intersection_mm3':volume,
                                   'pass':volume<1e-6})
    mass_entries=[]
    for name,shape in printed.items():
        mass_entries.append({'name':name,'mass_g':float(shape.volume)*material_density_g_cm3/1000,
                             'com_mm':_center(shape),'basis':'native solid volume times declared material density',
                             'volume_mm3':float(shape.volume)})
    for c in components:
        if c.get('mass_g',0):
            mass_entries.append({'name':c['id'],'mass_g':c['mass_g'],
                                 'com_mm':[c['min'][i]+c['size'][i]/2 for i in range(3)],
                                 'basis':c.get('mass_basis','allocated point mass; not measured')})
    for row in case.get('additional_mass_entries',[]):
        mass_entries.append(dict(row))
    mass=mass_properties(mass_entries,contingency_fraction)
    for name,shape in solids.items():
        rgb=(.55,.58,.62) if name in printed else (.12,.48,.28)
        if name=='lid':rgb=(.62,.68,.78)
        if 'antenna' in name or 'coil' in name:rgb=(.15,.17,.20)
        if name=='camera':rgb=(.26,.29,.33)
        shape.color=b.Color(*rgb)
    assembly=b.Compound(children=list(solids.values())); assembly.label=case['id']
    hard_pass=all(x['inside_with_margin'] for x in containment) and all(x['pass'] for x in pair_checks+material_checks)
    report={'case_id':case['id'],'status':'executed_model_geometry',
            'stock_box_fit':'indeterminate_unmeasured',
            'component_representation':'labeled hard-envelope proxies, not supplier detailed component CAD',
            'hard_clearance_mm':clearance,'hard_envelope_pass':hard_pass,
            'containment_checks':containment,'component_pair_checks':pair_checks,
            'printed_material_checks':material_checks,'keepout_checks':keepout_checks,
            'represented_keepouts_pass':all(x['pass'] for x in keepout_checks),
            'printed_solids_valid':all(x.is_valid for x in printed.values()),
            'assembly_bounds_mm':_bounds(assembly),'mass_properties':mass,
            'mass_complete':not any(c.get('excluded_from_mass') for c in components),
            'mass_exclusions':[c['id'] for c in components if c.get('excluded_from_mass')],
            'unknown_gates':case.get('unknown_gates',[]),
            'full_installation_pass':False,
            'interpretation':'Hard-envelope and represented-keepout outcomes do not pass full RF, cabling, thermal, structure, actual chassis or stock-box fit gates.'}
    return {'case':case,'report':report,'printed_shapes':printed,'all_shapes':solids,
            'assembly':assembly}


def export_case(result, output_dir):
    """Export native STEP, printed STL, assembly GLB, mesh JSON and dimension SVG."""
    b = _cad(); output_dir.mkdir(parents=True,exist_ok=True)
    b.export_step(result['assembly'], output_dir/'assembly.step')
    b.export_gltf(result['assembly'],output_dir/'assembly.glb',binary=True,
                  linear_deflection=.1,angular_deflection=.2)
    files=['assembly.step','assembly.glb']
    (output_dir/'export-coordinates.json').write_text(json.dumps({
        'native_step_stl_and_mesh_json':'millimetres,+Zup',
        'gltf':'metres,+Yup',
        'gltf_transform_from_cad_mm':'[x,y,z] -> [x/1000,z/1000,-y/1000]',
        'source':'installed build123d0.13.0export_gltf rotatesX-90degrees and writes Unit.MM',
        'component_models':'all electronics are labeled envelope proxies',
        'keepout_boxes_mm':result['case'].get('keepouts',[])},indent=2)+'\n')
    files.append('export-coordinates.json')
    for name,shape in result['printed_shapes'].items():
        for ext,fn in [('step',b.export_step),('stl',b.export_stl)]:
            detached=deepcopy(shape);detached.parent=None
            fn(detached,output_dir/f'{name}.{ext}');files.append(f'{name}.{ext}')
    mesh_objects=[]
    for name,shape in result['all_shapes'].items():
        vertices,triangles=shape.tessellate(.1,.2)
        mesh_objects.append({'name':name,'representation':'printed-native-solid' if name in result['printed_shapes'] else 'component-envelope-proxy',
                             'vertices':[[float(q) for q in p] for p in vertices],
                             'triangles':[list(map(int,t)) for t in triangles],
                             'bounds_mm':_bounds(shape)})
    (output_dir/'assembly-meshes.json').write_text(json.dumps({'units':'mm','axes':'+Xforward,+Yleft,+Zup',
                                                             'objects':mesh_objects},separators=(',',':'))+'\n')
    files.append('assembly-meshes.json')
    _dimension_svg(result,output_dir/'dimensions-top.svg');files.append('dimensions-top.svg')
    (output_dir/'report.json').write_text(json.dumps(result['report'],indent=2)+'\n');files.append('report.json')
    return files


def _dimension_svg(result,path):
    c=result['case'];l,w,h=c['outer_mm'];scale=5;pad=100
    bounds=result['report']['assembly_bounds_mm'];minx=min(0,bounds['min'][0]);miny=min(0,bounds['min'][1])
    xoff=pad-minx*scale;yoff=pad-miny*scale
    def rect(row,fill,stroke,label):
        x,y=row['min'][:2];sx,sy=row['size'][:2]
        return (f'<rect x="{xoff+x*scale}" y="{yoff+y*scale}" width="{sx*scale}" height="{sy*scale}" '
                f'fill="{fill}" fill-opacity=".18" stroke="{stroke}"/>'
                f'<text x="{xoff+x*scale+3}" y="{yoff+y*scale+14}" font-size="11">{escape(label)}</text>')
    content=[rect({'min':[0,0,0],'size':[l,w,h]},'#777','#222','shell')]
    for comp in c.get('components',[]): content.append(rect(comp,'#159','#067',comp['id']))
    for k in c.get('keepouts',[]): content.append(rect(k,'#d90','#a60',k['id']))
    content.append(f'<text x="{pad}" y="35" font-size="16">{escape(c["id"])}: shell {l} × {w} × {h} mm; projected two-level proxy layout</text>')
    content.append(f'<text x="{pad}" y="60" font-size="13">Hard envelopes: {result["report"]["hard_envelope_pass"]}; stock box: INDETERMINATE. Filled boxes overlap in projection across levels.</text>')
    content.append(f'<text x="{pad}" y="85" font-size="12">+X forward →, +Y left ↓ in this top projection. Orange: separate service/RF zones. All components are envelope proxies.</text>')
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(bounds["size"][0]*scale+2*pad)}" height="{int(bounds["size"][1]*scale+2*pad)}" viewBox="0 0 {int(bounds["size"][0]*scale+2*pad)} {int(bounds["size"][1]*scale+2*pad)}"><rect width="100%" height="100%" fill="white"/>'+''.join(content)+'</svg>\n')


def require_fresh_output(path):
    if path.exists():
        raise FileExistsError(f'Run output must not already exist: {path}')


def committed_snapshot(root, relative_paths):
    """Verify bytes match HEAD, rejecting untracked, staged and dirty inputs."""
    def git(*args):
        return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL)
    try:
        commit=git('rev-parse','HEAD').decode().strip()
        rows=[]
        for name in relative_paths:
            current=(root/name).read_bytes()
            original=git('show',f'HEAD:{name}')
            if current != original:
                raise RuntimeError(f'Input differs from committed preregistration: {name}')
            rows.append({'path':name,'sha256':hashlib.sha256(current).hexdigest()})
        return {'commit':commit,'inputs':rows}
    except (subprocess.CalledProcessError,FileNotFoundError) as e:
        raise RuntimeError('All execution inputs and protocol must exist and be committed before running') from e


def resolve_cases(protocol,parts):
    """Resolve frozen placements against sourced envelope allocation sizes/masses."""
    allocations={p['id']:p for p in parts['parts']}
    cases=[]
    for frozen in protocol['cases']:
        case=json.loads(json.dumps(frozen))
        for c in case['components']:
            pid=c.get('part_id')
            if pid:
                p=allocations[pid];allocation=p['model_allocation']
                if 'size' not in c:
                    c['size']=list(allocation['hard_envelope_mm'])
                if c.get('rotate_xy'):
                    c['size'][:2]=c['size'][1::-1]
                if 'mass_g' not in c:
                    c['mass_g']=allocation['mass_allowance_g']
                c['source_ids']=p['source_ids']
        cases.append(case)
    return cases


def run(output_dir:Path,protocol_path:Path=DEFAULT_PROTOCOL):
    """Execute only committed frozen project cases into a new immutable run folder."""
    output_dir=Path(output_dir);protocol_path=Path(protocol_path)
    require_fresh_output(output_dir)
    protocol=json.loads(protocol_path.read_text())
    paths=list(protocol['commit_required_paths'])
    protocol_rel=str(protocol_path.resolve().relative_to(ROOT))
    if protocol_rel not in paths: raise RuntimeError('Selected protocol is not in committed input list')
    snapshot=committed_snapshot(ROOT,paths)
    parts=json.loads((ROOT/protocol['parts_path']).read_text())
    cases=resolve_cases(protocol,parts)
    version={'python':platform.python_version(),'build123d':_cad().__version__,
             'cadquery-ocp-novtk':importlib.metadata.version('cadquery-ocp-novtk')}
    for name,expected in protocol.get('expected_tools',{}).items():
        if version.get(name)!=expected:
            raise RuntimeError(f'Frozen CAD tool mismatch: {name} expected{expected},found{version.get(name)}')
    output_dir.mkdir(parents=True)
    reports=[]
    for case in cases:
        result=build_case(case,protocol['material_density_g_cm3'],protocol['contingency_fraction'])
        export_case(result,output_dir/case['id'])
        reports.append(result['report'])
        if case['id']==protocol['physics_payload_case']:
            provenance={'study_id':protocol['study_id'],'case_id':case['id'],**snapshot,
                        'mass_boundary':'Replaces original60g shell allocation with native base/lid/tray volume; all nonplastic allowances and cablemass retained.',
                        'uncertainty':'No measured vehicle or installed component geometry/mass/CG; RF/cable/thermal/mount gates unresolved.'}
            payload=physics_payload(result['report']['mass_properties'],result['report']['assembly_bounds_mm'],
                                    case['outer_mm'],protocol['deck_ground_mm'],protocol['chassis_origin_ground_mm'],provenance)
            payload['hard_envelope_pass']=result['report']['hard_envelope_pass']
            payload['represented_keepouts_pass']=result['report']['represented_keepouts_pass']
            payload['installation_status']='indeterminate_real_vehicle'
            (output_dir/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
    summary={'study_id':protocol['study_id'],'tools':version,'source_snapshot':snapshot,'cases':reports,
             'timestamp_utc':datetime.now(timezone.utc).isoformat()}
    (output_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    outputs=[]
    for p in sorted(output_dir.rglob('*')):
        if p.is_file():outputs.append({'path':str(p.relative_to(output_dir)),'bytes':p.stat().st_size,
                                       'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    manifest={'study_id':protocol['study_id'],'timestamp_utc':summary['timestamp_utc'],
              'tools':version,'source_snapshot':snapshot,'outputs':outputs,'command':sys.argv}
    (output_dir/'run-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return summary


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Usage: python -m experiments.packaging_cad NEW_OUTPUT_DIRECTORY')
    run(Path(sys.argv[1]))

"""Engineering repair of retained stage023 cable/printed-part interference.

Layouts and passages are informed by explicitly disclosed pre-freeze regression
tests. Earlier source/results are immutable; only run() records stage028 cases.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
import importlib.metadata
import itertools
import json
import math
from pathlib import Path
import platform
import sys

from experiments import solar_revision as prior

ROOT=prior.ROOT
DEFAULT_PROTOCOL=ROOT/'configs/solar/clearance-cad-protocol.json'
CABLES={'camera-cable','gnss-coax','pv-factory-lead','pv-extension-harness'}


def camera_route(case):
    b=prior.base._cad()
    height=100+case['camera_height_mm'];angle=case['fold_angle_deg']
    span=(112 if case['panel_variant']=='P126'else 148)+16
    side=65-span/2-16
    before=[prior.rotate_y([87,65,height],angle),prior.rotate_y([85,65,height],angle),
            prior.rotate_y([85,65,height+6],angle),prior.rotate_y([66,65,height+6],angle),
            prior.rotate_y([66,side,height+6],angle),
            [66,side,136],[66,side,98],[66,20,98],[66,20,88]]
    radius=10.;pitch=1.2;center=[40,40,82]
    def paths(turns):
        phase=math.pi;phi=phase+2*math.pi*turns
        start=[30,40,82];t0=prior._unit([0,-2*math.pi*radius,pitch])
        end=[center[0]+radius*math.cos(phi),center[1]+radius*math.sin(phi),82+pitch*turns]
        tangent=prior._unit([-2*math.pi*radius*math.sin(phi),2*math.pi*radius*math.cos(phi),pitch])
        lead_in=[start[i]-t0[i]*5 for i in range(3)];lead_out=[end[i]+tangent[i]*5 for i in range(3)]
        first=prior.rounded_path(before+[lead_in,start],5)
        coil=b.Wire([b.Helix(pitch=pitch,height=pitch*max(turns,1e-9),radius=radius,center=tuple(center)).rotate(b.Axis(tuple(center),(0,0,1)),180)])
        last=prior.rounded_path([end,lead_out,[65,25,78],[65,25,64]],5)
        return first,coil,last,phi
    turns=prior.solve_coil_turns(500,0,lambda t:sum(p.length for p in paths(t)[:3]))
    first,coil,last,phi=paths(turns);realized=[first,coil,last]
    def profile(path,end,xaxis):
        return b.Plane(origin=path.position_at(end),x_dir=xaxis,z_dir=path.tangent_at(end))*b.Rectangle(16,.2)
    first_shape=b.sweep([profile(first,0,(0,1,0)),profile(first,1,(-1,0,0))],first,multisection=True,transition=b.Transition.ROUND)
    coil_shape=b.sweep(profile(coil,0,(-1,0,0)),coil,is_frenet=True,transition=b.Transition.ROUND)
    last_shape=b.sweep([profile(last,0,(math.cos(phi),math.sin(phi),0)),profile(last,1,(0,1,0))],last,multisection=True,transition=b.Transition.ROUND)
    shapes=[first_shape,coil_shape,last_shape]
    continuous=all(prior._norm(prior._vector_sub(list(a.position_at(1)),list(c.position_at(0))))<1e-6
                   for a,c in zip(realized,realized[1:]))
    g1=all(prior._dot(list(a.tangent_at(1)),list(c.tangent_at(0)))>1-1e-7
           for a,c in zip(realized,realized[1:]))
    report={'allocated_length_mm':500,'realized_length_mm':sum(p.length for p in realized),
            'coil_radius_mm':10,'coil_turns':turns,'start_mm':before[0],'end_mm':[65,25,64],
            'endpoint_continuity_pass':continuous,'g1_join_tangents_match':g1,
            'profile_width_axis_at_camera':[0,1,0],
            'representation':'G1joined native ribbon segments, matched16x0.2mm joint profiles and radial coil; CSI widthY at both electrical endpoints; bend/twist unqualified'}
    report['repair']='Straight normal CSI termination legs; route15mm behind CF and16mm outboard of left post; original endpoints and500mm length retained'
    return shapes,report


def coax_route(case):
    width=112 if case['panel_variant']=='P126'else 148;ant_y=65+width/2+18
    shapes,report=prior.routed_auxiliary([[180,ant_y,118],[180,ant_y,97],[174,124,90]],
        [[116,40,88],[116,40,56],[116,44,56]],[144,88,84],6,2,200)
    report['repair']='Axial bounded bulkhead termination and printed bracket passthrough, then outward turn; original endpoints and200mm retained'
    return shapes,report


def pv_route(case,start,factory_external_mm,extension_mm):
    before=([start,[135,start[1],102],[155,65,102],[155,65,98]]if case['panel_variant']=='P126'else
            [start,[155,start[1],start[2]],[155,65,98]])
    before=before[:-1]+[[155,65,98],[155,35,98],[174,35,82]]
    def paths(turns):
        b=prior.base._cad();phi=2*math.pi*turns;end=[164+10*math.cos(phi),55+10*math.sin(phi),82+4*turns]
        tangent=prior._unit([-20*math.pi*math.sin(phi),20*math.pi*math.cos(phi),4])
        out=[end[i]+15*tangent[i]for i in range(3)]
        first=prior.rounded_path(prior._clean_points(before+[[174,55,82]]),5)
        coil=b.Wire([b.Helix(pitch=4,height=4*max(turns,1e-9),radius=10,center=(164,55,82))])
        after=prior.rounded_path([end,out,[out[0],out[1],60],[154,55,60],[154,55,32],[154,26,14]],5)
        return[first,coil,after]
    turns=prior.solve_coil_turns(factory_external_mm,extension_mm,lambda t:sum(p.length for p in paths(t)))
    realized=paths(turns);factory,extension=prior._sweep_partition(realized,factory_external_mm,1.6)
    done=0.;joint=None
    for path in realized:
        if done<=factory_external_mm<=done+path.length:
            joint=list(path.position_at((factory_external_mm-done)/path.length));break
        done+=path.length
    return {'factory_shapes':factory,'extension_shapes':extension,
        'report':{'factory_external_length_mm':factory_external_mm,'extension_length_mm':extension_mm,
          'realized_length_mm':sum(p.length for p in realized),'coil_turns':turns,'coil_radius_mm':10,'coil_pitch_mm':4,
          'start_mm':start,'end_mm':[154,26,14],'extension_join_mm':joint,
          'endpoint_continuity_pass':all(prior._norm(prior._vector_sub(list(a.position_at(1)),list(c.position_at(0))))<1e-6
                                        for a,c in zip(realized,realized[1:])),
          'repair':'P126 lower rail passage route; P105 retained factory path; exact source external length plus separately declared extension',
          'bend_gate':'Radii, coil transitions, connector dimensions and retention remain assumptions'}}


def apply_passages(printed,cuts):
    """Copy and cut declared PRINTED targets last; return actual removed material."""
    result={name:deepcopy(shape)for name,shape in printed.items()};records=[]
    for cut in cuts:
        if not cut['targets']or any(name not in printed for name in cut['targets']):
            raise ValueError('Passages may target declared printed parts only; never native PV/electronics/CF')
        if cut.get('kind')=='cylinder':
            shape=prior.tube_between(cut['start'],cut['end'],cut['diameter_mm'],0)
        else:shape=prior.base._box(cut['size'],cut['min'])
        if cut.get('camera_angle_deg'):shape=prior._move(shape,cut['camera_angle_deg'])
        for name in cut['targets']:
            before=float(result[name].volume);modified=result[name]-shape
            if not modified.is_valid or modified.volume<=0:
                raise ValueError('Passage removes or invalidates a printed part: '+name)
            removed=before-float(modified.volume)
            if removed<-1e-5:raise RuntimeError('A passage cannot add material')
            result[name]=modified
            records.append({'passage':cut['id'],'printed_part':name,'before_volume_mm3':before,
                            'after_volume_mm3':float(modified.volume),'removed_volume_mm3':max(0,removed),
                            'removed_mass_g':max(0,removed)*1.27/1000,
                            'reason':cut.get('reason','Declared cable/service passage')})
    return result,records


def intersection_outside_regions(first,second,regions):
    """Per-solid positive overlap; only explicit terminal volumes may be excepted."""
    total=outside=0.
    for a in first.solids():
        for c in second.solids():
            if prior.base.signed_gap(prior.base._bounds(a),prior.base._bounds(c))>=-1e-7:continue
            common=a&c
            if common is None or common.volume<=1e-8:continue
            total+=max(0,float(common.volume));remaining=common
            for region in regions:
                remaining=remaining-region
                if remaining is None:break
            if remaining is not None:outside+=max(0,float(remaining.volume))
    return total,outside


def terminal_regions(case,pv_report):
    height=100+case['camera_height_mm'];angle=case['fold_angle_deg'];ant_y=65+(112 if case['panel_variant']=='P126'else 148)/2+18
    def box(low,size):return prior.base._box(size,low)
    values={frozenset(('camera-cable','camera-body')):[prior._move(box([85,55,height-2],[4,20,4]),angle)],
      frozenset(('camera-cable','pi')):[box([55,15,63.8],[20,20,2.4])],
      frozenset(('gnss-coax','gnss-bulkhead')):[box([179.2,ant_y-.8,109.8],[1.6,1.6,8.4])],
      frozenset(('gnss-coax','gnss-antenna')):[box([179.2,ant_y-.8,117.8],[1.6,1.6,.5])],
      frozenset(('gnss-coax','gnss')):[box([112,43,52],[8,4,8])],
      frozenset(('pv-panel-body','pv-factory-lead')):[box([pv_report['start_mm'][i]-2 for i in range(3)],[4,4,4])]}
    for cable in ('pv-factory-lead','pv-extension-harness'):
        values[frozenset((cable,'pv-input-connector'))]=[box([151.8,21.8,9.8],[4.4,8.4,8.4])]
    if case['panel_variant']=='P105':
        values[frozenset(('pv-factory-lead','pv-extension-harness'))]=[
            box([v-2 for v in pv_report['extension_join_mm']],[4,4,4])]
    return values


def resolve_cases(protocol):
    base_protocol=json.loads((ROOT/protocol['base_protocol_path']).read_text())
    inventory=json.loads((ROOT/base_protocol['inventory_path']).read_text())
    groups=json.loads((ROOT/base_protocol['groups_path']).read_text())
    cases=prior.resolve_cases(base_protocol,groups,inventory)
    if [c['id']for c in cases]!=protocol['case_ids']:raise ValueError('Six frozen comparison IDs must be preserved')
    for case in cases:
        cuts=deepcopy(protocol['common_passages']+protocol['panel_passages'][case['panel_variant']])
        rear=deepcopy(protocol['camera_rear_passage'])
        rear['min']=[*rear.pop('min_x_y'),100+case['camera_height_mm']+rear.pop('z_offset_from_camera_mm')]
        rear['camera_angle_deg']=case['fold_angle_deg'];cuts.append(rear)
        coax=deepcopy(protocol['coax_passthrough']);ant_y=65+case['panel_spec']['body_size_mm'][1]/2+18
        coax['kind']='cylinder';coax['start']=[180,ant_y,coax.pop('z_min_mm')];coax['end']=[180,ant_y,coax.pop('z_max_mm')]
        cuts.append(coax);case['clearance_passages']=cuts
        case['unknown_gates']+=protocol['unknown_gates']
    return cases,inventory,base_protocol


def _owner(name,case):
    if name.startswith('camera-frame-'):return'camera-frame'
    if name in {'camera-body','camera-lens'}:return'camera'
    if name in {'pv-panel-body','pv-factory-lead'}:return'pv-panel'
    if name in {'pv-extension-harness','pv-input-connector'}:return'pv-harness'
    components={c['id']:c for c in case['components']}
    return components.get(name,{}).get('assembly_group',name)


def _cable_checks(shapes,regions):
    rows=[];seen=set()
    for cable in sorted(CABLES&shapes.keys()):
        for other,obstacle in shapes.items():
            key=frozenset((cable,other))
            if cable==other or key in seen:continue
            seen.add(key)
            gap=prior.base.signed_gap(prior.base._bounds(shapes[cable]),prior.base._bounds(obstacle))
            if gap>=-1e-7:continue
            allowed=regions.get(key,[]);total,outside=intersection_outside_regions(shapes[cable],obstacle,allowed)
            rows.append({'a':cable,'b':other,'aabb_gap_mm':gap,'intersection_mm3':total,
                         'outside_termination_region_mm3':outside,'bounded_terminal':bool(allowed),
                         'allowed_region_bounds_mm':[prior.base._bounds(r)for r in allowed],
                         'pass':outside<1e-6})
    return rows


def _keepout_checks(case,shapes):
    rows=[]
    for zone in case.get('keepouts',[]):
        shape=prior.base._box(zone['size'],zone['min'])
        for name,obstacle in shapes.items():
            if _owner(name,case)in zone.get('owners',[]):continue
            if prior.base.signed_gap(zone,prior.base._bounds(obstacle))>=-1e-7:continue
            volume=prior.intersection_volume(shape,obstacle)
            rows.append({'keepout':zone['id'],'obstacle':name,'kind':zone['kind'],
                         'intersection_mm3':volume,'pass':volume<1e-6})
    return rows


def build_case(case,inventory,density=1.27):
    """Declared pre-run repair regression helper; no archived artifact is edited."""
    b=prior.base._cad();result=prior.build_case(case,inventory,density)
    original=deepcopy(result['report']);shapes=dict(result['all_shapes'])
    old_pv=original['routes']['pv']
    pv=pv_route(case,old_pv['start_mm'],old_pv['factory_external_length_mm'],old_pv['extension_length_mm'])
    shapes['pv-factory-lead']=b.Compound(children=pv['factory_shapes'])
    if pv['extension_shapes']:shapes['pv-extension-harness']=b.Compound(children=pv['extension_shapes'])
    fpc,fpc_report=camera_route(case);shapes['camera-cable']=b.Compound(children=fpc)
    coax,coax_report=coax_route(case);shapes['gnss-coax']=b.Compound(children=coax)
    # Cut after EVERY printed addition and cable route is constructed.
    printed,removed=apply_passages(result['printed_shapes'],case['clearance_passages'])
    shapes.update(printed)
    regions=terminal_regions(case,pv['report']);cable_checks=_cable_checks(shapes,regions)
    noncable=[deepcopy(r)for r in original['component_pair_checks']if r['a']not in CABLES and r['b']not in CABLES]
    keepouts=_keepout_checks(case,shapes)
    entries=[];derived=[]
    for row in original['mass_properties']['entries']:
        name=row['name']
        if name in printed:
            entry=prior.native_mass_entry(name,printed[name],density,density,density,'PETG');derived.append(entry)
        else:
            entry=deepcopy(row)
            if name in result['carbon_shapes']:derived.append(entry)
            elif name in CABLES:
                target=shapes[name]
                if name=='pv-extension-harness':target=b.Compound(children=[target,shapes['pv-input-connector']])
                entry['com_mm']=prior.base._center(target);entry['size_mm']=prior.base._bounds(target)['size']
                entry['mass_position_basis']='Same frozen inventory mass distributed over repaired route; never cablevolume*density'
        entries.append(entry)
    mass=prior.previous.aggregate_mass(entries)
    ledger=prior.component_ledger(inventory,case['mass_inventory_ids'],derived)
    removed_mass=sum(r['removed_mass_g']for r in removed)
    if not math.isclose(original['mass_properties']['nominal_mass_g']-mass['nominal_mass_g'],removed_mass,abs_tol=1e-5):
        raise RuntimeError('Only declared printed material removal may change nominal mass')
    if not math.isclose(sum(r['counted_payload_nominal_g']for r in ledger),mass['nominal_mass_g'],abs_tol=1e-6):
        raise RuntimeError('All input rows + native material must reconcile once')
    shell_case=deepcopy(case);shell_case.update(components=[],panel_supports=[],mounts=[])
    boxes=prior.previous.collision_boxes(shell_case)
    for name,shape in shapes.items():
        if name in {'base','lid','tray'}:continue
        for index,solid in enumerate(shape.solids()):boxes.append({'id':f'{name}-{index}',**prior.base._bounds(solid)})
    for name,shape in shapes.items():
        shape.label=name
        shape.color=b.Color(*((.12,.18,.34)if name=='pv-panel-body'else(.56,.64,.64)if name in printed else(.15,.18,.20)if name in result['carbon_shapes']else(.2,.48,.34)))
    assembly=b.Compound(children=list(shapes.values()));assembly.label=case['id']
    report=deepcopy(original)
    printed_checks=[r for r in cable_checks if r['b']in printed]
    component_checks=noncable+[r for r in cable_checks if r['b']not in printed]
    valid=all(s.is_valid for s in shapes.values())
    report.update({'component_pair_checks':component_checks,'printed_material_checks':printed_checks,
       'keepout_checks':keepouts,'hard_envelope_pass':valid and all(r['inside_with_margin']for r in report['containment_checks'])and all(r['pass']for r in noncable+cable_checks),
       'represented_keepouts_pass':all(r['pass']for r in keepouts),'all_native_shapes_valid':valid,
       'printed_solids_valid':all(s.is_valid for s in printed.values()),'mass_properties':mass,
       'assembly_bounds_mm':prior.base._bounds(assembly),'collision_boxes_mm':boxes,
       'routes':{'pv':pv['report'],'camera_csi':fpc_report,'gnss_coax':coax_report},
       'passage_cuts':removed,'printed_mass_removed_g':removed_mass,
       'bounded_termination_policy':'Every cable/part pair checked, including shared owner. Only explicitly bounded connector/junction volumes excepted; remote penetration remains failure.',
       'repair_regression':{'prior_stage':'solar-service-revision-023',
         'prior_hard_envelope_pass':original['hard_envelope_pass'],
         'prior_failed_pairs':[r for r in original['component_pair_checks']if not r['pass']],
         'disclosure':'Geometry repair was informed by retained023failures and tested onall6casesbefore028freeze; not blind hypothesisvalidation.'},
       'interpretation':'Printed cable passages and routes repaired; no hardware fit, seal, connector, strainrelief, RF, strength, optics or branch-impact qualification.'})
    report['fold_sweep']['repair_monotonicity']='Rigid moving/fixed structure unchanged except printed material removed; prior conservative rigid sweep remains valid. Flexible cable motion between poses unqualified.'
    report['wheel_sweep']=prior.wheel_sweep_clearance(shapes)
    result.update(report=report,all_shapes=shapes,printed_shapes=printed,assembly=assembly,component_ledger=ledger)
    return result


def export_case(result,path):
    files=prior.export_case(result,path)
    target=Path(path)/'export-coordinates.json';data=json.loads(target.read_text())
    data['clearance_repair']={'prior_stage':'solar-service-revision-023',
        'printed_passage_cuts':result['report']['passage_cuts'],
        'bounded_terminal_policy':result['report']['bounded_termination_policy']}
    target.write_text(json.dumps(data,indent=2)+'\n')
    return files


def run(output_dir,protocol_path=DEFAULT_PROTOCOL):
    output_dir=Path(output_dir);prior.base.require_fresh_output(output_dir)
    protocol_path=Path(protocol_path).resolve();protocol=json.loads(protocol_path.read_text())
    if str(protocol_path.relative_to(ROOT))not in protocol['commit_required_paths']:
        raise ValueError('Executing protocol must be part of input closure')
    snapshot=prior.base.committed_snapshot(ROOT,protocol['commit_required_paths'])
    cases,inventory,base_protocol=resolve_cases(protocol)
    versions={'python':platform.python_version(),'build123d':prior.base._cad().__version__,
              'cadquery-ocp-novtk':importlib.metadata.version('cadquery-ocp-novtk')}
    for name,value in base_protocol['expected_tools'].items():
        if versions.get(name)!=value:raise RuntimeError('Pinned CAD version mismatch')
    output_dir.mkdir(parents=True);reports=[]
    for case in cases:
        result=build_case(case,inventory,base_protocol['material_density_g_cm3']);path=output_dir/case['id']
        export_case(result,path);reports.append(result['report'])
        payload=prior.physics_payload(result,base_protocol,{'study_id':protocol['study_id'],**snapshot})
        (path/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
        if case['id']==base_protocol['physics_payload_case']:
            (output_dir/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
    summary={'study_id':protocol['study_id'],'tools':versions,'source_snapshot':snapshot,
             'timestamp_utc':datetime.now(timezone.utc).isoformat(),'cases':reports,
             'regression_disclosure':protocol['regression_disclosure']}
    (output_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    outputs=[{'path':str(path.relative_to(output_dir)),'bytes':path.stat().st_size,
              'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
             for path in sorted(output_dir.rglob('*'))if path.is_file()]
    (output_dir/'run-manifest.json').write_text(json.dumps({'study_id':protocol['study_id'],'tools':versions,
       'source_snapshot':snapshot,'outputs':outputs,'command':sys.argv},indent=2)+'\n')
    return summary


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python -m experiments.solar_revision_clearance NEW_OUTPUT_DIRECTORY')
    run(Path(sys.argv[1]))

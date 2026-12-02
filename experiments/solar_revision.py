"""Separate frozen revision: cell-face-up panels, routed leads and folding camera.

Original supplier STEP and earlier runs remain unchanged. Only run() executes
project cases; helpers below support synthetic/source-orientation tests.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
import csv
import hashlib
import importlib.metadata
import itertools
import json
import math
from pathlib import Path
import platform
import sys

from experiments import packaging_cad as base
from experiments import solar_packaging as previous

ROOT=base.ROOT
DEFAULT_PROTOCOL=ROOT/'configs/solar/revision-cad-protocol.json'
PANEL_DEFAULTS={
 'P126':{'id':'P126','path':'configs/solar/source-cad/P126_3D.stp',
         'sha256':'a6aee577dab9c66c5f679ad6f324bc2c45dc0b6d53e6f80dd59b7176f5d505b9',
         'rotation_deg':[-90,0,-90],'removed_indices':[26,27,28,29,30,31],
         'junction_index':32,'front_indices':list(range(2,26)),
         'factory_length_mm':260.,'factory_internal_length_mm':10.65,
         'source_wire_core_length_mm':278.,'source_outer_bundle_index':28,
         'exit_raw_mm':[-8.88,5.12,25.5],'body_size_mm':[136,112,3.1],
         'factory_lead_mass_g':5.,'extension_mm':0},
 'P105':{'id':'P105','path':'configs/solar/source-cad/P105_3D.stp',
         'sha256':'831f743c6b58e2dfcb87ec837bc5c392923fef8a57a83069d96f4c5d32b19fe9',
         'rotation_deg':[0,0,90],'removed_indices':[13,14,15,16,17],
         'junction_index':12,'front_indices':list(range(1,11)),
         'factory_length_mm':100.,'factory_internal_length_mm':5.,'source_outer_bundle_index':13,
         'exit_relative_oriented_mm':[161.5,74.0815,4.75],
         'body_size_mm':[223,148,3.6],'factory_lead_mass_g':3.,'extension_mm':200.}}


def _vector_sub(a,b):return [a[i]-b[i] for i in range(3)]
def _norm(a):return math.sqrt(sum(x*x for x in a))
def _unit(a):
    length=_norm(a)
    if length<=1e-10:raise ValueError('Zero-length route leg')
    return [x/length for x in a]
def _dot(a,b):return sum(x*y for x,y in zip(a,b))
def _cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]


def rotate_y(point,angle_deg,hinge=(81,65,136)):
    a=math.radians(angle_deg);x,y,z=_vector_sub(point,hinge)
    return [hinge[0]+x*math.cos(a)+z*math.sin(a),hinge[1]+y,
            hinge[2]-x*math.sin(a)+z*math.cos(a)]


def camera_pose(height_above_lid_mm,angle_deg):
    center=rotate_y([95,65,100+height_above_lid_mm],angle_deg)
    vertices=[rotate_y([95+x,65+y,100+height_above_lid_mm+z],angle_deg)
              for x,y,z in itertools.product([-8,8],[-15,15],[-15,15])]
    low=[min(v[i]for v in vertices)for i in range(3)]
    high=[max(v[i]for v in vertices)for i in range(3)]
    a=math.radians(angle_deg)
    return {'center_mm':center,'bounds_mm':{'min':low,'size':[high[i]-low[i]for i in range(3)]},
            'lens_direction':[math.cos(a),0,-math.sin(a)]}


def component_ledger(inventory,selected_ids,derived):
    selected_ids=set(selected_ids);rows=[]
    for item in inventory['components']:
        row=deepcopy(item);row['input_scope']=item['scope']
        row['effective_scope']='payload'if item['id']in selected_ids else item['scope']if item['scope']=='base'else'excluded'
        row['counted_payload_nominal_g']=item['mass_nominal_g']if item['id']in selected_ids else 0.
        row['counted_payload_high_g']=item['mass_high_g']if item['id']in selected_ids else 0.
        row['origin']='frozen_inventory_row_total';rows.append(row)
    for item in derived:
        rows.append({'id':item['name'],'input_scope':'derived','effective_scope':'payload',
                     'group':item.get('material','native-material'),'quantity':1,
                     'mass_nominal_g':item['mass_g'],'mass_low_g':item['mass_low_g'],
                     'mass_high_g':item['mass_high_g'],'counted_payload_nominal_g':item['mass_g'],
                     'counted_payload_high_g':item['mass_high_g'],'mass_basis':item['basis'],
                     'origin':'native_material_volume','volume_mm3':item.get('volume_mm3')})
    return rows


def solve_coil_turns(factory_external_mm,extension_mm,length_function,max_turns=12):
    available=factory_external_mm+extension_mm
    if length_function(0)>available+1e-7:
        raise ValueError('Factory lead is too short: explicit extension required; never stretch source cable')
    low,high=0.,float(max_turns)
    if length_function(high)<available:raise ValueError('Allocated coil cannot accommodate cable length')
    for _ in range(40):
        mid=(low+high)/2
        if length_function(mid)<available:low=mid
        else:high=mid
    return (low+high)/2


def tube_between(start,end,outer_mm=4,inner_mm=3):
    b=base._cad();delta=_vector_sub(end,start);length=_norm(delta)
    if not 0<=inner_mm<outer_mm:raise ValueError('Tube bore must be smaller than outside diameter')
    shape=b.Cylinder(outer_mm/2,length,align=(b.Align.CENTER,b.Align.CENTER,b.Align.MIN))
    if inner_mm:shape-=b.Cylinder(inner_mm/2,length,align=(b.Align.CENTER,b.Align.CENTER,b.Align.MIN))
    return b.Plane(origin=start,z_dir=delta)*shape


def native_mass_entry(name,shape,density,low,high,material):
    volume=float(shape.volume)
    if not shape.is_valid or volume<=0:raise ValueError('Native material must be a valid positive-volume solid')
    return {'name':name,'mass_g':volume*density/1000,'mass_low_g':volume*low/1000,
            'mass_high_g':volume*high/1000,'volume_mm3':volume,'com_mm':base._center(shape),
            'size_mm':base._bounds(shape)['size'],'material':material,
            'basis':f'Native material volume times density {density}g/cm3 once; low/high {low}/{high} sensitivity'}


def rounded_path(points,radius_mm=5):
    """Tangent circular fillets for spatial polyline corners, preserving endpoints."""
    b=base._cad();edges=[];current=list(points[0])
    for a,corner,c in zip(points,points[1:],points[2:]):
        incoming=_unit(_vector_sub(corner,a));outgoing=_unit(_vector_sub(c,corner))
        angle=math.acos(max(-1,min(1,_dot(incoming,outgoing))))
        if angle<1e-8:continue
        if abs(math.pi-angle)<1e-7:raise ValueError('Route must not reverse at a zero-radius corner')
        offset=min(radius_mm*math.tan(angle/2),.45*_norm(_vector_sub(corner,a)),.45*_norm(_vector_sub(c,corner)))
        actual_radius=offset/math.tan(angle/2)
        start=[corner[i]-incoming[i]*offset for i in range(3)]
        end=[corner[i]+outgoing[i]*offset for i in range(3)]
        normal=_unit(_cross(incoming,outgoing));toward=_cross(normal,incoming)
        center=[start[i]+toward[i]*actual_radius for i in range(3)]
        bisector=_unit([start[i]+end[i]-2*center[i]for i in range(3)])
        middle=[center[i]+bisector[i]*actual_radius for i in range(3)]
        if _norm(_vector_sub(start,current))>1e-8:edges.append(b.Line(tuple(current),tuple(start)))
        edges.append(b.ThreePointArc(tuple(start),tuple(middle),tuple(end)));current=end
    if _norm(_vector_sub(points[-1],current))>1e-8:edges.append(b.Line(tuple(current),tuple(points[-1])))
    if not edges:raise ValueError('Route has no length')
    return b.Wire(edges)


def sweep_cable(path,radius_mm, ribbon_width_mm=None):
    b=base._cad();wire=b.Wire(path.edges());plane=b.Plane(origin=wire.position_at(0),z_dir=wire.tangent_at(0))
    profile=plane*(b.Rectangle(ribbon_width_mm,.2)if ribbon_width_mm else b.Circle(radius_mm))
    return b.sweep(profile,wire,is_frenet=False,transition=b.Transition.ROUND)


def panel_body(spec,front_z_mm=112,center_xy_mm=(95,65)):
    b=base._cad();path=ROOT/spec['path'];raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=spec['sha256']:raise ValueError('Supplier source bytes changed')
    source=b.import_step(path);solids=source.solids();retained=[i for i in range(len(solids))if i not in spec['removed_indices']]
    original_bounds=base._bounds(source);oriented=[]
    for solid in solids:
        for axis,angle in zip((b.Axis.X,b.Axis.Y,b.Axis.Z),spec['rotation_deg']):
            if angle:solid=solid.rotate(axis,angle)
        oriented.append(solid)
    kept=b.Compound(children=[oriented[i]for i in retained]);bounds=base._bounds(kept)
    offset=[center_xy_mm[0]-(bounds['min'][0]+bounds['size'][0]/2),
            center_xy_mm[1]-(bounds['min'][1]+bounds['size'][1]/2),
            front_z_mm-(bounds['min'][2]+bounds['size'][2])]
    moved=[s.translate(offset)for s in oriented]
    body=b.Compound(children=[moved[i]for i in retained]);body.label='pv-panel-body'
    junction=base._bounds(moved[spec['junction_index']])
    if 'exit_raw_mm'in spec:
        point=b.Vector(spec['exit_raw_mm'])
        for axis,angle in zip((b.Axis.X,b.Axis.Y,b.Axis.Z),spec['rotation_deg']):
            if angle:point=point.rotate(axis,angle)
        exit_mm=[x+y for x,y in zip(point,offset)]
    else:
        full_bounds=base._bounds(b.Compound(children=oriented))
        exit_mm=[full_bounds['min'][i]+spec['exit_relative_oriented_mm'][i]+offset[i]for i in range(3)]
    return {'shape':body,'solids':{i:moved[i]for i in retained},'retained_indices':retained,
            'removed_indices':list(spec['removed_indices']),'source_sha256':digest,'raw_bounds_mm':original_bounds,
            'junction_exit_mm':exit_mm,'factory_external_length_mm':spec['factory_length_mm']-spec['factory_internal_length_mm'],
            'native_laminate_bounds_mm':base._bounds(moved[0 if spec['id']=='P126'else 11]),
            'orientation':{'front_z_mm':front_z_mm,'front_normal':[0,0,1],
                           'cell_solid_indices':spec['front_indices'],'junction_solid_index':spec['junction_index'],
                           'junction_bottom_z_mm':junction['min'][2],
                           'junction_top_z_mm':junction['min'][2]+junction['size'][2],
                           'basis':'Cell-layer side faces +Z; junction box below laminate; no source geometry scaling'}}


def intersection_volume(a,b):
    """AABB reject then individual native-solid intersections, never compound Common."""
    volume=0.
    for first in a.solids():
        for second in b.solids():
            if base.signed_gap(base._bounds(first),base._bounds(second))>=-1e-7:continue
            common=first&second
            if common is not None:volume+=max(0,float(common.volume))
    return volume


def wheel_sweep_clearance(shapes,chassis_origin_cad_mm=(95,65,-28)):
    b=base._cad();rows=[]
    for spring in (-12,0,12):
        for index,(sx,sy)in enumerate(itertools.product((-1,1),repeat=2)):
            position=[chassis_origin_cad_mm[0]+sx*77.5,chassis_origin_cad_mm[1]+sy*55,
                      chassis_origin_cad_mm[2]-25+spring]
            wheel=b.Cylinder(30,20,align=(b.Align.CENTER,)*3).rotate(b.Axis.X,90).translate(position)
            for name,shape in shapes.items():
                gap=base.signed_gap(base._bounds(wheel),base._bounds(shape))
                rows.append({'spring_mm':spring,'wheel':index,'part':name,'aabb_gap_mm':gap,
                             'intersection_mm3':intersection_volume(wheel,shape)if gap<0 else 0.})
    gap=min(row['aabb_gap_mm']for row in rows)
    return {'minimum_aabb_gap_mm':gap,'clearance_goal_mm':3,'clearance_goal_met':gap>=3-1e-7,
            'samples':rows,'scope':'Same wheel cylinder radius30mm/width20mm and ±12mm spring geometry as frozen MuJoCo model; CAD static envelope, independent MuJoCo continuous preflight remains required'}


def _clean_points(points):
    result=[]
    for point in points:
        if not result or _norm(_vector_sub(point,result[-1]))>1e-7:result.append(point)
    return result


def _coil_paths(before_points,after_points,center,radius,pitch,turns):
    b=base._cad();start=[center[0]+radius,center[1],center[2]]
    angle=2*math.pi*turns;end=[center[0]+radius*math.cos(angle),center[1]+radius*math.sin(angle),center[2]+pitch*turns]
    before=rounded_path(_clean_points(before_points+[start]),5)
    after=rounded_path(_clean_points([end]+after_points),5)
    paths=[before]
    if turns>1e-8:paths.append(b.Wire([b.Helix(pitch=pitch,height=pitch*turns,radius=radius,center=tuple(center))]))
    paths.append(after)
    return paths


def _sweep_partition(paths,first_length,radius,ribbon_width=None):
    first=[];second=[];done=0.
    for path in paths:
        length=path.length;split=(first_length-done)/length
        if split>=1-1e-9:first.append(sweep_cable(path,radius,ribbon_width))
        elif split<=1e-9:second.append(sweep_cable(path,radius,ribbon_width))
        else:
            first.append(sweep_cable(path.trim(0,split),radius,ribbon_width))
            second.append(sweep_cable(path.trim(split,1),radius,ribbon_width))
        done+=length
    return first,second


def routed_lead(junction_exit,factory_external_mm,extension_mm):
    """Separate assumed rerouted factory bundle and any explicit extension."""
    center=[168,65,82];radius=10.;pitch=4.
    before=[junction_exit,[155,junction_exit[1],junction_exit[2]],[155,65,98]]
    after=[[154,65,32],[154,26,32],[154,26,14]]
    def paths(turns):return _coil_paths(before,after,center,radius,pitch,turns)
    turns=solve_coil_turns(factory_external_mm,extension_mm,lambda t:sum(p.length for p in paths(t)))
    realized=paths(turns);factory,extension=_sweep_partition(realized,factory_external_mm,1.6)
    length=sum(p.length for p in realized)
    return {'factory_shapes':factory,'extension_shapes':extension,'paths':realized,
            'report':{'factory_external_length_mm':factory_external_mm,'extension_length_mm':extension_mm,
                      'realized_length_mm':length,'coil_turns':turns,'coil_radius_mm':radius,'coil_pitch_mm':pitch,
                      'coil_center_mm':center,'minimum_route_without_coil_mm':sum(p.length for p in paths(0)),
                      'start_mm':junction_exit,'end_mm':[154,26,14],
                      'endpoint_continuity_pass':all(_norm(_vector_sub(list(a.position_at(1)),list(c.position_at(0))))<1e-6
                                                    for a,c in zip(realized,realized[1:])),
                      'representation':'New assumed native swept routing geometry, not supplier native cable. Factory length preserved after internal junction allowance; extension length separately allocated.',
                      'bend_gate':'10mm coil radius and filleted route assumptions; tangent transitions at coil joins and real vendor bend radius unqualified'}}


def routed_auxiliary(before,after,center,radius,pitch,length_mm,ribbon_width=None):
    def paths(turns):return _coil_paths(before,after,center,radius,pitch,turns)
    turns=solve_coil_turns(length_mm,0,lambda t:sum(p.length for p in paths(t)))
    realized=paths(turns);shapes,_=_sweep_partition(realized,length_mm,.6,ribbon_width)
    return shapes,{'realized_length_mm':sum(p.length for p in realized),'allocated_length_mm':length_mm,
                   'coil_turns':turns,'coil_radius_mm':radius,'start_mm':before[0],'end_mm':after[-1],
                   'endpoint_continuity_pass':all(_norm(_vector_sub(list(a.position_at(1)),list(c.position_at(0))))<1e-6
                                                for a,c in zip(realized,realized[1:])),
                   'bend_gate':'Routing, ribbon twist and bend radii are modeling assumptions; no cable-fatigue/connector validation'}


def _move(shape,angle):
    b=base._cad()
    return shape.rotate(b.Axis((81,65,136),(0,1,0)),angle)if angle else shape


def camera_structure(case):
    """Hinged outboard U frame; no post or fastener pierces the native panel."""
    b=base._cad();height=100+case['camera_height_mm'];span=case['panel_spec']['body_size_mm'][1]+16
    ys=[65-span/2,65+span/2];angle=case['fold_angle_deg'];printed={};carbon={};moving={}
    for side,y in zip(('left','right'),ys):
        post=tube_between([81,y,102],[81,y,140],10,7)
        pin=tube_between([81,y-5,136],[81,y+5,136],3.2,0)
        post-=base._box([16,7,12],[73,y-3.5,130])
        post-=pin
        printed[f'camera-hinge-post-{side}']=post
        inside=4 if side=='left'else 126
        printed[f'camera-outrigger-{side}']=base._box([8,abs(y-inside)+8,2],[77,min(y,inside)-4,100])
        collar=tube_between([81,y,132],[81,y,143],6.4,4.2)-pin
        collar=_move(collar,angle);printed[f'camera-rotating-collar-{side}']=collar
        moving[f'camera-rotating-collar-{side}']=_move(collar,-angle)
        carbon[f'camera-frame-{side}']=_move(tube_between([81,y,140],[81,y,height-4],4,3),angle)
        moving[f'camera-frame-{side}']=tube_between([81,y,140],[81,y,height-4],4,3)
        corner=base._box([8,8,10],[77,y-4,height-7])
        corner-=tube_between([81,y,height-8],[81,y,height],4.2,0)
        corner-=tube_between([81,y-5,height],[81,y+5,height],4.2,0)
        printed[f'camera-corner-{side}']=_move(corner,angle);moving[f'camera-corner-{side}']=corner
    cross=tube_between([81,ys[0],height],[81,ys[1],height],4,3)
    carbon['camera-frame-crossbar']=_move(cross,angle);moving['camera-frame-crossbar']=cross
    body=base._box([13,30,30],[87,50,height-15])
    lens=tube_between([100,65,height],[103,65,height],10,0)
    camera={'camera-body':_move(body,angle),'camera-lens':_move(lens,angle)}
    moving.update({'camera-body':body,'camera-lens':lens})
    for index,y in enumerate((48,77)):
        bracket=base._box([4,5,12],[83,y,height-6])
        bracket-=base._box([6,2.4,6],[82,y+1.3,height-3])
        printed[f'camera-pitch-slot-bracket-{index}']=_move(bracket,angle)
        moving[f'camera-pitch-slot-bracket-{index}']=bracket
    rear=base._box([2,30,18],[75,50,height-9])
    rear-=base._box([4,14,10],[74,58,height-5])
    for y in (50,76):rear+=base._box([2,4,4],[77,y,height-2])
    printed['camera-rear-empty-mount']=_move(rear,angle);moving['camera-rear-empty-mount']=rear
    a=math.radians(angle)
    view={'lens_center_mm':rotate_y([101.5,65,height],angle),
          'optical_axis_cad':[math.cos(a),0,-math.sin(a)],'up_axis_cad':[math.sin(a),0,math.cos(a)],
          'operational_view':angle==0,'scope':'Forward camera geometry only; field of view, image coverage and viewing near the ground unvalidated. Folded pose is parked.'}
    return printed,carbon,camera,moving,ys,view


def fold_sweep_check(panel_shape,moving,fixed_shapes=None):
    rows=[];fixed_checks=[]
    panel_bounds=base._bounds(panel_shape)
    fixed=[(name,shape,base._bounds(shape))for name,shape in (fixed_shapes or {}).items()]
    for angle in range(0,91,5):
        for name,shape in moving.items():
            moved=_move(shape,angle);moved_bounds=base._bounds(moved);gap=base.signed_gap(panel_bounds,moved_bounds)
            rows.append({'angle_deg':angle,'part':name,'panel_aabb_gap_mm':gap,
                         'intersection_mm3':intersection_volume(panel_shape,moved)if gap<0 else 0.})
            for other,obstacle,bounds in fixed:
                fixed_gap=base.signed_gap(moved_bounds,bounds)
                if fixed_gap>=-1e-7:continue
                volume=intersection_volume(moved,obstacle)
                fixed_checks.append({'angle_deg':angle,'moving_part':name,'fixed_part':other,
                                     'intersection_mm3':volume,'pass':volume<1e-6})
    bounds=[]
    for name,shape in moving.items():
        box=base._bounds(shape)
        for x,z in itertools.product((box['min'][0],box['min'][0]+box['size'][0]),
                                     (box['min'][2],box['min'][2]+box['size'][2])):
            dx,dz=x-81,z-136;angles=[0,math.pi/2]
            critical=math.atan2(-dx,dz)
            angles.extend(a for a in (critical,critical+math.pi,critical-math.pi)if 0<=a<=math.pi/2)
            bounds.append(min(136+dz*math.cos(a)-dx*math.sin(a)for a in angles))
    lower=min(bounds);panel_top=base._bounds(panel_shape)['min'][2]+base._bounds(panel_shape)['size'][2]
    return {'samples':rows,'sample_step_deg':5,'minimum_sampled_aabb_gap_mm':min(r['panel_aabb_gap_mm']for r in rows),
            'sampled_no_panel_penetration':all(r['intersection_mm3']<1e-6 for r in rows),
            'continuous_rotated_aabb_z_lower_bound_mm':lower,
            'continuous_panel_vertical_gap_lower_bound_mm':lower-panel_top,
            'fixed_structure_checks':fixed_checks,
            'sampled_no_fixed_penetration':all(r['pass']for r in fixed_checks),
            'continuous_bound_method':'Minimize each rigid native-part AABB corner Z(theta) analytically for0..90deg, including stationary points. Conservative for every intermediate rigid pose.',
            'scope':'Continuous vertical bound relative to panel; fixed hinges, antenna and enclosure checked at5deg samples with per-solid booleans. Flexiblecables excluded from rigid sweep; bend/fatigue, forces, optics and branch impact unvalidated.'}


def _component_mass(name,shape,c,fraction=1):
    return {'name':name,'mass_g':c['mass_g']*fraction,'mass_low_g':c['mass_low_g']*fraction,
            'mass_high_g':c['mass_high_g']*fraction,'com_mm':base._center(shape),
            'size_mm':base._bounds(shape)['size'],'inventory_ids':c.get('inventory_ids',[]),
            'mass_fraction_of_group':fraction,'basis':c['mass_basis'],
            'mass_position_basis':'Uniform routed/model group volume gives allocated mass center; no density-derived electronics or cable mass'}


def build_case(case,inventory,density=1.27):
    """Explicit synthetic/frozen-case helper, without reading project configuration."""
    b=base._cad();case=deepcopy(case);components={c['id']:c for c in case['components']}
    printed=previous._printed(case)
    for cut in case.get('roof_openings',[]):
        for name in ('base','lid','tray'):
            if name in printed:printed[name]-=base._box(cut['size'],cut['min'])
    panel=panel_body(case['panel_spec']);pvroute=routed_lead(panel['junction_exit_mm'],panel['factory_external_length_mm'],case['panel_spec']['extension_mm'])
    frame_print,carbon,camera,moving,ys,view=camera_structure(case);printed.update(frame_print)
    all_shapes={**printed,**carbon,**camera,'pv-panel-body':panel['shape']}
    owners={name:name for name in all_shapes};owners.update({name:'camera-frame'for name in carbon})
    owners.update({name:'camera'for name in camera})
    native_entries=[];derived=[];routes={'pv':pvroute['report']}
    for name,shape in printed.items():derived.append(native_mass_entry(name,shape,density,density,density,'PETG'))
    cf=case.get('carbon_density_g_cm3',{'nominal':1.6,'low':1.4,'high':1.8})
    for name,shape in carbon.items():derived.append(native_mass_entry(name,shape,cf['nominal'],cf['low'],cf['high'],'carbon-fiber-tube'))
    pv=components['pv-panel'];lead_fraction=(case['panel_spec']['factory_lead_mass_g']/pv['mass_g'])*panel['factory_external_length_mm']/case['panel_spec']['factory_length_mm']
    factory=b.Compound(children=pvroute['factory_shapes']);all_shapes['pv-factory-lead']=factory;owners['pv-factory-lead']='pv-panel'
    owners['pv-panel-body']='pv-panel'
    body_mass=_component_mass('pv-panel-body',panel['shape'],pv,1-lead_fraction)
    body_mass['com_mm']=[95,65,112-case['panel_spec']['body_size_mm'][2]/2]
    body_mass['size_mm']=case['panel_spec']['body_size_mm']
    body_mass['mass_position_basis']='Remaining manufacturer panel total allocated at laminate cuboid center, including unknown junction/internal-lead distribution; no homogeneous native-panel density or exact supplier inertia claimed'
    native_entries.extend([body_mass,_component_mass('pv-factory-lead',factory,pv,lead_fraction)])
    if 'camera'in components:
        native_entries.extend([_component_mass('camera-body',camera['camera-body'],components['camera'],.8),
                               _component_mass('camera-lens',camera['camera-lens'],components['camera'],.2)])
        for entry in native_entries[-2:]:entry['mass_position_basis']='Assumed80/20 body/lens split of one allocated camera row; no second camera'
    # PV terminal connector is a new allocation. It never stretches factory wire.
    connector=base._box([4,8,8],[152,22,10]);all_shapes['pv-input-connector']=connector;owners['pv-input-connector']='pv-harness'
    harness_row=next((r for r in inventory['components']if r['id']=='pv-branch-harness'),None)
    if 'pv-harness'in components and harness_row:
        allocation=components['pv-harness'];remaining=deepcopy(allocation);selected=deepcopy(allocation)
        selected['inventory_ids']=['pv-branch-harness'];remaining['inventory_ids']=[x for x in allocation['inventory_ids']if x!='pv-branch-harness']
        for field,key in [('mass_g','mass_nominal_g'),('mass_low_g','mass_low_g'),('mass_high_g','mass_high_g')]:
            selected[field]=harness_row[key];remaining[field]-=harness_row[key]
        if pvroute['extension_shapes']:
            extension=b.Compound(children=pvroute['extension_shapes']);all_shapes['pv-extension-harness']=extension;owners['pv-extension-harness']='pv-harness'
            # One allocation covers extension plus its connector, not another mass row.
            native_entries.append(_component_mass('pv-extension-harness',b.Compound(children=[extension,connector]),selected))
        else:native_entries.append(_component_mass('pv-branch-connector',connector,selected))
        components['pv-harness']=remaining
    antenna=components.get('gnss-antenna')
    if antenna:
        x,y,z=antenna['min'];center=[x+9.25,y+9.25,z]
        stalk=tube_between(center,[center[0],center[1],z+3.85],6.35,0)
        stalk+=tube_between([center[0],center[1],z+3.85],[center[0],center[1],z+41.85],18.5,0)
        all_shapes['gnss-antenna']=stalk;owners['gnss-antenna']='gnss-antenna';native_entries.append(_component_mass('gnss-antenna',stalk,antenna))
        bracket=base._box([8,center[1]-114+8,4],[176,110,100])
        bracket+=tube_between([180,center[1],104],[180,center[1],114],10,6.5)
        printed['gnss-stalk-bracket']=bracket;all_shapes['gnss-stalk-bracket']=bracket;owners['gnss-stalk-bracket']='gnss-stalk-bracket'
        derived.append(native_mass_entry('gnss-stalk-bracket',bracket,density,density,density,'PETG'))
        coax_shapes,coax_report=routed_auxiliary([[180,center[1],118],[174,124,90]],
            [[116,40,88],[116,40,56],[116,44,56]],[144,88,84],6,2,200)
        coax=b.Compound(children=coax_shapes);all_shapes['gnss-coax']=coax;owners['gnss-coax']='gnss-coax';routes['gnss_coax']=coax_report
        if 'gnss-coax'in components:native_entries.append(_component_mass('gnss-coax',coax,components['gnss-coax']))
    height=100+case['camera_height_mm'];angle=case['fold_angle_deg']
    fpc_before=[rotate_y([87,65,height],angle),rotate_y([81,65,height+3],angle),
                rotate_y([81,ys[0]-3,height+3],angle),[81,ys[0]-3,139],
                [81,ys[0]-3,104],[96,4,104],[96,4,88]]
    fpc_shapes,fpc_report=routed_auxiliary(fpc_before,[[65,25,64]],[40,26,82],10,1.2,500,16)
    fpc=b.Compound(children=fpc_shapes);all_shapes['camera-cable']=fpc;owners['camera-cable']='camera-cable';routes['camera_csi']=fpc_report
    if 'camera-cable'in components:native_entries.append(_component_mass('camera-cable',fpc,components['camera-cable']))
    special={'pv-panel','camera','gnss-antenna','gnss-coax','camera-cable'}
    for name,c in components.items():
        if name in special:continue
        if name=='gnss':
            shape=base._box(c['size'],c['min'])+tube_between([116,44,56],[116,46,56],6,0)
        elif name=='pi':
            shape=base._box(c['size'],c['min'])+base._box([6,4,2],[62,23,64])
        elif name=='gnss-bulkhead':
            x,y,z=[c['min'][i]+c['size'][i]/2 for i in range(3)]
            shape=tube_between([x,y,z-4],[x,y,z+4],6.35,0)
            shape+=tube_between([x,y,z],[x,y,z+2],8,0)
        elif name.startswith('hinge-hardware-'):
            x,y,z=[c['min'][i]+c['size'][i]/2 for i in range(3)]
            shape=tube_between([x,y-6,z],[x,y+6,z],3,0)
            for sign in (-1,1):shape+=tube_between([x,y+sign*5,z],[x,y+sign*7,z],5,0)
        else:shape=base._box(c['size'],c['min'])
        all_shapes[name]=shape;owners[name]=c.get('assembly_group',name)
        native_entries.append(_component_mass(name,shape,c))
    entries=derived+native_entries;mass=previous.aggregate_mass(entries)
    ledger=component_ledger(inventory,case['mass_inventory_ids'],derived)
    if not math.isclose(sum(r['counted_payload_nominal_g']for r in ledger),mass['nominal_mass_g'],abs_tol=1e-6):
        raise RuntimeError('Every input row + native material must reconcile exactly once')
    cavity={'min':[case['wall_mm'],case['wall_mm'],case['floor_mm']],
            'size':[case['outer_mm'][0]-2*case['wall_mm'],case['outer_mm'][1]-2*case['wall_mm'],case['outer_mm'][2]-case['floor_mm']-case['lid_mm']]}
    containment=[{'id':c['id'],'inside_with_margin':base.contained(c,cavity,case.get('hard_clearance_mm',2))}
                 for c in case['components']if not c.get('external')]
    contacts={frozenset(pair)for pair in case.get('intentional_contacts',[])}
    checks=[]
    for (name,a),(other,c)in itertools.combinations(all_shapes.items(),2):
        first,second=owners[name],owners[other]
        if first==second or(name in printed and other in printed):continue
        gap=base.signed_gap(base._bounds(a),base._bounds(c))
        if gap>=-1e-7:continue
        volume=intersection_volume(a,c);intentional=frozenset((first,second))in contacts
        checks.append({'a':name,'b':other,'a_group':first,'b_group':second,
                       'aabb_gap_mm':gap,'intersection_mm3':volume,'intentional_contact':intentional,
                       'pass':intentional or volume<1e-6})
    keepouts=[]
    for zone in case.get('keepouts',[]):
        shape=base._box(zone['size'],zone['min'])
        for name,obstacle in all_shapes.items():
            if owners[name]in zone.get('owners',[zone.get('owner')]):continue
            gap=base.signed_gap(zone,base._bounds(obstacle))
            if gap>=-1e-7:continue
            volume=intersection_volume(shape,obstacle)
            keepouts.append({'keepout':zone['id'],'obstacle':name,'kind':zone['kind'],
                             'intersection_mm3':volume,'pass':volume<1e-6})
    # Hollow shell decomposes into walls; every other native solid has its own box.
    shell_case=deepcopy(case);shell_case['components']=[];shell_case['panel_supports']=[];shell_case['mounts']=[]
    boxes=previous.collision_boxes(shell_case)
    for name,shape in all_shapes.items():
        if name in {'base','lid','tray'}:continue
        for index,solid in enumerate(shape.solids()):boxes.append({'id':f'{name}-{index}',**base._bounds(solid)})
    for name,shape in all_shapes.items():
        shape.label=name;shape.color=b.Color(*((.12,.18,.34)if name=='pv-panel-body'else(.16,.19,.21)if name in carbon else(.2,.48,.34)if name not in printed else(.58,.64,.64)))
    assembly=b.Compound(children=list(all_shapes.values()));assembly.label=case['id']
    flexible={'pv-factory-lead','pv-extension-harness','camera-cable','gnss-coax'}
    fixed_sweep={name:shape for name,shape in all_shapes.items()
                 if name not in moving and name not in flexible and name!='pv-panel-body'}
    fold=fold_sweep_check(panel['shape'],moving,fixed_sweep)
    wheel=wheel_sweep_clearance(all_shapes)
    report={'case_id':case['id'],'status':'executed_model_geometry','component_representation':'Retained supplier panel-body solids; separately assumed native routed cables; other electronics are envelope allocations',
            'native_source_checks':[{'panel':case['panel_variant'],'sha256':panel['source_sha256'],
                'retained_indices':panel['retained_indices'],'removed_factory_lead_connector_indices':panel['removed_indices'],
                'source_file_unchanged':True,'orientation':panel['orientation'],'raw_bounds_mm':panel['raw_bounds_mm'],
                'factory_centerline_length_mm':case['panel_spec']['factory_length_mm'],
                'factory_length_basis':'Outer insulated bundle centerline; original core and connector differ, no source cable stretching',
                'source_outer_bundle_index':case['panel_spec']['source_outer_bundle_index'],
                'source_wire_core_length_mm':case['panel_spec'].get('source_wire_core_length_mm'),
                'factory_internal_junction_allowance_mm':case['panel_spec']['factory_internal_length_mm'],
                'factory_external_length_mm':panel['factory_external_length_mm'],
                'native_laminate_bounds_mm':panel['native_laminate_bounds_mm'],
                'datasheet_body_mm':case['panel_spec']['body_size_mm']}],
            'camera_view':view,'camera_pose':camera_pose(case['camera_height_mm'],angle),'routes':routes,
            'containment_checks':containment,'component_pair_checks':checks,'printed_material_checks':[],
            'keepout_checks':keepouts,'hard_clearance_mm':case.get('hard_clearance_mm',2),
            'hard_envelope_pass':all(r['inside_with_margin']for r in containment)and all(r['pass']for r in checks),
            'represented_keepouts_pass':all(r['pass']for r in keepouts),'printed_solids_valid':all(s.is_valid for s in printed.values()),
            'mass_properties':mass,'assembly_bounds_mm':base._bounds(assembly),'collision_boxes_mm':boxes,
            'mass_complete_in_model':True,'inventory_row_count':len(inventory['components']),
            'selected_payload_inventory_ids':case['mass_inventory_ids'],
            'mass_boundary':'All selected inventory row totals once, plus every native PETG part and CF tube once; base and excluded inputs retained uncounted in component-ledger. Allocations are not weighed hardware.',
            'collision_policy':'Separated walls/tray/native-solid AABBs; ports conservatively filled; no complete assembly airspace box',
            'fold_sweep':fold,'wheel_sweep':wheel,'unknown_gates':case.get('unknown_gates',[]),
            'full_installation_pass':False,'stock_box_fit':'indeterminate_unmeasured',
            'interpretation':'No hardware fit/strength/FOV/branch-impact/battery qualification claim. Native routing, material and hinge geometry are hypotheses; original runs unchanged.'}
    return {'case':case,'report':report,'printed_shapes':printed,'carbon_shapes':carbon,
            'all_shapes':all_shapes,'assembly':assembly,'component_ledger':ledger}


def export_case(result,output_dir):
    output_dir=Path(output_dir);files=base.export_case(result,output_dir)
    path=output_dir/'assembly-meshes.json';data=json.loads(path.read_text())
    for row in data['objects']:
        name=row['name']
        if name=='pv-panel-body':row['representation']='supplier-native-retained-body-solids'
        elif name in result['carbon_shapes']:row['representation']='native-carbon-tube-material'
        elif name in {'pv-factory-lead','pv-extension-harness','gnss-coax','camera-cable'}:row['representation']='assumed-native-routed-cable'
        elif name in {'camera-body','camera-lens','gnss-antenna'}:row['representation']='native-component-envelope-proxy'
    path.write_text(json.dumps(data,separators=(',',':'))+'\n')
    path=output_dir/'export-coordinates.json';meta=json.loads(path.read_text())
    meta.update({'camera_view':result['report']['camera_view'],
                 'component_models':result['report']['component_representation'],
                 'chassis_origin_in_cad_mm':[95,65,-28],
                 'panel_body_mapping':result['report']['native_source_checks']})
    path.write_text(json.dumps(meta,indent=2)+'\n')
    rows=result['component_ledger']
    (output_dir/'component-ledger.json').write_text(json.dumps(rows,indent=2)+'\n')
    keys=list(dict.fromkeys(key for row in rows for key in row))
    with (output_dir/'component-ledger.csv').open('w',newline='')as stream:
        writer=csv.DictWriter(stream,fieldnames=keys);writer.writeheader()
        writer.writerows({k:json.dumps(v)if isinstance(v,(list,dict))else v for k,v in row.items()}for row in rows)
    files+=['component-ledger.json','component-ledger.csv']
    b=base._cad()
    for name,shape in result['carbon_shapes'].items():
        detached=deepcopy(shape);detached.parent=None
        b.export_step(detached,output_dir/f'{name}.step');files.append(f'{name}.step')
    return files


def resolve_cases(protocol,groups,inventory):
    cases=previous.resolve_cases(protocol,groups,inventory)
    for case in cases:case['carbon_density_g_cm3']=deepcopy(protocol['carbon_density_g_cm3'])
    return cases


def physics_payload(result,protocol,provenance):
    data=previous.physics_payload(result,protocol,provenance)
    data['camera_view']=result['report']['camera_view']
    data['revision_pose']={'panel':result['case']['panel_variant'],
                           'camera_height_above_lid_mm':result['case']['camera_height_mm'],
                           'fold_angle_deg':result['case']['fold_angle_deg']}
    data['wheel_clearance_geometry']=result['report']['wheel_sweep']
    data['coordinates'].update({'shell_bottom_cad_mm':0,'shell_bottom_world_mm':83,
                               'chassis_origin_world_mm':55})
    return data


def run(output_dir,protocol_path=DEFAULT_PROTOCOL):
    output_dir=Path(output_dir);base.require_fresh_output(output_dir)
    protocol_path=Path(protocol_path).resolve();protocol=json.loads(protocol_path.read_text())
    required=protocol['commit_required_paths']
    actual_protocol=str(protocol_path.relative_to(ROOT))
    if actual_protocol not in required:raise ValueError('Executing protocol itself must be in frozen input closure')
    snapshot=base.committed_snapshot(ROOT,required)
    versions={'python':platform.python_version(),'build123d':base._cad().__version__,
              'cadquery-ocp-novtk':importlib.metadata.version('cadquery-ocp-novtk')}
    for name,value in protocol['expected_tools'].items():
        if versions.get(name)!=value:raise RuntimeError('Pinned CAD version mismatch: '+name)
    groups=json.loads((ROOT/protocol['groups_path']).read_text());inventory=json.loads((ROOT/protocol['inventory_path']).read_text())
    cases=resolve_cases(protocol,groups,inventory);output_dir.mkdir(parents=True);reports=[]
    for case in cases:
        result=build_case(case,inventory,protocol['material_density_g_cm3']);path=output_dir/case['id']
        export_case(result,path);reports.append(result['report'])
        payload=physics_payload(result,protocol,{'study_id':protocol['study_id'],**snapshot})
        (path/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
        if case['id']==protocol['physics_payload_case']:
            (output_dir/'payload-for-physics.json').write_text(json.dumps(payload,indent=2)+'\n')
    summary={'study_id':protocol['study_id'],'tools':versions,'source_snapshot':snapshot,
             'timestamp_utc':datetime.now(timezone.utc).isoformat(),'cases':reports}
    (output_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    outputs=[{'path':str(path.relative_to(output_dir)),'bytes':path.stat().st_size,
              'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
             for path in sorted(output_dir.rglob('*'))if path.is_file()]
    (output_dir/'run-manifest.json').write_text(json.dumps({'study_id':protocol['study_id'],
        'tools':versions,'source_snapshot':snapshot,'outputs':outputs,'command':sys.argv},indent=2)+'\n')
    return summary


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python -m experiments.solar_revision NEW_OUTPUT_DIRECTORY')
    run(Path(sys.argv[1]))

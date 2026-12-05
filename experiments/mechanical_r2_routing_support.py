"""053 passive harness ribs and conditional, gravity-loaded wire clearance."""
import json
import math
from collections import defaultdict

from experiments import mechanical_r2_routing as r
from experiments.mechanical_r2_routing import arc, arc_point

PLAN='configs/mechanical-r2/routing-retention-053.json'
PDF='research/sources/mechanical-r2-routing-053/routing-epotek-301.pdf'
MATERIALS='research/sources/mechanical-r2-routing-053/routing-materials.json'
MODULE='experiments/mechanical_r2_routing_support.py'
MANUAL='https://products.meridianadhesives.com/storage/downloads/bjmbyotbrbkyg8dpbwqlggzjq4v5i0tw/301.pdf'
VENDOR='https://www.hisco.com/Product/301-8OZ-17997'
COPPER='https://alloys.copper.org/alloy/C11000'
DENSITY=25/(20/1.15+5/.87)
MPN='301-8OZ'
STOCK='custom/'+MPN
ROOT_BUDGET=.012
RELIEF=.82
RELIEF_FINISH=.10
INCIDENTAL_MARGIN=.50
EYE_HALF_LENGTH=8.

def split_guide(d):
    from experiments import mechanical_r2_study as st
    ins=d['instances']
    region=st.cad.primitive
    z=21.43403325088777
    deck=ins['frame/deck-0']
    floor=ins['frame/base']
    for part,sign,reach in [(deck,1,63-z),(floor,-1,z-2)]:
        st.union(part,region([178.3,137,z+3.8 if sign>0 else 2],[3.4,3,reach-3.8]))
        st.union(part,region([178.3,132.8,z if sign>0 else z-3.8],[3.4,11.9,3.8]))
        for y in [136.25,141.25]:
            st.cut(part,region([178.2,y-1.875,z-1.875],[3.6,3.75,3.75]))
    sites={}
    permissions=[]
    for i in range(2):
        k=f'harness/pack/main/{i}'
        path=ins[k]['path']
        at=0.
        for seg in map(arc,path):
            at+=seg['length_mm']
            if abs(seg['b'][0]-180)<1e-5:break
        else:raise ValueError('Main lead misses split guide')
        sites[k]=[[at,'split battery guide']]
        for anchor in [deck['id'],floor['id']]:
            permissions.append(dict(pair=[anchor,k],region=region([178.25,132.7,z-3.8],[3.5,12,7.6])))
    volume_mm3=3.4*(3*(61-7.6)+11.9*7.6-2*3.75**2)
    return dict(analytic_added_mm3=volume_mm3,halves=[floor['id'],deck['id']],sites=sites,permissions=permissions,
                section_mm=[3.75,3.75],engagement_mm=3.4,radial_gap_mm=.125*math.sqrt(2),
                release='The lower guide leaves with the floor. The leads can drop away from the upper half while unplugging. Verify floor seating, OD, lateral wear and guide strain.')

EYE=.080
LENGTH=1.25
PETG='research/sources/mechanical-r2-2026-12-05/raw/prusament-petg-tds.pdf'

def prepare(root,d):
    from experiments import mechanical_r2_study as st
    h=d['routing'];ins=d['instances']
    cfg=json.loads((root/PLAN).read_text())
    h['source_paths'].extend([PLAN,PDF,PETG,MATERIALS,MODULE])
    split=split_guide(d)
    groups=defaultdict(list);mapping={}
    for part in cfg['blocks']:
        groups[part['tree']].append(part)
        mapping[part['id']]=part['tree']
    held=defaultdict(list)
    bonds=[];spans={};gross=0;max_volume=0
    for rt in h['routes'].values():
        k=rt['shape']
        length=rt['check']['length_mm']
        sites=[[0.,'terminal A']]
        for i,(at,bid) in enumerate(cfg['sites'].get(k,[])):
            t=mapping[bid]
            label='tack/'+k.removeprefix('harness/')+'-'+str(i)
            held[t].append(dict(wire=k,at=at,bond=label,branch=bid))
            sites.append([at,t])
            bonds.append(label)
            od=ins[k]['od_mm']
            band=r.subpath(ins[k]['path'],at-LENGTH/2,at+LENGTH/2)
            patch=r.tube_descriptor(d,label,dict(od_mm=od+EYE*2,source=MANUAL,reference=None),band,od)
            patch.update(kind='tack',role='adhesive',mpn=MPN,retainer=t,wire=k)
            min_od=od-.1016 if rt['spec'].get('awg') in (20,22) else od
            max_volume+=math.pi*LENGTH*((od/2+EYE+.010)**2-(min_od/2)**2)
            gross+=math.pi*LENGTH*((od/2+EYE)**2-(od/2)**2)
        sites.extend(split['sites'].get(k,[]))
        sites.append([length,'terminal B'])
        stiff,mass,limit=stiffness_spec(rt)
        spans[k]=dict(sites=sites,limit_mm=limit,max_span_mm=max(b[0]-a[0]for a,b in zip(sites,sites[1:])),
                      stiffness_n_mm2=stiff,line_mass_g_mm=mass)
    trees={}
    for t,branches in groups.items():
        base=branches[0]['base']
        rec=dict(id=t,blocks=branches,anchor=base,wire_seats=held[t],radial_relief_mm=RELIEF)
        rec['bores']=[]
        for k,i,delta,*extent in cfg.get('bores',{}).get(t,[]):
            path=[ins[k]['path'][i]]
            rec['bores'].append(dict(wire=k,section=i,diameter_mm=ins[k]['od_mm']+2*delta,
                                     path=r.subpath(path,*extent) if extent else path,extent=extent))
        trees[t]=rec
        ins[base].setdefault('integral_guides',[]).append(rec)
    kit=8*28.349523125
    h['inventory_overrides'][STOCK]=dict(mpn='301/8OZ',quantity=len(bonds),quantity_unit='bonded tack band',
        description='EPO-TEK 301 metered into retained wire eyes after threading',
        procurement_quantity=1,procurement_unit='8 oz two-component kit',
        package_mass_g=kit,gross_volume_mm3=gross,alpha_tolerance_max_tack_mm3=max_volume,gross_mass_g=gross*DENSITY/1000,density_g_cm3=DENSITY,
        manual_url=MANUAL,vendor_url=VENDOR,source=MANUAL,unit_price_usd=93.22,
        price_basis=dict(source=VENDOR,observed_date='2026-12-05',basis='USD per 8 oz kit. Verify fill by mass.'),
        mass=dict(source='Volume of fitted bands × estimated cured density. Additive volumes of A:B at 20:5 by mass, SG 1.15/0.87. Measure cure shrinkage, spreading and actual density.'),
        process='Supplier limits mixed batches to 25 g. Verify pot life, cure and surface adhesion. Nominal tack volume excludes wicking. Measure actual dispensed mass.')
    h['retention']=dict(trees=trees,split=split,spans=spans,bonds=bonds,
        printed=dict(parent_ids=sorted(set(v['anchor']for v in trees.values())),
                     gross_added_volume_mm3=sum(math.prod(r.sub(b['high'],b['low']))for b in cfg['blocks']),
                     manual=PETG,density_g_cm3=1.27,procurement='Integral to existing printed parents. Count final native parent volumes only.'),
        eyes=dict(tack_length_mm=LENGTH,radial_gap_mm=EYE,bore_diameter_allowance_mm=.02,
                  alpha3051_od_mm=[1.524,1.6256],alpha3053_od_mm=[1.7018,1.8034],
                  alpha3051_bore_mm=[1.7656,1.8056],alpha3053_bore_mm=[1.9434,1.9834],
                  free_center_play_mm=[.07,.1408],bonded_play_proof_mm=.010,
                  other_crossings='Unrelated bore diameter is 1.64 mm larger than the maximum jacket diameter. Allow 0.10 mm radial finishing error. Require at least 0.50 mm remaining after both 1g motions. An intended eye extends at most 8 mm in either direction from its assigned tack.'),
        procedure='Print the integral skeleton and finish the curved guides with flexible abrasive cord and diameter gauges. Assemble the empty rack. Thread jacketed, unterminated ends through marked guides in route order with a draw cord. For J1102 draw the split, tinned ends before soldering. Stage a temporary draw line through each guide sequence while stacking the empty decks, and leave flexible dispensing access before fitting crowded neighbors. Verify bore finish and stock OD at each guide. Fixture all paths and inspect bends and continuity. Meter capillary tack bands into assigned eyes from an accessible guide mouth. The nominal band represents a minimum engagement within the bore. Actual resin may wick along the channel. Verify delivered mass and wetting on sectioned coupons and each installed band by optical inspection. Respect resin working time and product handling instructions. Cure before terminating or installing boards, battery and moving leads. Check assembly and dispensing access on the physical rack.',
        service='Closed eyes retain the wire mechanically. The tack must arrest axial slip and rotation. Replace the passive rack as a unit for field service. Bench wire replacement needs terminal extraction, cutting old leads, removal of cured bonds, bore requalification and rethreading. Split battery support opens with the underside. Receiver and donor leads are free of permanent rack bonds.',
        load_basis=dict(acceleration_g=1.,axis='arbitrary static direction',root_motion_budget_mm=ROOT_BUDGET,
                        source=COPPER,elastic_modulus_ksi=17000,rigidity_modulus_ksi=6400,
                        source_scope='Reference C11000. Actual tinned wire alloy, strand lay and effective stiffness require coupon testing.',
                        strand_mm=.254,strand_count=[7,10],bending_formula='n E π d⁴ / 64',torsion_formula='n G π d⁴ / 32',
                        alpha_criteria='Use isotropic bending/torsional rigidity below the independent straight-strand sums. No jacket stiffness credit. Effective minima 100/145 N mm² and mass ceilings 6/8 g/m must be verified on finished cables.',
                        oem_criteria='Factory wire stiffness and mass are required coupon limits. Verify terminal stiffness, residual bending stress, creep and delivered shape. The calculated envelope covers 1g at rest. Shock, vibration and handling require separate bench tests.'))
    h['retention']['coverage']=coverage(d,ins)

def coverage(d,shapes):
    h=d['routing']['retention']
    expected=set(h['bonds'])
    present={k for k in shapes if k.startswith('tack/')}
    guide_ids=[x['id'] for k in shapes if k in d['instances']for x in d['instances'][k].get('integral_guides',[])]
    missing=set(h['trees'])-set(guide_ids)
    failures=[]
    for k,p in h['spans'].items():
        if k not in shapes:failures.append(k);continue
        sites=p['sites']
        for a,b in zip(sites,sites[1:]):
            if b[0]<=a[0] or b[0]-a[0]>p['limit_mm']+1e-5:failures.append(k)
        for at,t in sites[1:-1]:
            if t=='split battery guide':
                if set(h['split']['halves'])-set(shapes):failures.append(t)
                continue
            if t not in h['trees']:failures.append(t);continue
            rec=h['trees'][t]
            if rec['anchor'] not in shapes:failures.append(t)
    return {'pass':expected==present and not (failures or missing) and len(guide_ids)==len(h['trees']),
            'missing':sorted(expected-present),'extra':sorted(present-expected),'missing_features':sorted(missing),
            'broken':failures,'feature_count':len(guide_ids),'tack_count':len(expected)}
def clamped_response(path,stiffness,line_mass,step_mm=1.):
    """Linear 3D elastic rod at 1g. Terminal reaction enforces six fixed end coordinates."""
    import numpy as np
    seg=list(map(arc,path))
    pos=[];width=[]
    for p in seg:
        n=max(1,math.ceil(p['length_mm']/step_mm))
        h=p['length_mm']/n
        for i in range(n):
            pos.append(arc_point(p,(i+.5)*h))
            width.append(h)
    x=np.array(pos)-seg[0]['a']
    h=np.array(width)[:,None,None]
    def skew(v):
        m=np.zeros((len(v),3,3))
        m[:,0,1]=-v[:,2];m[:,1,0]=v[:,2]
        m[:,0,2]=v[:,1];m[:,2,0]=-v[:,1]
        m[:,1,2]=-v[:,0];m[:,2,1]=v[:,0]
        return m
    def integrate(a):return np.cumsum(a,axis=0)-.5*a
    cross_x=skew(x)
    i3=np.tile(np.eye(3),(len(x),1,1))
    remainder=h.sum()-integrate(h)
    q=line_mass*.00980665
    f=remainder*i3*q
    moment=(np.sum(h*cross_x,axis=0)-integrate(h*cross_x)-cross_x*remainder)*q
    # Six unknown terminal force and couple components. Minimize complementary
    # energy, including isotropic axial/shear stiffness (N) and bending/twist (N mm²).
    axial=1000.
    end=np.array(seg[-1]['b'])-seg[0]['a']
    a=np.concatenate([skew(end-x),i3],axis=2)
    b=np.concatenate([i3,0*i3],axis=2)
    ta=a.transpose(0,2,1)*h/stiffness;tb=b.transpose(0,2,1)*h/axial
    reaction=-np.linalg.solve(np.sum(ta@a+tb@b,axis=0),np.sum(ta@moment+tb@f,axis=0))
    rotation=(moment+a@reaction)*h/stiffness
    u=integrate((f+b@reaction)*h/axial+cross_x@rotation)-cross_x@integrate(rotation)
    delta=np.linalg.svd(u,compute_uv=False)[:,0].max()
    forces=[reaction[:3]+np.eye(3)*q*h.sum(),reaction[:3]]
    moments=[q*np.sum(h*cross_x,axis=0)+skew(end[None,:])[0]@reaction[:3]+reaction[3:],reaction[3:]]
    return dict(deflection_mm=float(delta),load_n=float(q*h.sum()),
                reactions_n=[float(np.linalg.norm(v,ord=2)) for v in forces],
                moments_n_mm=[float(np.linalg.norm(v,ord=2)) for v in moments])

def stiffness_spec(route):
    key=route['shape']
    if '/pack/main' in key:return 400.,.033,65.
    if '/pack/balance' in key:return 45.,.007,65.
    if '/donor-servo' in key:return 35.,.006,30.
    if '/receiver' in key:return 35.,.006,75.
    if '/pigtail' in key:return 130.,.014,70.
    return (145.,.008,70.) if route['spec']['awg']==20 else (100.,.006,70.)
def pin_response(path,sites,stiffness,line_mass,play,step_mm=1.):
    """3D rod pinned transversely at each guide, free to rotate and slide axially."""
    import numpy as np
    length=sum(v['length_mm']for v in map(arc,path))
    pos=[];width=[];bands=[];pins=[];directions=[]
    for i,(a,b)in enumerate(zip([0,*sites],[*sites,length])):
        seg=list(map(arc,r.subpath(path,a,b)))
        for p in seg:
            n=max(1,math.ceil(p['length_mm']/step_mm))
            h=p['length_mm']/n
            for j in range(n):
                pos.append(arc_point(p,(j+.5)*h));width.append(h);bands.append(i)
        pins.append(p['b']);directions.append(p['exit'])
    x=np.array(pos)-path[0][0]
    pins=np.array(pins)-path[0][0]
    h=np.array(width)[:,None,None];bands=np.array(bands)
    def skew(v):
        m=np.zeros((len(v),3,3))
        m[:,0,1]=-v[:,2];m[:,1,0]=v[:,2]
        m[:,0,2]=v[:,1];m[:,2,0]=-v[:,1]
        m[:,1,2]=-v[:,0];m[:,2,1]=v[:,0]
        return m
    def integrate(a):return np.cumsum(a,axis=0)-.5*a
    cross_x=skew(x)
    i3=np.tile(np.eye(3),(len(x),1,1))
    remainder=h.sum()-integrate(h)
    q=line_mass*.00980665
    f=remainder*i3*q
    moment=(np.sum(h*cross_x,axis=0)-integrate(h*cross_x)-cross_x*remainder)*q
    axial=1000.
    ma=[skew(pins[-1]-x),i3];mb=[i3,0*i3]
    for i,pt in enumerate(pins[:-1]):
        t=directions[i]
        n=r.unit(r.cross(t,[0,1,0]if abs(t[1])<.8 else [1,0,0]))
        b=np.array([n,r.cross(t,n)]).T
        active=(bands<=i)[:,None,None]
        ma.append((skew(pt-x)@b)*active)
        mb.append(b*active)
    a=np.concatenate(ma,axis=2);b=np.concatenate(mb,axis=2)
    ta=a.transpose(0,2,1)*h/stiffness;tb=b.transpose(0,2,1)*h/axial
    K=np.sum(ta@a+tb@b,axis=0)
    gap=np.eye(6+2*len(sites))[:,6:]*np.repeat(play,2)
    rhs=np.concatenate([-np.sum(ta@moment+tb@f,axis=0),gap],axis=1)
    reaction=np.linalg.solve(K,rhs)
    rot=a@reaction;rot[:,:,:3]+=moment
    rot*=h/stiffness
    force=b@reaction;force[:,:,:3]+=f
    u=integrate(force*h/axial+cross_x@rot)-cross_x@integrate(rot)
    def mag(m):return np.linalg.svd(m,compute_uv=False)[...,0]
    gravity=mag(u[:,:,:3])
    offset=np.zeros(len(u))
    for i in range(len(sites)):offset+=mag(u[:,:,3+i*2:5+i*2])
    reactions=[float(mag(reaction[6+i*2:8+i*2,:3]))for i in range(len(sites))]
    return gravity,offset,np.cumsum(width)-np.array(width)*.5,reactions
def elastic_network(d,step_mm=3.,measurements=None):
    """Condensed shear-flexible isotropic 3D beam elements, solved at all free nodes."""
    import numpy as np
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    h=d['routing']['retention']
    xyz=[];mass=[];fixed=set();elements=[];ties=[];seatnodes={}
    def node(p):
        xyz.append(np.array(p,dtype=float));mass.append(0.)
        return len(xyz)-1
    def beam(i,j,K,G,grams):
        elements.append((i,j,K,G))
        mass[i]+=grams*.5;mass[j]+=grams*.5
    def skew(v):
        x,y,z=v
        return np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    ends={};sections={}
    for k,span in h['spans'].items():
        if '/pack/main/' in k:continue
        path=d['instances'][k]['path']
        at=0.;last=node(path[0][0]);fixed.add(last)
        pmap={}
        zones=[]
        sites=[a for a,b in span['sites'][1:-1]]
        for v in map(arc,path):
            l=v['length_mm'];ids=[last]
            bounds=[0]+[x-at for x in sites if at+1e-6<x<at+l-1e-6]+[l]
            for u,t in zip(bounds,bounds[1:]):
                n=max(1,math.ceil((t-u)/step_mm))
                for i in range(1,n+1):
                    j=node(arc_point(v,u+(t-u)*i/n))
                    beam(last,j,span['stiffness_n_mm2'],1000.,span['line_mass_g_mm']*(t-u)/n)
                    last=j;ids.append(j)
                for x in sites:
                    if abs(at+t-x)<1e-6:pmap[x]=last
            zones.append(ids);at+=l
        fixed.add(last)
        ends[k]=pmap;sections[k]=zones
    roots={};Rgroup=defaultdict(list)
    for tree,rec in h['trees'].items():
        blocks=rec['blocks'];local={};ports=defaultdict(dict)
        for b in blocks:
            a=np.array(b['low']);z=np.array(b['high']);axis=b['axis']
            loc=(a+z)/2;loc[axis]=z[axis] if b['sign']>0 else a[axis]
            direction=np.eye(3)[axis]*-b['sign'];length=z[axis]-a[axis]
            w=min(z[x]-a[x]for x in range(3)if x!=axis)
            local[b['id']]=(loc,direction,length,w)
        def socket(b,p):
            loc,t,l,w=local[b];u=max(0.,min(l,float((p-loc)@t)))
            for pos,idx in ports[b].items():
                if abs(pos-u)<.05:return idx
            j=node(loc+t*u);ports[b][u]=j
            Rgroup[tree].append(j)
            return j
        for b in blocks:
            q=b['id'];loc,t,l,w=local[q];base=socket(q,loc)
            socket(q,loc+t*l)
            if b['base'] in local:
                parent=socket(b['base'],loc)
                ties.append((parent,base,1000.,10000.,None))
            else:fixed.add(base);roots[tree]=base
        for pad in rec['wire_seats']:
            i=ends[pad['wire']][pad['at']]
            j=socket(pad['branch'],xyz[i])
            ties.append((j,i,5.,100.,pad['bond']))
            mass[j]+=.0015
        for block in blocks:
            q=block['id'];loc,t,l,w=local[q]
            ratio=(measurements or {}).get('retained_volume_fraction',{}).get(tree,1.)
            K=min(.40,.6*ratio)*1400*w**4/12
            nodes=sorted(ports[q].items())
            for (a,i),(b,j) in zip(nodes,nodes[1:]):
                beam(i,j,K,500*w*w,(b-a)*w*w*.00127)
    ii=[];jj=[];values=[];special={}
    I=np.eye(3);I6=np.eye(6)
    def prepare(i,j):
        v=xyz[j]-xyz[i]
        mat=np.zeros((6,12))
        mat[:,:6]=-I6;mat[:,6:]=I6
        mat[:3,3:6]=skew(v)
        ids=np.r_[np.arange(i*6,i*6+6),np.arange(j*6,j*6+6)]
        return v,mat,ids
    def stamp(mat,ids):
        ii.append(np.repeat(ids,12));jj.append(np.tile(ids,12));values.append(mat.ravel())
    for i,j,K,GA in elements:
        v,B,ids=prepare(i,j);l=np.linalg.norm(v)
        C=np.zeros((6,6))
        C[:3,:3]=l*(I/GA+(I*l*l-np.outer(v,v))/(3*K))
        C[3:,3:]=I*l/K
        C[:3,3:]=-l*skew(v)/(2*K);C[3:,:3]=C[:3,3:].T
        stamp(B.T@np.linalg.solve(C,B),ids)
    for i,j,k1,k2,label in ties:
        v,B,ids=prepare(i,j)
        q=np.diag([k1]*3+[k2]*3)@B
        if label:special[label]=(q,ids)
        stamp(B.T@q,ids)
    n=len(xyz)*6
    K=coo_matrix((np.concatenate(values),(np.concatenate(ii),np.concatenate(jj))),shape=(n,n)).tocsr()
    free=np.repeat([j not in fixed for j in range(len(xyz))],6)
    result=np.zeros((n,3));load=np.zeros((len(xyz),6,3))
    load[:,:3,:]=np.array(mass)[:,None,None]*.00980665*I
    load=load.reshape(n,3)
    result[free]=spsolve(K[free,:][:,free].tocsc(),load[free])
    if not np.all(np.isfinite(result)):raise ValueError('Elastic model singular')
    delta=result.reshape(-1,6,3)
    x=delta[:,:3,:]
    mag=lambda a:np.linalg.svd(a,compute_uv=False)[...,0]
    peak=mag(x)
    stresses={}
    for label,(q,ids) in special.items():
        fm=q@result[ids]
        f=float(mag(fm[:3]));m=float(mag(fm[3:]))
        stresses[label]=dict(force_n=f,moment_n_mm=m,slip_mm=f/5,rotation_rad=m/100,
                              proof_force_n=max(.03,3*f),proof_moment_n_mm=max(.1,3*m))
    root_load=K@result-load
    balance=(root_load+load).reshape(-1,6,3)[:,:3].sum(axis=0)
    return dict(count=len(xyz),mesh_step_mm=step_mm,force_balance_n=float(np.abs(balance).max()),residual_n=float(np.abs(root_load[free]).max()),
        tack=stresses,sections={k:[float(peak[g].max())for g in z]for k,z in sections.items()},
        support={k:float(peak[g].max())for k,g in Rgroup.items()},
        anchors={k:dict(force_n=float(mag(root_load[6*i:6*i+3])),moment_n_mm=float(mag(root_load[6*i+3:6*i+6])))for k,i in roots.items()})


def bore_schedule(d):
    """Broad phase. Center samples <1 mm apart, plus half the sample gap."""
    import numpy as np
    from scipy.spatial import cKDTree
    allp=[];sec=[];names=[];radii=[]
    for k in d['routing']['retention']['spans']:
        p=d['instances'][k]
        if k.startswith(('harness/pack/','harness/receiver/','harness/donor-servo/')):continue
        for i,segment in enumerate(p['path']):
            pts=list(r.sample([segment],.8))
            sec.extend([len(names)]*len(pts));allp.extend(pts)
            names.append((k,i));radii.append(p['od_mm']/2)
    pts=np.array(allp);idx=cKDTree(pts)
    sections=np.array(sec);rad=np.array(radii)
    result={}
    for tree,rec in d['routing']['retention']['trees'].items():
        cut=set()
        held={p['wire'] for p in rec['wire_seats']}
        for block in rec['blocks']:
            a,b=np.array(block['low']),np.array(block['high'])
            picked=np.array(idx.query_ball_point((a+b)*.5,np.linalg.norm(a-b)*.5+3),dtype=int)
            delta=np.maximum(0,np.maximum(a-pts[picked],pts[picked]-b))
            mask=np.sum(delta**2,axis=1) <= (rad[sections[picked]]+RELIEF+.405)**2
            cut.update(sections[picked[mask]])
        rows=[]
        for k,i in (names[n] for n in sorted(cut)):
            if k not in held:
                rows.append((k,i,RELIEF))
                continue
            wire=d['instances'][k]
            sites=[p['at']for p in rec['wire_seats']if p['wire']==k]
            origin=sum(arc(v)['length_mm']for v in wire['path'][:i])
            path=[wire['path'][i]]
            length=arc(path[0])['length_mm']
            stops={q-origin+h for q in sites for h in (-EYE_HALF_LENGTH,EYE_HALF_LENGTH)}
            marks=[0]+sorted(x for x in stops if 1e-5<x<length-1e-5)+[length]
            for a,b in zip(marks,marks[1:]):
                midpoint=origin+.5*(a+b)
                gap=EYE if min(abs(p-midpoint)for p in sites)<EYE_HALF_LENGTH else RELIEF
                if len(marks)==2:
                    rows.append((k,i,gap))
                    continue
                ps=np.array(list(r.sample(r.subpath(path,a,b),.8)))
                if any(np.linalg.norm(np.maximum(0,np.maximum(np.array(v['low'])-ps,ps-v['high'])),axis=1).min()
                       <=wire['od_mm']/2+gap+.405 for v in rec['blocks']):
                    rows.append((k,i,gap,round(a,9),round(b,9)))
        result[tree]=rows
    return result

def cast(blocks,cutters):
    """One continuous printed feature after every scheduled bore."""
    import build123d as b
    boxes=[b.Solid.make_box(*r.sub(p['high'],p['low'])).translate(tuple(p['low'])) for p in blocks]
    base=boxes[0].fuse(*boxes[1:]) if len(boxes)>1 else boxes[0]
    cut=base.cut(*cutters) if cutters else base
    solids=list(cut.solids()) if cut is not None else []
    if len(solids)!=1 or not solids[0].is_valid or solids[0].volume<=1e-6:
        ids=[b.get('id',str(i))for i,b in enumerate(blocks)]
        volumes={str(i):float(v.volume)for i,v in enumerate(solids)}
        raise ValueError(f'Expected one valid connected guide {ids}, volumes_mm3={volumes}')
    return solids[0]

def integrated(base,posts):
    shapes=base.fuse(*posts)
    if len(shapes.solids())!=1:raise ValueError('Disconnected integral guides: '+base.label)
    core=shapes.solids()[0]
    core.label=base.label
    if base.color:core.color=base.color
    return core

def section_retained(post,wire,at):
    # Material witnesses around the installed ring. Exact root fusion separately required.
    p,t,_=r.subpath(wire['path'],at,at+.01)[0]
    v=r.unit(r.cross(t,[0,1,0]if abs(t[1])<.8 else [1,0,0]));w=r.cross(t,v)
    radius=wire['od_mm']/2+EYE+.18
    witnesses=[]
    for i in range(16):
        a=math.pi*i/8
        pt=r.add(p,r.add(r.scale(v,radius*math.cos(a)),r.scale(w,radius*math.sin(a))))
        witnesses.append(bool(post.is_inside(tuple(pt))))
    return {'pass':all(witnesses),'count':sum(witnesses),'probe_radius_mm':radius}

def bond_test(post,base,block):
    p=[(a+b)/2 for a,b in zip(block['low'],block['high'])]
    axis=block['axis'];sign=block['sign']
    p[axis]=block['high' if sign>0 else 'low'][axis]
    v=[.02*sign if k==axis else 0. for k in range(3)]
    good=post.is_inside(tuple(r.sub(p,v))) and base.is_inside(tuple(r.add(p,v)))
    return {'pass':bool(good),'root_xyz':p}

def build(d):
    from experiments import mechanical_r2_study as st
    h=d['routing']['retention'];ins=d['instances']
    cuts=bore_schedule(d)
    fractions={}
    pieces={};compiled={};witnesses={};batches=defaultdict(dict)
    for name,rec in h['trees'].items():
        expected=[(v['wire'],v['section'],v['diameter_mm'],*v['extent'])for v in rec['bores']]
        actual=[(k,i,ins[k]['od_mm']+2*x,*ext)for k,i,x,*ext in cuts[name]]
        if len(expected)!=len(actual) or any(a[:2]!=b[:2] or len(a)!=len(b) or math.dist(a[2:],b[2:])>1e-7
                                              for a,b in zip(expected,actual)):
            raise ValueError('Frozen bore schedule mismatch: '+name)
        cutters=[]
        for row in rec['bores']:
            key=row['wire'],row['section'],row['diameter_mm'],*row['extent']
            if key not in compiled:
                compiled[key]=r.segment_solid(arc(row['path'][0]),row['diameter_mm'])
            cutters.append(compiled[key])
        post=cast(rec['blocks'],cutters)
        volume=sum(math.prod(r.sub(q['high'],q['low'])) for q in rec['blocks'])
        fractions[name]=post.volume/volume
        batches[rec['anchor']][name]=post
        witnesses[name]={v['bond']:section_retained(post,ins[v['wire']],v['at']) for v in rec['wire_seats']}
    volume=0
    for name,ribs in batches.items():
        base=st.cad.native(ins[name])
        p=integrated(base,list(ribs.values()))
        # Keep exact pre-union members for the compliance clearance audit.
        # Export and STEP comparisons use the single fused solid.
        p.retention_base=base;p.retention_ribs=ribs
        pieces[name]=p
        volume+=p.volume-base.volume
    for k in h['bonds']:
        shape=r.tube(ins[k]);solid=shape.solids()
        if len(solid)>1:solid=solid[0].fuse(*solid[1:]).solids()
        if len(solid)!=1:raise ValueError('Disconnected tack '+k)
        pieces[k]=solid[0];pieces[k].color=shape.color
    pieces['frame/deck-1'].native_construction=dict(eyes=witnesses,retained_volume_fraction=fractions,bore_sections=cuts,added_petg_volume_mm3=volume,
        added_petg_mass_g=volume*1.27/1000,tack_volume_mm3=sum(pieces[k].volume for k in h['bonds']))
    return pieces

def motion_pairs(shapes,expanded,exclusions,contacts,possible=None):
    from experiments import mechanical_r2_system_cad as nc
    check=nc.pairs(dict(shapes,**expanded),contacts,filter_pair=lambda a,b:
                   (a in expanded or b in expanded) and frozenset((a,b)) not in exclusions
                   and (possible is None or a not in expanded or b not in expanded or frozenset((a,b)) in possible))
    check.pop('native_pairs',None)
    return check


def displacement(d,measurements=None):
    """Conditional 1g installed envelope with a sliding counterexample."""
    import numpy as np
    fine=elastic_network(d,2.,measurements)
    coarse=elastic_network(d,4.,measurements)
    h=d['routing']['retention']
    allowances={};sliding={};worst=0.;change=0.
    for k,row in h['spans'].items():
        site=[p[0]for p in row['sites'][1:-1]]
        path=d['instances'][k]['path']
        split=k in h['split']['sites']
        if site:
            play=h['split']['radial_gap_mm'] if split else .1408
            g,e,s,reactions=pin_response(path,site,row['stiffness_n_mm2'],row['line_mass_g_mm'],[play]*len(site))
            sliding[k]=dict(load_peak_mm=float(g.max()),play_peak_mm=float(e.max()),
                            combined_mm=float((g+e).max()),reactions_n=reactions)
        if split:
            v=[float((g+e).max())]*len(path)
            diff=[0]*len(path)
        else:
            v=fine['sections'][k]
            diff=[abs(a-b)for a,b in zip(v,coarse['sections'][k])]
        change=max(change,max(diff))
        allowances[k]=[1.05*(a+2*b)+ROOT_BUDGET+.010 for a,b in zip(v,diff)]
    margin={}
    for t,v in fine['support'].items():
        err=abs(v-coarse['support'][t])
        margin[t]=ROOT_BUDGET+1.05*(v+2*err)
    for label,v in fine['tack'].items():
        diameter=d['instances'][label]['inner_mm']
        area=math.pi*diameter*LENGTH
        v.update(nominal_contact_mm2=area,direct_shear_mpa=v['proof_force_n']/area,
                 couple_shear_scale_mpa=2*v['proof_moment_n_mm']/(area*diameter),
                 strain_scope='Force per cylindrical surface area and torsional shear scale. Test peel and bending separately. Rotation and slip limits cover the complete bonded assembly, including the jacket.')
        v.update(proof_slip_limit_mm=v['proof_force_n']/5,
                 proof_rotation_limit_rad=v['proof_moment_n_mm']/100)
    return dict(conditional=True,step_mm=2,comparison_step_mm=4,mesh_nodes=fine['count'],
        mesh_peak_change_mm=change,free_residual_n=fine['residual_n'],
        modeled_peaks_mm={k:max(v) for k,v in fine['sections'].items()},
        support_peaks_mm=fine['support'],jacket_allowance_mm=allowances,rib_allowance_mm=margin,
        tack_proof=fine['tack'],frame_reactions=fine['anchors'],unbonded_sliding=sliding,
        negative_sliding_exceeds_design=sum(v['load_peak_mm']>max(allowances[k]) for k,v in sliding.items()),
        force_balance_n=fine['force_balance_n'],qualification_3g='Task 5 remains pending. Native envelopes use 1g. A factor of three sets local coupon proof loads only.',
        materials=dict(petg_modulus_mpa=1400,net_inertia_fraction=.40,axial_shear_mpa=500,
                       source=PETG,wire_axial_shear_n=1000,adhesive_shear_n_mm=5,adhesive_moment_n_mm_rad=100),
        scope='3D isotropic shear-flexible beams on arc chords, coupled to printed ribs via translation and rotation springs. Three unit gravity solutions combine by largest singular value at each node. Use the peak for the whole native arc, plus twice the refinement change, 5% and 0.022 mm for frame positioning and residual junction play. Full PETG blanks contribute gravity. 40% of square section inertia is the proposed effective floor after boring and layer anisotropy. The observed volume fraction further limits stiffness to 60% of its value. Local ligament and root stiffness require measurement. The split pack guide uses a transverse sliding pin with ±0.125 mm per-axis clearance. The unbonded comparison allows axial slip and free rotation at each guide.',
        proof='Test retained jackets in the actual apertures at each tabulated force and moment separately and in combination. Confirm stiffness ≥5 N/mm and ≥100 N mm/rad, residual play ≤0.010 mm and frame/terminal movement contribution ≤0.012 mm. The loaded ladder, neighboring equipment and attachment rotation are outside the local network. Task 5 must assess whether the frame can actually meet this bound. Repeat under dwell, temperature, humidity and vibration. The manufacturer storage modulus cannot establish adhesion, slip, creep or perforated rib stiffness. Add manufacturing alignment and joint rotation effects to the measured installed excursion and verify it remains inside every stated envelope.')

def local_contact_allowances(d):
    from experiments import mechanical_r2_study as st
    h=d['routing']
    perms=list(h['retention']['split']['permissions'])
    for comb in h['combs']:
        lo,hi=comb['x_interval_mm']
        for segment in comb['wires']:
            v=h['routes'][segment];k=v['shape'];spec=v['spec']
            side='start' if comb['anchor'].startswith(spec.get('start_station','?')+'/')else 'end'
            x,y,z=spec[side]
            perms.append(dict(pair=[comb['anchor'],k],region=st.cad.primitive([lo-.001,y-1,z-1],[hi-lo+.002,2,2])))
    return perms

def envelopes(d,shapes,analysis):
    import build123d as b
    h=d['routing']['retention']
    expanded={}
    for k,limits in analysis['jacket_allowance_mm'].items():
        p=d['instances'][k]
        solids=[r.segment_solid(arc(seg),p['od_mm']+2*v) for seg,v in zip(p['path'],limits)]
        expanded[k]=b.Compound(children=solids)
    static={k:getattr(s,'retention_base',s) for k,s in shapes.items()}
    matches={frozenset((k,d['instances'][k]['wire']))for k in h['bonds']}
    # The separately retained bore walls have an explicit relative-motion check below.
    check=motion_pairs(static,expanded,matches,local_contact_allowances(d),plausible_pairs(d,analysis))
    allowance=analysis['jacket_allowance_mm'];post=analysis['rib_allowance_mm']
    faults=[];unused=[]
    for t,cuts in shapes['frame/deck-1'].native_construction['bore_sections'].items():
        for k,i,rad,*unused_extent in cuts:
            if rad==EYE:continue
            available=rad-RELIEF_FINISH-post[t]-allowance[k][i]
            unused.append(available)
            if available<INCIDENTAL_MARGIN:faults.append([t,k,i,available])
    check.update(required_unassigned_reserve_mm=INCIDENTAL_MARGIN,radial_finish_allowance_mm=RELIEF_FINISH,unassigned_aperture_failures=faults,minimum_unassigned_aperture_reserve_mm=min(unused,default=None),
                 scope='Expanded sweeps against all other nominal parts, excluding the bearing surfaces of mating combs, split floor guide and matched tack. Integral bores checked separately by relative-motion allowance. Positive eye containment and tack proof are required at designated sites.')
    check['pass'] &= not faults
    return check

def audit(d,shapes):
    h=d['routing']['retention']
    cov=coverage(d,shapes)
    if not cov['pass']:return {'pass':False,'coverage':cov}
    eyes=shapes['frame/deck-1'].native_construction['eyes']
    failures=[(t,k) for t,v in eyes.items()for k,p in v.items()if not p['pass']]
    import build123d as b
    for label in h['bonds']:
        tack=d['instances'][label]
        expected=[r.properties(x,tack['od_mm'],tack['inner_mm']) for x in map(arc,tack['path'])]
        vol=sum(v['volume_mm3']for v in expected)
        center=[sum(v['volume_mm3']*v['centre_mm'][i]for v in expected)/vol for i in range(3)]
        solid=shapes[label]
        if abs(vol-solid.volume)>1e-5 or math.dist(center,list(solid.center(b.CenterOf.MASS)))>1e-4:
            failures.append((tack['retainer'],label,'wrong installed bond geometry'))
    response=displacement(d,shapes['frame/deck-1'].native_construction)
    clearance=envelopes(d,shapes,response)
    return {'pass':not failures and clearance['pass'] and response['mesh_peak_change_mm']<.01 and response['force_balance_n']<1e-4,
            'qualification':'Conditional static 1g model. No physical retention or clearance established.',
            'coverage':cov,'unretained_sections':failures,'manufactured':shapes['frame/deck-1'].native_construction,
            'gravity':response,'clearance':clearance}


def isolated_parent_fixture(parent):
    """One translated substrate and its own bored features, without the installed assembly."""
    from experiments import mechanical_r2_study as st
    delta=parent['xyz']
    base=st.cad.native(dict(parent,xyz=[0,0,0]))
    cache={};posts={}
    shift=lambda p:r.sub(p,delta)
    for x in parent['integral_guides']:
        blocks=[dict(id=b['id'],low=shift(b['low']),high=shift(b['high']))for b in x['blocks']]
        cuts=[]
        for b in x['bores']:
            key=b['wire'],b['section'],b['diameter_mm'],tuple(b['path'][0][0]),tuple(b['path'][0][2])
            if key not in cache:
                a,t,z=b['path'][0]
                cache[key]=r.segment_solid(arc([shift(a),t,shift(z)]),b['diameter_mm'])
            cuts.append(cache[key])
        posts[x['id']]=cast(blocks,cuts)
    shape=integrated(base,list(posts.values()))
    shape.retention_base=base;shape.retention_ribs=posts
    return shape


def plausible_pairs(d,analysis):
    """Conservative center samples. Add 0.5 mm on each path for a ≤1 mm step."""
    import numpy as np
    from scipy.spatial import cKDTree
    radii=[];names=[];ids=[];points=[]
    a=analysis['jacket_allowance_mm']
    for k,limits in a.items():
        v=d['instances'][k]
        for s,gap in zip(v['path'],limits):
            ps=list(r.sample([s],1.))
            names.append(k)
            points.extend(ps);ids.extend([len(names)-1]*len(ps));radii.append(v['od_mm']/2+gap+.501)
    xyz=np.array(points);ids=np.array(ids);rad=np.array(radii)
    tree=cKDTree(xyz)
    possible=set()
    rows=tree.query_pairs(rad.max()*2,output_type='ndarray')
    idx=ids[rows]
    possible_contacts=np.sum((xyz[rows[:,0]]-xyz[rows[:,1]])**2,axis=1) <= (rad[idx[:,0]]+rad[idx[:,1]])**2
    for i,j in np.unique(idx[possible_contacts],axis=0):
        possible.add(frozenset((names[i],names[j])))
    return possible


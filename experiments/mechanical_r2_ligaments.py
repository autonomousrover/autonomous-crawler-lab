"""Conservative printable-core screen for the individual guide trees.

Centers of balls at pitch h are accepted wholly inside stock and outside
the bores. Radius sqrt(r²+(h/2)²) guarantees the union of two face-neighbor
balls contains the capsule of radius r along their edge. A connected chain
therefore certifies a path of diameter 2r, even between sampled centers.
A failed search can be inconclusive for a curved ligament near the limit.
"""
import math
import itertools
from experiments import mechanical_r2_routing as rt

MODULE='experiments/mechanical_r2_ligaments.py'
DIAMETER=.50
PITCH=.25
EMBED=.50

def distances(points,s):
    """Exact nearest distance to a finite straight segment or circular arc."""
    import numpy as np
    relative=points-s['a']
    along=relative@s['t']
    R=s['radius_mm']
    if R is None:
        q=np.clip(along,0,s['length_mm'])
        d=relative-q[:,None]*s['t']
        return np.sqrt(np.sum(d*d,axis=1))
    toward=relative@s['n']
    normal=relative@rt.cross(s['t'],s['n'])
    radius=np.hypot(along,R-toward)
    angle=np.arctan2(along,R-toward)%(2*math.pi)
    nearest=np.hypot((along**2+toward**2-2*R*toward)/(radius+R),normal)
    outside=angle>s['length_mm']/R
    if outside.any():
        start=relative[outside];end=points[outside]-s['b']
        nearest[outside]=np.sqrt(np.minimum(np.sum(start**2,axis=1),np.sum(end**2,axis=1)))
    return nearest

def inside_boxes(parts):
    """Add virtual boxes strictly within the stock across rectangular seams."""
    boxes=[(b['low'],b['high']) for b in parts]
    for a,b in itertools.combinations(parts,2):
        lo=[max(i,j)for i,j in zip(a['low'],b['low'])]
        hi=[min(i,j)for i,j in zip(a['high'],b['high'])]
        if any(h<l for l,h in zip(lo,hi)):continue
        for axis in range(3):
            if any(hi[j]-lo[j]<=0 for j in range(3) if j!=axis):continue
            low=list(lo);high=list(hi)
            low[axis]=min(a['low'][axis],b['low'][axis])
            high[axis]=max(a['high'][axis],b['high'][axis])
            boxes.append((low,high))
    return boxes

def section(path,at):
    a=rt.subpath(path,at,at+.001)[0]
    return a[0],rt.unit(a[1])

def check(tree,parts,diameter=DIAMETER,pitch=PITCH,options=None):
    import numpy as np
    from scipy.ndimage import label
    if min(diameter,pitch)<=0 or not math.isfinite(pitch+diameter):raise ValueError('Invalid ligament size')
    rad=diameter/2
    probe=math.hypot(rad,pitch/2)+1e-7
    depth=probe+.001
    root=tree['blocks'][0]
    axis=root['axis'];sign=root['sign']
    center=(np.array(root['low'])+np.array(root['high']))*.5
    center[axis]=root['high' if sign>0 else 'low'][axis]
    origin=center.copy()
    origin[axis]-=sign*depth
    boxes=inside_boxes(tree['blocks'])
    cutters=[(rt.arc(seg),b['diameter_mm']*.5) for b in tree['bores'] for seg in b['path']]
    low=np.min([b[0]for b in boxes],axis=0)
    high=np.max([b[1]for b in boxes],axis=0)
    grid=[o+pitch*np.arange(math.floor((l-o)/pitch),1+math.ceil((h-o)/pitch)) for l,h,o in zip(low,high,origin)]
    mask=np.zeros(tuple(map(len,grid)),dtype=bool)
    for lo,hi in boxes:
        ix=tuple(slice(np.searchsorted(g,a+probe),np.searchsorted(g,b-probe)) for g,a,b in zip(grid,lo,hi))
        mask[ix]=True
    idx=np.where(mask)
    pts=np.column_stack([g[i]for g,i in zip(grid,idx)])
    good=np.ones(len(pts),dtype=bool)
    for arc,r in cutters:
        good&=distances(pts,arc)>=r+probe
    mask[idx]=good
    components,n=label(mask)
    labels=components[idx]
    rooted={}
    near=np.isclose(pts[:,axis],origin[axis],atol=1e-9,rtol=0)&good
    for k in range(3):
        if k!=axis:near&=(pts[:,k]>=root['low'][k]+probe)&(pts[:,k]<=root['high'][k]-probe)
    for c in np.unique(labels[near]):
        subset=pts[near&(labels==c)]
        candidates=subset[np.argsort(np.sum((subset-origin)**2,axis=1),kind='stable')]
        candidates[:,axis]=center[axis]
        rooted[c]=candidates[0].tolist()
        if options is not None:options[tuple(rooted[c])]=candidates.tolist()
    reach=np.isin(labels,list(rooted))
    points=pts[reach];labels=labels[reach]
    def safe(x):
        ok=np.zeros(len(x),dtype=bool)
        for lo,hi in boxes:
            ok|=((x-np.asarray(lo)>=rad-1e-9)&(np.asarray(hi)-x>=rad-1e-9)).all(axis=1)
        for arc,r in cutters:ok&=distances(x,arc)>=r+rad-1e-8
        return ok
    def endpoint(seat):
        bond=seat['bond'];wire=parts[seat['wire']]['path']
        target_radius=parts[bond]['od_mm']*.5+rad
        middle,_=section(wire,seat['at'])
        near=np.linalg.norm(points-middle,axis=1)<=target_radius+pitch/2+.3
        candidates=points[near];groups=labels[near]
        for add in (0.,-.1,.1,-.2,.2):
            at=seat['at']+add
            a,t=section(wire,at)
            d=candidates-a
            axial=d@t
            d=d-axial[:,None]*t
            r=np.linalg.norm(d,axis=1)
            take=np.hypot(axial,r-target_radius)<=pitch*.5
            if not take.any():continue
            contact=a+(target_radius/r[take,None])*d[take]
            fits=np.flatnonzero(safe(contact))
            if len(fits):
                i=fits[0];p=candidates[take][i]
                root_point=rooted[groups[take][i]]
                return dict(root_mm=root_point,grid_end_mm=p.tolist(),eye_mm=contact[i].tolist(),eye_station_mm=at,**{'pass':True})
        return {'pass':False}
    sites={s['bond']:endpoint(s)for s in tree['wire_seats']}
    return dict(id=tree['id'],parent=tree['anchor'],diameter_mm=diameter,pitch_mm=pitch,probe_radius_mm=probe,
                root_axis=axis,root_sign=sign,depth_mm=depth,sites=sites,components=n,
                **{'pass':bool(sites)and all(x['pass']for x in sites.values())})

def root_check(result,post,base,offset=(0,0,0),options=None):
    import build123d as b
    out=[]
    axis=result['root_axis'];sign=result['root_sign'];depth=result['depth_mm']
    direction=[sign if j==axis else 0 for j in range(3)]
    roots={tuple(v['root_mm'])for v in result['sites'].values()if v['pass']}
    def witness(point):
        a=rt.sub(rt.sub(point,offset),rt.scale(direction,depth))
        plane=b.Plane(origin=tuple(a),z_dir=tuple(direction))
        cylinder=b.Solid.make_cylinder(result['diameter_mm']*.5,depth+EMBED,plane=plane)
        missing=cylinder.cut(post,base)
        volume=float(missing.volume)if missing else 0.
        valid=not missing or missing.is_valid
        return dict(xyz_mm=point,missing_mm3=volume,**{'pass':valid and volume<=1e-6})
    for first in sorted(roots):
        candidates=(options or {}).get(first,[first])
        best=None
        for i,point in enumerate(candidates,1):
            v=witness(point)
            if v['pass']:
                best=v
                break
            if best is None or v['missing_mm3']<best['missing_mm3']:best=v
        out.append(dict(best,initial_point_mm=first,tested=i))
    return {'pass':bool(out)and all(v['pass']for v in out),'roots':out,'embed_mm':EMBED}


def one(tree,parts,shape,offset=(0,0,0)):
    key=tree['id']
    options={}
    q=check(tree,parts,options=options)
    root=root_check(q,shape.retention_ribs[key],shape.retention_base,offset,options)
    actual={tuple(v['initial_point_mm']):v['xyz_mm']for v in root['roots']if v['pass']}
    for v in q['sites'].values():
        if v['pass']:
            point=actual.get(tuple(v['root_mm']))
            if point is None:v['pass']=False
            else:v['root_mm']=point
    q['root_witness']=root
    q['pass']=q['pass'] and root['pass']
    return q

def audit(d,shapes):
    rows={key:one(t,d['instances'],shapes[t['anchor']])for key,t in d['routing']['retention']['trees'].items()}
    missing=[k for k,v in rows.items()if not v['pass']]
    return {'pass':bool(rows)and not missing,'diameter_mm':DIAMETER,'pitch_mm':PITCH,
        'root_embed_mm':EMBED,'results':rows,'failures':missing,
        'scope':'Geometric lower bound on a connected material path from substrate to each wall at the nominal CAD dimensions. The separate native shell check tests continuity of the bonded wall. Section stiffness, print orientation, actual minimum wall after finishing, defects and pull strength require tests.',
        'method':'Centers on a grid remain inside the stock boxes and outside tubes around the finite bore centerlines. Each accepted center carries a ball of radius sqrt((diameter/2)² + (pitch/2)²). The union of adjacent accepted balls contains a swept core with the required diameter. Virtual transition boxes lie wholly in the union across block seams. Search face-neighbor routes to the mid-wall radius of each eye, with an endpoint ball of diameter 0.50 mm no further than half a grid pitch from the last grid center. Candidate ring points lie within ±0.20 mm along the centerline from the bonded midpoint. Neighboring bores are excluded along their exact straight or circular paths, with spherical end caps as a conservative reserve. An explicit native cylinder at the root spans the last grid plane to 0.50 mm inside the parent base. A failed search can also reflect finite grid resolution. This is a design criterion for prototype coupons. It gives no printer accuracy or material modulus.'}

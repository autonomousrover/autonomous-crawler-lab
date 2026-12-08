# PV071 direct shrinking-driver construction — proposal only

**Decision: mathematical set construction PASS with explicit winding/endpoint rules; adoption HOLD.** No geometry change is adopted. Native behavior, retained equivalence and any causal relation to the actual COMMON failure remain unknown. Root must obtain the actual kernel report before selecting a change. The reported native-v3 run47985182514 has nine successes and one driver COMMON error/warning for H6,dy3,dz2, without the needed dumps; that is not full native qualification. Diagnostic-only helper SHA9f9d5d0a288e67cfcb67a84a4ad8c4ad79fe833730dd5d2c7868567d57ebe9d8 and reported source4ac0/ordinaryCI47986747826 supply context, not a diagnostic result in this report.

Only these two private reports are owned. Work used source reads and small stdlib arithmetic/hashes; no production/test/registry/workflow edit, production import, CAD, test, network, compression, job, browser or delegation occurred. Local admission remains DENIED; this assignment has no reservation/process/run handle or scratch. Installed research-plan guidance applies to this bounded preparation, not a new research node or launch.

## Exact set and cross-section proof

Let radius r>0, fixed top C=250, initial bottom z0=C−H with H>0, and displacement (0,d,q) where d=dy, q=dz. For this nonstationary construction require 0<q<=H and any signed d. At fraction lambda, use the closed set

    T(lambda)={(x,y,z): z0+lambda*q<=z<=C,
                         (x−x0)^2+(y−y0−lambda*d)^2<=r^2}.

The zero-height terminal member is a boundary disk mathematically, not a zero-height native solid. Equivalently take the closure of the union of positive-height tools. This is the registered inclusive-cap convention. If one instead declares the zero-height member empty and omits closure, the final extreme cap points can be absent; an ordinary closed BREP would not represent that nonclosed alternative. Do not hide that distinction behind zero volume.

For z outside [z0,C], the section is empty. Inside it, lambda ranges exactly over [0,b], b=min(1,(z−z0)/q). Thus the XY section is the radius-r closed stadium around the center segment from (x0,y0) to (x0,y0+d*b), sorted in Y when d<0.

The proposed union A∪B∪P∪W has exactly that section:

- A: initial cylinder, radius r, bottom (x0,y0,z0), height H. It supplies the first endpoint disk at every z.
- B: end cylinder, radius r, bottom (x0,y0+d,z0+q), height H−q. For H>q it supplies the second endpoint disk above the ramp. Omit a separate B primitive only when q=H.
- P: bottom XY disk at z0, extruded by (0,d,q). For z0<=z<=z0+q its section is the second endpoint disk at center y0+d*(z−z0)/q, including both caps. It supplies the terminal disk at C when q=H.
- W: extrude in +X from x0−r through x0+r the filled YZ polygon (y0,z0),(y0,C),(y0+d,C),(y0+d,z0+q). Its section is the rectangle x∈[x0−r,x0+r] between the two disk centers. Rectangle plus endpoint disks is precisely the stadium.

Every piece is also contained in the desired sweep: endpoint disks correspond to allowed lambda; a web point chooses lambda=(y−y0)/d within [0,b], leaving radial distance |x−x0|<=r. Therefore section equality gives whole closed-set equality, including bottom/top caps. It is not merely a containing envelope, volume match or sampled path.

Integrating section area pi*r^2+2*r*|d|*min(1,s/q), s=z−z0, gives

    V = pi*r^2*H + 2*r*|d|*(H−q/2).

The piece volumes are VA=pi*r^2*H, VB=pi*r^2*(H−q), VP=pi*r^2*q and VW=2*r*|d|*(H−q/2). They overlap. Summing piece volumes overcounts the union by pi*r^2*H; they are not a disjoint partition. The formula V=VA+VW is an integral identity, not permission to omit B/P or infer zero pairwise commons.

## Orientation, degeneracy and public domain

The listed YZ polygon has signed area −d*(H−q/2), using world +X normal convention. For d>0 reverse the order to p0,p3,p2,p1 to obtain +X; for d<0 keep p0,p1,p2,p3. At q=H, p2=p3 exactly: remove the duplicate and build the resulting triangle with the same positive-X winding. Do not pass a duplicate/zero edge and heal it afterwards. At d!=0 the web area |d|*(H−q/2)>0, including q=H; +2r X extrusion has positive volume. Use an actual planar face, not a solid, as prism basis.

Use +Z bottom-disk face orientation for P; its extrusion has normal component q>0 and volume pi*r^2*q>0 for either sign d. A is positive. B is positive only for q<H and is omitted with an exact zero-height reason for q=H. These are expected positive native pieces, not observations of valid native solids. Their topology, orientation, finite properties and Boolean diagnostics still require actual checks.

When d=0, every later shrinking tool lies in A, so the exact sweep is A alone, including q=H. Do not construct a collapsed web or redundant prism. Existing public segment allows stationary d=q=0: return A, with positive end tool H and explicit zero-motion provenance as appropriate. It rejects q=0,d!=0 and all negative-Z/horizontal-only motion. The formal horizontal limit V→pi*r^2*H+2*r*|d|*H is explanatory only; it does not expand that API. Reverse service traversal can reference a proved forward set only with the existing inverse-path/membership/mask proof.

## Both frozen driver fixtures

The frozen method uses r=1, x0=2,y0=4,C=250.

| Fixture | Exact union volume mm3 | Web area mm2 / volume mm3 | Positive pieces |
|---|---|---|---|
| H6,z0=244,d=3,q=2 | 6*pi+30 ≈48.84955592153876 |15 /30 |A6*pi, B4*pi, P2*pi, W30 |
| H3,z0=247,d=−3,q=3 |3*pi+9 ≈18.42477796076938 |9/2 /9 |A3*pi, P3*pi, W9; B omitted |

First fixture's +X web order is (4,244),(7,246),(7,250),(4,250). At z244 the section is the source disk; at z245 its center interval is [4,5.5]; from z246 through250 it is [4,7]. Exact bounds are x[1,3],y[3,8],z[244,250]. End tool has height4, and P/B share the exact z246 endpoint plane.

Second fixture's +X triangle is (4,247),(4,250),(1,250). At z247 the section is the source disk, at z248.5 the interval is [2.5,4], and at C it is [1,4]. Exact bounds are x[1,3],y[0,5],z[247,250]. No separate end solid exists, but P supplies the complete disk centered (2,1,250), including its far point (2,0,250).

Useful independent analytic discriminators: (2.9,5.5,248) in fixture1 lies in the web while its squared distance to both endpoint axes is153/50>1. In fixture2, (2.9,2.5,249.5) lies in the web; squared distances to A and the active P section axis are153/50 and181/100, both>1. Their squared distances to the allowed center segment are81/100<1. An X offset1.1 at the same interior Y/Z gives121/100>1 and must be outside. These are proposed controls, not executed point classifications; tangencies and cap extremes also require native observations without EPS adjustment.

## Independence, interface and remaining gates

Keep driver_reference as the independently built boundary_reference constant-height sweep intersected with the verified fixed-plane clip. Do not replace it with this same four-piece decomposition, alias primary/reference results or silently fall back when either fails. A reference COMMON failure still blocks equivalence. Avoiding a primary COMMON does not establish why native-v3 failed or predict FUSE robustness: the proposed pieces have overlaps and coincident cap/plane boundaries too.

Current frozen tests require the genuine five-piece actual.unclipped bundle, boundary-face reference.unclipped bundle, clip_box metadata, fixed return-key roster and actual plane250 vertices. Adoption must explicitly reconcile this interface: retaining a genuine auxiliary five-piece bundle may preserve existing checks but still incurs its cost; a direct bundle cannot be mislabeled five-piece/unclipped or imply an unexecuted COMMON. Any method/fixture contract change needs separate review/freeze before code. This report changes neither tests nor public behavior.

Before target credit, retain both fixed fixtures and axial/stationary/zero-height controls, analytic volumes, inclusive endpoint containment, ramp and above-ramp section discriminators, whole material equality in both native directed Cuts<=1e−6 mm3 against the unchanged independent reference, exact top-plane/no-positive-above250 observations, unchanged owner/input states and serialization/readback equivalence. Finite witnesses/volume alone cannot establish the swept set. Each new positive piece/union needs actual valid one-solid topology, source/pose readouts and checked fresh serial non-destructive Boolean completion with its own error/warning/report/dump observations. No EPS, healing, tolerance change, warning waiver or unavailable-status-to-zero conversion.

Retain raw BREP for operands/pieces/results, raw diagnostics, operation/owner/frame provenance and byte hashes, readbacks and first failures under the existing071 scientific/terminal/shard/expansion caps. No cap,240/720-second budget, coverage or admission is relaxed. Native binding, exact dynamic equality, retention and runtime feasibility remain unknown. Root owns the diagnostic interpretation, independent review, source freeze and any separately authorized native attempt; no native command or new node is created here.

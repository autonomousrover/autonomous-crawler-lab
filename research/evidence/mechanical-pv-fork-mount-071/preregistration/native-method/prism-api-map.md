# PV071 native prism API map

Source/API inspection only. Local admission remains **DENIED**. No native imports, tests, jobs, network, installation, delegation or implementation occurred; no live handle exists. The prior PV071 source closure remains authoritative and its45-file audit was not repeated. Only the two owned API-map reports are saved.

## A. XY circle disk Face

Existing project call sequence, routing.segment_solid:512–519:

    plane = b.Plane(origin=(cx,cy,z), z_dir=(0,0,1))
    outer = b.Wire.make_circle(radius, plane)
    disk = b.Face(outer, [])
    base = disk.wrapped

The source uses Face(outer,holes), with an empty list for a filled disk. Its straight branch calls Solid.extrude(Face(...), vector), not extrusion of a cylinder. This is an existing project API recipe; the exact routing source hash matches the056 runtime inputs and that run retained native routing bodies on Python3.11.15/build123d0.13.0/OCP8.0.1.1.0. This indirectly corroborates routing construction, not a dedicated standalone XY-disk or low-level oblique-prism control. No retained build123d0.13 implementation/stub or low-level gp_Circ disk recipe was located in the inspected trees.

## B. Face prism along (0,dy,dz)

Existing project source topology_native_069:525 calls:

    BRepPrimAPI_MakePrism(base, gp_Vec(0.,0.,height)).Shape()

Its base is a TopoDS_Face from _polygon:347–358. Substituting gp_Vec(0.,dy,dz) expresses the requested oblique translation with the same two-argument API shape, but **that arbitrary vector combination is not verified by retained binding evidence or an executed control**. Do not extrude a3D solid.

No retained BRepPrimAPI stub/member, immutable MakePrism implementation or dedicated no-VTK native prism observation was found. The069 run failed before body_operations and qualified_controls, both empty. Thus its MakePrism usage proves a source seam, not an executed binding. Optional constructor defaults or four-argument Copy/Canonize behavior are not established here. Constructed output still needs null/type/validity/positive-volume/bounds/readback checks under the separate hosted task.

## C. Planar YZ polygon followed by X prism

The source-supported polygon sequence is069 _polygon:347–358: MakePolygon(), Add(gp_Pnt(...)) for each ordered point, Close(), IsDone(), Wire(); then MakeFace(gp_Pln,wire,True), IsDone(), Face().

The actual YZ-plane recipe appears in070 _make_control_faces:292–348:

    plane = gp_Pln(gp_Ax3(gp_Pnt(x0,y0,z0),
                         gp_Dir(1,0,0), gp_Dir(0,1,0)))

That070 routine builds vertices/edges/wires and calls BRepBuilderAPI_MakeFace(plane,wire.Wire(),True):337. Its five native controls exercised YZ planar face construction. The same source also guards each vertex/edge/wire/face builder. Reuse the narrow API sequence in a new helper, rather than importing its frozen controller/native module.

The prospective final call is MakePrism(face,gp_Vec(dx,0,0)).Shape(). That X extrusion is the same **unobserved composition** as the oblique prism above. The prior exact-version typing review supports MakeFace(gp_Pln,wire,True), not the MakePrism constructor. Native YZ face controls do not close that missing gate.

## D. Native properties, sections and checked Common/Cut

Direct native measurement sources:

- system_cad.bounds:16–30 uses Bnd_Box and BRepBndLib.AddOptimal_s(shape,box,False,True); properties:33–42 uses GProp_GProps, VolumeProperties_s and Mass/centroid/inertia.
- routing_support.checked_volume:628–645 rejects null/invalid shape, iterates solids and calls VolumeProperties_s(solid,props,1e-11,True,False), requiring finite positive contributions. band_properties:776–790 also reads native area with SurfaceProperties_s.
- topology_native_069._measure:110, _props:116 and snapshot:137–168 read direct native measurements and compare serialized state around observation. These property/readback APIs executed before the later069 failure.
- boolean.raw:11–26 sets NonDestructive(True), RunParallel(False), arguments/tools lists, Build(), then rejects unsuccessful/null output. operate:31–37 validates the result and finite nonnegative volume. common/cut:39–40 expose the narrow checked wrapper.
- topology_native_069._raw_query:405 and _query:426 retain raw Boolean output, completion/validity/dimension/census and readback errors.070 controls exercised checked planar Common/Cut. Keep its overall scientific and operational failures unchanged.

These are analytic native BRep numerical doubles, **not mathematically exact real arithmetic**. AddOptimal bounds include recorded entity tolerances. For a2D section use area/dimension/face or edge census; zero volume alone cannot establish emptiness.

No BRepAlgoAPI_Section or native solid-plane section recipe was located. A Common with a finite planar face could compose existing APIs, but is not a previously verified section recipe or binding. The existing ligaments.section:54 is analytical path sampling, unrelated to native CAD cross-sections. Do not claim a Section overload is pinned or verified.

For reading an already available section face,069 _face:265–310 uses BRepAdaptor_Surface(face,True), surface type/plane axes, actual loops, area and native validity; _edge:220–230 reads actual curve type, range, endpoints and length. These are source navigation examples. Their old exact trim assumptions and failure dispositions are not acceptance policy for071.

## Retained binding evidence and limits

.tools/pcb8-070-binding-review.json records a prior selected-member CRC/type review from cadquery_ocp_stubs8.0.1.1.0, plus immutable OCCT8.0.1 source hashes. The retained MakeFace member is OCP-stubs/BRepBuilderAPI/__init__.pyi,108615 bytes, SHA256150c1534f65df8662a4f208b96c8dea822777ba33b48c89dbfbb81e1a50513c4. The matching MakeFace.cxx is12998 bytes, SHA256f3e40693f1763f076bbea4997a5ab83a854bd31fff0bc5ddb4bbdea55e748e09 at immutable commit b8f597c677811d1f9f4d8a97f5ae2825c0353a42.

The recorded stub-wheel provider SHA is e04f54e6f286b38422c5ab9240e3de9e5a484fc76b400a399c19df5b670581ed; the prior reviewer explicitly did not download/rehash the whole wheel. Stubs are signature evidence, not proof of no-VTK binary behavior. The raw .pyi/source bodies were not found in the inspected current/original-workspace .tools trees; this task reread retained review evidence, not those raw members. Its checked list excludes BRepPrimAPI, BRepAlgoAPI, BRepGProp and BRepBndLib. No new wheel/source retrieval occurred.

The adjacent JSON records exact current source/report bytes/hashes and API evidence classes. The056 routing construction and070 YZ controls give useful dynamic corroboration, while the low-level oblique/X prism and native section constructor remain explicit missing gates.

## Next step

After pure GREEN, the parent selects the smallest new versioned native construction, preserves all source/resource pins, and qualifies any missing binding and geometric behavior only through separately admitted bounded hosted controls. No new run or resource allocation was started here.

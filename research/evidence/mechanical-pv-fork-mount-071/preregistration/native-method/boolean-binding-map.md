# PV071 Boolean binding map

**Two prospective test calls are unsupported by the exact-version export inventory:** Common/Cut.HasErrors()/HasWarnings(), and the import OCP.TopTools.TopTools_ListOfShape. The whole-operation BOPAlgo_BOP API is a source-supported alternative for independent parent review; it is not adopted here.

No OCP/native imports, tests, CAD, installation, jobs or delegation occurred. Local expensive admission remains **DENIED**, with no live handle. New download bodies total **218,089 bytes of the512 KiB allowance**. All saved material is under the two owned reports and source-receipt directory.

## Common/Cut status and inheritance

The exact cadquery-ocp-stubs8.0.1.1.0 BRepAlgoAPI member was retrieved by validated ZIP range, decompressed, CRC/SHA checked and AST parsed. Common:599 and Cut:796 declare these bases: BooleanOperation:263 → BuilderAlgo:102 → Algo:32 → BRepBuilderAPI_MakeShape:194 → Command:174. None declares HasErrors, HasWarnings, GetReport, DumpErrors or DumpWarnings. BOPAlgo_Options is absent from their declared Python inheritance. IsDone is supported.

Thus test draft calls212–213 are not supported by this pinned Python binding inventory. The no-VTK binary was not imported, so this is not a direct observed AttributeError. Do not freeze those calls as guaranteed.

The same BRepAlgoAPI member exposes those status/report methods on **BRepAlgoAPI_Check:454**, a separate checking algorithm inheriting BOPAlgo_Options. That is not the executed Common/Cut operation. Common/Cut.DSFiller() returns BOPAlgo_PaveFiller, whose diagnostics describe its pave/intersection stage; those cannot establish the completed whole Boolean's warnings/errors. No declared whole-builder report accessor closes this gap. IsDone plus a valid shape does not prove zero warnings. Missing status must stay unavailable/ineligible, never zero or pass.

## Exact list factory

TopTools.pyi is10,358 bytes, SHA256 f13005cf3181f2ae341b8496dcfcba82c52984d15f34826d606c76e5417c329b. Its complete __all__ and declarations contain no TopTools_ListOfShape. The prospective import at test line153 is unsupported and predicts import failure; no dynamic import was run.

The supported exact factory is:

    from OCP.collections import List_TopoDS_Shape
    args = List_TopoDS_Shape()
    args.Append(raw_topods_shape)

The full collections member declares the no-argument constructor and Append(TopoDS_Shape); all relevant SetArguments/SetTools signatures require that collections type. This matches frozen boolean.raw. The3,420,799-byte expanded collections file was not saved: the104,496-byte compressed member receipt plus the exact relevant class excerpt preserves reproducibility. Whole-member CRC and raw SHA256 dad4c1b7f6f942476bd77219351786f883a54cbb9163aca7f79b079f5fa2d0eb were checked.

## Whole-operation BOPAlgo_BOP candidate

Exact BOPAlgo.pyi declares BOPAlgo_BOP:8359 and its full inheritance through ToolsProvider:4837, Builder:4257, BuilderShape:4092, Algo:3977 and Options:3861. It explicitly exposes the requested whole-operation API:

| Method | Exact stub line | Signature/result |
|---|---:|---|
| constructor |8628 | no-argument overload |
| SetArguments |8554 | List_TopoDS_Shape → None |
| SetTools |8597 | List_TopoDS_Shape → None |
| SetOperation |8579 | BOPAlgo_Operation → None |
| SetNonDestructive |8574 | bool → None |
| SetRunParallel |8587 | bool → None |
| Perform |8542 | optional Message_ProgressRange → None |
| Shape |8607 | TopoDS_Shape |
| HasErrors |8470 | bool |
| HasWarnings |8495 | bool |
| GetReport |8450 | Message_Report |
| DumpErrors |8424 | io.BytesIO → None |
| DumpWarnings |8429 | io.BytesIO → None |

The JSON contains AST-derived exact lines/signatures; use it if a hand-table line differs. The enum class at6774 provides BOPAlgo_Operation.BOPAlgo_COMMON=0, BOPAlgo_FUSE=1 and BOPAlgo_CUT=2. These are operation enum members, not invented integer semantics.

This candidate's declared status contract is: configure a fresh whole-operation object and its object/tool lists, set per-instance non-destructive and serial mode, choose the enum, call Perform and preserve its normal return or exception, then query **that same whole-operation object's** own HasErrors/HasWarnings/report and independently inspect Shape. The BOP hierarchy declares **no IsDone**, so do not transfer BRepAlgoAPI's completion call to it.

The source doc says SetNonDestructive applies when the internal filler is used; PerformWithFiller follows the supplied filler's setting. A prospective simple route must not substitute a precomputed filler or global SetParallelMode_s. This map proposes no implementation and proves no equivalence with frozen bo.raw.

GetReport returns a native handle, not JSON. DumpErrors and DumpWarnings accept **io.BytesIO**, with None return; source-supported capture would read getvalue() bytes after the call. StringIO, stdout parsing and implicit report stringification are not the declared bridge. Actual BytesIO conversion, report formatting, message handle behavior and bounded diagnostic capture remain native gates. No Message_Report internals were fetched. Preserve dump exceptions as unavailable/failure; never clear warnings or infer empty diagnostics from absent output.

Normal Perform return is not alone proof of a valid, warning-free Boolean. Error/warning flags, native null/type/dimension/validity/finite-volume/bounds and operand-state checks remain separate observations. A changed prospective API requires independent contract review before testfreeze; legacy source stays immutable.

## MakePrism Face support

The same small acquisition closes the earlier signature gap: BRepPrimAPI.pyi:784 documents that basis shapes must contain no solids and that **Faces generate Solids**. Its finite overload at856 is:

    BRepPrimAPI_MakePrism(S:TopoDS_Shape, V:gp_Vec,
                        Copy:bool=False, Canonize:bool=True)

IsDone:819 and Shape:842 are declared. An oblique(0,dy,dz) or X vector fits the source-supported gp_Vec overload. This is signature/documentation evidence, not native geometry, curve behavior, readback stability or sweep qualification.

## Acquisition provenance and limits

Exact metadata: https://pypi.org/pypi/cadquery-ocp-stubs/8.0.1.1.0/json

Wheel: https://files.pythonhosted.org/packages/46/7f/b91cd251ad52e3540b24f5f4536681c51647376a1700fd82cbbcd6f32d02/cadquery_ocp_stubs-8.0.1.1.0-py3-none-manylinux_2_28_x86_64.whl

Only metadata, the65,557-byte ZIP tail and six relevant local-member ranges were downloaded. Every206 response was checked for exact Content-Range/length; EOCD, central directory and local header agreed on names, flags, compression, lengths and CRC. Raw members were CRC/SHA checked; the complete small stubs and only the relevant collections class excerpt were AST parsed without import. acquisition.json records exact URLs, ranges, headers, wire bytes, CRCs and raw SHA256. The reports' machine JSON adds inheritance and method evidence.

Whole wheel size2,668,105 and provider SHA256 e04f54e6f286b38422c5ab9240e3de9e5a484fc76b400a399c19df5b670581ed come from exact PyPI metadata. **The whole wheel was not downloaded or rehashed.** Range CRC/SHA consistency is not a cryptographic proof against that whole-wheel hash. Exact-version stubs remain a separate package from the locked no-VTK binary; no dynamic native binding verification is claimed.

## Next step

Parent independently reviews the exact list factory and whether to select a new whole-operation BOP contract before freezing tests. Keep full-Boolean diagnostics unavailable where unsupported; preserve source/runtime pins and all resource guards. Continue only through the existing separately admitted hosted validation path. This source task starts no run.

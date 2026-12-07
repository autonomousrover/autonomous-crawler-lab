# PCB8 local trim 070 native helper source review

**Spec and quality HOLD for one collector interface integration point.**

The helper acquires the actual 3D adaptor edge at lines 214–229 and independently retains its measured pose and association result. The live ticket is only present inside `native_associations.installed_edge.handle`. Main looks for `adaptor_3d_edge`, which is absent and therefore bypasses its independent live check. Emit the existing ticket in the field consumed by main and require the production check, while retaining the nested observations. Verify the same interface for the synthetic positive and adverse fixtures.

The helper otherwise follows the intended source split. It reuses only frozen 069 measurement primitives, restores P once, walks the independent occurrence inventory and acquires the four signed target face trims. It records owned live axes, line coefficients, directed bounds, actual endpoint values and tolerances. Control code creates a shared edge through native identity, records both construction phases and checks the upper-only reversal and distinct off-plane owner. It retains actual classifier point bits and state/flags and writes synchronous partial receipts. Storage provenance is explicitly unknown for the associated pcurve. No 069 entry point, body Boolean or project geometry construction is called.

Python 3.11 AST parsing passed. Pinned OCP binding behavior, real control construction, parameterization and exact UV closure still require separate hosted native evidence. Nothing was imported or executed for this review. The previously reported main collector findings remain separate.

| Reviewed source | SHA-256 |
| --- | --- |
| helper | `0420b5697670da632d60c77ed5652d41253fe61c2ad8be5a5160570d2b00ba55` |
| legacy_helper | `b551ebe8594d8b37db0812620ced54afb79380782d1592b64749cf4c6ac97dbb` |
| implementation_md | `a9932848cd315dbb08f732e12900cafcbe9c6f05991a3372b58b68f2743a9d3e` |
| implementation_json | `d75469c2dd1cd239904b6229ba48dc9cf51a9f81059c102c1a4e0d947f26a439` |

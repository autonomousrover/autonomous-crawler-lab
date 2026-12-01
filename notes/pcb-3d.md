# Native carrier GLB for the interactive viewer

`pcb/carrier.glb` is an **actual KiCad 10.0.8 binary glTF export** of `pcb/crawler-carrier.kicad_pcb`. It includes the bare board body, copper tracks/vias, pads, silkscreen faces and soldermask. No assembled connector, resistor, ESP32, GNSS, Pi or other module models were added. The board remains a connector integration prototype; power conversion, active motor interlocks and Pi power-latch/isolation modules are external. It is **not fabrication ready**.

The export uses KiCad's installed `pcb export glb` implementation and Open CASCADE 7.9. The exact command, native PCB SHA-256, output SHA-256, tool version and original generator metadata are preserved in [`glb-metadata.json`](../pcb/glb-metadata.json); original console output is in [`export-glb.log`](../pcb/export-glb.log). KiCad's embedded `asset.extras.source_pcb_file` happens to name the output `carrier.glb`; use the separately recorded native PCB filename/hash for provenance.

The macOS exporter emits an “Error retrieving source file attributes” line referring to `carrier.glb`, then reports successful creation and exits zero. This message is retained in both the log and metadata warnings. The output was independently parsed and its complete position/index geometry audited; it is not treated as valid merely because a success message appeared.

## Geometry and loading

| Property | Audited value |
| --- | --- |
| File | GLB 2.0, **3,197,876 bytes** (about 3.05 MiB) |
| Dependencies | One embedded BIN buffer; **no external buffers, textures or images** |
| Meshes / materials / nodes | 7 / 6 / 8 |
| CAD face primitives | 2,048 |
| Triangle count | 75,123 |
| Position vertices | 77,597 across referenced position accessors |
| Native board outline | 165 × 100 mm |
| Exported world size | X **0.165 m**, Y **0.001635 m**, Z **0.100 m** |
| Minimum world coordinate | `[0.010, -0.000050, 0.010]` metres |
| Maximum world coordinate | `[0.175, 0.001585, 0.110]` metres |
| World center | `[0.0925, 0.0007675, 0.060]` metres |

The exported positions already use **metres**. The board lies in **XZ**, with **+Y as the front/top normal**; native board-coordinate +X maps to glTF +X, and native board-coordinate +Y maps to glTF +Z. The total Y extent includes exported surface geometry and is not a substrate thickness measurement. The measured native outline and binary vertices agree at the expected 0.001 mm-to-m scale. No manual scale or rotation was applied to the exported model.

For Three.js `GLTFLoader`, preserve its ordinary Y-up orientation. Compute `new THREE.Box3().setFromObject(gltf.scene)` and orbit around its center, or translate the loaded group by the negative center. A starting perspective-camera offset around `[0.17, 0.22, 0.18]` metres gives an oblique top view; tune fit using the actual viewport aspect and bounding sphere. A near plane around `0.0001` and far plane around `10` metres accommodates this model. These camera values are viewer suggestions, not changes to the GLB. For an exact top view, set camera up to `(0,0,-1)` before looking down from +Y so the board's +Z direction runs down the screen.

The native CAD export has 2,048 face primitives inside seven meshes. A loader may issue many draw calls even though the triangle count is modest. Try the unmodified GLB first; if browser performance requires geometry batching, preserve an unmodified source artifact and merge only compatible same-material geometry in the viewer. No mesh simplification, placeholder component geometry, texture download, Draco decoder or compression extension is needed for this artifact.

## Reproduction and verification

From the lab repository root, using its existing official KiCad app copy:

```sh
.venv/bin/python pcb/export_glb.py
.venv/bin/python -m pytest tests/test_pcb_glb.py -q
```

The standard-library helper runs this underlying native export with a writable temporary KiCad configuration directory:

```sh
KICAD_CONFIG_HOME=/private/tmp/crawler-kicad-config \
.tools/KiCad.app/Contents/MacOS/kicad-cli pcb export glb \
  --board-only --include-tracks --include-pads \
  --include-silkscreen --include-soldermask -f \
  -o pcb/carrier.glb pcb/crawler-carrier.kicad_pcb
```

The tests validate GLB magic/version/length/chunk boundaries, embedded data, buffer-view/accessor bounds, finite binary positions, position-bound declarations, index ranges, triangle topology, node transforms, full scene extents and current source/output hashes. Corrupted headers, an external buffer reference, false position bounds and an out-of-bounds buffer view are rejected. All four tests passed on the preserved export. These checks establish file/provenance/geometry integrity; browser rendering and screenshots are verified by the separate Pages viewer workflow.

No new libraries were installed for export or inspection. The helper uses Python's standard library and the existing KiCad executable; it writes only the GLB, export log and metadata. Source PCB geometry is unchanged.

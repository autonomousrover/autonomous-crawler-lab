# 070 native observer field correction

The field exposes the existing live ticket acquired from BRepAdaptor_Curve.Edge() with the actual owner, signed coedge path and returned native shape. The nested association continues to supply both poses and IsSame/IsEqual observations. Main can independently validate the ticket against the intended signed occurrence and owner. There is no second native query.

The complete source diff adds line 217.

```diff
+    row["adaptor_3d_edge"] = bindings["installed_edge"]["handle"]
```

Removed exactly the one new line in memory; resulting bytes equal the archived pre-fix module. Parsed candidate with ast.parse(feature_version=(3,11)). Source/data checks only. The candidate is 28535 bytes with SHA-256 `0d79afa93def9537e34f701e53222c0c5a9d181b045e31cd63f6df21ea8c0494`. The prior observer hash is `0420b5697670da632d60c77ed5652d41253fe61c2ad8be5a5160570d2b00ba55`.

All imports, protocol-v3 input, authenticated P BREP/census, native methods and storage callbacks match the archived 0420 observer. Full exact closure and native caveats are recorded in pcb8-070-native-implementation.json. The frozen 069 native dependency remains `b551ebe8594d8b37db0812620ced54afb79380782d1592b64749cf4c6ac97dbb`.

The coordinator preserved 7 failures and 14 errors across 113 combined tests. Earlier diagnostic errors mask some later checks. This software RED did not isolate the missing native 3D field or execute the native observer. No tests, native imports or jobs were run for this change. Independent review and fresh hosted software verification precede any native request.

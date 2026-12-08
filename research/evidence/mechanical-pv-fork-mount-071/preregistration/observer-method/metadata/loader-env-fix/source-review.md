# PV071 metadata loader environment fix review

**Spec PASS. Quality PASS for guarded ordinary software verification.**

The actual native attempt exited 127 before Python entered capture. The reviewed controller change validates the retained installation runtime, uses the unchanged pinned installer helper to prepend the private library directory, and passes that environment to the same guarded capture command. It does not change installation, shared state, resource limits, or the interpreter path.

The regression fixture retains installation environment and adds only an empty private library directory. It checks that capture prepends that owned path while preserving the existing loader search, shared-state setting and thread pins. All ten method identities and prior assertions survive. The revised profile changes only its fixture recipe, and reversing the one reader digest literal restores reader V4 byte for byte. The pre-functional fixture and authentication snapshots are preserved.

The earlier ordinary GREEN applies to its original producer. This revised source has received static review only. The failed B is observe-only and any future native attempt needs separate review and fresh admission.

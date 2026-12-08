# PV071 native metadata V3 failure evidence review

**Spec PASS. Quality PASS for the retained partial-failure evidence.**

Run 48078830817, job 147520997279, attempt 1 failed at B `56da16cdbd1668a688d81b83ab55cd2c266f1395` from A `a2b1aa1df5c9c71767eec83cf805181a16bad981`. Cached provider identities, both original archive sizes and hashes, safe unique members, CRC, and local mirrors verified. Both archives carry identical manifest, index and status bytes. All 37 report references, 22 authenticated source pins and 48 indexed raw/gzip pairs verified.

Both admission checks were ready. Install exited 0 and capture exited 1. The supervised reader exited 2 at 7.412 seconds, reaped with EOF and complete output. There was no recorded resource stop. Both phases reported absent scratch and process groups. The baseline was 66,819 bytes. Failure accounting recorded 201,863 owned bytes and 131,072 reserved bytes.

The reader retained 34 capture records: 28 source/readbacks, four input observations, and two result/readback slots. Of these, 32 are partial with reported native validity true and a sole `Bnd_Box::Limits` native bounds error. QSEP result and readback are unavailable with null properties and no BREP. The index contains 34 metadata objects, 12 distinct BREP objects, one context object and one shared stream frame. Both QSEP stream records are unavailable and reference that same empty placeholder. No BOP owner was constructed, no Perform was called, and no operation completed.

The earlier import-guard error did not recur, and native source observations were reached. This does not independently establish a complete installed RECORD or actual alias roster. The verifier’s earlier assumption that all shape properties were mappings was corrected for the two observed null records without modifying evidence or rerunning. Source diagnosis and durable public promotion are separate. B remains observe-only and all credit flags are false.

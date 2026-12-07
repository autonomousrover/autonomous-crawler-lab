# PCB8 topology 069 independent native failure analysis

Run 47899067762, job 146909402636, marker `f58cc9c0c091f7ac962f5ca289709ba86b14af4f`, source `b194bdd6373294b37d7e50dd21f618494fe625e7`. The run failed at **Unqualified or ambiguous retained seam incidence**. Readback of both archived bodies passed the exact historical comparison. It reached the retained-seam predicate. No whole-parent set operation, fixed leaf, face method control, cap-coverage proof or target clearance operation ran.

I checked both provider archive sizes and hashes, all 11 retained staged files against the result index, and four gzip length/hash receipts totaling 349,723 expanded bytes. The installed clip and oracle census both record empty error arrays and equal before/after state. The 10 clip face/wire occurrences, 48 coedge occurrences and 96 vertex endpoint occurrences reconcile to the retained baseline. The clip has 24 unique edge groups and 16 unique vertex groups. The oracle has 8 face/wire occurrences, 36 coedges, 72 vertex endpoints, 18 unique edge groups and 12 unique vertex groups. It has no interior-Z vertex. The collector had already required literal native owner resolution before classification. The retained files show owner paths and native identity groups. Individual owner-check Boolean answers were not separately emitted.

## Exact failure boundary

The clipped band's raw `vertices` map contains exactly three interior-Z identities. All are at 141 mm.

| Retained ID | Installed XYZ, mm | Matched by frozen seam predicate |
|---|---|---|
| P/TopAbs_VERTEX/0 | [22, 193.25, 141] | Yes, via edge 6 |
| P/TopAbs_VERTEX/5 | [22, 194.25, 141] | No |
| P/TopAbs_VERTEX/6 | [26.1, 193.25, 141] | Yes, via edge 6 |

Only edges 5 and 6 have both endpoint identities in that set. Both are nondegenerate straight native edges with paired opposite coedge directions and two distinct faces on the same respective signed support. Edge 6 is the y193.25 span from x22 to x26.1. Faces P/face/0.0.6 and P/face/0.0.1 have whole-face Z spans [138, 141] and [141, 141.1]. They meet all frozen edge conditions.

Edge 5 is the x22 span from y193.25 to y194.25, length 1 mm. Faces P/face/0.0.5 and P/face/0.0.0 have whole-face spans [138, 141] and [138, 141.1], outward −X and plane offset −22 mm. The source tests the upper-sorted face's **whole-face** minimum with `abs(spans[1][0] - 141.) <= 1e-6`. Its measured minimum is 138 mm, so the residual is 3 mm. All other edge-5 terms match. Only vertices 0 and 6 enter `matched`; the frozen equality `matched == internal` fails for vertex 5. See `edges["P/TopAbs_EDGE/5"]`, `faces[*].edge_uses`, `faces[*].z_span_mm` and `faces[*].outer_loop_xyz_mm` in the retained clip census. The source preserves the exact failed criterion.

The recorded trim of face P/face/0.0.0 has a corner at y194.25. Along the open edge-5 interval its polygon lies on the upper Z side. The same face descends to z138 for y194.25–201.25 elsewhere. Face P/face/0.0.5 occupies the lower Z side along edge 5. This identifies why a local shared edge can have an incident face whose global minimum reaches below it. It does not establish complete 3D material or cap coverage. All present coordinates are 069 readback observations. The 068 first recorded historical XY and Boolean ancestry remain unknown.

A smallest successor question, if separately preregistered, is whether a native local-side check on these exact same fixed-z141 shared edges can distinguish same-support continuation from an actual one-sided gap or incompatible patch. Use the recorded x22 trim as the specific discriminator and the y193.25 split as its companion. Any such study keeps the fixed source datum and existing tolerance and must independently preserve full body/leaf/cap gates. No in-place acceptance change or rerun is implied.

Python 3.11.15, build123d 0.13.0 and OCP 8.0.1.1.0 were recorded with all 58 pinned versions and one thread. The shared admissions were ready, input/install succeeded, and execution ended exit 1 after 6.5137693881988525 s. The final group RSS sample was 456,646,656 bytes. Peak RSS and post-exit cleanup had no independent measurement. No new work executed during this audit.

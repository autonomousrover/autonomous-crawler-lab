# PCB8 corner relief test proposal

The private patch proposes a successor-only seam in mechanical_r2_docking, apply_pcb8_head_relief(design). Given the existing assembled descriptor, select the stationary post-0 screw and its actual mount axis, then apply one Ø6 mm world-axis cylinder spanning 137.8–143.9 mm to the exact PCB8 tray with the existing study.cut relative transform. The proposal does not change the frozen producer or inject the relief into the original replay. The patch uses frame_design as the pure input and the eventual native successor should use the full assembled descriptor including final guides.

The nominal fixture checks the original Ø5.5 × 3 mm head, the world axis [31, 190.75] mm, and the one added cut. Removing only that cut must recover the entire baseline descriptor. That protects existing web/guide definitions, tower bearing and nut pocket geometry, the separate cap axis [26, 197.25] mm, dock fastener, contact allowances and seating records against edits. The second fixture changes the tray datum in isolation and checks world alignment, exposing a mistakenly local tool. These are descriptor checks. Removing a single native volume can still sever a web or interfere with a seat even when the original descriptors are kept.

After source preservation for 065 and registration of a successor, apply the private tests and observe hosted missing-helper RED. Implement the smallest successor transformation, verify pure GREEN, and freeze the corrected descriptor and comparator before admitted native validation. Carry the immutable original 065 evidence as the positive control. It recorded 0.011918107088027126 mm³ on the frozen original pair. No original rerun is required.

The native check must independently verify the corrected tray is one intact valid solid, original and corrected screw identity, mounting axes, cap and dock seating, nut capture, all residual web/ligament and guide-root requirements and complete tool approach and withdrawal. Use the unchanged bounded checker in the approved local context and retain the raw Common report and BREP, all endpoint states and lineage. A numeric zero must be valid, finite and bounded under the existing checker. A valid-empty raw result without a certificate remains null. To qualify separation, separately establish a valid measurable positive distance or independently certify emptiness under the existing contract. Never convert an uncertified null or invalid query to zero. Measure nominal and approved simultaneous maximum head and locating extrema, including axial seating and both lateral directions relative to the notch and nearest retained bearing or web. The 0.25 mm nominal radial reserve is not a tolerance specification. Freeze authoritative measured or approved extrema and exact case coordinates before any native run. No allowance or threshold change is proposed. Full wired PCB8 extraction remains a later gate.

| Reviewed input | SHA-256 |
| --- | --- |
| Saved correction plan | d2f3ece59a8351f256a7ab3e852ab16e454f6e1977c383927cf4a7839d60096d |
| Docking tests | bb058dd6faa1c613e398b7b29879c44310301aabee465d7a5fb0456849c12f59 |
| Retention tests | 3634476f8c930bec6695cdfa86eb2a2529d29a7bdc7403e70d32b29968ec2bee |
| CAD tests | f6539a3d0a82c5137b3c67d6cd2c3b4b36eec790222562a07c97f6dbdda6d568 |
| Docking source | 983c9a32e2932878c2d09d8144019ea539aed08dc99e86ab94e8d5da8d062352 |
| Placement study source | a7f35426a7fbbed4a4884e2a4b4597e9e994a39c733ed149f1f63483844b9816 |
| CAD source | 4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d |
| Native system CAD source | 449753f98e930d96d2990e71280525e4e12278bdc9d803402c8fbfca9781df83 |

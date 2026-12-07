# GNSS strip finish and stock test proposal

The unapplied patch targets the existing pure material plan suite. It requires the material-plan successor to set the independent installed expectation in cut_mm to 29 × 7.75 × 1.6 mm while retaining the 29 × 9 × 1.6 mm sheet_cut_mm, the released source row, bare FR4 stock and [43, 45.8] mm allocation. The 8 mm reservation can fit the finished shape but removes required process stock. A 10 mm reservation changes the released allocation. Both fail, along with 9 mm installed width and 7.5 mm overtrim. The sheet-edge witness allows an 8 mm width at exactly the 3 mm reserve while rejecting the true 9 mm blank. Existing pair-overlap checks stay intact.

The existing descriptor bounds function ignores subtractions. The patch supplies the fixed independent finish extent for GNSS in the pure aggregate fixture and checks the actual descriptor cut separately. It verifies the nominal lower edge trim, six socket bores, lower socket-bore ligament and mounting axes using the feature schedule. The schedule base remains the nominal precursor primitive. Its subtract feature represents the 1.25 mm edge relief. The 0.25 mm frame gap and the connector mating limits remain constraints from the saved correction plan. This patch establishes neither native clearance nor physical mount, mating or fabrication acceptance.

The next implementation dependency is a successor transformation for material usage and an audit that enforces the reserved precursor independently of the finished envelope, using the existing fields. Confirm the guarded RED first. Production native AABB, manufacturing exports and any carried finish/blank metadata need source review and hosted validation under the original acceptance gates. Preserve original 056 source and nominal control outcomes. Nothing was applied or executed.

| Reviewed input | SHA-256 |
| --- | --- |
| Saved correction plan | d2f3ece59a8351f256a7ab3e852ab16e454f6e1977c383927cf4a7839d60096d |
| Mechanical notes | 021f8f2a893955db5d29598093877f403dfd60c4bea2c161d8846333a940e28e |
| Material plan | 7d21b289c5eeaa061d98b56016b296423ecb14b91f531a39df1c5c473a6f32d0 |
| Population | 16ed16facc6fe79df191f41d673790ba9c594a1bab8f20c576ecf8d2aaacf2dd |
| Features | 0d1f06351882ecb40cbd7d24229fea9ef38f59412458bdcd364dd8da3765d0a0 |
| Routing | 1808e4ee1e384dde9d1dcf8fda50d452c8fe2518a8480900aa4f81a8455553dc |
| Existing tests | 09041e40487a67cd25f542af4046853301dc8208aa49250c477d531178da63e4 |
| Released material source | 6a5de2136b7039025594f0541700bc26366a93cb8ac584159b47dca7053285e0 |

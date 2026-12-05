# Procurement cost charts

User request: add component and category pie charts to the new interconnect page.

Design: place two responsive SVG pies in Parts & procurement. Reuse its build and
inventory selectors; installed-reference mode shows the one-rover purchase. Use
nominal OSH Park order lots, not installed-only values. Display top ten purchased
MPNs plus Other with a complete component table; category totals allocate shared
MPN lots by required BOM quantities, excluding bundled children. State that tools
and unquoted charges are excluded. Do not alter experiments or archived editions.

Plan:
- Verify aggregation against all four frozen order totals and bundled/shared parts.
- Add a dependency-free cost breakdown helper and accessible SVG/table rendering.
- Integrate and check one/five harness/carrier selectors, desktop and mobile.
- Commit the lab viewer, derive its pinned manifest, rebuild the documentation
  page from that clean snapshot, run publication checks and publish the update.

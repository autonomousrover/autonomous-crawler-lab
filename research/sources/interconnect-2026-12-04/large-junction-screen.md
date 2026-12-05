# Larger single signal-junction screen

Checked 4 December 2026 local time, before stage 046 routing. This supplements the earlier 24-position example. It does not select a third complete rover or a production connector.

The accepted circuit (`1bad75fd1d3c325ec945092d500d7b6dd06c1e3c`) has 14 selected four-position signal-junction pairs, 56 available positions and 46 populated contacts. Their 35 distinct net names are a lower bound if duplicate returns are collapsed, which is not automatically electrically acceptable. A 24-position part cannot preserve these connections. A 50-position pair can allocate the 46 populated positions individually and retain four spares. Native CSI, RF/coax and high-current power connections remain separate.

| Candidate part | Observed USD at 1 | Observed USD at 10 | Direct observed stock |
| --- | ---: | ---: | ---: |
| Amphenol L77SDD50S female solder cup | 3.92 | 3.331 | 59 |
| Amphenol L717SDD50P male solder cup | 4.26 | 3.619 | 236 |
| NorComp 977-050-020R121 backshell, two per pair | 4.43 | 3.763 | 2,300 |

The direct female page showed 59 while its search excerpt showed 192; no stock reservation was made. The hood's normal DigiKey endpoint was unavailable. The linked official DigiKey asset-domain page returned $4.43, replacing an older indexed $4.24 example. One male/female pair and two hoods total **$17.04**. Five pairs use five of each connector and ten hoods, totaling **$78.53** before wire, solder, insulation, fanout, assembly, tools, shipping, tax or tariff. These are partial mating-system outlays, not complete rover prices. Displayed quantity-one pricing is not checkout verification of every ordering control.

Amphenol identifies both parts as standard-density three-row 50-contact solder-cup signal connectors rated 3 A per contact under its specified conditions. NorComp lists the 50-position shell D version, internal strain relief and included 4-40 mating hardware. Its optional strain-relief kit and optional thumbscrews are separate; named optional thumbscrews for smaller shells are explicitly incompatible with 50 positions. Cross-vendor fit, aggregate loading and environmental performance remain unverified. The cable assembly requires 46 soldered positions at each half and a documented fanout/service boundary.

Manufacturer mass was not established. Do not use retailer zero-weight placeholders or silently treat an unrelated distributor's weight as a manufacturer specification. The official Amphenol drawing was found, but the binary download returned HTTP 403; no original PDF hash or verified mechanical dimensions are claimed. A whole-system weight comparison needs positive explicit estimates or measured/published masses for both connector bodies, both hoods, hardware and changed wiring.

Sources: [DigiKey female](https://www.digikey.com/en/products/detail/amphenol-cs-commercial-products/L77SDD50S/4888744), [DigiKey male](https://www.digikey.com/en/products/detail/amphenol-icc-commercial-products/L717SDD50P/3464976), [DigiKey backshell observation](https://sc-b.digikeyassets.com/en/products/detail/norcomp-inc/977-050-020R121/858506), [Amphenol female](https://www.amphenol-cs.com/product/l77sdd50s.html), [Amphenol male](https://www.amphenol-cs.com/product/l717sdd50p.html), [NorComp 977 series](https://www.norcomp.net/series/977series), [official Amphenol drawing](https://cdn.amphenol-cs.com/media/wysiwyg/files/drawing/l77sdxxxs.pdf). Exact parsed observations and the pinned input hash are in `large-junction-observations.json`.

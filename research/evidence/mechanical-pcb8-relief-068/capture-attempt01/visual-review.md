# PCB8 068 actual screenshot audit

**Spec and quality PASS for the recorded failure visual.** I inspected the actual 1440 × 1488 desktop PNG, SHA-256 `9e06aed25aad5781a2d033b1f330dd98d6f9ba90b605ab44d7a3736ada58d074`. All five rows and raw links are readable. The image clearly distinguishes three passing controls, the nominal topology guard stop at z = 141 mm, and the unexecuted target clearance and adverse work.

The driver selected Nominal guard stop and reset to all five rows at the 1440 × 1040 desktop viewport and the 390 × 844 mobile viewport without overflow. The mobile check produced no separate image. The independent status filter is visible in the default view but was not exercised by this driver. I verified six served assets totaling 44687 bytes, all three stage outputs, and both original ZIP digests and CRCs. The native result remains untouched.

Browser run 47878391868, job 146836169235, displayed the stage replay at marker `46ee615c5904260c87a97cb2a7b1828ba035f4ce` and captured it at 2026-12-07T17:24:56.817Z. Capture used Playwright Core 1.65.2, sandboxed unbranded Chromium 161.0.8206.0 and Node 26.13.1 on Ubuntu 22.04 with orchestration Python 3.11.18. These are later capture versions, separate from the original failed native run 47874186326 and its Python 3.11.15, build123d 0.13.0 and OCP 8.0.1.1.0.

The capture execution phase succeeded in about 1.7933277 seconds. Terminal group RSS was 8232960 bytes. This is an endpoint sample. Peak RSS and an independent residual-process, alias or scratch inventory were not retained. The proposed registry visual is embedded in the JSON review. It supports preserving the actual 068 failure record. It does not establish clearance, manufacturing or final engineering acceptance.

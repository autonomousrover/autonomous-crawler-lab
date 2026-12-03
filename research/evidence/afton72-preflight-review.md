# Afton mission preflight review

Independent evidence auditor and route model owner reviewed the unexecuted model. Initial allocation/drive15tests and initial mission9tests passed, but focused adversarial review found failures beyond global conservation. These were corrected before production execution.

- Periodic compute could freeze or falsely finish boot phases. Corrected separate mission modes, scheduled phases and boundary time steps; schedule is recomputed while parked.
- Active brake could hold with unserved energy. Added served-power check,rollback event and failure latch,including stopped stall/slip states.
- Capacitor leakage could vanish during blackout. Storage now loses actual leakage energy even with dead bus,with explicit energy loss.
- Subsystem ledger differed from delivered load. Separate bus and cap-output components now close against delivered-load energy.
- Partial20F reserve at4.508V passed a mere energy guard but retained6W transient fails after1.425s. Admission and restart now run retained stage015 transient at actual cap voltage; shutdown discharges through same ESR/path model. Aged12.6F remains unqualified.

Regression evidence: two targeted tests first failed (active hold/component closure),then passed; three reserve admission tests first failed for absent guard,then passed. Dark leakage test tightened to compare aftershutdown vs longerblackout. Existing stage015 failure and stage026 reproduction retained separately. Current warnings are pvlib0.16.1/Pandas3.1.2 dayofyear deprecations,not numerical failures.

No physical hardware was exercised. Ideal mechanical parking remains an optimistic assumed anchor; powered parking and no brake are separate sensitivities. Raw .5m and smoothed5m grades cannot resolve roots or soil. Actual motor/gearing,charge authority,usable pack energy and shutdown circuit remain measurement gates.

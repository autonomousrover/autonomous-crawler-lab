# Engineering experiments

Before changing a subsystem, read its report in `notes/`, its input configuration and the corresponding tests. The current scope is ESP32 primary, Wi-Fi plus GNSS, and an externally switched secondary Pi; source requirements and manufacturer research are in the sibling `autonomous-crawler-docs` repository or its public GitHub copy.

Keep measured values, manufacturer specifications and modeling assumptions distinct. Preserve failed cases and raw traces. New model behavior needs limiting-case or conservation tests appropriate to that subsystem. Run `run_all.py` after related inputs change and inspect its version/input-hash manifest. Treat generated success metrics as evidence about the stated model, not proof of a real vehicle's capability.

Commit tested code, inputs, results and explanatory notes together. The documentation repository's `scripts/build_reports.py` publishes notes and figures from a committed lab snapshot. Keep `.venv` and `.tools` local. The PCB carrier routes external module interfaces; it is not a validated motor-stop or power-protection circuit.

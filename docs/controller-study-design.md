# Controller-centered experimental program

Start with an existing rover and a candidate ESP32-S3 controller. The primary
controller owns actuator requests, local freshness/stop decisions and GNSS input.
The existing controller guide is a documented proposal and browser command model;
EXP-001 records a separate executed host-model replay with raw observations.

The next planned branches are external Pi power/lifecycle, direct GNSS/UART and
breadboard connectivity, camera capture options, edge/cloud/hybrid latency and
energy, fresh-observation integration, and an integrated power/interface layout.
Use one registered notebook per experiment. Execute and review them in order;
retain historical model suites as evidence, without relabeling them as new runs.

Compare Pi-local processing, an ESP32 camera node sending compressed frames to
offboard processing, and a hybrid. A camera is not an implicit capability of the
current development board; pin availability, PSRAM, capture format and timing
need evaluation. A Pi OS shutdown is not electrical power removal. An always-on
supervisor and an external supply switch/latch are required for fully-off recovery.

The GNSS breakout can be read by the primary ESP32; another microcontroller or
Pi is not required merely to acquire fixes. Preserve the proposed GPIO4 RX,
GPIO5 TX, optional GPIO6 PPS allocation until exact board revisions are checked.
GNSS fix accuracy and receiver protocols are separate experimental questions.

Remote processing supplies timestamped observations/requests. It does not remove
the need for local actuation deadlines and loss-of-observation behavior. No cloud
service is provisioned or billed by this program.

Experiment records identify exact executing tools/versions, source commits,
parts/manuals, assumed inputs, expected outcomes, raw traces, failures and next
decisions. Host state models, numerical simulations, breadboard connectivity,
firmware execution and physical measurements remain separate evidence levels.

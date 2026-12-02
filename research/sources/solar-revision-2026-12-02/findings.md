# Solar revision component research — 2026-12-02

This is manufacturer-source research for a proposed layout revision. It does not revise earlier experiments, qualify a circuit, authorize battery charging, or demonstrate rover capability. Exact retained-file SHA-256 values, URLs, revisions and evidence classifications are in `sources.json`. Manufacturer specifications, calculations and packaging allocations are separated below.

## Selected antenna: Maxtena M1575HCT-15A-SMA

Use exact ordering part **100-00028-07**, a real active helical GPS antenna, as the provisional lightweight stalk candidate. Its [manufacturer product page](https://maxtena.com/Products/Antenna-Solutions/GNSS-antennas/Helical-GNSS-Antennas/Single-Band-GNSS-Antennas/M1575HCT-15A-SMA) links the [retained two-page datasheet/drawing](https://maxtenawwwstorage.blob.core.windows.net/products/5%2Fdoc%2F100-00028-07.pdf). Drawing revision is 0; no issue date is printed.

| Manufacturer property | Value |
|---|---|
| Typical mass | 10.6 g, antenna only |
| Radome diameter / body height | 18.50 / 38 mm |
| Connector extension / overall height | 3.85 / 41.85 mm; overall is the sum of drawing dimensions |
| Connector | Standard SMA male screw mount |
| Explicit band | GPS L1, 1575.42 MHz, RHCP |
| Supply / typical current | 1.5–3.7 V / 30 mA at 3.3 V |
| Total active / passive gain | 28 dBic typical at 3.3 V / −2.5 dBic typical |
| LNA | Dual stage; 0.8 dB typical chain noise figure |
| Temperature | −40 to +85 °C |

The [manufacturer's April 2022 catalogue, PDF p42](https://maxtenawwwstorage.blob.core.windows.net/catalogues/ProductCatalogue2022_04.pdf), explicitly identifies this model as ground-plane independent. It specifies no minimum ground-plate size. This supports eliminating the large magnetic patch box; it does not establish an RF keep-out distance from the solar panel, a clear sky view, immunity to rover electronics, or installed reception. Retain **GPS L1-only** labeling; the retrieved part datasheet does not promise complete MAX-M10S multi-constellation band coverage.

For CAD use an allocated 19 × 19 × 42.2 mm envelope (includes drawing tolerances), with separate mounting and connector clearance. Neither a board nor a long coax is included in the 10.6 g manufacturer value. Position beside the panel edge with vertical axis upward is a proposed placement, not measured RF performance.

## MAX-M10S and the existing SparkFun board

The retained [u-blox MAX-M10S datasheet UBX-20035208 R08, 30-Jan-2026](https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf) specifies VCC_RF approximately VCC−0.1 V and **50 mA maximum operating output current**. Its 250 mA absolute maximum must not be used as operating headroom. RF_IN is 50 Ω and internally DC blocked. Maximum external gain is 30 dB in default low-gain mode and 40 dB in bypass mode. Startup supply sizing must also cover receiver inrush (up to 100 mA).

The [integration manual UBX-20053088 R05, 28-Apr-2026](https://content.u-blox.com/sites/default/files/MAX-M10S_IntegrationManual_UBX-20053088.pdf), §§2.1.2 and4.3.1, recommends bypass mode for sufficiently high external gain (10–15 dB or more). The antenna's total active gain in dBic and the receiver's external amplifier gain in dB are different quantities: 28−(−2.5)=30.5 dB is only an estimate of chain gain. Maximum gain, cable insertion loss and overload performance remain unverified. Use reversible RAM/BBR configuration for evaluation; OTP changes are permanent. A clean antenna supply is required (§4.3.4).

The pinned [SparkFun hardware schematic](https://raw.githubusercontent.com/sparkfun/SparkFun_u-blox_MAX-M10S/48faa7a1fa792576929a56a323324d562448b7f1/Hardware/SparkFun_u-blox_GNSS_MAX-M10S_Schematic_v10.pdf), board and Eagle schematic are retained at Git commit `48faa7a1fa792576929a56a323324d562448b7f1`, schematic v1.0. The source netlist is `VCC_RF → R14 33 Ω → ANT_VCC → FB2 → GPS_RF/SMA`; C1 filters ANT_VCC to ground. FB2's 2.66 Ω label is at 1 GHz, not a specified DC resistance. The board [hardware overview](https://raw.githubusercontent.com/sparkfun/SparkFun_u-blox_MAX-M10S/main/docs/hardware_overview.md) requires 3.3 V input.

At the antenna's 30 mA typical current, R14 drops **0.99 V**, dissipating 0.0297 W. With nominal3.3 V VCC, the antenna sees about **2.21 V before bead/coax losses**. This lies within its specified1.5–3.7 V supply range, but its published30 mA/gain/noise figures at3.3 V cannot be claimed for this installed bias. Typical30 mA leaves20 mA against the module's50 mA operating ceiling; no maximum antenna current was found, so this is not a completed worst-case supply check. The physical board revision must be checked against this source. No resistor change or new bias circuit is validated here.

The board source selects E1 `EDGE_SMA` / internal part `CONN-08289`, distinct from `EDGE_RPSMA`. The [manufacturer SMA connector page](https://www.sparkfun.com/sma-connector.html) and its [connector drawing](https://cdn.sparkfun.com/assets/4/1/2/2/0/SMA-Connector.pdf) confirm a female signal contact for standard SMA. The required internal extension therefore has **standard SMA female bulkhead at the stalk and standard SMA male at the board**,50 Ω, not RP-SMA. Exact cable manufacturer/part, DC resistance, insertion loss, bend radius, sealing and mass are not selected. A structural bracket must take antenna loads; this note does not establish that coax or the PCB connector can act as a mast.

A source-based sensitivity is **+0.066 W =3.3 V×(30−10)mA** compared with the old modeled10 mA antenna. This is an allocated incremental rail load, not a measured installed delta: old10 mA was an input assumption; new30 mA is typical at3.3 V, while actual board bias is lower. Apply it when GNSS is powered; a coordinated sleep case must switch the receiver's VCC (and bias) off to realize GNSS-off night power. Software standby alone does not prove that the board antenna feed is off, because VCC_RF exists whenever VCC is supplied.

## Documented wider-band alternative

The [Calian HC771 datasheet rev202407](https://sites.calian.com/app/uploads/sites/8/2024/06/Calian%C2%AE-HC771-Datasheet-Rev.-202407.pdf) specifies an active helical L1/G1/E1/B1 antenna:24 g, Ø33.3 ×54.2 mm, SMA male,2.5–16 V,15 mA typical,28 dB typical LNA gain, and no ground plane required. At15 mA typical, the same33 Ω feed gives about2.705 V before bead/coax losses; this is nominally within its2.5–16 V range, but margin at actual supply/current limits remains unchecked. Its envelope is larger. It is an alternative, not the selected CAD part. Conflicting IP67/IP69K statements in that PDF are not used as an assembled-rover rating. HC771E's attractive4 g claim was not adopted because the attempted primary datasheet URL returned404. A retained HCRING accessory datasheet supports only its associated ring, not availability or specifications of the embedded antenna.

## Camera mast and official CSI cable

Select the **official Raspberry Pi Camera Cable, Standard–Mini,500 mm**,15-pin camera to22-pin Zero2W board. The [official cable product page](https://www.raspberrypi.com/products/camera-cable/) states shielded cable, all Zero models, and200/300/500 mm lengths. The [official installation source](https://raw.githubusercontent.com/raspberrypi/documentation/master/documentation/asciidoc/accessories/camera/install.adoc) identifies15-pin camera and22-pin Zero connectors; the [official introduction](https://raw.githubusercontent.com/raspberrypi/documentation/master/documentation/asciidoc/accessories/camera/intro.adoc) supports Camera Module compatibility with CSI-equipped Pi computers. Choose the camera cable, not a display cable or22-to22 cable.

The [official hardware comparison](https://raw.githubusercontent.com/raspberrypi/documentation/master/documentation/asciidoc/accessories/camera/hardware-specification.adoc) gives Camera Module3 standard size approximately25 ×24 ×11.5 mm and mass4 g. Existing larger camera allocations may include enclosure and fasteners; do not silently overwrite them with bare-board mass.

A nominal300 mm routed run leaves approximately200 mm of the selected500 mm cable as a broad slack loop inside/below the mast. This is a layout allocation, not a manufacturer bend-radius or repeated-flex specification. Cable mass and minimum bend radius were not found in these sources. Allocate **5 g** for cable pending weighing/source confirmation; retain mount, enclosure, strain relief and empty rear mount mass separately. The proposed centered mast approximately100 mm above the lid and a future folding/breakaway action are engineering assumptions. They do not demonstrate branch survival, waterproofing, fatigue life, or reliable CSI operation beside GNSS/solar switching electronics. A rear camera mount carries no camera or cable unless explicitly modeled later.

## Retention and limits

The PDFs, official SparkFun source CAD/schematic, and official Pi documentation sources were retained byte-for-byte with SHA-256. Pi product/doc HTML direct downloads returned403; the product claim was read through the web tool and is recorded as such, without pretending an original HTML hash exists. Failed attempted URLs remain in `sources.json`. No manufacturer native3-D model for the stalk was found; a dimensional surrogate must be labeled as such. No purchases, physical charge, board alterations, new experiments or registry changes were performed for this research.

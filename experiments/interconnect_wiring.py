"""Connect physical board boundaries after assigning the named external cable runs.

A board pin in a termination identifies the local trace. The lead lands on a
strain-relieved solder pad on that trace, not directly on an IC leg.
"""
from collections import defaultdict
from math import dist, ceil

from .interconnect_vehicle import mechanical

SHEETS={
    "Pack protection":"PCB2", "Solar charger":"PCB1","Bank and metering":"PCB3",
    "Reserve charger":"PCB3","Bank hardware guard":"PCB4","Source selection and conversion":"PCB5",
    "Independent motor stop":"PCB6","Actuator signal gate":"PCB6","Pi power and metering":"PCB5",
    "Pi data isolation":"PCB5","Held Pi lifecycle":"PCB5","Monitoring bus":"PCB6",
}
# Engineering routing stations in mm, not measurements of an installed rover.
STATIONS={"PCB1":(20,35),"PCB2":(20,110),"PCB3":(85,85),"PCB4":(85,40),
          "PCB5":(145,80),"PCB6":(95,140),"ESP":(160,130),"GNSS":(200,30),
          "PACK":(5,115),"STOP":(25,165),"ESC":(35,160),"SERVO":(5,200),
          "MOTOR":(10,150),"PI":(170,65),"BANK":(60,65),"BANK_SENSOR":(65,70),
          "BMS_NTC":(5,100),"SOL_NTC":(5,105),"BANK_NTC":(60,75),
          "PV_SWITCH":(30,25)}
OVERRIDE={
    "U507":"BANK_SENSOR","C507":"BANK_SENSOR","R515":"BANK_SENSOR","R516":"BANK_SENSOR",
    "R517":"BANK_SENSOR","R518":"BANK_SENSOR","TH101":"BMS_NTC","TH201":"SOL_NTC","TH301":"BANK_NTC",
    "SW701":"STOP","SW1101":"PV_SWITCH","F1101":"PCB1","F1102":"PCB2","F1103":"PCB1",
    "R310":"BANK","R311":"BANK","R312":"BANK","R501":"BANK","R503":"BANK","R506":"BANK",
    "M1":"MOTOR","M2":"SERVO","ESC1":"ESC","MOD1":"ESP","MOD2":"GNSS","MOD3":"PI","J1404":"PCB6",
}
for i in range(301,309):
    OVERRIDE[f"C{i}"]="BANK"

POWER=set("CELL_P FET_PAIR_D PACK_P BANK_MID BANK_TOP BANK_BUS SYS_COMPUTE SYS_LOGIC SYS 5V_AON 5V_HELD 5V_PI GND ESC_BAT_PLUS DRIVE_FUSED MOTOR_A MOTOR_B SERVO_BEC".split())


def station(c,ref):
    return OVERRIDE.get(ref,SHEETS.get(c.parts[ref]["sheet"]))


def point(pair):
    return pair.split(".",1)


def add_spans(c,construction):
    # Native FPC/USB/RF and factory pack connections have their own mating table.
    # J1102 has the factory pigtail to the PV switch; J1303 is the plug mated to Pi.
    aliases={"J1104":"PCB2","J1303":"PI","J1102":"PV_SWITCH"}
    for ref,p in c.parts.items():
        loc=station(c,ref)
        if loc:p["physical_station"]=loc
    endpoints=defaultdict(dict)
    for ref,p in c.parts.items():
        loc=station(c,ref)
        if not loc:continue
        for n,v in p["pins"].items():
            net=v["net"]
            if net and not net.startswith(("CSI_","RF_","PI_USB","ESP_NATIVE","ESP_BRIDGE")):
                endpoints[net].setdefault(loc,ref+"."+n)
    links=defaultdict(list)
    def join(a,b):
        ra,pa=point(a);rb,pb=point(b)
        net=c.parts[ra]["pins"][pa]["net"]
        assert net and net==c.parts[rb]["pins"][pb]["net"],(a,b,net)
        sa=aliases.get(ra,station(c,ra));sb=aliases.get(rb,station(c,rb))
        if sa and sb:links[net].append((sa,sb))
    for _,a,b,_ in construction["high_current_cut_schedule_mm"]:join(a,b)
    for p in c.parts.values():
        for ends in p.get("wire_ends",{}).values():join(ends["front"],ends["rear"])
    # The antenna/camera ground rides with their purchased native cables; the
    # supply/return of the PV comes on the purchased panel mating pigtail.
    links["GND"].append(("PV_SWITCH","PCB1"))
    # Feed other boards from the relevant supply copper. The remote TMP390 bias
    # must never become a through-path to the bus buffer or another board.
    source_stars={
        "3V3_GUARD":"U501.5","3V3_AON":"MOD1.J1.1","PACK_P":"Q102.1",
        "SYS":"U201.25","SYS_COMPUTE":"F1103.2","BANK_TOP":"C301.1",
        "CAPGD":"U401.4","ESP_BANK_CFG_CLK":"MOD1.J3.5",
        "POWER_I2C_SCL":"R1401.2","POWER_I2C_SDA":"R1402.2",
    }
    rows=[]
    for net,ends in sorted(endpoints.items()):
        if len(ends)<2:continue
        groups={s:{s} for s in ends}
        def connect(a,b):
            both=groups[a]|groups[b]
            for s in both:groups[s]=both
        for a,b in links[net]:
            if a in ends and b in ends:connect(a,b)
        # Enumerated module terminals and preassigned cuts fix the graph. Choose
        # the shortest remaining physical jumper. Never link two different nets.
        source=source_stars.get(net)
        if source:
            source_ref,_=point(source)
            a=station(c,source_ref)
            ends[a]=source
            pairs=sorted((dist(STATIONS[a],STATIONS[b]),a,b) for b in ends if b!=a)
        else:
            pairs=sorted((dist(STATIONS[a],STATIONS[b]),a,b) for a in ends for b in ends if a<b)
        for length,a,b in pairs:
            if b in groups[a]:continue
            connect(a,b)
            awg=20 if net in POWER else 24
            cut=int(ceil((length*1.3+25)/5)*5)
            rows.append({"net":net,"from_station":a,"from_pin":ends[a],"to_station":b,"to_pin":ends[b],
                         "awg":awg,"length_mm":cut,"termination":"Strain-relieved solder land at each local trace"})
    for awg,mpn in ((20,"3053 BK005"),(24,"3050 BK005")):
        selected=[r for r in rows if r["awg"]==awg]
        total=sum(r["length_mm"] for r in selected)
        if total:
            mechanical(c,f"W{1800+awg}",mpn,f"AWG{awg} cross-board soldered links",
                       "wire",quantity=total,conductor_count=len(selected),cut_length_mm=total,wire_cuts=selected)
    return rows


def limit(net,awg):
    if net in ("MOTOR_A","MOTOR_B","ESC_BAT_PLUS","DRIVE_FUSED"):return "0–8.4V, 5A branch fuse; stall and interruption unqualified"
    if net in ("CELL_P","PACK_P"):return "0–8.4V; main 10A fuse. Branches separately protected"
    if net in ("BANK_BUS","BANK_TOP","BANK_MID"):return "0–5.4V stack; bank 5A fuse; sense taps high impedance"
    if net=="SERVO_BEC":return "6V BEC selected; servo stall unmeasured"
    if net in ("5V_PI","5V_HELD","5V_SHUNTED"):return "5V nominal; up to 3A branch fuse; Pi control envelope 6W"
    if net in ("SYS","SYS_COMPUTE","SYS_LOGIC","PACK_P"):return "2S system bus, 0–8.4V study envelope; compute 3A, logic 2A branch fuses"
    if net in ("GND","CELL_N"):return "Return to corresponding source on same branch; CELL_N local shunt boundary"
    if net in ("ESC_PWM_SAFE","STEER_PWM_SAFE"):return "0–5V actuator logic; signal only"
    if net in ("3V3_AON","3V3_GUARD","3V3_PI","3V3_HELD"):return "3.3V bias; 0.15A provisional per small-gauge feeder"
    if net in ("PV_FUSED","PV_RAW","PV_ISOLATED"):return "P126 input; 12V wiring assumption, 0.5A fuse"
    return "Signal or Kelvin measurement; limits per endpoint rail (3.3V logic, analog referenced to its sensed rail)"


def physical_rows(parts,construction,variant):
    by_ref={p["reference"]:p for p in parts}
    cuts=[];mates=[]
    for idx in range(14):
        front=by_ref[f"J{1500+idx*3}"]
        is_header=variant=="carrier" and idx!=13
        rear=by_ref[f"J{1500+idx*3+(2 if is_header else 1)}"]
        rear_wire=next(p for p in parts if p.get("rear_for")==front["reference"])
        for n,ends in front["wire_ends"].items():
            nr=int(n)
            net=front["pins"][n]["net"]
            front_pin=front["reference"]+"."+n
            rear_pin=rear["reference"]+"."+n
            limits=limit(net,24)
            land=f"MECH15.{idx*4+nr}" if is_header else rear_pin
            mates.append(dict(net=net,end_a=front_pin,mpn_a=front["mpn"],contact_a="0430300007",
                     end_b=rear_pin,mpn_b=rear["mpn"],contact_b="integral header pin" if is_header else "0430310007",
                     orientation="Key/latch aligned; mate same manufacturer cavity numbers, pin 1 to pin 1. Rear view is mirrored.",
                     limits=limits,physical_medium="AWG24",length_mm=str(front["wire_length_mm"])+" + "+str(rear_wire["per_wire_mm"]),
                     reference_a=ends["front"],reference_b=ends["rear"],board_land=land if is_header else ""))
            for piece,a,b,l in ((f"W{1500+idx}",ends["front"],front_pin,front["wire_length_mm"]),
                                (rear_wire["reference"],land,ends["rear"],rear_wire["per_wire_mm"])):
                cuts.append(dict(piece=piece,net=net,from_pin=a,to_pin=b,awg=24,length_mm=l,limits=limits,
                                 termination="Individual female crimp" if b==front_pin else "Through-hole solder rear" if is_header else "Male crimp rear"))
    for name,a,b,length in construction["high_current_cut_schedule_mm"]:
        ref,pin=point(a);net=by_ref[ref]["pins"][pin]["net"]
        cuts.append(dict(piece="MECH11",net=net,from_pin=a,to_pin=b,awg=20,length_mm=length,limits=limit(net,20),
                         termination=name+"; fused/soldered terminal, strain-relieved"))
    for wire in parts:
        for row in wire.get("wire_cuts",[]):
            net=row["net"];awg=row["awg"]
            cuts.append(dict(piece=wire["reference"],net=net,from_pin=row["from_pin"],to_pin=row["to_pin"],
                             awg=awg,length_mm=row["length_mm"],limits=limit(net,awg),termination=row["termination"]))
    return cuts,mates


def native_mates(parts):
    lookup={p["reference"]:p for p in parts};rows=[]
    def add(a,pins_a,b,pins_b,interface,medium,length,orientation,limits):
        for x,y in zip(pins_a,pins_b,strict=True):
            net=lookup[a]["pins"][x]["net"]
            assert net==lookup[b]["pins"][y]["net"],(a,x,b,y)
            if net is None:continue
            rows.append(dict(net=net,end_a=a+"."+x,mpn_a=lookup[a]["mpn"],contact_a="integral supplied contact",
                             end_b=b+"."+y,mpn_b=lookup[b]["mpn"],contact_b="integral supplied contact",
                             orientation=orientation,limits=limits,physical_medium=medium,length_mm=length,
                             reference_a=interface,reference_b=interface,board_land=""))
    for a,b in (("J1201","J1202"),("J1203","AE1")):
        add(a,["C","S"],b,["C","S"],"gnss-sma-mate","50 ohm RG174, normal SMA","200 overall",
            "Normal SMA male center pin to female socket, concentric shield. Thread bulkhead at enclosure.","GNSS RF with active antenna bias; do not short centre to shield")
    add("J1101",["C","S"],"J1102",["C","S"],"panel-m3511-mate","factory panel lead and mating jack pigtail","305 mating pigtail",
        "3.5/1.1mm barrel, center-positive candidate; verify thread, fit and polarity","P126, PV branch 0.5A fuse")
    add("J1103",["+","-"],"J1104",["+","-"],"pack-main-mate","XT60 main plus 20AWG listed cut","see wire cut list",
        "Polarized main plug; + to + and - to raw return. Verify delivered XT60 gender.","2S, <=8.4V, 10A main candidate")
    add("BT1",["B0","B1","B2"],"J1105",["1","2","3"],"pack-cell-groups","factory G-Tech sense lead / proposed XH mating header","factory length unpublished",
        "Proposed B0/B1/B2 function only. Vendor confirmation of exact plug, key and cavity order mandatory. ID unconnected.","0–8.4V raw sense, charge inhibited")
    for a,b,ap,bp in (("MOD3","W1301",[f"CSI.{i}" for i in range(1,23)],[f"P{i}" for i in range(1,23)]),
                       ("W1301","MOD4",[f"C{i}" for i in range(1,16)],[str(i) for i in range(1,16)])):
        add(a,ap,b,bp,"csi-camera-link","Native CSI camera flex","500 overall",
            "22-contact Pi end, 15-contact camera end. Align exposed fingers to socket contacts and close latches.","MIPI differential pairs, native 3.3V bias/supplies")
    add("J1301",list(lookup["J1301"]["pins"]),"J1302",list(lookup["J1302"]["pins"]),"pi-lifecycle-header",
        "2x20 2.54mm board/cable header","included in cross-board schedule","Align marked physical 1 to 1; no 5V injection via header.","3.3V Pi I/O only; receiving-domain buffers")
    add("J1303",["1","5"],"MOD3",["PWR.1","PWR.5"],"pi-pwr-in","factory micro-B socket and solder-tab plug","115 each conductor",
        "Pi PWR IN micro-B only. VBUS1, GND5; no D+/D-/ID.","5V switched branch up to 3A upstream fuse; plug current qualification open")
    return rows

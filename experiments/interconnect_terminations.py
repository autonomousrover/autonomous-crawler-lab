"""Fitted OEM drive interfaces, wired board fanouts and named copper terminations."""
from .interconnect_vehicle import included, purchased, mechanical, BASE_URL

ESC="https://www.injora.com/products/injora-mb100-g2-waterproof-brushed-esc-40a-for-1-24-1-18-rc-crawler-scx24-ax24-trx4m"
REDCAT="https://images.amainhobbies.com/images/resources/RER31320/Manuals/1-Redcat_Ascent-18_4WD_RTR_Rock_Crawler%20-%20Manual.pdf#page=6"
ESP="https://dl.espressif.com/dl/schematics/SCH_ESP32-S3-DevKitC-1_V1.1_20221130.pdf"
SAMTEC="https://www.samtec.com/products/ssw-122-01-g-s"
HEADER="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"


def drive_terms(c):
    purchased(c,"ESC1",ESC)
    c.section("motor-esc","Drive connectors",ESC)
    def supplied(ref,mpn,value,names,nets,parent="ESC1",source=ESC):
        c.part(ref,mpn,value,"",names,nets,kind="connector")
        included(c,ref,parent,source,value)
    power="+:BAT+:p -:BAT-:p"
    motor="A:MotorA:p B:MotorB:p"
    receiver="S:PWM:p V:BEC+:p R:BEC-:p AUX:AUX:p"
    supplied("J1110","MB100-G2 battery port","Red keyed ESC power port, top-view negative above positive",power,"ESC_BAT_PLUS GND")
    supplied("J1111","MB100-G2 supplied battery-adapter plug","Matching battery adapter; far end shortened and spliced",power,"ESC_BAT_PLUS GND")
    supplied("J1112","MB100-G2 motor port","Keyed ESC motor port",motor,"MOTOR_A MOTOR_B")
    supplied("J1113","MB100-G2 supplied motor-adapter plug","Matching motor adapter; far end shortened and spliced",motor,"MOTOR_A MOTOR_B")
    supplied("J1114","Ascent-18 PH2-to-blade extension","Original two insulated motor blade receptacles; PH end removed",motor,"MOTOR_A MOTOR_B","MECH1",REDCAT)
    supplied("J1115","MB100-G2 receiver port","Factory RX keyed interface; AUX unused",receiver,"ESC_PWM_SAFE SERVO_BEC GND ESC_AUX_PARKED")
    c.part("W1115","MB100-G2 supplied receiver cable","Factory receiver lead to JR female and parked AUX","",
           receiver+" J1:JR_SIGNAL:p J2:JR_POS:p J3:JR_NEG:p END:AUX_END:p",
           "ESC_PWM_SAFE SERVO_BEC GND ESC_AUX_PARKED ESC_PWM_SAFE SERVO_BEC GND ESC_AUX_PARKED",kind="cable")
    included(c,"W1115","ESC1",ESC,"Use supplied receiver lead. Shrouded ESC connector to JR contacts. AUX not used; insulate optional breakout.")
    c.section("physical-interconnect","Drive connectors","Harwin 2.54mm M20 headers on common soldered servo splitter. Verify connector shell and individual JR orientation.")
    for ref,name,net in (("J1116","JR receiver lead mate","ESC_PWM_SAFE"),("J1117","Steering servo mate","STEER_PWM_SAFE")):
        c.part(ref,"M20-9990346",name,HEADER,"1:SIGNAL:p 2:BEC+:p 3:RETURN:p",net+" SERVO_BEC GND",kind="connector")
    c.section("steering-servo","Drive connectors",REDCAT)
    supplied("J1118","RER21791 servo lead plug","Supplied servo female 3x2.54mm, center supply",
             "1:SIGNAL:p 2:BEC+:p 3:RETURN:p","STEER_PWM_SAFE SERVO_BEC GND","MECH1",REDCAT)
    c.section("physical-interconnect","Drive connectors","TE Raychem RNF-100 sleeving; individually sleeved in-line soldered pigtail splices.")
    splice_ends=["J1111.+","J1111.-","J1113.A","J1113.B","J1114.A","J1114.B"]
    mechanical(c,"MECH19","RNF-100-1/8-0-SP","20mm sleeve for one soldered OEM cable joint","retention",
               quantity=len(splice_ends),length_each_mm=20,splice_endpoints=splice_ends)
    c.part("PCB10","044-PCB-10","ESC/servo JR splitter; two 1x3 male headers and signal lands",
           "Rover:Drive_Splitter_Lands_044","1:THROTTLE:p 2:STEER:p","ESC_PWM_SAFE STEER_PWM_SAFE",kind="board_material",
               source="Study fabrication estimate, 13 × 18 × 1 mm FR4 splitter with two soldered headers and separate signal lands.",
               board_dimensions_mm=[13,18,1],assembly_estimate_minutes=[2,5,12],fabrication_batch=5)
    c.parts["ESC1"]["pins"]["AUX"]={"name":"AUX","type":"input","net":"ESC_AUX_PARKED"}


def esp_fanout(c):
    c.section("physical-interconnect","ESP fanout","ESP DevKitC-1 v1.1 includes the male header rails. Two Samtec SSW 22-position sockets mate with them.")
    for i,header in enumerate(("J1","J3")):
        fields=c.parts["MOD1"]["pins"]
        names=" ".join(f"{n}:{fields[f'{header}.{n}']['name']}:p" for n in range(1,23))
        nets=" ".join(fields[f"{header}.{n}"]["net"] or "-" for n in range(1,23))
        c.part(f"J{1410+i}","SSW-122-01-G-S",header+" fanout socket","Connector_PinSocket_2.54mm:PinSocket_1x22_P2.54mm_Vertical",
               names,nets,kind="connector",source_detail=SAMTEC)
    # One independently named through-hole per physical lead ending at this PCB.
    pin_names=[];nets=[];mapping={}
    def land(module_pin,net):
        pin=str(len(nets)+1)
        pin_names.append(f"{pin}:L{pin}:p");nets.append(net);mapping[pin]=module_pin
        return "PCB11."+pin
    for p in c.parts.values():
        for cavity,end in p.get("wire_ends",{}).items():
            for side in ("front","rear"):
                if end[side].startswith("MOD1.J"):
                    end[side]=land(end[side],p["pins"][cavity]["net"])
        for line in p.get("wire_cuts",[]):
            for key in ("from_pin","to_pin"):
                if line[key].startswith("MOD3.J8."):
                    line[key]="J1301."+line[key].split(".")[-1]
                if line[key].startswith("MOD1.J"):
                    line[key]=land(line[key],line["net"])
    c.part("PCB11","044-PCB-11","Socketed ESP fanout, individually drilled lead lands",
           "Rover:ESP_Fanout_Lands_044"," ".join(pin_names)," ".join(nets),kind="board_material",
           board_dimensions_mm=[38,64,1],assembly_estimate_minutes=[6,15,35],fabrication_batch=5,fanout_to=mapping)

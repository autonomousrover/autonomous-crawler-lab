"""Installed vehicle equipment, purchased module boundaries and physical connections."""
import json
from pathlib import Path

from .interconnect_power import regulator
from .interconnect_control import G, A

BASE_URL="https://www.redcatracing.com/products/redcat-ascent-18-crawler-1-18-rock-crawler"
PACK_URL="https://www.genstattu.com/gens-ace-2200mah-2s-60c-7-4v-hardcase-g-tech-lipo-battery-pack-with-xt60-plug/"
GNSS_URL="https://docs.sparkfun.com/SparkFun_u-blox_MAX-M10S/hardware_overview/"


def mechanical(c,ref,mpn,value,kind="hardware",**kw):
    return c.part(ref,mpn,value,"","","",kind=kind,**kw)


def purchased(c,ref,source):
    c.parts[ref]["bought_assembly"]={"source_kind":"manufacturer_specification","source":source}
    return ref


def included(c,ref,parent,source,detail):
    c.parts[ref]["included_in"]=parent
    parent_row=c.parts[parent]
    evidence={"source_kind":"manufacturer_specification","source":source}
    c.parts[ref]["inclusion"]={**evidence,"detail":detail}
    if c.parts[ref]["assembly"]!=parent_row["assembly"]:
        parent_row["bought_assembly"].setdefault("included_assemblies",{})[c.parts[ref]["assembly"]]=evidence


def vehicle(c):
    c.section("solar-panel","Sources and drive","Voltaic Systems P126 P126_ds and drawing; positive center candidate, verify before mating")
    purchased(c,c.part("PV1","P126","Factory panel / M3511 lead","","+:PV+:v -:PV-:p","PV_RAW GND",kind="panel"),"https://voltaicsystems.com/content/P126_ds.pdf")
    c.part("J1101","M3511","Factory panel plug","","C:center:p S:sleeve:p","PV_RAW GND",kind="connector")
    included(c,"J1101","PV1","https://voltaicsystems.com/content/P126_dwg.pdf","Factory cable/plug is part of panel.")
    c.section("solar-charger","Sources and drive","Tensility 10-02875 dimensional candidate; qualify lock, ingress, center polarity")
    c.part("J1102","10-02875","Mating 305 mm barrel jack pigtail","","C:center:p S:sleeve:p","PV_RAW GND",kind="connector")
    c.part("SW1101","7201SYZQE","PV disconnect, DPDT pole A (throw 3 open)","","1:p 2:p 3:p 4:p 5:p 6:p","PV_RAW PV_ISOLATED - - - -",kind="switch")
    c.transfer("SW1101")
    c.two("F1101","0451.500MRL","PV input 0.5A fuse","Fuse:Fuse_Littelfuse-NANO2-451_453","PV_ISOLATED","PV_FUSED","fuse")
    c.transfer("F1101")
    c.section("shared-pack","Sources and drive",PACK_URL)
    purchased(c,c.part("BT1","GEA222S60X76GT","2S1P pack / main and provisional balance interface","",
       "P:XT60+:v N:XT60-:p B0:B0:p B1:B1:p B2:B2:p ID:GTECH_ID:p","CELL_P CELL_N CELL_N CELL_MID CELL_P -",kind="battery"),PACK_URL)
    c.part("J1103","XT60-F","Supplied pack power connector","","+:positive:p -:negative:p","CELL_P CELL_N",kind="connector")
    included(c,"J1103","BT1",PACK_URL,"XT60 supplied. Verify gender on delivered pack.")
    c.section("pack-protection","Sources and drive","Gens ace G-Tech lead; AMASS XT60 mating pair. Balance-adapter fit and contact order unknown.")
    c.part("J1104","XT60-M","Main mating service disconnect","","+:positive:p -:negative:p","CELL_P CELL_N",kind="connector")
    c.part("J1105","B3B-XH-A(LF)(SN)","Midpoint-only adapter; outer crimp positions empty","Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical",
           "B0:p MID:p TOP:p","- CELL_MID -",kind="connector")
    c.section("motor-esc","Sources and drive",BASE_URL)
    purchased(c,mechanical(c,"MECH1","Redcat Ascent-18 brushed RTR","Installed donor glider with original RX/ESC and battery removed","donor"),BASE_URL)
    c.part("M1","RER30068","Installed donor 180 motor","","A:A:p B:B:p","MOTOR_A MOTOR_B",kind="motor")
    included(c,"M1","MECH1",BASE_URL,"Installed motor in the purchased donor, included in donor glider mass.")
    c.part("ESC1","MB100-G2","Brushed motor ESC / 6V BEC setting","",
       "B+:BAT+:s B-:BAT-:s M+:Motor+:o M-:Motor-:o S:PWM:i V:BEC+:v R:BEC-:p",
       "ESC_BAT_PLUS GND MOTOR_A MOTOR_B ESC_PWM_SAFE SERVO_BEC GND",kind="module")
    c.two("F1102","0451002.MRL","2 A provisional drive branch","Fuse:Fuse_Littelfuse-NANO2-451_453","PACK_P","DRIVE_FUSED","fuse")
    c.section("steering-servo","Sources and drive",BASE_URL)
    c.part("M2","RER21791","Installed Hexfly HX-M4K steering servo","","S:PWM:i V:BEC+:s R:BEC-:s","STEER_PWM_SAFE SERVO_BEC GND",kind="servo")
    included(c,"M2","MECH1",BASE_URL,"OEM steering servo is supplied and retained in the glider.")
    c.section("reserve-power-path","Sources and drive","TI application inputs; 3A candidate compute fuse upstream of charger and mux")
    c.two("F1103","0451003.MRL","3 A compute + reserve charging branch","Fuse:Fuse_Littelfuse-NANO2-451_453","SYS","SYS_COMPUTE","fuse")
    c.transfer("F1103")


def processor(c):
    c.section("esp32-controller","ESP and service","Espressif DevKitC-1 v1.1 J1/J3 tables; pins 35-37 reserved for octal PSRAM, 38 onboard RGB")
    hdr1="3V3 3V3 EN 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V GND".split()
    hdr3="GND 43 44 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND".split()
    io={"3V3":A,"5V":"5V_AON","GND":G,"EN":"ESP_EN","4":"GNSS_TX_TO_ESP","5":"ESP_TX_TO_GNSS","6":"GNSS_PPS",
        "7":"ESC_PWM_RAW","8":"STEER_PWM_RAW","9":"ACTUATOR_PERMIT_REQ","10":"PI_PWR_ON_REQ","11":"MANUAL_SHUTDOWN",
        "12":"PI_OFF_COMPLETE","13":"PI_APP_HEARTBEAT","14":"PI_5V_GOOD","15":"ESP_TX_TO_PI","16":"PI_TX_TO_ESP",
        "17":"ESP_WATCHDOG_TICK","18":"STOP_OK","21":"POWER_I2C_SDA","41":"POWER_I2C_SCL","42":"ACT_LATCH_Q",
        "1":"PI_IF_ENABLE","39":"POWER_FAULT_N","40":"PI_PWR_OFF_REQ","43":"ESP_DEBUG_TX","44":"ESP_DEBUG_RX",
        "2":"ESP_BANK_CFG_CLK","47":"ESP_SOL_PERMIT","48":"ESP_HEALTH_READY","20":"ESP_NATIVE_DP","19":"ESP_NATIVE_DM"}
    outputs=set("5 7 8 9 10 11 15 17 40 1 43 2 47 48".split())
    pins=[]
    nets=[]
    for h,items in (("J1",hdr1),("J3",hdr3)):
        for i,item in enumerate(items,1):
            typ="o" if item in outputs else "i"
            if item in {"GND","5V"}:typ="s"
            if item=="3V3":typ="v" if i==1 else "p"
            if item in {"21","41","20","19"}:typ="b"
            pins.append(f"{h}.{i}:{'IO' if item.isdigit() else ''}{item}:{typ}")
            nets.append(io.get(item,"-"))
    for h,net in (("USB","ESP_NATIVE"),("UARTUSB","ESP_BRIDGE")):
        for i,(name,n) in enumerate((("VBUS",net+"_VBUS"),("DM",net+"_DM"),("DP",net+"_DP"),("ID","-"),("GND",G)),1):
            pins.append(f"{h}.{i}:{name}:p"); nets.append(n)
    c.part("MOD1","ESP32-S3-DevKitC-1-N8R8","ESP32 primary / onboard Wi-Fi",""," ".join(pins)," ".join(nets),kind="module")
    c.section("gnss-receiver","GNSS and antenna",GNSS_URL)
    purchased(c,c.part("MOD2","GPS-18037","MAX-M10S breakout / antenna bias jumper closed","",
        "3V3:3V3:s G:GND:s TX:TX:o RX:RX:i PPS:PPS:o SMA.C:RF:b SMA.S:RF_RETURN:p SCL:SCL:b SDA:SDA:b EINT:EINT:b SAFE:SAFE:i RST:RST:i",
        "3V3_AON GND GNSS_TX_TO_ESP ESP_TX_TO_GNSS GNSS_PPS RF_BOARD GND - - - - -",kind="module"),GNSS_URL)
    c.part("J1201","GPS-18037 SMA jack","Factory SMA female","","C:center:p S:shield:p","RF_BOARD GND",kind="connector")
    included(c,"J1201","MOD2",GNSS_URL,"SMA jack is installed on the GNSS breakout.")
    c.section("gnss-antenna","GNSS and antenna","Siretta ASMA020X174S11; Maxtena 100-00028-07")
    cable=c.part("W1201","ASMA020X174S11","200mm SMA-M to bulkhead SMA-F RG174","",
       "P.C:center:p P.S:shield:p J.C:center:p J.S:shield:p","RF_BOARD GND RF_ANT GND",kind="cable",
       native_link={"standard":"sma-coax","length_mm":200})
    purchased(c,cable,"https://www.siretta.com/products/antennas/pigtail-smam-smaf-blkhd-rg174/")
    c.transfer(cable,"P.C","J.C")
    c.part("J1202","ASMA020X174S11 SMA male","Cable receiver end","","C:center:p S:shield:p","RF_BOARD GND",kind="connector")
    included(c,"J1202",cable,"https://www.siretta.com/products/antennas/pigtail-smam-smaf-blkhd-rg174/","Male plug and bulkhead hardware supplied with cable.")
    c.part("J1203","ASMA020X174S11 SMA female bulkhead","Cable antenna end","","C:center:p S:shield:p","RF_ANT GND",kind="connector")
    included(c,"J1203",cable,"https://www.siretta.com/products/antennas/pigtail-smam-smaf-blkhd-rg174/","Female bulkhead jack supplied on cable.")
    c.part("AE1","100-00028-07","Active GNSS helical SMA male","","C:SMA_CENTER:b S:SMA_SHIELD:p","RF_ANT GND",kind="antenna")


def camera(c):
    c.section("pi-compute","Pi and camera","Raspberry Pi Zero 2 W reduced schematic and CSI 22-to-15 adapter drawing RP-008255-DS-1.")
    small="GND D0N D0P GND D1N D1P GND CKN CKP GND - - GND - - GND IO0 IO1 GND SCL SDA VCC".split()
    large="GND D0N D0P GND D1N D1P GND CKN CKP GND IO0 IO1 SCL SDA VCC".split()
    csi=lambda s: G if s=="GND" else "-" if s=="-" else "CSI_"+s
    used={1:("3V3","3V3_PI"),2:("5V","5V_PI"),4:("5V","5V_PI"),17:("3V3","3V3_PI"),8:("BCM14","PI_TX_3V3"),10:("BCM15","PI_RX_3V3"),
          11:("BCM17","PI_SHUTDOWN_N"),13:("BCM27","PI_HB_3V3"),37:("BCM26","PI_DONE_3V3")}
    for p in (6,9,14,20,25,30,34,39):used[p]=("GND",G)
    # Pins unconsumed by the rover still exist between the populated mating headers.
    for i,bcm in {3:2,5:3,7:4,12:18,15:22,16:23,18:24,19:10,21:9,22:25,
                  23:11,24:8,26:7,27:0,28:1,29:5,31:6,32:12,33:13,35:19,36:16,38:20,40:21}.items():
        used[i]=(f"BCM{bcm}",f"PI_SPARE_GPIO{bcm}")
    names=[]; nets=[]
    for i in range(1,41):
        label,n=used.get(i,("UNUSED","-"))
        names.append(f"J8.{i}:{label}:"+("v" if i==1 else "p")); nets.append(n)
    for i,s in enumerate(small,1):names.append(f"CSI.{i}:{s}:p"); nets.append(csi(s))
    for h,ns in (("PWR",["5V_PI","-","-","-",G]),("USB",["5V_PI","PI_USB_DM","PI_USB_DP","-",G])):
        for i,s in enumerate(ns,1): names.append(f"{h}.{i}:{['VBUS','DM','DP','ID','GND'][i-1]}:p"); nets.append(s)
    c.part("MOD3","5291","Raspberry Pi Zero 2 W / Adafruit 5291",""," ".join(names)," ".join(nets),kind="module")
    mechanical(c,"SD1","SDSQQNR-032G-GN6IA","32 GB High Endurance microSD","media")
    c.section("camera","Pi and camera","RPi Camera Module 3 standard, Raspberry Pi CMCDA 1.1 (camera side) and Adafruit 5820")
    c.part("MOD4","5657","Camera Module 3 standard",""," ".join(f"{i}:{v}:p" for i,v in enumerate(large,1)),
           " ".join(csi(v) for v in large),kind="module")
    c.part("W1301","5820","500 mm 22-way to 15-way camera FPC","",
           " ".join([f"P{i}:{v}:p" for i,v in enumerate(small,1)]+[f"C{i}:{v}:p" for i,v in enumerate(large,1)]),
           " ".join(csi(v) for v in small+large),kind="cable",
           native_link={"standard":"csi-fpc","connector_positions":[22,15],"length_mm":500})
    c.section("pi-isolation","Pi and camera","Mating 2x20 header and harness, GPIO allocation per Zero 2W reduced schematic")
    c.part("J1301","M20-6102045","2x20 female on soldered PI fanout PCB9","Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical",
           " ".join(f"{i}:{used.get(i,('UNUSED','-'))[0]}:p" for i in range(1,41)),
           " ".join(used.get(i,('UNUSED','-'))[1] for i in range(1,41)),kind="connector")
    c.part("J1302","M20-9762046","2x20 male header installed on Zero 2 W","Connector_PinHeader_2.54mm:PinHeader_2x20_P2.54mm_Vertical",
           " ".join(f"{i}:{used.get(i,('UNUSED','-'))[0]}:p" for i in range(1,41)),
           " ".join(used.get(i,('UNUSED','-'))[1] for i in range(1,41)),kind="connector")
    c.section("pi-power-switch","Pi and camera","Micro-B power plug VBUS1/GND5. J8 and data USB expose the same 5V bus. Disconnect vehicle for accessory power.")
    c.part("J1303","1826","Adafruit solder-tab Micro-B power plug","",
           "VBUS:p DM:p DP:p ID:p GND:p","5V_PI - - - GND",kind="connector")


def bus_and_service(c):
    c.section("monitoring-bus","Monitoring bus","TI TCA9517 Rev D Table 1. Host on common A sides; independent B-side pullups and powered-off high impedance.")
    c.r("R1401","4.7k",A,"POWER_I2C_SCL"); c.r("R1402","4.7k",A,"POWER_I2C_SDA")
    regulator(c,"U1401","PACK_P","3V3_PACK_IO")
    regulator(c,"U1402","SYS","3V3_SOL_IO")
    for i,(target,rail) in enumerate((("BMS","3V3_PACK_IO"),("SOL","3V3_SOL_IO"),("RES","3V3_GUARD")),1):
        u="U"+str(1402+i)
        c.part(u,"TCA9517DGKR","Bidirectional "+target+" bus repeater","Package_SO:VSSOP-8_3x3mm_P0.65mm",
               "VCCA:s SCLA:b SDAA:b GND:s EN:i SDAB:b SCLB:b VCCB:s",
               f"{A} POWER_I2C_SCL POWER_I2C_SDA GND {rail} {target}_SDA {target}_SCL {rail}")
        c.transfer(u,2,7); c.transfer(u,3,6)
        c.r(f"R{1410+i*2}","4.7k",rail,target+"_SCL")
        c.r(f"R{1411+i*2}","4.7k",rail,target+"_SDA")
        c.c(f"C{1410+i*2}","100nF",A,G); c.c(f"C{1411+i*2}","100nF",rail,G)
    c.section("service-debug","ESP and service","Espressif v1.1 power options, Pi Zero 2 W reduced drawing, USB micro B pinout. Protected service ends parked during operation.")
    for i,(prefix,parent) in enumerate((("ESP_NATIVE","MOD1"),("ESP_BRIDGE","MOD1"),("PI_USB","MOD3")),1):
        ref=f"J{1400+i}"
        c.part(ref,"Factory micro-B receptacle","Board-resident service connector","",
               "VBUS:p DM:p DP:p ID:p GND:p",f"{prefix+'_VBUS' if parent=='MOD1' else '5V_PI'} {prefix}_DM {prefix}_DP - GND",kind="connector")
        source=("https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html"
                if parent=="MOD1" else "https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/")
        purchased(c,parent,source) if "bought_assembly" not in c.parts[parent] else None
        included(c,ref,parent,source,"Factory service jack; no programming cable installed. Factory VBUS remains an accessible live power entry. Service plug normally absent.")
    for ref,rail,original in (("D1401","ESP_BRIDGE_VBUS","D1"),("D1407","ESP_NATIVE_VBUS","D7")):
        c.part(ref,"1N5819HW-7-F","Factory USB to board-5V Schottky","","K:p A:p","5V_AON "+rail,kind="diode",assembly="esp32-controller")
        included(c,ref,"MOD1","https://dl.espressif.com/dl/schematics/SCH_ESP32-S3-DevKitC-1_V1.1_20221130.pdf",
                 "Factory "+original+" from accessory VBUS anode to module header 5V cathode.")
    c.part("J1404","M20-9990346","Unpowered UART service header, no VCC pin",
           "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical","RX:i TX:t G:p","ESP_DEBUG_TX ESP_DEBUG_RX GND",kind="connector")


def harness(c):
    c.section("physical-interconnect","Vehicle harness","Molex Micro-Fit 3.0 family drawings; engineering cut lengths and grouping")
    # Internal wire ends at the common harness splice or carrier header. Native RF/CSI/USB and
    # high-current drive remain external. The per-end contact population excludes unused cavities.
    groups={
      "GNSS A":("3V3_AON GND GNSS_TX_TO_ESP ESP_TX_TO_GNSS",140),
      "GNSS B":("GNSS_PPS GND - -",140),
      "Actuator commands":("ESC_PWM_SAFE - STEER_PWM_SAFE -",130),
      "Drive status":("STOP_OK GND ACT_LATCH_Q ESP_WATCHDOG_TICK",110),
      "Pi serial":("ESP_TX_TO_PI PI_TX_TO_ESP PI_APP_HEARTBEAT GND",120),
      "Pi lifecycle":("PI_PWR_ON_REQ MANUAL_SHUTDOWN PI_PWR_OFF_REQ GND",120),
      "Pi status":("PI_5V_GOOD POWER_FAULT_N PI_OFF_COMPLETE GND",120),
      "Power monitoring":("POWER_I2C_SCL POWER_I2C_SDA 3V3_AON GND",115),
      "Charge controls":("ESP_BANK_CFG_CLK ESP_HEALTH_READY ESP_SOL_PERMIT GND",105),
      "Pi interface gates":("PI_IF_ENABLE ACTUATOR_PERMIT_REQ ESC_PWM_RAW STEER_PWM_RAW",110),
      "Independent sensors":("BANK_HOT_OK BANK_COLD_OK 3V3_GUARD GND",80),
      "Bank temperature":("BANK_NTC GND - -",75),
      "Pack charger NTC":("SOL_TS GND - -",90),
      "Pack BMS NTC":("PACK_THERM CELL_N - -",90),
    }
    # From each external unit's board terminal to its receiver on another board.
    # A component pin specifies the local trace reached by the solder termination.
    terminations=[
        ("MOD2.3V3 MOD2.G MOD2.TX MOD2.RX","MOD1.J1.1 MOD1.J1.22 MOD1.J1.4 MOD1.J1.5"),
        ("MOD2.PPS MOD2.G - -","MOD1.J1.6 MOD1.J1.22 - -"),
        ("PCB10.1 - PCB10.2 -","R715.2 - R716.2 -"),
        ("MOD1.J1.11 MOD1.J1.22 MOD1.J3.6 MOD1.J1.10","U703.1 U703.7 U704.5 U701.6"),
        ("MOD1.J1.8 MOD1.J1.9 MOD1.J1.19 MOD1.J1.22","U901.2 U902.6 U902.3 U901.4"),
        ("MOD1.J1.16 MOD1.J1.17 MOD1.J3.8 MOD1.J1.22","U1008.3 U1005.5 U1005.10 U1005.7"),
        ("MOD1.J1.20 MOD1.J3.9 MOD1.J1.18 MOD1.J1.22","U804.6 U802.4 U804.3 U804.4"),
        ("MOD1.J3.7 MOD1.J3.18 MOD1.J1.1 MOD1.J1.22","U1403.2 U1403.3 U1403.1 U1403.4"),
        ("MOD1.J3.5 MOD1.J3.16 MOD1.J3.17 MOD1.J1.22","U506.3 U1004.5 R210.1 U506.7"),
        ("MOD1.J3.4 MOD1.J1.15 MOD1.J1.7 MOD1.J1.12","U904.1 U703.2 U707.2 U707.5"),
        ("U507.6 U507.4 U507.5 U507.3","U508.1 U508.2 U501.5 U508.7"),
        ("TH301.1 TH301.2 - -","U401.10 U401.39 - -"),
        ("TH201.1 TH201.2 - -","U201.16 U201.27 - -"),
        ("TH101.1 TH101.2 - -","U101.4 U101.1 - -"),
    ]
    landing_pins=[];landing_nets=[]
    for i,(name,(pins,length)) in enumerate(groups.items()):
        active=["harness","carrier"]
        isolated=name=="Pack BMS NTC"
        if isolated:c.assembly="pack-protection"
        pn="1:p 2:p 3:p 4:p"
        n=sum(x!="-" for x in pins.split())
        front_ends,rear_ends=[v.split() for v in terminations[i]]
        ends={str(j):{"front":a,"rear":b} for j,(a,b) in enumerate(zip(front_ends,rear_ends),1) if a!="-"}
        plug=c.part("J"+str(1500+i*3),"0430250400",name+" / cable receptacle","",pn,pins,kind="connector",wire_length_mm=length,wire_ends=ends)
        c.part("J"+str(1501+i*3),"0430200400",name+" / wire plug","",pn,pins,kind="connector",variants=active if isolated else ["harness"])
        if not isolated:
            c.part("J"+str(1502+i*3),"0430450400",name+" / carrier header",
                   "Connector_Molex:Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal",pn,pins,kind="connector",variants=["carrier"])
            for j,net in enumerate(pins.split(),1):
                if net!="-":
                    landing_pins.append(f"{4*i+j}:W{i+1}_{j}:p")
                    landing_nets.append(net)
        for j,(mpn,variants) in enumerate((("0430300007",active),("0430310007",active if isolated else ["harness"]))):
            mechanical(c,"CR"+str(1500+i*2+j),mpn,name+" contacts","contact",quantity=n,variants=variants)
        mechanical(c,"W"+str(1500+i),"3050 BK005",f"{n} x {length}mm AWG24 external tails","wire",quantity=n*length,
                   cut_length_mm=n*length,conductor_count=n,per_wire_mm=length)
        for j,v in enumerate(active):
            rear_mm=(80,60)[j] if not isolated else 55
            mechanical(c,"W"+str(1600+i*2+j),"3050 BK005",f"{n} x {rear_mm}mm AWG24 downstream tails","wire",
                       quantity=n*rear_mm, variants=[v], rear_for=plug, per_wire_mm=rear_mm,
                       conductor_count=n,cut_length_mm=n*rear_mm)
    c.assembly="physical-interconnect"
    for i,(ref,part,value,kind,q) in enumerate((
        ("MECH2","ENC-REV026","Enclosure, installed CAD material-volume model","enclosure",1),
        ("MECH3","PLT1M-M","Panel / harness strain relief ties","retention",10),
        ("MECH4","ABM2S-A-C","Adhesive tie mounts","retention",5),
        ("MECH5","762","PG7 cable glands, actual cable OD/sealing unverified","seal",3),
        ("MECH6","ISO4762-M2.5x8-A2","Module mounting screws","fastener",16),
        ("MECH7","M2.5-6MM-NYLON-FF","Nylon board standoffs","fastener",16),
        ("MECH8","SJ3540","Hook-and-loop pack and bank retention","retention",2),
        ("MECH9","201-2-300","Bank terminal insulation sheet","retention",1),
        ("MECH10","C110-0.5x5x80","Copper group bus strip","busbar",3),
        ("MECH11","3053 BK005","Power leads, sum of individually scheduled AWG20 cuts","wire",sum(row[3] for row in json.loads((Path(__file__).resolve().parents[1]/"configs/interconnect/construction.json").read_text())["high_current_cut_schedule_mm"])),
        
        ("MECH13","SMA-NATIVE-FPC-RETAINER-044","FPC clamp and antenna panel antirotation washer","retention",1),
    )):
        mechanical(c,ref,part,value,kind,quantity=q)
    for i,(title,w,h) in enumerate((("PV charger",32,38),("Pack protection",24,33),("Reserve charger",38,44),
           ("Reserve control / guards",35,38),("Held compute",37,46),("AON stop and bus control",44,54),("Remote thermal sensor",10,12),("Cell bus sense/ballast lands",16,27),("Pi stackthrough solder fanout",24,54))):
        mechanical(c,"PCB"+str(i+1),f"044-PCB-{i+1:02}",title+" bare 4-layer PCB and fitted solder","board_material",
                   board_dimensions_mm=[w,h,1.0],mass_basis="FR4/Cu area and solder. Fitted components billed individually.",
                   assembly_estimate_minutes=[15,35,75],fabrication_batch=5)
    mechanical(c,"MECH14","HARN-SPLICE-044","Harness junction splice backing / insulation","board_material",variants=["harness"])
    c.part("MECH15","CARRIER-044-DRAFT","Junction PCB, preliminary 50x65mm / rear wire lands",
           "Rover:Carrier_Wire_Lands_044"," ".join(landing_pins)," ".join(landing_nets),
           kind="board_material",variants=["carrier"],fabrication_batch=5)

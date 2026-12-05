"""Actuator, bus, compute switch and held lifecycle physical circuitry."""
from .interconnect_circuit import SOT23, SOT6, DIP14
from .interconnect_power import supervisor, regulator, logic4, DFF_PINS, SO14, kelvin

G="GND"
A="3V3_AON"
H="3V3_HELD"
LVC2="Package_SO:VSSOP-8_2.3x2mm_P0.5mm"
BUF_PINS="OE1_N:i A1:i Y2:t GND:s A2:i Y1:t OE2_N:i VCC:s"


def logic_invert(c, ref, rail, pairs):
    pairs=list(pairs)+[("GND","-")]*(6-len(pairs))
    nets=[*pairs[0],*pairs[1],*pairs[2],G,pairs[3][1],pairs[3][0],pairs[4][1],pairs[4][0],pairs[5][1],pairs[5][0],rail]
    c.part(ref,"SN74LVC14ADR","Schmitt inverters",SO14,
           "A1:i Y1:o A2:i Y2:o A3:i Y3:o GND:s Y4:o A4:i Y5:o A5:i Y6:o A6:i VCC:s"," ".join(nets))
    c.c("C"+str(3000+int(ref[1:])),"100nF",rail,G)


def drive(c):
    c.section("stop-watchdog-rearm","Independent motor stop","Integrated-electronics pin map; TI HC74, LVC08, TPS3431, TPS3808 pin tables.")
    c.part("SW701","A22E-M-02","A22E-M head/latch with retained A22-01 power NC","","11:NC1:p 12:NC1:p",
           "DRIVE_FUSED ESC_BAT_PLUS",kind="switch",source="Omron A22E-M-02 operator and NC power block. https://www.ia.omron.com/products/family/1111/specification.html")
    c.part("SW704","A22-01S","Microload NC on same SW701 operator","","21:NC2:p 22:NC2:p",
           "DRIVE_FUSED STOP_WET",kind="switch",source="Omron A22E A263-E1-20 pp43–44, compatible A22-01S NC microload block. https://www.ia.omron.com/products/family/1111/lineup.html")
    c.two("SW702","PTS645SK43SMTR92LFS","Manual rearm","Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92","REARM_SW",G,"switch")
    c.two("SW703","PTS645SK43SMTR92LFS","ESP hardware reset","Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92","ESP_EN",G,"switch")
    c.r("R701","100k",A,"REARM_RC"); c.r("R702","1k","REARM_RC","REARM_SW")
    c.c("C701","100nF","REARM_RC",G)
    c.r("R703","10k","STOP_OK",G); c.r("R704","10k","ACTUATOR_PERMIT_REQ",G)
    c.r("R705","10k","ESP_WATCHDOG_TICK",G); c.r("R706","10k",A,"WD_CWD")
    c.r("R707","10k",A,"WDO_N")
    c.part("U701","TPS3431SDRBR","Independent watchdog, 200ms","Package_SON:Texas_S-PVSON-N8",
           "VDD:s CWD:i EN:i GND:s SET1:i WDI:i WDO_N:d ENOUT:d PAD:s",
           "3V3_AON WD_CWD 3V3_AON GND 3V3_AON ESP_WATCHDOG_TICK WDO_N - GND")
    c.c("C702","100nF",A,G)
    logic_invert(c,"U702",A,[("REARM_RC","REARM_CLK"),("STOP_SENSE_N","STOP_OK")])
    # Keep protected pack voltage off the ESP GPIO while wetting the NC contact.
    c.r("R719","4.7k","STOP_WET",G)
    c.r("R720","10k","STOP_WET","STOP_FET_GATE")
    c.r("R721","100k","STOP_FET_GATE",G)
    c.part("Q702","2N7002K-7","Stop sense level shift",SOT23,"G:i S:p D:p","STOP_FET_GATE GND STOP_SENSE_N",kind="mosfet")
    c.r("R722","10k",A,"STOP_SENSE_N")
    c.transfer("R720");c.transfer("Q702",1,3);c.transfer("U702",3,4)
    logic4(c,"U703","SN74LVC08ADR",A,[("STOP_OK","ACTUATOR_PERMIT_REQ","ACT_A"),("WDO_N","ESP_EN","ACT_B"),
                                        ("ACT_A","ACT_B","ACT_C"),("ACT_C","AON_POR_N","ACT_CLR_N")])
    c.part("U704","SN74HC74N","Rearm latch, actuator power domain",DIP14,DFF_PINS,
           "ACT_CLR_N 3V3_AON REARM_CLK 3V3_AON ACT_LATCH_Q - GND - - 3V3_AON GND GND GND 3V3_AON",role="actuator-latch")
    c.c("C703","100nF",A,G)
    c.section("always-on-supply","Independent motor stop","Pololu 2850 D24V25F5 and TI TPS3808G33")
    supervisor(c,"U705","TPS3808G33DBVR",A,A,"AON_POR_N","aon-por")
    c.part("U706","2850","5V AON Pololu module","","VIN:VIN:s GND:GND:s VOUT:VOUT:v EN:EN:i","SYS_LOGIC GND 5V_AON -",kind="module")
    c.two("F701","0451002.MRL","2 A logic branch","Fuse:Fuse_Littelfuse-NANO2-451_453","SYS","SYS_LOGIC","fuse")
    c.transfer("F701")
    c.c("C704","10uF","SYS_LOGIC",G)
    c.c("C705","10uF",A,G)
    c.section("actuator-gate","Actuator signal gate","TI SN74AHCT125 datasheet; active-low OE with default inhibit")
    c.part("U707","SN74AHCT125N","5 V throttle and steering buffer",DIP14,
           "OE1:i A1:i Y1:t OE2:i A2:i Y2:t GND:s Y3:t A3:i OE3:i Y4:t A4:i OE4:i VCC:s",
           "PWM_OE_N ESC_PWM_RAW ESC_BUF PWM_OE_N STEER_PWM_RAW STEER_BUF GND - GND 5V_AON - GND 5V_AON 5V_AON")
    c.c("C706","100nF","5V_AON",G)
    c.part("Q701","2N3904G","PWM enable sink","Package_TO_SOT_THT:TO-92_Inline","E:p B:i C:p","GND PWM_BASE PWM_OE_N",kind="transistor")
    for i,(v,a,b) in enumerate((("4.7k","ACT_LATCH_Q","PWM_BASE"),("100k","PWM_BASE",G),("10k","5V_AON","PWM_OE_N"),
                                ("10k","ESC_PWM_RAW",G),("10k","STEER_PWM_RAW",G),("220","ESC_BUF","ESC_PWM_SAFE"),
                                ("220","STEER_BUF","STEER_PWM_SAFE"),("10k","ESC_PWM_SAFE",G),("10k","STEER_PWM_SAFE",G))):
        c.r("R"+str(710+i),v,a,b)


def pi_power(c):
    c.section("pi-power-switch","Pi power and metering","TI TPS25947, INA226 and TPS3808G01; source-pin table and previous compute design.")
    kelvin(c,"R801","WSK2512R0100FEA","10mOhm","5V_HELD","PI_K_IN","PI_K_OUT","5V_SHUNTED","1.19")
    c.part("U801","INA226AIDGSR","Compute-only ammeter, 0x40","Package_SO:MSOP-10_3x3mm_P0.5mm",
           "A1:i A0:i ALERT:d SDA:b SCL:b VS:s GND:s VBUS:i IN-:i IN+:i",
           "GND GND - POWER_I2C_SDA POWER_I2C_SCL 3V3_AON GND 5V_SHUNTED PI_IN_MINUS PI_IN_PLUS")
    c.r("R802","10","PI_K_IN","PI_IN_PLUS"); c.r("R803","10","PI_K_OUT","PI_IN_MINUS")
    c.c("C801","10nF","PI_IN_PLUS","PI_IN_MINUS"); c.c("C802","100nF",A,G)
    c.part("U802","TPS259470ARPWR","Protected Pi supply / auto retry","Rover:TI_RPW0010A",
           "EN:i OVLO:i AUXOFF:d FLT:d IN:s OUT:v DVDT:p GND:s ILM:p ITIMER:p",
           "EFUSE_EN EFUSE_OVLO - POWER_FAULT_N 5V_SHUNTED 5V_PI EFUSE_DVDT GND EFUSE_ILM -")
    for i,(v,a,b) in enumerate((("1k","PI_ON","EFUSE_EN"),("100k","EFUSE_EN",G),("357k","5V_SHUNTED","EFUSE_OVLO"),
                                ("100k","EFUSE_OVLO",G),("1.1k","EFUSE_ILM",G),("10k",A,"POWER_FAULT_N"),
                                ("1k","5V_PI",G),("1.05M","5V_PI","PI_SENSE"),("100k","PI_SENSE",G))):
        c.r("R"+str(804+i),v,a,b)
    c.c("C803","8.2nF","EFUSE_DVDT",G); c.c("C804","10uF","5V_SHUNTED",G)
    c.c("C805","100nF","5V_SHUNTED",G); c.c("C806","22uF","5V_PI",G)
    supervisor(c,"U803","TPS3808G01DBVR",H,"PI_SENSE","PI_RAIL_GOOD","pi-rail-supervisor")
    c.r("R813","100k","PI_RAIL_GOOD",G)
    # Held high cannot source an unpowered ESP input via its pad protection.
    c.part("U804","SN74LVC2G125DCUR","AON status receivers",LVC2,BUF_PINS,
           "GND PI_RAIL_GOOD PI_OFF_COMPLETE GND DONE_HELD PI_5V_GOOD GND 3V3_AON")
    c.c("C807","100nF",A,G)
    c.transfer("U804",2,6); c.transfer("U804",5,3)


def isolation(c):
    c.section("pi-isolation","Pi data isolation","TI SN74LVC2G125 partial-power-down feature / TI LVC08. BCM17 active low, BCM26 active high.")
    for ref,nets in (("U901","PI_OE_N ESP_TX_TO_PI - GND GND PI_RX_3V3 3V3_PI 3V3_PI"),
                     ("U902","AON_OE_N PI_TX_3V3 PI_APP_HEARTBEAT GND PI_HB_3V3 PI_TX_TO_ESP AON_OE_N 3V3_AON"),
                     ("U903","GND PI_DONE_3V3 - GND GND DONE_HELD 3V3_HELD 3V3_HELD")):
        c.part(ref,"SN74LVC2G125DCUR","Partial power-down receiver",LVC2,BUF_PINS,nets,
               role="held-completion-receiver" if ref=="U903" else "")
        c.transfer(ref,2,6)
        if ref=="U902":c.transfer(ref,5,3)
    for i,n in enumerate(("3V3_PI",A,H),901):c.c(f"C{i}","100nF",n,G)
    logic4(c,"U904","SN74LVC08ADR",H,[("PI_IF_ENABLE","NOT_PENDING","DATA_PERMIT_1"),
                                       ("DATA_PERMIT_1","PI_RAIL_GOOD","DATA_PERMIT")])
    for i,(n,supply) in enumerate((("PI_OE_N","3V3_PI"),("AON_OE_N",A)),1):
        ref="Q"+str(900+i)
        c.part(ref,"2N7002K-7","OE open-drain gate",SOT23,"G:i S:p D:p","DATA_PERMIT GND "+n,kind="mosfet")
        c.r(f"R{900+i}","10k",supply,n)
    c.r("R903","100k","PI_IF_ENABLE",G); c.r("R904","100k","DATA_PERMIT",G)
    for i,(v,a,b) in enumerate((("10k","3V3_PI","PI_RX_3V3"),("10k",A,"PI_TX_TO_ESP"),("100k","PI_HB_3V3",G),
        ("100k","PI_DONE_3V3",G),("100k","PI_TX_3V3",G),("100k","PI_APP_HEARTBEAT",G),("100k","PI_OFF_COMPLETE",G),
        ("10k","3V3_PI","PI_SHUTDOWN_N"),("100k","MANUAL_SHUTDOWN",G),("100k","PENDING",G))):
        c.r("R"+str(905+i),v,a,b)
    for i,gate in enumerate(("MANUAL_SHUTDOWN","PENDING"),903):
        c.part(f"Q{i}","2N7002K-7","Shutdown request wired-OR sink",SOT23,"G:i S:p D:p",gate+" GND PI_SHUTDOWN_N",kind="mosfet")
        c.transfer(f"Q{i}",1,3)


def lifecycle(c):
    c.section("held-lifecycle","Held Pi lifecycle","TI LVC74, LVC08, LVC32, LVC14, TPS3808; ADI LTC6994-1 Rev C Table 1.")
    supervisor(c,"U1001","TPS3808G33DBVR",H,H,"HELD_POR_N","lifecycle-por")
    supervisor(c,"U1002","TPS3808G01DBVR",H,"SYS_SENSE","SYS_GOOD","source-supervisor")
    supervisor(c,"U1003","TPS3808G01DBVR",H,"BANK_SENSE","BANK_LEVEL_OK","bank-eligibility")
    c.r("R1001","140k","SYS","SYS_SENSE"); c.r("R1002","10k","SYS_SENSE",G)
    c.r("R1003","110k","BANK_BUS","BANK_SENSE"); c.r("R1004","10k","BANK_SENSE",G)
    for i,n in enumerate(("PI_PWR_ON_REQ","ESP_HEALTH_READY","PI_PWR_OFF_REQ","ESP_BANK_CFG_CLK"),1005):
        c.r(f"R{i}","100k",n,G)
    logic4(c,"U1004","SN74LVC08ADR",H,[("SYS_GOOD","MAIN_SELECTED","MAIN_OK"),
         ("BANK_LEVEL_OK","ESP_HEALTH_READY","HEALTH_OK"),("MAIN_OK","HEALTH_OK","START_A"),
         ("START_A","HELD_PG","BOOT_SUPPLY_OK")])
    logic4(c,"U1012","SN74LVC08ADR",H,[("CONFIG_VALID","CAPGD","MANAGER_READY"),
                                          ("BOOT_SUPPLY_OK","MANAGER_READY","START_READY")])
    c.r("R1014","100k","CONFIG_VALID",G); c.r("R1015","100k","CAPGD",G)
    logic4(c,"U1005","SN74LVC32ADR",H,[("START_READY","PI_ON","POWER_D"),("MAIN_LOST","MANUAL_SHUTDOWN","STOP_REQUEST_A"),
        ("STOP_REQUEST_A","PI_PWR_OFF_REQ","STOP_REQUEST"),("TIMEOUT","CLEAN_COMPLETE","CUT_POWER")])
    logic_invert(c,"U1006",H,[("MAIN_OK","MAIN_LOST"),("CUT_POWER","KEEP_POWER"),("PENDING_SET","PRE_PENDING_N"),
                              ("DONE_HELD","DONE_LOW"),("ARM_SET","PRE_ARM_N")])
    logic4(c,"U1007","SN74LVC08ADR",H,[("KEEP_POWER","HELD_POR_N","POWER_CLEAR_N"),("PI_ON","HELD_POR_N","CYCLE_LIVE"),
         ("CYCLE_LIVE","STOP_REQUEST","PENDING_SET"),("PENDING","PI_RAIL_GOOD","DONE_WINDOW")])
    c.part("U1008","SN74LVC74ADR","Pi power and shutdown-pending latches",SO14,DFF_PINS,
           "POWER_CLEAR_N POWER_D PI_PWR_ON_REQ 3V3_HELD PI_ON - GND NOT_PENDING PENDING PRE_PENDING_N GND GND CYCLE_LIVE 3V3_HELD",role="lifecycle-latches")
    c.c("C1008","100nF",H,G)
    logic4(c,"U1009","SN74LVC08ADR",H,[("DONE_WINDOW","DONE_LOW","ARM_SET"),("DONE_WINDOW","ARMED_LOW","COMPLETE_D")])
    c.part("U1010","SN74LVC74ADR","Fresh completion qualifier, reset on rail loss",SO14,DFF_PINS,
           "DONE_WINDOW GND GND PRE_ARM_N ARMED_LOW - GND - CLEAN_COMPLETE 3V3_HELD DONE_HELD COMPLETE_D DONE_WINDOW 3V3_HELD")
    c.c("C1010","100nF",H,G)
    c.part("U1011","LTC6994IS6-1#TRMPBF","Deadline, delayed rising edge",SOT6,
           "IN:i GND:s SET:p DIV:i V+:s OUT:o","PENDING GND TIMER_SET TIMER_DIV 3V3_HELD TIMEOUT",role="shutdown-deadline")
    c.r("R1011","237k","TIMER_SET",G); c.r("R1012","1M",H,"TIMER_DIV"); c.r("R1013","887k","TIMER_DIV",G)
    c.c("C1011","100nF",H,G)

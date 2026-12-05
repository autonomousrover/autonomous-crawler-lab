"""Power circuit populations, with IC pin order taken from their package tables."""
from .interconnect_circuit import SOT23, SOT6


def fet8(c, ref, mpn, gate, source, drain, footprint):
    if "PowerPAK_1212" in footprint:
        # Stock KiCad assigns one physical land number to the common drain.
        names="S:p S:p S:p G:i D5-8:p"
        nets=[source]*3+[gate,drain]
    else:
        names="S:p S:p S:p G:i D:p D:p D:p D:p D_PAD:p"
        nets=[source]*3+[gate]+[drain]*5
    c.part(ref,mpn,"N-MOSFET",footprint,names," ".join(nets),kind="mosfet")
    c.transfer(ref,"1","5")


def kelvin(c, ref, mpn, value, current_a, sense_a, sense_b, current_b, length):
    c.part(ref,mpn,value,"Resistor_SMD:R_Shunt_Vishay_WSK2512_6332Metric_T"+length+"mm",
           "I1:p S1:p S2:p I2:p"," ".join((current_a,sense_a,sense_b,current_b)),kind="shunt")
    for a,b in ((1,2),(3,4),(1,4)):
        c.transfer(ref,a,b)


def populate_pack(c):
    c.section("pack-protection","Pack protection","TI SLUSE07B Fig 9-1, DRZ0012A")
    r,cap=c.r,c.c
    c.part("U101","BQ28Z610DRZR-R1","2S pack gauge and protector","Rover:TI_DRZ0012A",
           "VSS:s SRN:i SRP:i TS1:i SCL:b SDA:b DSG:o PACK:s CHG:o PBI:v VC2:i VC1:i PAD:s",
           "CELL_N SHUNT_NF SHUNT_PF PACK_THERM GAUGE_SCL GAUGE_SDA BMS_DSG PACK_SENSE BMS_CHG PBI VC2 VC1 CELL_N")
    c.two("F101","0451010.MRL","10 A candidate DC main fuse","Fuse:Fuse_Littelfuse-NANO2-451_453","CELL_P","PACK_FUSED","fuse")
    c.transfer("F101")
    fp="Rover:TI_DNH0008A"
    fet8(c,"Q101","CSD17581Q3A","GATE_CHG","PACK_FUSED","FET_PAIR_D",fp)
    fet8(c,"Q102","CSD17581Q3A","GATE_DSG","PACK_P","FET_PAIR_D",fp)
    r("R101","10M","GATE_CHG","PACK_FUSED")
    r("R102","10M","GATE_DSG","PACK_P")
    r("R103","5.1k","GATE_CHG","BMS_CHG")
    r("R104","5.1k","GATE_DSG","BMS_DSG")
    c.part("Q103","2N7002K-7","Discharge gate assist",SOT23,"G:i S:p D:p","BMS_AUX_G GATE_DSG PACK_P",kind="mosfet")
    r("R105","10k","BMS_AUX_G","GND")
    r("R106","10","PACK_SENSE","PACK_P")
    r("R107","100","CELL_MID","VC1")
    r("R108","5.1","CELL_P","VC2")
    cap("C101","1uF","VC1","VC2")
    cap("C102","100nF","VC1","CELL_N")
    cap("C103","2.2uF","PBI","CELL_N")
    for ref,a,b in (("C104","PACK_FUSED","FET_CAP_MID"),("C105","FET_CAP_MID","PACK_P"),
                    ("C106","PACK_P","PACK_ESD_MID"),("C107","PACK_ESD_MID","GND")):
        cap(ref,"100nF",a,b)
    kelvin(c,"R109","WSK25122L000FEA","2mOhm","CELL_N","PACK_K_CELL","PACK_K_OUT","GND","2.21")
    r("R110","100","PACK_K_CELL","SHUNT_PF")
    r("R111","100","PACK_K_OUT","SHUNT_NF")
    cap("C108","100nF","SHUNT_PF","SHUNT_NF")
    cap("C109","100nF","SHUNT_PF","CELL_N")
    cap("C110","100nF","SHUNT_NF","CELL_N")
    for ref,signal in ((112,"SCL"),(114,"SDA")):
        a=r(f"R{ref}","100","BMS_"+signal,"ESD_"+signal)
        b=r(f"R{ref+1}","100","ESD_"+signal,"GAUGE_"+signal)
        c.transfer(a); c.transfer(b)
        c.part("D"+str(ref),"MM3Z5V6C","5.6V bus clamp","Diode_SMD:D_SOD-323",
               "K:p A:p","ESD_"+signal+" GND",kind="diode")
    c.section("temperature-sensing","Pack protection","TI SLUSE07B Fig 9-1, Semitec 103AT-2")
    c.two("TH101","103AT-2","10k pack gauge sensor","", "PACK_THERM","CELL_N","thermistor")


def populate_solar(c):
    c.section("solar-charger","Solar charger","TI BQ25798 Rev C pin table, EVM SLUUCB5E sheets 1-2")
    r,cap=c.r,c.c
    c.part("U201","BQ25798RQMR","PV buck-boost / 2S NVDC",
           "Package_DFN_QFN:Texas_RQM0029A_VQFN-29_4x4mm_P0.4mm",
           "STAT:d VBUS:s VBUS:s BTST1:s REGN:v D+:b D-:b VAC2:s VAC1:s ACDRV2:o ACDRV1:o QON:i CE_N:i SCL:b SDA:b TS:i ILIM:i BATP:i BTST2:s PROG:i INT_N:d BAT:b BAT:b SDRV:o SYS:v SW2:o GND:s SW1:o PMID:s",
           "- PV_VBUS PV_VBUS BST1 REGN - - PV_VBUS PV_FUSED GND PV_GATE QON SOLAR_CE_N SOL_SCL SOL_SDA SOL_TS ILIM BATP BST2 PROG - PACK_P PACK_P SDRV SYS SW2 GND SW1 PMID")
    for ref,drain in (("Q201","PV_FUSED"),("Q202","PV_VBUS")):
        fet8(c,ref,"CSD17581Q3A","PV_GATE_FET","PV_SOURCE_PAIR",drain,"Rover:TI_DNH0008A")
    r("R201","10","PV_GATE","PV_GATE_FET")
    c.part("D201","BZT52C12T-7","12V gate-source clamp","Diode_SMD:D_SOD-523","K:p A:p","PV_GATE_FET PV_SOURCE_PAIR",kind="diode")
    cap("C201","100nF","PV_FUSED","GND")
    cap("C202","10uF","PV_FUSED","GND")
    cap("C203","47nF","BST1","SW1")
    cap("C204","47nF","BST2","SW2")
    cap("C205","4.7uF","REGN","GND")
    c.two("C206","GRM155R71H102KA01D","1nF / 50V",
          "Capacitor_SMD:C_0402_1005Metric","SDRV","GND","capacitor")
    c.lf("L201","XAL5030-102MEC","1uH","Inductor_SMD:L_Coilcraft_XAL5030-XXX","SW1","SW2")
    for idx,(net,n) in enumerate((("PV_VBUS",2),("PMID",3),("SYS",5),("PACK_P",2))):
        for i in range(n):cap("C"+str(210+10*idx+i),"10uF",net,"GND")
        if net!="PACK_P":cap("C"+str(219+10*idx),"100nF",net,"GND")
    r("R202","100","PACK_P","BATP")
    r("R203","6.04k","PROG","GND")
    r("R204","30.1k","REGN","ILIM")
    r("R205","10k","ILIM","GND")
    r("R206","5.23k","REGN","SOL_TS")
    r("R207","30.1k","SOL_TS","GND")
    # Always-valid when charging is possible. The commissioning link remains physically open.
    r("R208","10k","REGN","SOLAR_CE_N")
    c.part("Q203","2N7002K-7","Qualified permit sink",SOT23,"G:i S:p D:p","SOL_CHARGE_GATE GND SOL_CE_DRAIN",kind="mosfet")
    c.part("JP201","M20-9990246","Normally OPEN commissioning link","Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
           "CE:p DRAIN:p","SOLAR_CE_N SOL_CE_DRAIN",kind="connector")
    r("R209","100k","SOL_CHARGE_GATE","GND")
    r("R210","10k","ESP_SOL_PERMIT","SOL_CHARGE_GATE")
    c.two("SW201","PTS645SK43SMTR92LFS","Battery wake/service","Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92","QON","GND","switch")
    c.section("temperature-sensing","Solar charger","TI BQ25798 TS network / Semitec AT")
    c.two("TH201","103AT-2","10k dedicated charger NTC","","SOL_TS","GND","thermistor")


def populate_reserve(c):
    c.section("reserve-bank","Bank and metering","Eaton HV family, HV1030-2R7106-R drawing")
    for i in range(8):
        a,b=("BANK_TOP","BANK_MID") if i<4 else ("BANK_MID","GND")
        c.part("C"+str(301+i),"HV1030-2R7106-R","10F 2.7V","Capacitor_THT:CP_Radial_D10.0mm_P5.00mm",
               "+:p -:p",a+" "+b,kind="supercapacitor")
    c.two("F301","0451005.MRL","5A candidate bank fuse","Fuse:Fuse_Littelfuse-NANO2-451_453","BANK_TOP","BANK_FUSED","fuse")
    c.transfer("F301")
    c.section("reserve-management","Bank and metering","TI INA226; ADI LTC3350 monitor reference")
    kelvin(c,"R301","WSK2512R0100FEA","10mOhm","BANK_FUSED","BANK_K_RAW","BANK_K_BUS","BANK_BUS","1.19")
    c.part("U301","INA226AIDGSR","Bidirectional bank terminal current, 0x41","Package_SO:MSOP-10_3x3mm_P0.5mm",
           "A1:i A0:i ALERT:d SDA:b SCL:b VS:s GND:s VBUS:i IN-:i IN+:i",
           "GND 3V3_AON - POWER_I2C_SDA POWER_I2C_SCL 3V3_AON GND BANK_BUS BANK_IN_MINUS BANK_IN_PLUS")
    c.r("R302","10","BANK_K_RAW","BANK_IN_PLUS")
    c.r("R303","10","BANK_K_BUS","BANK_IN_MINUS")
    c.c("C309","100nF","BANK_IN_PLUS","BANK_IN_MINUS")
    c.c("C310","100nF","3V3_AON","GND")
    c.section("reserve-charger","Reserve charger","ADI LTC3350 Rev D pp. 10-12, 17-24. DC1937B rev 3.")
    c.part("U401","LTC3350EUHF#PBF","Charger only / 2S stack monitor","Package_DFN_QFN:WQFN-38-1EP_5x7mm_P0.5mm_EP3.15x5.15mm",
           "SCL:b SDA:b SMBALERT:d CAPGD:d VC:o CAPFB:i OUTFB:i SGND:s RT:i GPI:i ITST:i CAPRTN:b CAP1:b CAP2:b CAP3:b CAP4:b CFP:b CFN:b VCAPP5:b OUTFET:o VCAP:i ICAP:i VCC2P5:v SW:b TGATE:o BST:s BGATE:o DRVCC:s INTVCC:v VOUTSN:i VOUTSP:s VOUTM5:b INFET:o VIN:s CAP_SLCT0:i CAP_SLCT1:i PFI:i PFO:d PGND:s",
           "LTC_SCL LTC_SDA - CAPGD VC CAPFB INTVCC GND RT BANK_NTC ITST CAPRTN CAP1 CAP2 CAP2 CAP2 CFP CFN VCAPP5 - BANK_BUS ICAP VCC2P5 RES_SW TGATE BST BGATE INTVCC INTVCC CBUCK_IN CBUCK_PRE VOUTM5 INFET SYS_COMPUTE VCC2P5 GND PFI - GND")
    fet8(c,"Q401","SIS438DN-T1-GE3","INFET","SYS_COMPUTE","CBUCK_PRE","Package_SO:Vishay_PowerPAK_1212-8_Single")
    c.two("R401","WSL2010R1600FEA","160mOhm input limit","Resistor_SMD:R_2010_5025Metric","CBUCK_PRE","CBUCK_IN","shunt")
    fet8(c,"Q402","BSZ060NE2LSATMA1","TGATE","RES_SW","CBUCK_IN","Rover:Infineon_TSDSON8")
    fet8(c,"Q403","BSZ060NE2LSATMA1","BGATE","GND","RES_SW","Rover:Infineon_TSDSON8")
    c.part("D401","1N4448HWT-7","Bootstrap diode","Diode_SMD:D_SOD-523","K:p A:p","BST INTVCC",kind="diode")
    c.lf("L401","SRN5040-470M","47uH","Rover:Bourns_SRN5040","RES_SW","ICAP")
    # 160 mOhm || (4 x 160 mOhm) gives exactly 128 mOhm nominal with orderable elements.
    for ref,a,b in ((402,"ICAP","BANK_BUS"),(403,"ICAP","CC_SER_1"),(404,"CC_SER_1","CC_SER_2"),
                    (405,"CC_SER_2","CC_SER_3"),(406,"CC_SER_3","BANK_BUS")):
        c.two("R"+str(ref),"WSL2010R1600FEA","160mOhm","Resistor_SMD:R_2010_5025Metric",a,b,"shunt")
        c.transfer("R"+str(ref))
    c.r("R407","316k","BANK_BUS","CAPFB",precision=True)
    c.r("R408","100k","CAPFB","GND",precision=True)
    c.r("R409","107k","RT","GND")
    c.r("R410","499","ITST","GND")
    for i,(v,a,b) in enumerate((
        ("100nF","SYS_COMPUTE","GND"),("10uF","SYS_COMPUTE","GND"),("10uF","CBUCK_IN","GND"),
        ("10uF","CBUCK_IN","GND"),("1uF","VOUTM5","CBUCK_PRE"),("100nF","BST","RES_SW"),
        ("4.7uF","INTVCC","GND"),("1uF","VCC2P5","GND"),("6.8nF","VC","GND"),
        ("100nF","CFP","CFN"),("100nF","VCAPP5","BANK_BUS"),("22uF","BANK_BUS","GND"))):
        c.c("C"+str(401+i),v,a,b)
    c.section("reserve-management","Bank and metering","ADI LTC3350 Rev D 2S shunt ballast and sensor interfaces")
    for i,(a,b) in enumerate((("GND","CAPRTN"),("BANK_MID","CAP1"),("BANK_TOP","CAP2"))):
        c.two("R"+str(310+i),"RMCF2512FT2R70","2.7R / 1W","Resistor_SMD:R_2512_6332Metric",a,b,"resistor")
        c.transfer("R"+str(310+i))
    c.r("R313","10k","INTVCC","BANK_NTC")
    c.r("R314","100","LTC_SCL","RES_SCL")
    c.r("R315","100","LTC_SDA","RES_SDA")
    c.c("C311","100nF","CBUCK_PRE","GND")
    c.section("temperature-sensing","Bank and metering","ADI GPI and Semitec AT series")
    c.two("TH301","103AT-2","10k bank-contact NTC","","BANK_NTC","GND","thermistor")


def regulator(c,ref,source,out,ground="GND"):
    c.part(ref,"TPS70933DBVR","3.3V regulator","Package_TO_SOT_SMD:SOT-23-5",
           "IN:s GND:s EN:i NC:p OUT:v",f"{source} {ground} - - {out}")
    n=int(ref[1:])
    c.c("C"+str(2*n+8000),"1uF",source,ground)
    c.c("C"+str(2*n+8001),"2.2uF",out,ground)


def supervisor(c,ref,mpn,rail,sense,reset,role):
    c.part(ref,mpn,"Voltage supervisor, 20 ms nominal release",SOT6,
           "RESET_N:d GND:s MR_N:i CT:p SENSE:i VDD:s",
           f"{reset} GND {rail} - {sense} {rail}",role=role)
    c.r("R"+str(2000+int(ref[1:])),"10k",rail,reset)
    c.c("C"+str(2000+int(ref[1:])),"100nF",rail,"GND")


DFF_PINS = "CLR1:i D1:i CK1:i PRE1:i Q1:o NQ1:o GND:s NQ2:o Q2:o PRE2:i CK2:i D2:i CLR2:i VCC:s"
GATE_PINS = "A1:i B1:i Y1:o A2:i B2:i Y2:o GND:s Y3:o A3:i B3:i Y4:o A4:i B4:i VCC:s"
SO14="Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"


def logic4(c,ref,mpn,rail,gates,**kw):
    gates=list(gates)+[("GND","GND","-")]*(4-len(gates))
    a,b,d,e=gates
    c.part(ref,mpn,mpn.split("DR")[0],SO14,GATE_PINS,
           " ".join((*a,*b,"GND",d[2],d[0],d[1],e[2],e[0],e[1],rail)),**kw)
    c.c("C"+str(3000+int(ref[1:])),"100nF",rail,"GND")


def guard(c):
    c.section("reserve-management","Bank hardware guard","TI TLV1702 SBOS589D, REF3325 SBOS392I, TMP390 SBOS904A. ADI LTC3350 Rev D.")
    regulator(c,"U501","CBUCK_PRE","3V3_GUARD")
    c.part("U502","REF3325AIDBZR","2.500 V reference",SOT23,"VIN:s VOUT:v GND:s","3V3_GUARD VREF25 GND")
    c.c("C501","1uF","VREF25","GND")
    c.c("C502","100nF","3V3_GUARD","GND")
    c.part("U503","TLV1702AIDGKR","Independent upper/lower OV","Package_SO:VSSOP-8_3x3mm_P0.65mm",
           "OUT1:d IN1-:i IN1+:i V-:s IN2+:i IN2-:i OUT2:d V+:s",
           "LOW_OV_OK LOW_SAMPLE VREF25 GND HIGH_REF HIGH_SAMPLE HIGH_OV_OK 3V3_GUARD")
    c.c("C503","100nF","3V3_GUARD","GND")
    for i,(v,a,b) in enumerate((("3.2k","BANK_MID","LOW_SAMPLE"),("100k","LOW_SAMPLE","GND"),
        ("3.2k","BANK_MID","HIGH_REF_R"),("100k","HIGH_REF_R","HIGH_REF"),("100k","VREF25","HIGH_REF"),
        ("3.2k","BANK_TOP","HIGH_SAMPLE_R"),("100k","HIGH_SAMPLE_R","HIGH_SAMPLE"),("100k","HIGH_SAMPLE","GND"))):
        c.r("R"+str(501+i),v,a,b,precision=True)
    for r,n in enumerate(("LOW_OV_OK","HIGH_OV_OK","CAPGD"),509):c.r("R"+str(r),"10k","3V3_GUARD",n)
    supervisor(c,"U504","TPS3808G01DBVR","3V3_GUARD","MANAGER_VSENSE","MANAGER_POR_N","manager-por")
    c.r("R512","47k","VCC2P5","MANAGER_VSENSE"); c.r("R513","10k","MANAGER_VSENSE","GND")
    logic4(c,"U505","SN74LVC08ADR","3V3_GUARD",[
        ("LOW_OV_OK","HIGH_OV_OK","GROUPS_OK"),("GROUPS_OK","MANAGER_POR_N","GROUP_POR_OK"),
        ("GROUP_POR_OK","TEMPERATURE_OK","GUARD_CLEAR_N"),("CONFIG_VALID","GUARD_CLEAR_N","BANK_PERMIT")])
    c.part("U506","SN74LVC74ADR","Configuration permit cleared by faults and manager POR",SO14,DFF_PINS,
        "GUARD_CLEAR_N 3V3_GUARD ESP_BANK_CFG_CLK 3V3_GUARD CONFIG_VALID - GND - - 3V3_GUARD GND GND GND 3V3_GUARD")
    c.c("C506","100nF","3V3_GUARD","GND"); c.r("R514","47k","ESP_BANK_CFG_CLK","GND")
    c.section("temperature-sensing","Bank hardware guard","TI TMP390 SBOS904A Tables 7-1 and 7-2")
    c.part("U507","TMP390A2DRLR","Bank thermal switch, 60 C / 0 C","Package_TO_SOT_SMD:SOT-563",
           "SETA:i SETB:i GND:s OUTB:d VDD:s OUTA:d","HOT_SET COLD_SET GND BANK_COLD_OK 3V3_GUARD BANK_HOT_OK")
    c.r("R515","9.09k","HOT_SET","GND"); c.r("R516","21.5k","COLD_SET","GND")
    c.r("R517","4.7k","3V3_GUARD","BANK_HOT_OK"); c.r("R518","4.7k","3V3_GUARD","BANK_COLD_OK")
    c.c("C507","100nF","3V3_GUARD","GND")
    c.section("reserve-charger","Bank hardware guard","TI LVC08, LTC3350 PFI divider. Sensor-side pulls and receiving-side low defaults.")
    logic4(c,"U508","SN74LVC08ADR","3V3_GUARD",[("BANK_HOT_OK","BANK_COLD_OK","TEMPERATURE_OK")],role="bank-temperature-and")
    c.r("R519","47k","BANK_HOT_OK","GND"); c.r("R520","47k","BANK_COLD_OK","GND")
    c.part("Q501","BSS84-7-F","PFI divider switch",SOT23,"G:i S:p D:p","PFI_GATE SYS_COMPUTE PFI_FEED",kind="mosfet")
    c.part("Q502","2N7002K-7","PFI gate sink",SOT23,"G:i S:p D:p","BANK_PERMIT GND PFI_GATE",kind="mosfet")
    c.r("R521","100k","SYS_COMPUTE","PFI_GATE"); c.r("R522","100k","BANK_PERMIT","GND")
    c.r("R523","39.2k","PFI_FEED","PFI"); c.r("R524","10k","PFI","GND")
    c.c("C508","1nF","PFI","GND")


def conversion(c):
    c.section("reserve-power-path","Source selection and conversion","TI TPS2121 Rev F RUX and TPS63070 RNM pin table/Fig.10")
    c.part("U601","TPS2121RUXR","Dual-input priority mux","Package_DFN_QFN:Texas_VQFN-HR-12_2x2.5mm_P0.5mm",
           "OUT:v IN2:s CP2:i OV2:i OV1:i PR1:i IN1:s OUT:p ST:d ILIM:i SS:p GND:s",
           "MUX_OUT BANK_BUS MUX_CP2 GND GND MUX_PR1 SYS_COMPUTE MUX_OUT MAIN_SELECTED MUX_ILIM MUX_SS GND")
    c.r("R601","33k","SYS_COMPUTE","MUX_PR1"); c.r("R602","10k","MUX_PR1","GND")
    c.r("R603","23.2k","BANK_BUS","MUX_CP2"); c.r("R604","10k","MUX_CP2","GND")
    c.r("R605","43.2k","MUX_ILIM","GND")
    c.c("C601","10nF","MUX_SS","GND")
    for i,n in enumerate(("SYS_COMPUTE","BANK_BUS","MUX_OUT")):c.c("C"+str(602+i),"10uF",n,"GND")
    c.part("U602","TPS63070RNMR","5V held buck-boost","Rover:TI_RNM0015A",
           "PS_SYNC:i PG:d VAUX:v GND:s FB:i FB2:d VOUT:v VOUT:p L2:b PGND:s L1:b VIN:s VIN:s EN:i VSEL:i",
           "GND HELD_PG VAUX GND HELD_FB - 5V_HELD 5V_HELD BB_L2 GND BB_L1 MUX_OUT MUX_OUT HELD_UV_EN GND")
    # TPS63070 EN has separate rising/falling thresholds. This divider determines
    # endpoint energy at the loaded converter input, independently of boot readiness.
    c.r("R610","47.5k","MUX_OUT","HELD_UV_EN",precision=True)
    c.r("R611","10k","HELD_UV_EN","GND",precision=True)
    c.lf("L601","XFL4020-152MEC","1.5uH","Inductor_SMD:L_Coilcraft_XxL4020","BB_L1","BB_L2")
    c.r("R606","523k","5V_HELD","HELD_FB",precision=True)
    c.r("R607","100k","HELD_FB","GND",precision=True)
    c.c("C605","100nF","VAUX","GND")
    for i,(v,n) in enumerate([("10uF","MUX_OUT")]*2+[("22uF","5V_HELD")]*3+[("10uF","5V_HELD")]):
        c.c("C"+str(606+i),v,n,"GND")
    c.r("R608","10k","3V3_HELD","HELD_PG")
    c.r("R609","10k","3V3_HELD","MAIN_SELECTED")
    regulator(c,"U603","5V_HELD","3V3_HELD")


def solar_bus_series(c):
    c.section("solar-charger","Solar charger","TI BQ25798, 33 ohm series damping candidate")
    for n,sig in enumerate(("SCL","SDA"),221):
        c.r(f"R{n}","33","SOL_"+sig,"BQ_"+sig)
        c.transfer(f"R{n}")
        c.parts["U201"]["pins"]["14" if sig=="SCL" else "15"]["net"]="BQ_"+sig

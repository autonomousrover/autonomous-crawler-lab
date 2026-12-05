"""Compact component-level input helpers. Physical pin numbers remain explicit."""
from collections import defaultdict
from decimal import Decimal

TYPES = {"i":"input", "o":"output", "p":"passive", "s":"power_in", "v":"power_out",
         "b":"bidirectional", "d":"open_collector", "t":"tri_state"}
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
SOT6 = "Package_TO_SOT_SMD:SOT-23-6"
DIP14 = "Package_DIP:DIP-14_W7.62mm"

class Circuit:
    def __init__(self):
        self.parts = {}
        self.ports = {}
        self.transfers = []
        self.assembly = self.sheet = self.source = ""
        self.numbers = defaultdict(int)

    def section(self, assembly, sheet, source):
        self.assembly, self.sheet, self.source = assembly, sheet, source

    def part(self, ref, mpn, value, footprint, names, nets, *, kind="ic", role="", assembly=None, **extra):
        """Names are NAME:type in manufacturer order, or pad:NAME:type for nonsequential interfaces."""
        if ref.endswith("#"):
            key = ref[:-1]
            self.numbers[key] += 1
            ref = key + str(self.numbers[key])
        assert ref not in self.parts, ref
        pins = {}
        assert len(names.split()) == len(nets.split()), (ref,names,nets)
        for i,(name,net) in enumerate(zip(names.split(),nets.split()),1):
            fields = name.split(":")
            num, label, typ = ([str(i)] + fields) if len(fields)==2 else fields
            pins[num] = {"name":label, "type":TYPES[typ], "net":None if net=="-" else net}
        self.parts[ref] = {"reference":ref,"mpn":mpn,"value":value,"kind":kind,"sheet":self.sheet,
                           "assembly":assembly or self.assembly,"footprint":footprint,"pins":pins,
                           "source":self.source,"role":role,**extra}
        return ref

    def two(self, ref, mpn, value, footprint, a, b, kind, **kwargs):
        return self.part(ref,mpn,value,footprint,"1:p 2:p",f"{a} {b}",kind=kind,**kwargs)

    def r(self, ref, value, a, b, *, precision=False, **kw):
        # Yageo RC/RT series: three significant digits with R/K/M as decimal position.
        multiplier = {"k":1000,"M":1000000}.get(value[-1],1)
        ohms = Decimal(value[:-1] if multiplier!=1 else value) * multiplier
        suffix = value.upper().replace(".","R")
        if multiplier != 1:
            unit = value[-1].upper()
            suffix = value[:-1].replace(".",unit) if "." in value else value.upper()
        elif "." not in value: suffix=value+"R"
        return self.two(ref,("RT0603BRD07" if precision else "RC0603FR-07")+suffix+"L",
                        value,R0603,a,b,"resistor", tolerance="0.1%" if precision else "1%",**kw)

    def c(self, ref, value, a, b, **kw):
        # Individual orderable Murata parts. Bulk ceramics get larger voltage-rated cases.
        caps = {
            "100nF":("GRM188R71H104KA93D","0603_1608"),"47nF":("GRM188R71H473KA61D","0603_1608"),
            "1nF":("GRM188R71H102KA01D","0603_1608"),"1uF":("GRM188R71C105KA12D","0603_1608"),
            "4.7uF":("GRM21BR71C475KA73L","0805_2012"),"10uF":("GRM31CR71E106KA12L","1206_3216"),
            "22uF":("GRM32ER71C226KE18L","1210_3225"),"2.2uF":("GRM21BR71C225KA12L","0805_2012"),
            "6.8nF":("GRM188R71H682KA01D","0603_1608"),"8.2nF":("GRM188R71H822KA01D","0603_1608"),
            "10nF":("GRM188R71H103KA01D","0603_1608"),"470nF":("GRM188R71C474KA88D","0603_1608"),
            "2.2nF":("GRM188R71H222KA01D","0603_1608"),"3.3uF":("GRM21BR71A335KA01L","0805_2012")
        }
        mpn, size = caps[value]
        return self.two(ref,mpn,value,"Capacitor_SMD:C_"+size+"Metric",a,b,"capacitor",**kw)

    def lf(self, ref, mpn, value, footprint, a, b):
        return self.two(ref,mpn,value,footprint,a,b,"inductor")

    def transfer(self, ref, a="1", b="2"):
        self.transfers.append((ref,str(a),str(b)))

    def port(self, port, ref, pin):
        endpoint=(ref,str(pin))
        assert endpoint[1] in self.parts[ref]["pins"], (port,endpoint)
        self.ports[self.parts[ref]["assembly"],port]=endpoint

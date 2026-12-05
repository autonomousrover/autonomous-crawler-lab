"""Walk only real wire, mate, fitted board and native-cable segments for each functional path."""
from collections import defaultdict
from heapq import heappop, heappush
from itertools import count
from .interconnect_limits import path_limits

CUSTOM={"J1410":"ESP_FAN","J1411":"ESP_FAN","PCB11":"ESP_FAN","J1301":"PI_FAN",
        "D1407":"ESP","D1401":"ESP","J1401":"ESP","J1402":"ESP","J1403":"PI",
        "J1302":"PI","J1103":"PACK","BT1":"PACK","J1101":"PANEL","PV1":"PANEL",
        "J1110":"ESC","J1112":"ESC","J1115":"ESC","J1116":"SPLIT","J1117":"SPLIT",
        "J1118":"SERVO","AE1":"ANTENNA","J1201":"GNSS","MOD4":"CAMERA","J1105":"PCB2"}


# Shared factory traces, fitted bus bars, and the remote guard bias board have
# known internal joins. A routing coordinate alone never creates a conductor.
COPPER_GROUPS={
    "BANK":set("C301 C302 C303 C304 C305 C306 C307 C308 R310 R311 R312 R501 R503 R506".split()),
    "BANK_SENSOR":set("U507 R515 R516 R517 R518 C507".split()),
    "SPLIT":{"J1116","J1117","PCB10"},
    "ESP":{"MOD1"}, "PI":{"MOD3"}, "GNSS":{"MOD2"}, "ESC":{"ESC1"}, "SERVO":{"M2"},
}


class PhysicalRoutes:
    def __init__(self,parts,cuts,mates):
        self.parts={p["reference"]:p for p in parts}
        self.edges=defaultdict(list)
        self.details={}
        for p in parts:
            ref=p["reference"]
            station=p.get("physical_station","")
            local=station if station.startswith("PCB") or ref in COPPER_GROUPS.get(station,()) else None
            location=CUSTOM.get(ref,local)
            if location:
                for pin,data in p["pins"].items():
                    if data["net"]:
                        a=ref+"."+pin;b="@"+location+"."+data["net"]
                        self.link(a,b,"copper:"+a,0.01,kind="local trace")
        for cut in cuts:
            # A 20AWG distribution branch is preferred over an incidental signal return.
            self.link(cut["from_pin"],cut["to_pin"],cut["segment_id"],1 if cut["awg"]==20 else 2,
                      wire=cut["piece"],kind="cut lead",limits=cut)
        for mate in mates:
            a,b=mate["end_a"],mate["end_b"]
            self.link(a,b,"mate:"+a+">"+b,1,mate=a+"/"+b,kind="mated contact",limits=mate)
        for m in mates:
            if m["board_land"] and m["end_b"]!=m["board_land"]:
                self.link(m["end_b"],m["board_land"],"trace:"+m["end_b"]+">"+m["board_land"],.05,kind="carrier trace")
        # Purchased lead, cable and pigtail terminals excluded from generic same-net copper.
        for a,b,label in (
            ("J1102.C","SW1101.1","305mm barrel pigtail center"),("J1102.S","C201.2","305mm barrel pigtail sleeve"),
            ("J1202.C","W1201.P.C","SMA plug center"),("J1202.S","W1201.P.S","SMA plug shield"),
            ("J1203.C","W1201.J.C","bulkhead jack center"),("J1203.S","W1201.J.S","bulkhead jack shield"),
            ("W1201.P.S","W1201.J.S","RG174 outer shield"),
            ("W1115.S","W1115.J1","JR throttle conductor"),("W1115.V","W1115.J2","JR BEC conductor"),
            ("W1115.R","W1115.J3","JR return conductor"),("W1115.AUX","W1115.END","insulated spare AUX"),
        ):
            self.link(a,b,"factory:"+a+">"+b,1,kind=label)

    def service_injection(self):
        # Walk actual installed conductors, plus the forward-only factory USB
        # diodes. Connector removal is a change in the physical graph. Net names
        # alone cannot distinguish a parked cable from an energized service jack.
        def reaches(start,target,remove):
            pending=[start];seen=set()
            while pending:
                node=pending.pop()
                if node in seen:continue
                if node==target:return True
                seen.add(node)
                for dst,key,_ in self.edges[node]:
                    ends=(node,dst)
                    if self.details[key].get("mate") and any(x.startswith(remove) for x in ends):continue
                    pending.append(dst)
                for ref in ("D1401","D1407"):
                    if node==ref+".2":pending.append(ref+".1")
            return False
        rows=[]
        targets={"J1401.1":"U706.VOUT","J1402.1":"U706.VOUT","MOD1.J1.21":"U706.VOUT",
                 "MOD1.J1.1":"U701.1","MOD1.J1.2":"U701.1",
                 "J1403.1":"U802.6","MOD3.J8.2":"U802.6","MOD3.J8.4":"U802.6",
                 "MOD3.PWR.1":"U802.6","MOD3.J8.1":"U901.8","MOD3.J8.17":"U901.8"}
        for port,target in targets.items():
            esp=port.startswith(("J1401","J1402","MOD1."))
            removed=("J1410.","J1411.") if esp else ("J1303.","J1301.","W1301.")
            rows.append({"source":port,"exposed_vehicle_port":target,
                         "assembled_backfeeds":reaches(port,target,()),
                         "isolated_backfeeds":reaches(port,target,removed),"open_mates":list(removed)})
        return rows

    def link(self,a,b,key,cost,**detail):
        self.edges[a].append((b,key,cost));self.edges[b].append((a,key,cost))
        self.details[key]=detail

    def walk(self,start,end,heavy=False):
        todo=[(0,0,start,())];seen=set();serial=count(1)
        while todo:
            cost,_,node,path=heappop(todo)
            if node in seen:continue
            if node==end:return list(path)
            seen.add(node)
            for target,key,weight in self.edges[node]:
                if target in seen:continue
                info=self.details[key]
                if heavy and info.get("limits",{}).get("awg")==24:continue
                if heavy and info.get("limits",{}).get("physical_medium") in ("AWG24","50 ohm RG174, normal SMA","Native CSI camera flex"):continue
                heappush(todo,(cost+weight,next(serial),target,path+(key,)))
        raise ValueError(f"No physical route from {start} to {end} (power-rated={heavy})")

    def route(self,i,conductor,refs):
        net_at=lambda pair: self.parts[pair[0]]["pins"][pair[1]]["net"]
        heavy=i in {"reserve-mux-main","solar-charger-sys","reserve-bank-output","reserve-mux-bank",
                    "reserve-charge-sys-input","protected-pack-path","pi-pwr-in","drive-branch-protection",
                    "pack-main-protection","solar-charger-pack","reserve-charge-bank-output","aon-5v-distribution"}
        ids=[]
        for a,b in zip(refs,refs[1:]):
            src,dst=".".join(a),".".join(b)
            if a==b:continue
            if a[0]==b[0] and (net_at(a)!=net_at(b) or a[0] in ("W1201","W1301")):
                key="part:"+src+">"+dst
                self.details[key]={"kind":"native cable/internal physical transfer"}
                ids.append(key)
            else:
                ids.extend(self.walk(src,dst,heavy and net_at(a) in ("GND","PACK_P","BANK_BUS","SYS","SYS_COMPUTE","5V_PI")))
        mats=[self.details[k] for k in ids]
        limits=path_limits(i,conductor,[net_at(e) for e in refs])
        # A shared return can carry a higher-voltage branch elsewhere. Its wiring
        # allocation does not raise the operating voltage of the traced circuit.
        operating_voltage=max(x["voltage_limit_v"] for x in limits)
        aperture=min(x["current_limit_a"] for x in limits)
        physical=[x["limits"] for x in mats if "limits" in x]
        limiting=[x for x in physical if x["current_limit_a"]<aperture]
        basis=" | ".join(dict.fromkeys(x["limit_basis"] for x in limits+limiting))
        limits.extend(physical)
        return {"physical_segment_ids":" > ".join(ids),
                "mating_cavities":" > ".join(x["mate"] for x in mats if "mate" in x),
                "wire_cut_pieces":" > ".join(x["wire"] for x in mats if "wire" in x),
                "voltage_limit_v":operating_voltage,"limit_basis":basis,
                "current_limit_a":min(x["current_limit_a"] for x in limits)}


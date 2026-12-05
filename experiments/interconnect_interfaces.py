"""Cross-check each required conductor through a deliberate, named circuit path."""
from collections import defaultdict

# Ordered package contacts that change net within the named physical path.
VIA={
 ("stop-sense-pole","sense"):"R720:1>2 Q702:1>3 U702:3>4",
 ("pv-input-protection","source"):"SW1101:1>2 F1101:1>2",
 ("pack-main-protection","positive"):"F101:1>2 Q101:1>5 Q102:5>1",
 ("pack-main-protection","return"):"R109:1>4",
 ("pack-fet-shunt","charge-discharge-fets"):"F101:1>2 Q101:1>5 Q102:5>1",
 ("pack-fet-shunt","shunt"):"R109:1>4",
 ("pack-fet-shunt","kelvin-cell"):"R110:1>2",
 ("pack-fet-shunt","kelvin-protected"):"R111:1>2",
 ("solar-charger-sys","sys"):"F1103:1>2",
 ("reserve-mux-main","sys"):"F1103:1>2",
 ("reserve-charge-sys-input","sys"):"F1103:1>2",
 ("pi-uart","esp-to-pi"):"U901:2>6",("pi-uart","pi-to-esp"):"U902:2>6",
 ("pi-shutdown-request","request"):"Q903:1>3",("pi-heartbeat","heartbeat"):"U902:5>3",
 ("pi-poweroff-complete","completion"):"U903:2>6 U804:5>3",
 ("held-shutdown-path","held-request"):"Q904:1>3", ("held-shutdown-path","held-completion"):"U903:2>6",
 ("reserve-cell-midpoint","midpoint"):"R311:1>2",
 ("reserve-charge-bank-output","positive"):"R301:4>1 F301:2>1",
 ("reserve-bank-output","positive"):"F301:1>2 R301:1>4",
 ("reserve-mux-bank","positive"):"F301:1>2 R301:1>4",
 ("gnss-sma-mate","center"):"W1201:P.C>J.C",
 ("gnss-antenna-bias","bias"):"W1201:P.C>J.C",
 ("pack-bms-communications","scl"):"U1403:2>7 R112:1>2 R113:1>2",
 ("pack-bms-communications","sda"):"U1403:3>6 R114:1>2 R115:1>2",
 ("reserve-manager-communications","scl"):"U1405:2>7 R314:2>1",
 ("reserve-manager-communications","sda"):"U1405:3>6 R315:2>1",
 ("monitoring-off-domain","scl"):"U1403:2>7", ("monitoring-off-domain","sda"):"U1403:3>6",
 ("solar-charger-control","scl"):"R221:1>2",("solar-charger-control","sda"):"R222:1>2",
 ("local-rearm","rearm"):"R702:2>1 U702:1>2",
 ("compute-current-sense","kelvin-source"):"R802:1>2",("compute-current-sense","kelvin-load"):"R803:1>2",
 ("pi-efuse-control","enable"):"R804:1>2",("pi-rail-supervision","voltage-sense"):"R811:1>2",
 ("reserve-charge-sense","voltage"):"R407:1>2",
 ("reserve-manager-sense","kelvin-bank"):"R302:1>2", ("reserve-manager-sense","kelvin-system"):"R303:1>2",
 ("reserve-manager-balance","upper"):"R312:1>2",("reserve-manager-balance","midpoint"):"R311:1>2",
 ("reserve-manager-balance","bottom"):"R310:1>2",
 ("held-latch-reset","held-por"):"U1007:2>3",
 ("held-latch-reset","shutdown-pending-reset"):"U1007:5>6",
}
for path,original in (("esp-to-pi","pi-uart"),("pi-to-esp","pi-uart"),("request","pi-shutdown-request"),
                      ("heartbeat","pi-heartbeat"),("completion","pi-poweroff-complete")):
    VIA["pi-esp-isolation",path]=VIA[original,path]

EXTRA={
 "panel-m3511-mate":"J1101 J1102", "pack-main-mate":"J1103 J1104",
 "gnss-sma-mate":"J1201 J1202 W1201 J1203", "gnss-antenna-bias":"W1201",
 "csi-camera-link":"W1301","pi-pwr-in":"J1303",
 "service-source-exclusion":"J1401 J1402 J1403 J1404",
 "vehicle-harness-interfaces":"J1500 J1503",
}
MECHANICAL={
 "pv-cable-retention":("PV1 MECH3","P126 factory cable is restrained at the panel and chassis entry."),
 "pack-retention":("BT1 MECH8","Hook-and-loop cradle retains one installed 2S pack."),
 "gnss-bulkhead-support":("AE1 W1201 MECH13","Cable bulkhead nut and external retention keep load off the board SMA."),
 "pi-media":("MOD3 SD1","The endurance microSD occupies the Pi slot."),
 "csi-cable-retention":("MOD4 W1301 MECH13","Lock FPC at each end, relieve flex at enclosure exit."),
 "reserve-bank-retention":("C301 MECH9 MECH10","Insulated clamp supports eight cylindrical cells and joined group busbars."),
 "temperature-placement":("TH101 TH201 TH301 U507 MECH8","Bond pack sensors independently and place both bank sensors at representative cell surfaces."),
 "harness-strain-relief":("MECH3 MECH4","Support cable bundles at each disconnect and chassis entry."),
 "vehicle-mounting":("MECH2 MECH6 MECH7","PCB and enclosure standoffs resist assembly strain."),
 "weather-sealing":("MECH2 MECH5","Match gland and cable diameters, qualify seals separately."),
}
def endpoint(pair):
    return {"reference":pair[0],"pin":pair[1]}


def build_interfaces(c, req, root):
    owners=defaultdict(set)
    for paths in req["electrical_paths"].values():
        for ends in paths.values():
            for e in ends:owners[e["port"]].add(e["assembly"])
    for line in (root/"configs/interconnect/port-map.txt").read_text().splitlines():
        if not line or line.startswith("#"):continue
        ref,pin,*ports=line.split()
        part=c.parts[ref]
        fields=part["pins"][pin]
        assert fields["net"],(ref,pin)
        for port in ports:
            primary=part["assembly"]
            if primary in owners[port]:owner=primary
            else:
                assert ref=="U401" and owners[port]=={"reserve-management"},(ref,pin,port,owners[port])
                owner="reserve-management"
                fields.setdefault("functional_assemblies",{})[owner]={"source_kind":"manufacturer_specification",
                     "source":"ADI LTC3350 Rev D pin descriptions pp. 10-12; this package also performs charger control."}
            c.ports[owner,port]=(ref,pin)
        fields.setdefault("ports",[]).extend(ports)
    rows=[]
    for key in sorted(set(i for a in req["assemblies"] for i in a["interfaces"])):
        base={"id":key,"variants":["harness","carrier"]}
        if key in MECHANICAL:
            refs,detail=MECHANICAL[key]
            rows.append({**base,"components":refs.split(),"kind":"mechanical","nets":[],"mechanical_detail":detail})
            continue
        refs=set(EXTRA.get(key,"").split()); nets=set(); paths=[]; transfers={}
        for name,ends in req["electrical_paths"].get(key,{}).items():
            first,last=[c.ports[e["assembly"],e["port"]] for e in ends]
            route=[first]
            for step in VIA.get((key,name),"").split():
                ref,pair=step.split(":");a,b=pair.split(">")
                transfers[ref,tuple(sorted((a,b)))]={
                    "reference":ref,"pins":[a,b],"source_kind":"design_assumption",
                    "rationale":f"{ref}, {c.parts[ref]['value']}: signal/current transfer in the stated enabled or normal polarity state. See {c.parts[ref]['source']}."}
                route.extend(((ref,a),(ref,b)))
            if key=="csi-camera-link":
                route.extend((("W1301","P"+first[1].split(".")[1]),("W1301","C"+last[1])))
            if key=="gnss-sma-mate" and name=="shield":route.extend((("W1201","P.S"),("W1201","J.S")))
            route.append(last)
            clean=[]
            for point in route:
                if not clean or clean[-1]!=point:clean.append(point)
            for ref,p in clean:
                refs.add(ref)
                net=c.parts[ref]["pins"][p]["net"]
                assert net,(key,name,ref,p)
                nets.add(net)
            paths.append({"id":name,"pins":list(map(endpoint,clean))})
        if not paths:
            for ref in refs:
                nets.update(p["net"] for p in c.parts[ref]["pins"].values() if p["net"])
        rows.append({**base,"components":sorted(refs),"nets":sorted(nets),"paths":paths,"transfers":list(transfers.values())})
    return rows

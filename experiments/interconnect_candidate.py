"""Build canonical physical circuit and cost inputs. No KiCad run is performed here."""
import json
from collections import defaultdict
from pathlib import Path
from .interconnect_circuit import Circuit
from .interconnect_limits import limit_register
from .interconnect_power import populate_pack,populate_solar,populate_reserve,guard,conversion,solar_bus_series
from .interconnect_control import drive,pi_power,isolation,lifecycle
from .interconnect_vehicle import vehicle,processor,camera,bus_and_service,harness,mechanical
from .interconnect_interfaces import build_interfaces
from .interconnect_data import validate_model

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"configs/interconnect"
SOURCES=ROOT/"research/sources/interconnect-2026-12-04"
VARIANTS=["harness","carrier"]


def bounds(mid,lo=.5,hi=1.6):
    return {"low":round(mid*lo,8),"nominal":mid,"high":round(mid*hi,8)}


def assumed(reason):
    return {"source_kind":"design_assumption","rationale":reason}


def cost_estimate(mpn,mid,description):
    reason=f"Unquoted US small-lot allowance for {description} ({mpn}); estimate covers one installed unit or indicated raw-material increment."
    return {"mpn":mpn,"description":description,**assumed(reason),"prices":{"1":bounds(mid,.5,2.5)},
            "package":"individual item, or custom cut/board as described","order_multiple":1,"minimum_order":None,
            "minimum_order_verified":False,"minimum_displayed_price_quantity":1,"stock_observed":None,
            "lifecycle_observed":None}


def source_market(market):
    for r in json.loads((SOURCES/"core-price-observations.json").read_text())["items"]:
        market["items"][r["mpn"]]={**r,"observation_original_kind":r["source_kind"],"source_kind":"distributor_observation","description":r.get("note",r["mpn"]),"minimum_order":None,
           "minimum_order_verified":False,"minimum_displayed_price_quantity":min(map(int,r["prices"])),
           "order_multiple":1,"package":"individual module / cut tape","source_note":r["note"]}
    for r in json.loads((SOURCES/"core-pricing-followup.json").read_text())["rows"]:
        prices=r["usd_unit_by_order_qty"]
        if not prices:continue
        mpn=r["mpn"]
        m={"mpn":mpn,"description":r["description"],"prices":prices,"source_kind":"distributor_observation",
           "source":r["price_url"],"observed_date":"2026-12-04","seller":r["vendor"],"package":"individual module / cut tape",
           "order_multiple":1,"minimum_order":None,"minimum_order_verified":False,"minimum_displayed_price_quantity":min(map(int,prices)),
           "source_note":r["qualification"],"stock_observed":0 if "0 in stock" in r["qualification"].lower() else None}
        if r["mass_g"] is not None:
            x=r["mass_g"]
            m["mass_g"]={**bounds(x,.85,1.15),"source_kind":"manufacturer_specification" if "manufacturer" in r["mass_basis"] else "distributor_observation",
                         "source":r["evidence_url"] or r["price_url"],"basis":r["mass_basis"]}
            if mpn=="GEA222S60X76GT":m["mass_g"].update(low=87,high=127)
        market["items"][mpn]=m
    for mpn,cost,stock,url in [
        ("3050 BK005",74.85,939,"https://www.digikey.com/en/products/detail/alpha-wire/3050-BK005/188639"),
        ("3053 BK005",100.74,629,"https://www.digikey.com/en/products/detail/alpha-wire/3053-BK005/204390"),
    ]:
        market["items"][mpn]={"mpn":mpn,"source_kind":"distributor_observation","source":url,"description":"Alpha Wire, installed unit 1 mm; cash purchase in 100 ft spools",
            "observed_date":"2026-12-04","prices":{"30480":cost/30480},"package":"100 ft spool (30,480 mm)",
            "order_multiple":30480,"minimum_order":30480,"minimum_order_verified":True,"minimum_displayed_price_quantity":30480,
            "stock_observed":stock,"lifecycle_observed":"active","source_note":"Spool price converted to per-mm basis; unmatched cut lengths remain inventory."}
    for mpn,price,source,desc in [
        ("A22-01S",58.66,"https://www.digikey.com/en/products/detail/omron-automation-and-safety/A22-01S/455979","Omron microload NC, incremental to purchased A22E-M-02"),
        ("1826",.95,"https://www.adafruit.com/product/1826","Solder-tab Micro B plug with shell"),
        ("762",1.95,"https://www.adafruit.com/product/762","PG7 nylon gland"),
    ]:
        market["items"][mpn]={"mpn":mpn,"description":desc,"source":source,"source_kind":"distributor_observation",
            "prices":{"1":price},"observed_date":"2026-12-04","package":"each","order_multiple":1,
            "minimum_order":None,"minimum_order_verified":False,"minimum_displayed_price_quantity":1}

    market["items"]["A22-01S"].update(stock_observed=5,source_note="DigiKey exact A22-01S. Stock snapshot; no guaranteed availability.")

def estimates(part):
    # Mass per fitted piece in g, price allowance in USD. Actual dated offers override allowances.
    kind=part["kind"]; fp=part["footprint"]; mpn=part["mpn"]
    package={"resistor":(.003,.07),"capacitor":(.008,.19),"inductor":(.24,1.7),"fuse":(.33,.85),
        "shunt":(.11,.8),"connector":(1.3,.95),"diode":(.012,.18),"mosfet":(.08,.75),"thermistor":(.55,1.1),
        "transistor":(.18,.2),"hardware":(.8,.5),"module":(15,8),"switch":(1.3,1),"media":(.3,8),
        "ic":(.045,1.1),"retention":(1.2,.5),"wire":(.0027,.0025),"contact":(.1,.12),"fastener":(.55,.15),
        "board_material":(10,12),"busbar":(1.8,.65),"seal":(3,1.95),"supercapacitor":(3.2,3.48),"cable":(5,3)}
    m,p=package.get(kind,(1,1))
    if kind=="capacitor":
        m= .04 if "1210" in fp else .022 if "1206" in fp else .012 if "0805" in fp else .005
    if kind=="resistor" and "2512" in fp:m=.09
    if kind=="ic" and "DIP-14" in fp:m=1.1
    if kind=="ic" and "SOT-23" in fp:m=.016
    specific={
        "MECH1":(590,129.99),"MECH2":(373.7307,22),"MECH8":(2.5,.75),"MECH9":(2,.6),"MECH10":(1.79,.8),
        "MECH11":(.0057,.0033),"MECH12":(22,32),"MECH13":(2,.9),"MECH14":(6,3),"MECH15":(9.6,3.3),
        "MECH16":(3,1),"MECH17":(.5,.2),"MECH18":(1.25,.2),"SW701":(70,33),
        "PV1":(79,35),"MOD1":(15,14),"MOD2":(20,35),"MOD3":(10,16),"MOD4":(4,30),"W1301":(5,2.5),
        "J1301":(2.2,2),"J1302":(1.6,1.2),"J1303":(.75,.95),"SW1101":(6.2,5.5),"J1104":(3.6,.95)}
    m,p=specific.get(part["reference"],(m,p))
    mass={**bounds(m),**assumed(f"Unweighed per-piece package/geometry allowance for {kind} in {fp or 'installed assembly'}; broad sensitivity.")}
    if mpn in ("3050 BK005","3053 BK005"):
        # Nominal solid PVC OD less equivalent bare copper area, in mm2.
        # g/mm = mm2 * (density g/cm3) / 1000. Include only installed cut lengths.
        from math import pi
        cu,od=(0.23,1.42) if mpn=="3050 BK005" else (0.51,1.75)
        metal=cu*8.96/1000
        plastic=(pi*od**2/4-cu)*1.40/1000
        mass={"low":metal+.8*plastic,"nominal":metal+plastic,"high":metal+1.3*plastic,
              "source_kind":"calculation","rationale":"Alpha Wire 300V PVC table p5, conductor areas 0.23/0.51 mm2 and nominal jacket OD 1.42/1.75 mm, PVC density 1.40g/cm3 sensitivity. Installed unit 1 mm; copper density 8.96g/cm3.",
              "source":"https://www.alphawire.com/-/media/Project/AlphaWire/AlphaWire/Files/Brochures/AL_1998_HUWbro_web-12-2023.pdf"}
    if part["reference"]=="MECH19":mass={**bounds(.07,.65,1.5),**assumed("20mm, 3.2mm-ID installed crosslinked polyolefin sleeve allowance; one per soldered cable joint.")}
    if part["reference"]=="SW701":mass={**bounds(62,.55,1.5),**assumed("70g estimated A22E-M-02 less one assumed 8g standard NC block removed; one head, latch and retained A22-01.")}
    if part["reference"]=="SW704":mass={**bounds(8,.5,1.65),**assumed("Estimated 8g microload NC block; independently unweighed, replacement on same head/latch.")}
    if part["reference"]=="J1301":
        mass={**bounds(6.186,.95,1.05),"source_kind":"manufacturer_specification","source":"https://www.harwin.com/products/M20-6102045","basis":"Harwin component weight 6.186g; full untrimmed stock connector."}
    if part["reference"]=="MECH1":mass={**assumed("Donor 350/600/840g glider includes drivetrain. Subtract assumed old RX/ESC 15/10/5g in low/nominal/high; added ESC booked separately."),"low":335,"nominal":590,"high":835}
    if part["reference"]=="MECH2":mass={**bounds(m,.85,1.15),"source_kind":"calculation","rationale":"Existing CAD part-volume × material density, single enclosure assembly, mass tolerance +/-15% sensitivity."}
    if mpn=="HV1030-2R7106-R":mass={**bounds(3.2,.9,1.1),"source_kind":"manufacturer_specification","source":"https://www.eaton.com/us/en-us/skuPage.HV1030-2R7106-R.html","basis":"3.2 g typical per cell; endpoints are study sensitivities."}
    if kind=="wire" and "cut_length_mm" in part: assert part["quantity"]==part["cut_length_mm"]
    if mpn=="P126":mass={**bounds(79,.9,1.1),"source_kind":"manufacturer_specification","source":"https://voltaicsystems.com/content/P126_ds.pdf","basis":"Panel plus factory lead."}
    if "board_dimensions_mm" in part:
        w,h,t=part["board_dimensions_mm"]
        grams=w*h*t*.0019+0.2
        mass={**bounds(round(grams,5),.80,1.30),"source_kind":"calculation","rationale":"1.0 mm laminate at effective 1.9 g/cm³ including copper, +0.2g solder. Dimensions provisional."}
        p=4.5
    return mass,p


from .interconnect_terminations import drive_terms, esp_fanout
from .interconnect_wiring import add_spans


def assemble(market):
    c=Circuit()
    for build in (populate_pack,populate_solar,populate_reserve,guard,conversion,solar_bus_series,
                  drive,pi_power,isolation,lifecycle,vehicle,processor,camera,bus_and_service,harness):
        build(c)
    mechanical(c,"MECH16","MAST-PIN-REV026","Camera mast hinge pin, detent and keeper","hardware")
    mechanical(c,"MECH17","TETHER-REV026","Flexible camera retention lanyard","retention")
    mechanical(c,"MECH18","ISO4762-M2.5x10-A2","Separate solar rail mounting screws","fastener",quantity=4)
    drive_terms(c)
    add_spans(c,json.loads((BASE/"construction.json").read_text()))
    esp_fanout(c)
    req=json.loads((BASE/"requirements.json").read_text())
    interfaces=build_interfaces(c,req,ROOT)
    nets=defaultdict(list);parts=[]
    for ref,part in c.parts.items():
        part.setdefault("quantity",1);part.setdefault("variants",VARIANTS.copy())
        mass,price=estimates(part)
        if part["mpn"] in ("3050 BK005","3053 BK005"):
            part["source"]=mass["source"]
        if "included_in" not in part:
            offer=market["items"].setdefault(part["mpn"],cost_estimate(part["mpn"],price,part["value"]))
            if part.get("fabrication_batch"):
                count=part["fabrication_batch"]
                per_board=next(iter(offer["prices"].values()))
                offer.update(prices={str(count):per_board},order_multiple=count,minimum_order=count,
                    minimum_order_verified=False,minimum_displayed_price_quantity=count,
                    package=f"Assumed fabrication batch of {count}; unquoted unit price")
            if not offer.get("prices"):
                raise ValueError(f"{ref} lacks an offer or an explicit estimate")
            part["cost"]={k:offer[k] for k in ("source_kind","source","rationale") if k in offer}
            part["mass_g"]=offer.get("mass_g") or mass
        for p,data in part["pins"].items():
            net=data["net"]
            if net:nets[net].append({"reference":ref,"pin":p})
            data["domain"]=domain(net)
        parts.append(part)
    rows=[]
    for n,ends in sorted(nets.items()):
        media=["pcb"]
        if n.startswith(("RF_","CSI_")) or n==G:media.append("native_cable")
        if any(c.parts[e["reference"]]["kind"] in ("connector","battery","motor","module","supercapacitor") for e in ends):
            media.append("wire_harness")
        rows.append({"id":n,"domain":domain(n),"variants":VARIANTS.copy(),"media":media,"endpoints":ends})
    model={"schema_version":1,"evidence_boundary":"Candidate shared circuits and two physical interconnect populations. Unmeasured values, open qualifications and service states are retained in protocol.json.",
       "variants":{v:{"tools":{"0640160201":1},"junction":"wire-to-wire 4-position" if v=="harness" else "right-angle 4-position PCB headers"} for v in VARIANTS},
       "assemblies":req["assemblies"],"sources":[{"id":"pack-and-power","source_kind":"manufacturer_specification",
            "source":"research/sources/interconnect-2026-12-04/power-reference-audit.md"}],
       "design_limits":{"domains":{name:{"high_current":name in {"power","ground","switching"},"reserved":name=="unused"} for name in ("logic","power","ground","analog","switching","rf","csi","unused")}},
       "components":parts,"interfaces":interfaces,"nets":rows}
    protocol=json.loads((BASE/"protocol.json").read_text())
    model["source_annotations"]=protocol["erc_source_annotations"]
    for net,ref,pin,reason in model["source_annotations"]:
        assert c.parts[ref]["pins"][pin]["net"]==net and reason
    return model,req


G="GND"
def domain(n):
    if n is None:return "unused"
    domains=limit_register()["net_domains"]
    if n in domains:return domains[n]
    if n in (G,"CELL_N"):return "ground"
    if n.startswith("RF_"):return "rf"
    if n.startswith("CSI_"):return "csi"
    if n in ("SW1","SW2","RES_SW","BB_L1","BB_L2","MOTOR_A","MOTOR_B"):return "switching"
    if n in set("CELL_P PACK_FUSED FET_PAIR_D PACK_P PV_RAW PV_FUSED PV_ISOLATED PV_SOURCE_PAIR PV_VBUS PMID SYS SYS_LOGIC SYS_COMPUTE DRIVE_FUSED ESC_BAT_PLUS SERVO_BEC 5V_AON 5V_PI 5V_HELD 5V_SHUNTED BANK_FUSED BANK_BUS BANK_TOP BANK_MID MUX_OUT CBUCK_IN CBUCK_PRE ICAP".split()):return "power"
    if n.startswith(("BST","VC","SHUNT_","PACK_K_","BANK_K_","CC_SER","PI_K_","HIGH_","LOW_")):return "analog"
    return "logic"


def write_inputs():
    market=json.loads((BASE/"market.json").read_text())
    source_market(market)
    model,req=assemble(market)
    market["items"]={k:v for k,v in market["items"].items() if not (v.get("source_kind")=="design_assumption" and k not in {p["mpn"] for p in model["components"]})}
    validate_model(model,req)
    for name,data in (("model",model),("market",market)):
        (BASE/(name+".json")).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")


if __name__=="__main__":
    write_inputs()

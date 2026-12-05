"""Candidate land patterns for packages absent from the stock KiCad 10.0.8 library.

Coordinates below are millimetres, top view. Thermal vias, stencil thinning and
thermal relief are separate power-PCB layout decisions.
"""
from pathlib import Path


def lands():
    d={}
    def line(start,count,x,y,dx,dy,w,h):
        return [(start+i,x+i*dx,y+i*dy,w,h) for i in range(count)]
    d["TI_DRZ0012A"]=("TI SLUSE07B DRZ0012A board layout 4218895/B",4,3,
         line(1,6,-1.9,-1,0,.4,.6,.2)+line(7,6,1.9,1,0,-.4,.6,.2)
         +[(13,0,0,2.45,1.95),(13,-1.125,0,.20,2.90),(13,1.125,0,.20,2.90)])
    d["TI_DNH0008A"]=("TI CSD17581Q3A SLPS629 section 7.2, common pad 9 is drain",3.3,3.3,
         line(1,4,-1.55,-.975,0,.65,.6,.30)+line(5,4,1.5325,.975,0,-.65,.635,.30)+[(9,.3275,0,1.775,2.45)])
    d["TI_RNM0015A"]=("TI TPS63070 RNM0015A board layout 4222000/B, paired output and input pins share copper",3,2.5,
         line(1,4,-1.15,-.75,0,.5,.6,.25)+[(5,-.725,1.40,.25,.6),(6,-.225,1.40,.25,.6),
           (7,.275,1.40,.25,.6),(8,.775,1.40,.25,.6),(7,.525,1.23,.75,.25),
           (9,.775,.5,1.35,.25),(10,.60,0,1.70,.25),(11,.775,-.5,1.35,.25),
           (12,.775,-1.4,.25,.6),(13,.275,-1.4,.25,.6),(13,.525,-1.23,.75,.25),
           (14,-.225,-1.4,.25,.6),(15,-.725,-1.4,.25,.6)])
    rpw=[(1,-.90,-.70,.60,.30),(2,-.90,-.225,.6,.25),(3,-.90,.225,.6,.25),(4,-.90,.70,.6,.30),
         (5,-.25,0,.30,2.4),(6,.25,0,.30,2.4),(7,.90,.70,.60,.30),(8,.90,.225,.6,.25),
         (9,.90,-.225,.6,.25),(10,.90,-.70,.6,.30)]
    for n,x,y in ((1,-.725,-.875),(4,-.725,.875),(7,.725,.875),(10,.725,-.875)):
        rpw.append((n,x,y,.25,.65))
    d["TI_RPW0010A"]=("TI TPS25947 RPW0010A board layout 4225183/A",2,2,rpw)
    d["Bourns_SRN5040"]=("Bourns SRN5040 series recommended layout: 4mm long lands, 1.5mm wide and spaced 1.5mm",5,5,
        [(1,-1.5,0,1.5,4),(2,1.5,0,1.5,4)])
    d["Infineon_TSDSON8"]=("Infineon BSZ060NE2LS Rev 2.3 PG-TSDSON-8 FL; candidate assembly geometry using package maximum metal envelope",
        3.3,3.3,line(1,4,-1.48,-.975,0,.65,.65,.40)+line(5,4,1.50,.975,0,-.65,.6,.40)
        +[(9,.37,0,1.74,2.39)])
    return d


def write_library(folder:Path,esp_land_numbers=()):
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"Drive_Splitter_Lands_044.kicad_mod").write_text(
        '(footprint "Drive_Splitter_Lands_044" (version 20240108) (generator "rover_interconnect") (layer "F.Cu")\n'
        ' (attr exclude_from_bom) (descr "Separate marked AWG24 throttle and steering solder lands")\n'
        ' (pad "1" thru_hole rect (at 0 0) (size 1.9 1.9) (drill 1) (layers "*.Cu" "*.Mask"))\n'
        ' (pad "2" thru_hole circle (at 2.54 0) (size 1.9 1.9) (drill 1) (layers "*.Cu" "*.Mask")))\n')
    fanout=['(footprint "ESP_Fanout_Lands_044" (version 20240108) (generator "rover_interconnect") (layer "F.Cu")',
            '(descr "Individually numbered AWG24/20 lead holes on socket fanout; module mates via two 22-position headers") (attr exclude_from_bom)']
    for pin in esp_land_numbers:
        column,row=divmod(int(pin)-1,14)
        fanout.append(f'(pad "{pin}" thru_hole circle (at {column*3.4:.2f} {row*3.4:.2f}) '
                      '(size 2.2 2.2) (drill 1.15) (layers "*.Cu" "*.Mask"))')
    (folder/"ESP_Fanout_Lands_044.kicad_mod").write_text("\n".join(fanout+[')'])+"\n")
    # Integral rear wire holes, keyed to the 13 central carrier headers.
    # The isolated raw pack NTC remains on its local cable pair.
    carrier=['(footprint "Carrier_Wire_Lands_044" (version 20240108) (generator "rover_interconnect") (layer "F.Cu")',
             '(descr "Integral carrier wire lands. Pin (4*group + cavity), 1mm drill for stripped AWG24.") (attr exclude_from_bom)']
    unused={7,8,10,12,47,48,51,52}
    for n in range(1,53):
        if n in unused: continue
        group,cavity=divmod(n-1,4)
        x=(group//7)*15.24+cavity*2.54; y=(group%7)*5.08
        shape="rect" if cavity==0 else "circle"
        carrier.append(f'(pad "{n}" thru_hole {shape} (at {x:.2f} {y:.2f}) (size 1.85 1.85) (drill 1) (layers "*.Cu" "*.Mask"))')
    (folder/"Carrier_Wire_Lands_044.kicad_mod").write_text("\n".join(carrier+[')'])+"\n")
    for name,(source,w,h,pads) in lands().items():
        lines=[f'(footprint "{name}" (version 20240108) (generator "rover_interconnect") (layer "F.Cu")',
               f'(descr "{source}") (attr smd)',
               f'(fp_rect (start {-w/2} {-h/2}) (end {w/2} {h/2}) (stroke (width 0.10) (type default)) (fill none) (layer "F.Fab"))',
               f'(fp_rect (start {-w/2-.4} {-h/2-.4}) (end {w/2+.4} {h/2+.4}) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))']
        for n,x,y,pw,ph in pads:
            lines.append(f'(pad "{n}" smd rect (at {x:.4f} {y:.4f}) (size {pw:.4f} {ph:.4f}) (layers "F.Cu" "F.Paste" "F.Mask"))')
        (folder/(name+".kicad_mod")).write_text("\n".join(lines+[')'])+"\n")

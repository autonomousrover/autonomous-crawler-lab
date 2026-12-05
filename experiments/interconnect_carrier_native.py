"""Execute under the pinned KiCad pcbnew Python interpreter."""
import argparse
import json
import math
from pathlib import Path

import pcbnew as k

from .interconnect_carrier import CAD, FACES, HEADERS, HOLES, NAME, junction_parts, sch

ORIGIN = (50,50)
MM=k.FromMM
BOARD=CAD/(NAME+'.kicad_pcb')
LIB=Path('/usr/share/kicad/footprints')


def point(x,y):
    return k.VECTOR2I(MM(x+ORIGIN[0]),MM(y+ORIGIN[1]))


def footprint(libid,ref,value,x,y,angle=0):
    lib,part=libid.split(':')
    folder=CAD.parent/'Rover.pretty' if lib=='Rover' else LIB/(lib+'.pretty')
    fp=k.FootprintLoad(str(folder),part)
    fp.SetFPID(k.LIB_ID(lib,part))
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(point(x,y))
    fp.SetOrientationDegrees(angle)
    fp.Value().SetVisible(False)
    return fp


def silk(board,label,x,y,size=.9):
    text=k.PCB_TEXT(board)
    text.SetText(label)
    text.SetLayer(k.F_SilkS)
    text.SetTextSize(k.VECTOR2I(MM(size),MM(size)))
    text.SetTextThickness(MM(.15))
    text.SetPosition(point(x,y))
    board.Add(text)


def make(out):
    board=k.BOARD()
    board.SetFileName(str(BOARD))
    board.SetCopperLayerCount(2)
    board.GetDesignSettings().SetBoardThickness(MM(1.6))
    edge=k.PCB_SHAPE()
    edge.SetShape(k.SHAPE_T_RECT)
    edge.SetStart(point(0,0))
    edge.SetEnd(point(94,66))
    edge.SetWidth(MM(.05))
    edge.SetLayer(k.Edge_Cuts)
    board.Add(edge)
    nets={}
    for i,p in enumerate(junction_parts()):
        ref=p['reference']
        if ref=='MECH15':
            x,y,a=34,18,0
        elif i<7:
            x,y,a=8+i*12.5,10,0
        else:
            x,y,a=12+(i-7)*14,56,180
        fp=footprint(p['footprint'],ref,sch.printed_value(p),x,y,a)
        if ref=='MECH15':
            fp.SetAttributes(fp.GetAttributes() | k.FP_EXCLUDE_FROM_BOM | k.FP_EXCLUDE_FROM_POS_FILES)
        else:
            fp.SetAttributes(fp.GetAttributes() & ~k.FP_EXCLUDE_FROM_BOM)
        for name,value in [('MPN',p['mpn']),('Assembly',p['assembly'])]:
            field=k.PCB_FIELD(fp,k.FIELD_T_USER,name)
            field.SetText(value)
            field.SetVisible(False)
            field.SetLayer(k.F_Fab)
            fp.Add(field)
        root=sch.uid(NAME,'root')
        fp.SetPath(k.KIID_PATH('/'+sch.uid(NAME,'/'+root,ref)))
        fp.Reference().SetPosition(point(x+(1.5 if i<7 else -1.5),15.6 if i<7 else 50.6))
        if ref=='MECH15':
            fp.Reference().SetVisible(False)
        for pad in fp.Pads():
            pin=pad.GetNumber()
            if not pin:
                continue
            net=p['pins'][pin]['net'] or f'unconnected-({ref}-Pad{pin})'
            if net not in nets:
                nets[net]=k.NETINFO_ITEM(board,net)
                board.Add(nets[net])
            pad.SetNet(nets[net])
        board.Add(fp)
    for i,(x,y) in enumerate(HOLES,1):
        fp=footprint('Rover:MountingHole_2.7mm_M2.5',f'H{i}','M2.5',x,y)
        fp.SetBoardOnly(True)
        fp.Reference().SetVisible(False)
        board.Add(fp)
    for i,ref in enumerate(HEADERS):
        col,row=divmod(i,7)
        silk(board,ref,30 if col==0 else 62,18+row*5.08,.85)
    silk(board,'046 JUNCTION',14,30,1.15)
    silk(board,'WIRE LANDS',14,33)
    silk(board,'1  2  3  4',37.8,14.5,.8)
    silk(board,'1  2  3  4',53.1,14.5,.8)
    silk(board,'LOW CURRENT',78,32)
    silk(board,'REV 046',78,35)
    k.SaveBoard(str(out/'unrouted.kicad_pcb'),board)
    # KiCad's DSN exporter uses the board's effective default net class.
    netclass=board.GetAllNetClasses()['Default']
    netclass.SetTrackWidth(MM(.35))
    netclass.SetClearance(MM(.25))
    netclass.SetViaDiameter(MM(.8))
    netclass.SetViaDrill(MM(.4))
    if not k.ExportSpecctraDSN(board,str(out/'junction.dsn')):
        raise RuntimeError('DSN export failed')


def inspect(board):
    outline=k.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outline,False):
        raise ValueError('no closed native outline')
    bbox=outline.BBox()
    widths=set()
    lengths={}
    vias=[]
    drill_area=0.
    plated_mm=0.
    bynet={}
    holes=[]
    faces={}
    pads={}
    pad_geo={}
    material=None
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        if ref=='MECH15':
            material=fp.GetFieldText('MPN')
        if ref in HEADERS:
            face='north' if fp.GetOrientationDegrees()==0 else 'south' if abs(fp.GetOrientationDegrees())==180 else 'side'
            faces[ref]=face
        for pad in fp.Pads():
            pos=pad.GetPosition()
            xy=[round(k.ToMM(pos[i])-ORIGIN[i],5) for i in range(2)]
            drill=k.ToMM(pad.GetDrillSize().x)
            drill_area+=math.pi*(drill/2)**2
            if fp.IsBoardOnly():
                if drill!=2.7: raise ValueError('mount drill diameter')
                holes.append(xy)
            if pad.GetNumber():
                end=ref+'.'+pad.GetNumber()
                name=pad.GetNetname()
                pads[end]=None if name.startswith('unconnected-') else name
                pad_geo[end]={'xy_mm':xy,'drill_mm':drill,'size_mm':[k.ToMM(v) for v in pad.GetSize()]}
                plated_mm+=math.pi*drill
    for track in board.GetTracks():
        net=track.GetNetname()
        if isinstance(track,k.PCB_VIA):
            drill=k.ToMM(track.GetDrillValue())
            vias.append(drill)
            drill_area+=math.pi*(drill/2)**2
            plated_mm+=math.pi*drill
        else:
            width=k.ToMM(track.GetWidth())
            widths.add(width)
            key=board.GetLayerName(track.GetLayer())
            length=k.ToMM(track.GetLength())
            lengths[key]=lengths.get(key,0)+length
            bynet[net]=bynet.get(net,0)+length
    areas=[]
    for layer in (k.F_Cu,k.B_Cu):
        poly=k.SHAPE_POLY_SET()
        board.ConvertBrdLayerToPolygonalContours(layer,poly)
        poly.Simplify()
        # Copper plots include disks over the plated drill centres; drilling removes them.
        removed=sum(math.pi*(p['drill_mm']/2)**2 for p in pad_geo.values())+sum(math.pi*(v/2)**2 for v in vias)
        areas.append(poly.Area()/1e12-removed)
    board.BuildConnectivity()
    return dict(dimensions_mm=[k.ToMM(bbox.GetWidth()),k.ToMM(bbox.GetHeight())],
                thickness_mm=k.ToMM(board.GetDesignSettings().GetBoardThickness()),layers=board.GetCopperLayerCount(),
                copper_area_mm2=areas,drill_area_mm2=drill_area,plated_perimeter_mm=plated_mm,
                widths_mm=sorted(widths),length_mm_by_layer=lengths,length_mm_by_net=bynet,via_drills_mm=vias,
                board_material_mpn=material,pads=pads,pad_geometry=pad_geo,holes=holes,faces=faces,
                clearance_mm=k.ToMM(board.GetAllNetClasses()['Default'].GetClearance()),
                unconnected=board.GetConnectivity().GetUnconnectedCount(False))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('action',choices=['make','import','inspect'])
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    if args.action=='make':
        make(args.out)
    elif args.action=='import':
        board=k.LoadBoard(str(args.out/'unrouted.kicad_pcb'))
        if not k.ImportSpecctraSES(board,str(args.out/'junction.ses')):
            raise ValueError('Failed to import routed session')
        k.SaveBoard(str(BOARD),board)
        text=BOARD.read_text()
        BOARD.write_text(text.replace('(setup\n', '(setup\n'+(CAD/'junction-stackup.sexp').read_text(),1))
    else:
        data=inspect(k.LoadBoard(str(BOARD)))
        (args.out/'native-board.json').write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':
    main()

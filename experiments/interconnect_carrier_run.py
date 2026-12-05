"""Execute and audit the frozen 046 native manufacturing and comparison stage."""
import argparse
import csv
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .interconnect_carrier import CAD,ROOT,NAME,HEADERS,SCHEDULE,expected_contacts,junction_parts,verify,check_assembly
from .interconnect_carrier_route import sha,stamp
from .interconnect_schematic_run import compare_xml
from .interconnect_study import read,save,produce,tabulate,decision_note,CONFIG,SOURCES


def validate_fabrication(folder,pth):
    wanted={'gtl':'Copper,L1,Top','gbl':'Copper,L2,Bot','gts':'Soldermask,Top','gbs':'Soldermask,Bot',
            'gto':'Legend,Top','gbo':'Legend,Bot','gm1':'Profile,NP'}
    summary={}
    for ext,kind in wanted.items():
        files=list(folder.glob('*.'+ext))
        if len(files)!=1 or 'TF.FileFunction,'+kind not in files[0].read_text() or 'M02*' not in files[0].read_text():
            raise ValueError('missing or mismatched fabrication layer '+kind)
        summary[ext]=dict(file=files[0].name,function=kind)
    for group,n in [('NPTH',17),('PTH',pth)]:
        files=list(folder.glob('*-'+group+'.drl'))
        if len(files)!=1: raise ValueError('missing drill '+group)
        text=files[0].read_text()
        hits=len(re.findall(r'^X[-.\d]+Y[-.\d]+$',text,re.M))
        if hits!=n or 'M30' not in text: raise ValueError(f'{group} drill {hits}, expected {n}')
        summary[group]=dict(file=files[0].name,hits=hits)
    return summary


def archive(path,files):
    manifest={name:sha(src) for name,src in files.items()}
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,src in sorted(files.items()):
            z.write(src,name)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(path) as z:
        if z.testzip() or set(z.namelist())!={*manifest,'SHA256.json'}: raise ValueError('ZIP member closure')
        for name,digest in manifest.items():
            if hashlib.sha256(z.read(name)).hexdigest()!=digest: raise ValueError('ZIP hash '+name)
    return manifest


def material_figure(out,summary):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for ax,units in zip(axes,[1,5]):
        pair=summary['paired_carrier_minus_harness'][units]
        data=pair['outlay_usd']
        ax.errorbar([data['nominal']],[1],xerr=[[data['nominal']-data['low']],[data['high']-data['nominal']]],fmt='o',capsize=6,color='#21587D')
        scenarios=pair['labor_scenarios']
        for j,key in enumerate(['owned bench','repeat build','first spin']):
            ax.scatter([scenarios[key]['delta_with_labor_and_fab_shipping_usd']],[2+j],color='#97502C',s=30)
        ax.axvline(0,color='gray',linewidth=1)
        ax.set_yticks([1,2,3,4],['Material range','Owned bench','Repeat build','First spin'])
        ax.set_ylim(4.6,.4)
        ax.set_xlabel('Carrier minus harness (USD)')
        ax.set_title(f'{units} rover'+('s' if units>1 else ''))
        ax.grid(axis='x',alpha=.2)
    fig.suptitle('Passive junction comparison at the OSH Park area rate')
    fig.savefig(out/'cost-comparison.png',dpi=160)
    plt.close(fig)


def run(out):
    if subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],text=True).strip():
        raise ValueError('tracked source must be clean before release')
    out.mkdir(exist_ok=False)
    fab=out/'fab'
    fab.mkdir()
    review=out/'review'
    review.mkdir()
    native=out/'source'
    native.mkdir()
    logs=out/'logs'
    logs.mkdir()
    rel=lambda p:str(p.relative_to(ROOT))
    producer=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    runtime=read(ROOT/'.tools/interconnect-runtime.json')
    base=['docker','exec','-e','KICAD10_3DMODEL_DIR=/work/.tools/kicad-3d','-w','/work','rover-kicad-tools']
    cli=base+['kicad-cli']
    args=[]
    project_files=[CAD/(NAME+'.'+ext) for ext in ['kicad_pcb','kicad_sch','kicad_pro']]
    sourcefiles=[*CONFIG.glob('*.json'),*ROOT.glob('experiments/interconnect_*.py'),
                 ROOT/'tests/test_interconnect_carrier.py',*project_files,CAD/'junction-stackup.sexp',CAD/'junction-mount.json',ROOT/'configs/solar/revision-cad-protocol.json',
                 CAD/'fp-lib-table',CAD/'sym-lib-table',CAD.parent/'Rover.kicad_sym',
                 *CAD.parent.glob('Rover.pretty/*.kicad_mod'),SOURCES/'large-junction-observations.json',
                 ROOT/'configs/solar/revision-inventory.csv',ROOT/'results/junction-carrier/routing-03/manifest.json',
                 ROOT/'results/interconnect-schematic/run-09/manifest.json']
    for v in ['carrier','harness']:
        sourcefiles.extend(SCHEDULE.parent/v/f for f in ['mating-schedule.csv','netlist.xml','wire-cut-list.csv','interface-schedule.csv'])
    inputs={rel(p):sha(p) for p in sourcefiles}
    for key,h in inputs.items():
        if hashlib.sha256(subprocess.check_output(['git','show',producer+':'+key])).hexdigest()!=h:
            raise ValueError('unfrozen input '+key)
    manifest=dict(producer=producer,started=stamp(),platform=platform.platform(),python=sys.version,inputs=inputs,
                  runtime=runtime['kicad'],runtime_sha256=sha(ROOT/'.tools/interconnect-runtime.json'),commands=args)
    def cmd(argv,stdout=None):
        name=f'{len(args):02}.log'
        with (logs/name).open('wb') as log:
            process=subprocess.run(argv,stdout=log if stdout is None else stdout,stderr=log)
        args.append(dict(argv=argv,log=name,returncode=process.returncode))
        process.check_returncode()
    pcb=rel(CAD/(NAME+'.kicad_pcb'))
    sch=rel(CAD/(NAME+'.kicad_sch'))
    try:
        cmd(cli+['version'])
        cmd(base+['python3','-c','import pcbnew; print(pcbnew.GetBuildVersion())'])
        cmd(cli+['pcb','drc','--schematic-parity','--format','json','--exit-code-violations','-o',rel(review/'drc.json'),pcb])
        cmd(cli+['sch','export','netlist','--format','kicadxml','-o',rel(review/'netlist.xml'),sch])
        cmd(cli+['sch','export','pdf','-o',rel(review/'junction-schematic.pdf'),sch])
        cmd(cli+['sch','export','bom','--fields','Reference,MPN,Footprint,QUANTITY','--labels','Reference,MPN,Footprint,Quantity','-o',rel(review/'junction-bom.csv'),sch])
        cmd(base+['python3','-m','experiments.interconnect_carrier_native','inspect',rel(review)])
        board=read(review/'native-board.json')
        parts=junction_parts()
        pins=expected_contacts(parts)
        verify(board,pins)
        xml=compare_xml(review/'netlist.xml',parts)
        if xml['differences'] or xml['missing'] or xml['unexpected']: raise ValueError(xml)
        save(review/'schematic-equivalence.json',xml)
        with (SCHEDULE/'mating-schedule.csv').open() as f:
            schedule=[r for r in csv.DictReader(f) if r['board_land'].startswith('MECH15.')]
        tabulate(review/'header-land-wire-assignments.csv',schedule)
        cmd(cli+['pcb','export','gerbers','--layers','F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts','-o',rel(fab)+'/',pcb])
        cmd(cli+['pcb','export','drill','--excellon-separate-th','--generate-report','--report-path',rel(review/'drill-report.txt'),'-o',rel(fab)+'/',pcb])
        cmd(cli+['pcb','export','pos','--format','csv','--units','mm','-o',rel(review/'placement.csv'),pcb])
        cmd(cli+['pcb','export','svg','--mode-single','--page-size-mode','2','--exclude-drawing-sheet','--layers','F.Fab,F.Silkscreen,Edge.Cuts','--sketch-pads-on-fab-layers','-o',rel(review/'assembly-top.svg'),pcb])
        for side,layers in [('front','F.Cu,F.Silkscreen,Edge.Cuts'),('back','B.Cu,B.Silkscreen,Edge.Cuts')]:
            cmd(cli+['pcb','export','svg','--mode-single','--page-size-mode','2','--exclude-drawing-sheet','--layers',layers,'-o',rel(review/(side+'.svg')),pcb])
        cmd(cli+['pcb','export','step','--board-only','--include-tracks','--include-pads','--cut-vias-in-body','-o',rel(review/'drilled-board.step'),pcb])
        cmd(cli+['pcb','render','--background','opaque','--width','1250','--height','900','--rotate','25,0,15','-o',rel(review/'junction-3d.png'),pcb])
        artifacts=validate_fabrication(fab,len(pins)+len(board['via_drills_mm']))
        save(review/'fabrication-validation.json',artifacts)
        with (review/'placement.csv').open() as f:
            placement=list(csv.DictReader(f))
        with (review/'junction-bom.csv').open() as f:
            assembly_bom=list(csv.DictReader(f))
        if not (review/'drilled-board.step').read_text().rstrip().endswith('END-ISO-10303-21;'): raise ValueError('incomplete STEP')
        summary=produce(board,out)
        board_id=board['board_material_mpn']
        sch_id=ET.parse(review/'netlist.xml').findtext("./components/comp[@ref='MECH15']/fields/field[@name='MPN']")
        procurement=read(out/'carrier/order-1.json')
        installed=procurement['installed_mass']['items']['MECH15']['mpn']
        ordered=procurement['procurement']['items'][installed]['mpn']
        check_assembly(assembly_bom,placement,board_id,sch_id,ordered)
        save(review/'assembly-reconciliation.json',dict(board_id=board_id,schematic_id=sch_id,ordered_id=ordered,
             bom_refs=[r['Reference'] for r in assembly_bom],placement_refs=[r['Ref'] for r in placement],
             integral_land_count=sum(key.startswith('MECH15.') for key in board['pads']),mount=summary['junction_mount']))
        material_figure(out,summary)
        decision_note(summary,out)
        # Keep the review ZIP editable with the exact used footprint data, without a global library dependency.
        for f in project_files: shutil.copy2(f,native/f.name)
        shutil.copy2(CAD.parent/'Rover.kicad_sym',native/'Rover.kicad_sym')
        library=native/'Rover.pretty'
        library.mkdir()
        for fn in ['Carrier_Wire_Lands_044','MountingHole_2.7mm_M2.5']:
            shutil.copy2(CAD.parent/'Rover.pretty'/(fn+'.kicad_mod'),library/(fn+'.kicad_mod'))
        stock=native/'Connector_Molex.pretty'
        stock.mkdir()
        fp=parts[0]['footprint'].split(':')[1]+'.kicad_mod'
        with (stock/fp).open('wb') as dest:
            cmd(base+['cat','/usr/share/kicad/footprints/Connector_Molex.pretty/'+fp],stdout=dest)
        (native/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "Rover")(type "KiCad")(uri "${KIPRJMOD}/Rover.kicad_sym")(options "")(descr "")))\n')
        (native/'fp-lib-table').write_text('(fp_lib_table (version 7) '+''.join('(lib (name "'+lib+'")(type "KiCad")(uri "${KIPRJMOD}/'+lib+'.pretty")(options "")(descr ""))' for lib in ['Rover','Connector_Molex'])+')\n')
        cmd(cli+['pcb','drc','--schematic-parity','--format','json','--exit-code-violations','-o',rel(review/'packaged-source-drc.json'),rel(native/(NAME+'.kicad_pcb'))])
        (out/'README.md').write_text(f"""# Junction manufacturing review

Source commit `{producer}`, KiCad 10.0.8. The fabrication folder contains seven X2 plots and separate plated/nonplated drill data. The board uses two 35 µm nominal copper layers, 1.6 mm stack, 94 × 66 mm finished outline, 2.7 mm mounting drills. The bottom legend has no drawn features. No paste stencil applies to these manually inserted through-hole parts. Confirm the offered finish and stack tolerances with the selected fabricator. No upload or order occurred.

The 13 Molex 43045-0400 headers face outward at the north and south edges. Identify each noninterchangeable electrical function by its printed J reference; mechanically identical plugs can be cross-mated. Pin one uses the stock keyed drawing, rear views mirror the mating face. Numbered wire lands follow groups of four, with 44 populated positions in total. The eight unused header cavities still require soldering their factory tails. The included assembly-top drawing shows actual body outlines and locating pegs. MECH15 is integral bare-board geometry, H1–H4 are drilled features, only the 13 headers are components to place. Four Würth 970120144 12 mm brass standoffs take eight Bossard 1422103 M2.5 × 6 mm screws. Each side provides 6 mm of thread depth. The 1.6 mm PCB side engages 4.4 mm, the 2 mm tray side 4.0 mm, and opposing tips clear by 3.6 mm. Confirm hole alignment, retention, enclosure height, mating clearance, strain relief and cable reach on hardware.

The native source and vendored footprint subset reopen independently. The official KiCad model set pinned at 706ebf838bc436fbfd8ff19ad9da44e89574bc11 lacks the selected right-angle header body. No supplier STEP was available. The 3D render and board-only STEP omit these thirteen bodies deliberately. Use actual 2D fabrication outlines for their plan view. The manufacturer's 10.29 mm mated height is an external constraint, with no validated enclosure fit. No other 3D files are needed to reproduce this board-only STEP.

Board-only review scope. Motor, pack, solar and reserve currents stay external. The raw pack thermistor retains its own wire-to-wire contact pair in both alternatives. Native RF coax and CSI ribbon stay external. The system schematic's custom power assemblies, battery charging permission, reserve deadline, stop interruption, thermal behavior and vehicle integration still require separate engineering and hardware qualification.
""")
        ref_files={str(p.relative_to(out)):p for d in [native,review,fab] for p in d.rglob('*') if p.is_file() and p.suffix not in ['.kicad_prl','.lck']}
        ref_files['README.md']=out/'README.md'
        archive(out/'junction-manufacturing-review.zip',ref_files)
        archive(out/'junction-fabrication.zip',{p.name:p for p in fab.iterdir() if p.is_file()})
    finally:
        manifest['ended']=stamp()
        manifest['outputs']={str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
        save(out/'manifest.json',manifest)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    run(parser.parse_args().out.resolve())

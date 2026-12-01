#!/usr/bin/env python3
"""One-time, source-backed import of the pre-registry crawler research history.

Refuses an existing nonempty registry. Later work uses the Research Workflow CLI.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = 'https://github.com/pwdel/autonomous-crawler-lab'
SITE = 'https://pwdel.github.io/autonomous-crawler-docs'
sys.path.insert(0, str(ROOT / 'tools/research-workflow/scripts'))
from model import load, validate, write_json
from research import commit_change


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def commit(ref):
    return git('rev-parse', ref).decode().strip()


def date(ref):
    return git('show', '-s', '--format=%cI', ref).decode().strip()


def snapshot(ref, path):
    return git('show', f'{ref}:{path}')


def files(ref, paths):
    return git('ls-tree', '-r', '--name-only', ref, '--', *paths).decode().splitlines()


def artifact(ref, path):
    return dict(repository=REPO, commit=commit(ref), path=path,
                sha256=hashlib.sha256(snapshot(ref, path)).hexdigest(), description=path)


def part(name, revision, product, manual):
    return dict(name=name, revision=revision, product_url=product, manual_url=manual)


REDCAT = part('Redcat Ascent-18 HS brushed candidate', 'Received model/revision unconfirmed',
    'https://www.redcatracing.com/products/redcat-ascent-18-crawler-1-18-rock-crawler',
    'https://images.amainhobbies.com/images/resources/RER43481/Manuals/1-RER4348_Ascent-18_4WD_RTR_Brushed_Rock_Crawler%20-%20Manual.pdf')
ESP = part('ESP32-S3-DEVKITC-1-N8R8', 'v1.1 header allocation; actual board unconfirmed',
    'https://www.digikey.com/en/products/detail/espressif-systems/ESP32-S3-DEVKITC-1-N8R8/15295894',
    'https://documentation.espressif.com/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html')
GNSS = part('SparkFun GPS-18037 / u-blox MAX-M10S', 'MAX-M10S datasheet UBX-20035208 R08; breakout revision unconfirmed',
    'https://www.sparkfun.com/sparkfun-gnss-receiver-breakout-max-m10s-qwiic.html',
    'https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf')
PI = part('Raspberry Pi secondary compute candidate', 'Zero/4B alternatives; no board selected',
    'https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/',
    'https://www.raspberrypi.com/documentation/computers/getting-started.html#power-supply')
SWITCH = part('TI TPS259470ARPWR candidate', 'TPS25947 family; actual suffix/behavior requires review',
    'https://www.digikey.com/en/products/detail/texas-instruments/TPS259470ARPWR/14123984',
    'https://www.ti.com/lit/ds/symlink/tps25947.pdf')
WATCHDOG = part('TI TPS3431SDRBR candidate', 'TPS3431; external implementation not validated',
    'https://www.ti.com/product/TPS3431', 'https://www.ti.com/lit/ds/symlink/tps3431.pdf')


STAGES = [
 dict(id='lab-foundation', title='Reproducible lab foundation', stage='requirements', ref='a7e62c3', kind='documentation',
      question='How should reproducible engineering inputs, experiments, tests and evidence be separated?',
      hypothesis='A versioned lab can preserve code, assumed inputs, tests and raw outcomes independently of the public website.',
      paths=['README.md'],
      outcome='Initialized the repository and reproducible-research plan. Runnable setup and executed evidence arrived in later commits; no physical capability was established.',
      procedure='git show a7e62c3:README.md',
      limitations='This foundation is repository infrastructure, not an executed hardware test.',
      failures='No discarded experiment run is inferred from repository initialization.', next='Read the executed suites before choosing the next physical measurement.'),
 dict(id='lab-mechanics-v1', title='V1 mechanics, traction and payload sensitivity', stage='simulation', ref='2246336', first='e1b4e2f', kind='simulation',
      question='How do grade, friction, roots and raised payload affect the assumed mini-crawler?',
      hypothesis='Reduced traction causes rollback; a raised center of mass increases side-slope overturning sensitivity.',
      paths=['notes/mechanics.md','results/mechanics','experiments/mechanics.py','tests/test_mechanics.py','results/run-manifest.json'],
      note='notes/mechanics.md', report='experiments/mechanics.html', parts=[REDCAT], packages=['mujoco','numpy','matplotlib'],
      outcome='Preserved 21 rigid-body cases: negative climb distances and high-tilt outcomes remain evidence, not successful vehicle trials.',
      procedure='.venv/bin/python -m experiments.mechanics; .venv/bin/python -m pytest tests/test_mechanics.py -q',
      limitations='Uncalibrated rigid cylinders, independent slide-spring suspension and assumed mass/torque; no soil deformation or stock steering model.',
      failures='Keep all rollback cases, including grade_30_mu_0.35, and both high-payload tilt >65 degree cases. Earlier settling artifact and its regression are described in the original note.',
      next='Measure chassis geometry, mass, center of mass, suspension response and wheel torque before calibration.'),
 dict(id='lab-drive-navigation-v1', title='V1 drive control, navigation and command freshness', stage='simulation', ref='2246336', first='e1b4e2f', kind='simulation',
      question='How do motor assumptions, GNSS noise, fix dropout and power removal affect the modeled crawler?',
      hypothesis='Idealized heading/odometry cannot remove GNSS error; removing drive energy need not stop downhill motion.',
      paths=['notes/drive-navigation.md','results/drive_navigation','experiments/drive_navigation.py','tests/test_drive_navigation.py','results/run-manifest.json'],
      note='notes/drive-navigation.md', report='experiments/drive-navigation.html', parts=[REDCAT,GNSS], packages=['scipy','numpy','matplotlib'],
      outcome='Seven drive traces, eight navigation traces, 60 seeded trials and watchdog bounds are retained, including low-traction and failed-stop outcomes.',
      procedure='.venv/bin/python -m experiments.drive_navigation; .venv/bin/python -m pytest tests/test_drive_navigation.py -q',
      limitations='Separate motor and bicycle models; ideal heading/odometry, instantaneous commanded stopping and illustrative per-axis GNSS noise. No firmware or measured radio link.',
      failures='Retain negative low-traction speed, continued kill_downhill motion and all seeds. The old gearbox-loss solver failure is documented with its limiting-case regression.',
      next='Bench-measure winding parameters, servo response, actual neutral/brake behavior and stop/rollback response.'),
 dict(id='lab-energy-compute-v1', title='V1 solar, battery, switched compute and deadlines', stage='simulation', ref='2246336', kind='simulation',
      question='What do assumed load, sunlight, reserve, Pi transitions and CPU schedules imply about mission endurance?',
      hypothesis='Finite battery reserve and transition overhead constrain useful compute duty; physical power-switch faults need explicit detection.',
      paths=['notes/energy-compute.md','configs/energy_compute.json','results/energy_compute','experiments/energy_compute.py','tests/test_energy_compute.py','results/run-manifest.json'],
      note='notes/energy-compute.md', report='experiments/energy-compute.html', parts=[ESP,PI], packages=['pvlib','numpy','matplotlib'],
      outcome='Preserved 45 PV points, 28 battery cases, eight Pi-cycle cases, seven supervisor scenarios, four CPU workloads and two offload cases.',
      procedure='.venv/bin/python -m experiments.energy_compute --output results/energy_compute; .venv/bin/python -m pytest tests/test_energy_compute.py -q',
      limitations='Synthetic irradiance and assumed load/capacity; no real panel, battery, Pi, ESP32 or switch was measured. Supervisor and energy policy are separate models.',
      failures='Retain reserve/unserved-load traces, boot/shutdown timeout, stale heartbeat, stuck switch and missed CPU deadlines. These failures constrain interpretation.',
      next='Measure pack usable capacity, current profiles, compute boot/shutdown energy and route irradiance.'),
 dict(id='lab-electrical-v1', title='V1 electrical rail, inrush and interlock simulations', stage='simulation', ref='a66a13d', first='2246336', kind='simulation',
      question='How do assumed supply impedance, inrush and protection/interlock logic affect the modeled rails?',
      hypothesis='Separating logic and compute supplies and controlling inrush reduces modeled disturbance, subject to unvalidated component/plant assumptions.',
      paths=['notes/electrical-pcb.md','results/electrical','circuits','experiments/electrical.py','tests/test_electrical.py','results/run-manifest.json'],
      note='notes/electrical-pcb.md', report='experiments/electrical-pcb.html', parts=[ESP,PI,SWITCH,WATCHDOG], packages=['numpy','matplotlib'], ngspice=True,
      outcome='Eight real ngspice transient runs and their console logs are preserved; generic circuits are not vendor-model or physical validation.',
      procedure='.venv/bin/python -m experiments.electrical; .venv/bin/python -m pytest tests/test_electrical.py -q',
      limitations='Assumed circuit models; no fabricated regulators, independent stop module, power latch or signal-isolation path has been validated.',
      failures='Retain shared-rail droop, fast-inrush disturbances, undervoltage and watchdog/interlock fault cases. No failed trace is omitted.',
      next='Bench-measure startup/stall/radio transients and validate independent interlocks on the actual components.'),
 dict(id='lab-carrier-layout-v1', title='V1 preliminary connector carrier layout', stage='layout', ref='a66a13d', first='2246336', kind='documentation',
      question='Can the proposed external module interfaces be represented in a routed, inspectable carrier?',
      hypothesis='A connector-only carrier can document interface allocation while active power and stop functions remain external.',
      paths=['notes/electrical-pcb.md','pcb'], note='notes/electrical-pcb.md', report='experiments/electrical-pcb.html',
      parts=[ESP,GNSS,PI,SWITCH,WATCHDOG], kicad=True,
      outcome='Preserved native KiCad board, nine footprints, 23 nets, routed copper, net/pin map, DRC and STEP evidence. This is preliminary CAD.',
      procedure='KICAD_CONFIG_HOME=/private/tmp/crawler-kicad-config .tools/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 pcb/build_carrier.py\n.venv/bin/python pcb/connectivity_visual.py\n.venv/bin/python pcb/render_carrier.py\n.tools/KiCad.app/Contents/MacOS/kicad-cli pcb drc -o pcb/drc-report.txt pcb/crawler-carrier.kicad_pcb',
      limitations='No assembled modules; no fabricated board; routing/DRC does not establish electrical safety, footprint compatibility or manufacturability.',
      failures='Keep console warnings and DRC report. GPIO38 was reserved and SCL moved to GPIO41 due to the selected DevKitC-1 v1.1 LED conflict.',
      next='Verify actual board revisions, connector pin maps and external watchdog/latch/isolation implementation before fabrication.'),
 dict(id='lab-mission-replay-v1', title='V1 connected motor-energy replay', stage='analysis', ref='2246336', kind='simulation',
      question='How does feeding recorded motor-energy traces into the battery ledger change the modeled mission?',
      hypothesis='A conserved ledger can connect recorded drive demand with compute duty and solar scenarios without claiming synchronized full-vehicle dynamics.',
      paths=['notes/mission.md','results/mission','experiments/mission.py','tests/test_mission.py','results/run-manifest.json'],
      note='notes/mission.md', report='experiments/mission.html', parts=[REDCAT,ESP,PI], packages=['numpy','matplotlib'],
      outcome='Preserved 12 motor-trace/Pi-duty/panel combinations with input trace hashes and conserved battery ledgers.',
      procedure='.venv/bin/python -m experiments.mission; .venv/bin/python -m pytest tests/test_mission.py -q',
      limitations='Replay couples motor-energy demand to a separate ledger, not every mechanical, radio and perception subsystem in one digital twin.',
      failures='Retain every scenario and reserve/exhaustion outcome; keep all source trace hashes and assumptions.',
      next='Replace assumed plant parameters with bench measurements before extending model coupling.'),
 dict(id='lab-recorded-replays-v1', title='V1 verified mechanics and navigation replay exports', stage='analysis', ref='6a97f54', kind='simulation',
      question='Can the browser consume exported states without inventing unrecorded physics or hiding failed cases?',
      hypothesis='Case-complete exports can reproduce every recorded sample while retaining timing offsets and physical interpretation boundaries.',
      paths=['notes/visual-replays.md','results/visuals','experiments/export_visuals.py','tests/test_visual_exports.py'],
      note='notes/visual-replays.md', report='visuals/', parts=[REDCAT], replay=True,
      outcome='Exported all 21 mechanics and eight navigation cases; exact sample comparisons use the recorded 1e-9 tolerance.',
      procedure='.venv/bin/python -m experiments.export_visuals; .venv/bin/python -m pytest tests/test_visual_exports.py -q',
      limitations='Browser interpolation does not rerun physics; native pose-time offsets remain. Navigation wheel/contact dynamics were not recorded.',
      failures='Rollback and high-tilt cases remain selectable. Export fidelity errors stop generation rather than relaxing the tolerance.',
      next='Keep source/output hashes and case coverage synchronized when deliberately producing a new replay stage.'),
 dict(id='lab-native-pcb-glb-v1', title='V1 native KiCad board GLB export', stage='layout', ref='6a97f54', kind='documentation',
      question='Can the actual routed bare-board geometry be exported as a self-contained, auditable GLB?',
      hypothesis='Native CAD export plus binary-geometry checks can establish file fidelity without inventing assembled components.',
      paths=['notes/pcb-3d.md','pcb/carrier.glb','pcb/glb-metadata.json','pcb/export-glb.log','pcb/export_glb.py','tests/test_pcb_glb.py','pcb/tool-version.txt'],
      note='notes/pcb-3d.md', report='visuals/?mode=pcb', parts=[ESP,GNSS], kicad=True,
      outcome='Preserved 3,197,876-byte GLB, 75,123 triangles and native 165 x 100 mm outline; no external buffers or assembled component meshes.',
      procedure='.venv/bin/python pcb/export_glb.py; .venv/bin/python -m pytest tests/test_pcb_glb.py -q',
      limitations='Bare connector carrier, not fabricated/assembled hardware. Geometry checks do not validate electronics.',
      failures='Retain the macOS source-file-attributes warning despite exporter exit zero; independent binary/geometry checks establish file integrity.',
      next='Preserve the original native GLB when adding viewer batching or future assembled models.'),
 dict(id='lab-static-renditions-v1', title='V1 static simulation and CAD renditions', stage='analysis', ref='cb2a484', kind='documentation',
      question='Can source-backed static views remain available when native/browser rendering is unavailable?',
      hypothesis='Headless renditions can show the exact selected case/frame/CAD mesh while disclosing their rendering limits.',
      paths=['results/visuals/posters','pcb/poster-metadata.json','pcb/carrier-3d.png','experiments/render_visual_posters.py','pcb/render_pcb_3d.py','tests/test_visual_posters.py','tests/test_pcb_poster.py'],
      report='visuals/', parts=[REDCAT,ESP], renderer=True,
      outcome='Preserved three recorded-state posters and a native-board rendition with source hashes, camera choices and image hashes.',
      procedure='.venv/bin/python -m experiments.render_visual_posters; .venv/bin/python pcb/render_pcb_3d.py',
      limitations='Scientific Matplotlib rendition, not a photograph or physically based renderer. Transparent-mask painter ordering has documented limitations.',
      failures='Native MuJoCo CGL attempt failed with invalid CoreGraphics connection; the documented headless Matplotlib fallback remains explicit.',
      next='Keep source case/frame, camera and renderer provenance attached to every published rendition.')
]

PLANNED = [
 ('measure-platform','Measure the actual platform and route','bench-test',['lab-mechanics-v1'],[REDCAT],
  'What measured geometry, mass, center of mass, payload and route clearance should replace model assumptions?',
  'Record instrument, calibration, units, uncertainty, exact chassis revision, terrain and repeat measurements; completion requires a traceable measured baseline.'),
 ('bench-drive-stop','Bench-measure drive, steering and stopping','bench-test',['lab-drive-navigation-v1','lab-electrical-v1'],[REDCAT,ESP],
  'What are actual servo dynamics, motor parameters, neutral/brake behavior and stop/rollback response?',
  'Use a controlled bench procedure with exact ESC/manual revision, current/position traces and fault cases; define quantitative limits before powered trials.'),
 ('measure-energy-solar','Measure pack, compute and solar energy','bench-test',['lab-energy-compute-v1','lab-mission-replay-v1'],[ESP,PI],
  'How do usable pack energy, compute transitions and measured shade differ from the assumed budgets?',
  'Record calibrated current/voltage/time traces, battery limits, tool versions and conditions; report uncertainty and reconcile the measured energy ledger.'),
 ('evaluate-perception','Build a rover-height image benchmark','research',['lab-foundation'],[],
  'Can independent route/session imagery support traversability and hazard evaluation?',
  'Version image provenance, labels, session-separated evaluation splits and inference environment; choose acceptance metrics before fitting a model.'),
 ('survey-wireless','Survey route radio and positioning behavior','field-test',['lab-drive-navigation-v1'],[ESP,GNSS],
  'Where do canopy, antenna placement and terrain interrupt Wi-Fi or positioning?',
  'Log exact radio/antenna revisions, surveyed checkpoints, firmware versions, timestamps, errors and dropouts; do not infer measured coverage from catalogs.'),
 ('supervised-route-trial','Plan a short supervised route experiment','field-test',['measure-platform','bench-drive-stop','measure-energy-solar','evaluate-perception','survey-wireless'],[],
  'Can a calibrated platform meet defined navigation and stop criteria on a controlled route?',
  'Prerequisites are measured plant parameters, reviewed stop behavior and explicit test boundaries; record all faults and compare results with preregistered criteria.')
]


def main():
    project, registry = load(ROOT)
    if registry['nodes']:
        raise SystemExit('Existing registry is nonempty; use new/amend/link instead of repeating the historical import.')
    project['repositories'] = [{'role':'lab','url':REPO}, {'role':'documentation','url':'https://github.com/pwdel/autonomous-crawler-docs'}]
    project['site_url'] = SITE + '/history/'
    write_json(ROOT/'research/project.json', project)
    manifest = json.loads(snapshot('2246336', 'results/run-manifest.json'))
    imported = []
    for spec in STAGES:
        ref = commit(spec['ref'])
        selected = files(ref, spec['paths'])
        node = dict(id=spec['id'], title=spec['title'], stage=spec['stage'], status='completed',
            evidence_kind=spec['kind'], created_at=date(spec.get('first',ref)), updated_at=date(ref),
            question=spec['question'], outcome=spec['outcome'], next_steps=spec['next'],
            notebook=f'research/notebooks/{spec["id"]}.md', parts=spec.get('parts',[]), software=[],
            sources=[dict(repository=REPO,commit=ref,path=spec.get('note',selected[0]))],
            artifacts=[artifact(ref,p) for p in selected],
            links=[dict(label='Published report or view',url=SITE+'/'+spec['report'])] if spec.get('report') else [],
            metadata_notes='Retrospective import. Dates identify first/current committed evidence, not inferred run times; within-commit ordering is unresolved. Parts are unvalidated candidates, not an assembled inventory.')
        if spec.get('packages'):
            node['software'].append(dict(name='Python', version=manifest['python'].split()[0], role='numerical runtime', evidence='results/run-manifest.json at '+commit('2246336')))
            for package in spec['packages'] + ['pytest']:
                node['software'].append(dict(name=package,version=manifest['dependencies'][package],role='numerical/test toolchain',evidence='results/run-manifest.json at '+commit('2246336')))
        if spec.get('ngspice'):
            node['software'].append(dict(name='ngspice',version='47',role='circuit transient solver',evidence='results/electrical/versions.txt at '+ref))
        if spec.get('kicad'):
            node['software'].append(dict(name='KiCad',version='10.0.8',role='layout/native CAD export',evidence='pcb/tool-version.txt and generation/export metadata at '+ref))
        if spec.get('replay'):
            version=json.loads(snapshot(ref,'results/visuals/manifest.json'))['provenance']['mujoco_version']
            node['software'].append(dict(name='MuJoCo',version=version,role='replay geometry/sample verification',evidence='results/visuals/manifest.json provenance at '+ref))
            node['metadata_notes'] += ' Export-interpreter version was not separately captured; no complete exporter-runtime claim is made.'
        if spec.get('renderer'):
            version=json.loads(snapshot(ref,'pcb/poster-metadata.json'))['renderer_version']
            node['software'].append(dict(name='Matplotlib',version=version,role='headless 3-D rendition',evidence='pcb/poster-metadata.json and poster manifests at '+ref))
        if not node['software']:
            node['metadata_notes'] += ' No execution environment was recorded for this repository-infrastructure stage.'
        original = next((p for p in selected if p.startswith('notes/')),None)
        observation = spec['outcome']
        if original:
            observation += '\n\n[Full original experimental report]('+REPO+'/blob/'+ref+'/'+original+')'
        notebook = f'''# {spec['title']}

## Question
{spec['question']}

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
{spec['hypothesis']}

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
{spec['procedure']}
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
{observation}

## Failures and exclusions
{spec['failures']}

## Interpretation
{spec['outcome']}
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
{spec['limitations']}

## Next steps
{spec['next']}
'''
        (ROOT/node['notebook']).write_text(notebook)
        imported.append(node)
    from research import now
    timestamp=now()
    for ident,title,stage,parents,parts,question,criteria in PLANNED:
        node=dict(id=ident,title=title,stage=stage,status='planned',evidence_kind='planned',created_at=timestamp,updated_at=timestamp,
            question=question,outcome='Planned physical/data-collection work; no execution claimed.',next_steps=criteria,
            notebook=f'research/notebooks/{ident}.md',parts=parts,software=[],sources=[],artifacts=[],links=[],
            metadata_notes='Tool/instrument versions and actual hardware revisions must be captured when selected. Referenced parts are candidates; no physical build is claimed.')
        (ROOT/node['notebook']).write_text(f'''# {title}

## Question
{question}

## Hypothesis
To be specified before execution after the actual platform and measurement method are known.

## Inputs and assumptions
Use the linked prior stages as hypotheses. Capture measured inputs with units and uncertainty.

## Procedure
{criteria}

## Observations and raw results
Not executed. No physical or benchmark result is claimed.

## Failures and exclusions
Not executed. Preserve all future raw trials and explain exclusions.

## Interpretation
This is a registered next research stage, not an established capability.

## Limitations
Tools, numerical acceptance thresholds and the actual hardware revision remain to be specified before execution.

## Next steps
{criteria}
''')
        imported.append(node)
    edges=[]
    def edge(a,b,reason,relation='informs'):
        edges.append({'from':a,'to':b,'relation':relation,'rationale':reason})
    for ident in ['lab-mechanics-v1','lab-drive-navigation-v1','lab-energy-compute-v1','lab-electrical-v1','lab-carrier-layout-v1']:
        edge('lab-foundation',ident,'The separate executable lab provides reproducible inputs, tests and raw evidence.')
    for ident in ['lab-drive-navigation-v1','lab-energy-compute-v1']:
        edge(ident,'lab-mission-replay-v1','The replay explicitly consumes the recorded motor-demand assumptions or energy-ledger model.','prerequisite_for')
    for ident in ['lab-mechanics-v1','lab-drive-navigation-v1']:
        edge(ident,'lab-recorded-replays-v1','Native recorded states and raw traces are exported and checked without replacing the source experiment.','prerequisite_for')
    edge('lab-carrier-layout-v1','lab-native-pcb-glb-v1','The native carrier board is the geometry source for GLB export.','prerequisite_for')
    edge('lab-recorded-replays-v1','lab-static-renditions-v1','Renditions identify their recorded case, frame and source hashes.','prerequisite_for')
    edge('lab-native-pcb-glb-v1','lab-static-renditions-v1','The board rendition uses the actual GLB geometry.','prerequisite_for')
    for ident,title,stage,parents,parts,question,criteria in PLANNED:
        for parent in parents:
            edge(parent,ident,'The planned measurement addresses assumptions or evidence gaps in this earlier stage.','prerequisite_for')
    registry.update(nodes=imported,edges=edges)
    validate(ROOT,project,registry)
    commit_change(ROOT,registry,'historical-import',{'source_snapshots':sorted({n['sources'][0]['commit'] for n in imported if n['sources']}),'node_ids':[n['id'] for n in imported], 'method':'git objects, recorded manifests and original notes; retrospective hypotheses explicitly labeled'})
    source_map={}
    for spec in STAGES:
        for p in files('HEAD',spec['paths']):
            if p.endswith('.py') or p.startswith('notes/'):
                source_map.setdefault(p,[]).append(spec['id'])
    # Modules and notes with no direct numerical role still have explicit ownership.
    for p in files('HEAD',['experiments','notes','pcb']):
        if (p.startswith('experiments/') and p.endswith('.py')) or (p.startswith('notes/') and p.endswith('.md')) or (p.startswith('pcb/') and p.endswith('.py')):
            source_map.setdefault(p,['lab-foundation'])
    write_json(ROOT/'research/source-map.json',{'schema_version':1,'sources':source_map})
    print(f'Imported {len(imported)} stages and {len(edges)} directed relationships')


if __name__=='__main__':
    main()

"""Execute exact committed system descriptors after the registered input freeze."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import traceback

from experiments.packaging_cad import committed_snapshot, require_fresh_output

ROOT=Path(__file__).resolve().parents[1]


def dump(path, data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def preflight(root, protocol_path):
    root=Path(root).resolve()
    protocol_path=Path(protocol_path).resolve()
    config=json.loads(protocol_path.read_text()).get('system_execution',{})
    if config.get('status')!='frozen':
        raise ValueError('System execution requires a frozen protocol')
    relative=protocol_path.relative_to(root).as_posix()
    paths=config['commit_required_paths']
    if len(paths)!=len(set(paths)) or paths.count(relative)!=1:
        raise ValueError('Protocol and inputs must be included exactly once')
    if any(Path(p).is_absolute() or '..' in Path(p).parts for p in paths):
        raise ValueError('Inputs must be repository-relative paths')
    snapshot=committed_snapshot(root,paths)
    registry=json.loads((root/'research/registry.json').read_text())
    nodes=[n for n in registry['nodes'] if n['id']==config['stage_id']]
    if len(nodes)!=1 or nodes[0]['status']!='planned':
        raise ValueError('Stage must be registered as planned before execution')
    frozen=config['source_inputs']
    if len(frozen)!=len({r['path'] for r in frozen}) or {r['path'] for r in frozen}!=set(paths)-{relative}:
        raise ValueError('Frozen digests must cover every non-protocol input exactly once')
    actual={r['path']:r['sha256'] for r in snapshot['inputs']}
    if any(actual[r['path']]!=r['sha256'] for r in frozen):
        raise ValueError('Frozen input digest mismatch')
    placement=config['placement_freeze_path']
    if placement not in paths:raise ValueError('Frozen design dependency absent from committed inputs')
    design=json.loads((root/placement).read_text())
    if design['stage']!=config['stage_id']:raise ValueError('Frozen design stage differs from protocol')
    if design['cases']!=config['cases']:raise ValueError('Frozen design cases differ from protocol')
    if set(design['source_paths'])-set(paths):raise ValueError('Frozen design dependency absent from committed inputs')
    return config,snapshot,design


def run(output, protocol_path=ROOT/'configs/mechanical-r2/protocol.json'):
    output=Path(output)
    require_fresh_output(output)
    config,snapshot,design=preflight(ROOT,protocol_path)
    if output.name!=config['run_id']:
        raise ValueError('Output directory must have the frozen run ID')
    tools={'python':platform.python_version(),**{name:importlib.metadata.version(name)
            for name in ['build123d','cadquery-ocp-novtk']}}
    if tools!=config['expected_tools']:raise RuntimeError(f'Frozen native runtime mismatch: {tools}')
    from experiments import mechanical_r2_study as study
    manifest=dict(stage_id=config['stage_id'],run_id=config['run_id'],cases=config['cases'],
                  source_repository='https://github.com/pwdel/autonomous-crawler-lab',
                  source_commit=snapshot['commit'],inputs=snapshot['inputs'],tools=tools,
                  started_at=datetime.now(timezone.utc).isoformat(),seed=None,
                  units={'length':'mm','volume':'mm3','central_volume_inertia':'mm5'},
                  scope='Native modeled assembly and wired service screens; no physical qualification')
    # The exporter requires a fresh target. Preserve a start record separately
    # so even a runner interruption before export retains the producing inputs.
    log=ROOT/'.tools/mechanical-r2-runner'
    log.mkdir(parents=True,exist_ok=True)
    dump(log/(config['run_id']+'-start.json'),manifest)
    audits={}
    try:
        audits['descriptor']=study.runtime_coverage(ROOT,design,design['inventory'],design['instances'])
        if not audits['descriptor']['pass']:raise RuntimeError('Independent descriptor coverage failed')
        result=study.build_system(design)
        audits['native']=study.runtime_coverage(ROOT,design,design['inventory'],result['shapes'])
        if not audits['native']['pass']:raise RuntimeError('Independent native coverage failed')
        report=study.export_system(result,output)
        manifest.update(status='executed',selected_static_pass=report['selected_static_pass'],
                        wired_service_pass=report['wired_service_pass'],fitted_screen_pass=report['fitted_screen_pass'])
        print(json.dumps({k:manifest[k] for k in ('stage_id','source_commit','selected_static_pass','wired_service_pass')}))
    except Exception:
        output.mkdir(parents=True,exist_ok=True)
        manifest['status']='execution_failed'
        dump(output/'execution-failure.json',{'traceback':traceback.format_exc()})
        raise
    finally:
        output.mkdir(parents=True,exist_ok=True)
        dump(output/'runtime-coverage.json',audits)
        dump(output/'runtime.json',{k:v for k,v in manifest.items() if k not in ('outputs',)})
        manifest['finished_at']=datetime.now(timezone.utc).isoformat()
        manifest['outputs']=[{'path':p.relative_to(output).as_posix(),
                              'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
                             for p in sorted(output.rglob('*')) if p.is_file()]
        dump(output/'manifest.json',manifest)


if __name__=='__main__':
    if len(sys.argv) not in (2,3):
        raise SystemExit('Usage: python -m experiments.mechanical_r2_system_run NEW_OUTPUT_DIRECTORY [PROTOCOL_PATH]')
    run(Path(sys.argv[1]),*map(Path,sys.argv[2:]))

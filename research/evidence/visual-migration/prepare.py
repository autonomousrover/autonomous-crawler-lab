#!/usr/bin/env python3
"""Prepare audited additive visual patches; never write the shared registry."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

DOCS_URL = 'https://github.com/pwdel/autonomous-crawler-docs'
LAB_URL = 'https://github.com/pwdel/autonomous-crawler-lab'
CAPTURE_COMMIT = '4da4021af2c37f4e60123502a2adc484d91949fc'
EXP_SOURCE = '039ff33f4b1b863f8f23230fd1efb445a5044960'
EXP_ARCHIVE = '4aabe8fd8cfa8767f090505f7bb5ad6589a14e14'
CAPTURE_DIR = 'results/visual-captures-20261202'
SPECS = [
    ('lab-mechanics-v1', 'mechanics', ['results/mechanics/mechanics.png'],
     ['results/mechanics/summary.json'],
     'Rigid-body traction and payload sensitivity: travel (m), slope and world tilt (degrees); uncalibrated model, no physical vehicle validation.'),
    ('lab-drive-navigation-v1', 'drive-navigation', ['results/drive_navigation/drive-navigation.png'],
     ['results/drive_navigation/summary.json', 'results/drive_navigation/nav_sigma_0.5_drop_True.csv'],
     'Recorded motor/navigation model sensitivity with speed/current and path-error units on the axes; no measured motor, GNSS, network or braking performance.'),
    ('lab-energy-compute-v1', 'energy-compute',
     ['results/energy_compute/battery_runtime.png', 'results/energy_compute/cpu_deadlines.png',
      'results/energy_compute/solar_and_pi_cycles.png', 'results/energy_compute/supervisor_states.png'],
     ['results/energy_compute/summary.json', 'results/energy_compute/inputs.json'],
     'Historical assumed battery/compute/PV/supervisor model: plotted units and case labels identify each sensitivity; no measured power or hardware qualification.'),
    ('lab-electrical-v1', 'electrical', ['results/electrical/electrical-transients.png'],
     ['results/electrical/summary.json', 'results/electrical/rails_shared.dat', 'results/electrical/inrush_fast_large.dat'],
     'ngspice behavioral rail, inrush and interlock traces in volts/amperes versus milliseconds; assumed circuits, no measured hardware or validated protection design.'),
    ('lab-mission-replay-v1', 'mission', ['results/mission/mission.png'],
     ['results/mission/summary.json', 'results/mission/mild_pi_0.1_panel_0.0.csv'],
     'Recorded motor-energy replay and assumed compute/PV battery ledger, with time and SOC/energy units on axes; not a synchronized vehicle simulation or measured mission.'),
    ('lab-recorded-replays-v1', 'recorded-replays', [],
     ['results/visuals/manifest.json', 'results/visuals/mechanics/root_0.02.json'],
     'Later static poster of historical recorded root_0.02 native poses: pose 1.600 s, CSV label 1.602 s and world tilt 1.7 degrees. Not a new physics run or functioning interactive viewer.'),
]
INSPECTION = {
    'mechanics': 'Inspected: readable report, geometry poster, numerical table and historical sensitivity figure.',
    'drive-navigation': 'Inspected: report and navigation poster visible; sensitivity image is broken in this actual capture and a Markdown sensitivity table is rendered inline. Separate pinned original figure is supplied.',
    'energy-compute': 'Inspected: long-form assumptions, results tables and all four experiment plots are visible.',
    'electrical': 'Inspected: assumptions, transient results and transient plot are visible; PCB poster/carrier images are absent from the capture despite source references. Screenshot is not PCB assembly evidence.',
    'mission': 'Inspected: method, numerical table and limitations are visible; the mission plot is absent from this actual capture despite the source reference. Separate pinned original plot is supplied.',
    'recorded-replays': 'Inspected: a standalone static crawler poster with time/tilt labels; no interactive viewer controls or playback were captured.',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':')).encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


class GitObjects:
    """Cache immutable reads and bound any individual Git read."""
    def __init__(self, root):
        self.root = root
        self.cache = {}

    def read(self, commit, path):
        key = (commit, path)
        if key not in self.cache:
            if not re.fullmatch('[0-9a-f]{40}', commit) or '\n' in path:
                raise ValueError('unsafe Git object reference')
            self.cache[key] = subprocess.check_output(['git', 'show', f'{commit}:{path}'],
                cwd=self.root, timeout=30)
        return self.cache[key]

    def close(self):
        pass


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if (tag in ('img', 'script', 'link', 'source', 'video') and
                    key in ('src', 'href', 'poster')):
                self.urls.append(value)


def source_assets(git, commit, path):
    """Audit page dependencies, including CSS-local fonts/images, without fetching."""
    found, pending = {}, [path]
    while pending:
        current = pending.pop()
        if current in found:
            continue
        data = git.read(commit, current)
        found[current] = {'path': current, 'sha256': digest(data), 'bytes': len(data)}
        urls = []
        if current.endswith('.html'):
            parser = Assets()
            parser.feed(data.decode())
            urls = parser.urls
        elif current.endswith('.css'):
            urls = re.findall(r'url\([\s\'\"]*([^\)\s\'\"]+)', data.decode())
        for value in urls:
            parsed = urlsplit(value)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            relative = unquote(parsed.path)
            target = posixpath.normpath(posixpath.join(posixpath.dirname(current), relative))
            if target.startswith('../') or target.startswith('/'):
                raise ValueError('escaping source asset: ' + value)
            pending.append(target)
    return list(sorted(found.values(), key=lambda a: a['path']))


def prepare(root, docs, plugin):
    registry_path = root / 'research/registry.json'
    before = registry_path.read_bytes()
    registry = json.loads(before)
    candidate = copy.deepcopy(registry)
    by_id = {node['id']: node for node in candidate['nodes']}
    original = {node['id']: node for node in registry['nodes']}
    project = json.loads((root / 'research/project.json').read_text())
    destination = root / 'research/evidence/visual-migration'
    git_docs, git_lab = GitObjects(docs), GitObjects(root)
    repos = {DOCS_URL: git_docs, LAB_URL: git_lab}
    audited = []
    patches, reports = {}, []
    capture_manifest_path = CAPTURE_DIR + '/capture-records.json'
    captures = {r['name']: r for r in json.loads((root / capture_manifest_path).read_text())}

    def artifact(node, path, description, commit=None, repository=DOCS_URL):
        data = repos[repository].read(commit, path) if commit else (root / path).read_bytes()
        item = {'path': path, 'sha256': digest(data), 'description': description}
        if commit:
            item.update(repository=repository, commit=commit)
        matching = [a for a in node['artifacts'] if a['path'] == path]
        if matching and matching[0] != item:
            raise ValueError('artifact path already has different provenance: ' + path)
        if not matching:
            node['artifacts'].append(item)
        return path

    try:
        selected = [s[0] for s in SPECS] + ['controller-command-replay-001']
        for ident in selected:
            print('Auditing original evidence: ' + ident, file=sys.stderr, flush=True)
            for existing in original[ident]['artifacts']:
                data = (repos[existing['repository']].read(existing['commit'], existing['path'])
                        if 'repository' in existing else (root / existing['path']).read_bytes())
                if digest(data) != existing['sha256']:
                    raise ValueError(f'original evidence hash mismatch: {ident} {existing["path"]}')
                audited.append({'id': ident, 'path': existing['path'], 'sha256': existing['sha256'],
                                'commit': existing.get('commit'), 'repository': existing.get('repository', LAB_URL)})
        for ident, name, figures, raw, caption in SPECS:
            print('Preparing visual patch: ' + ident, file=sys.stderr, flush=True)
            node = by_id[ident]
            record = captures[name]
            dependencies = source_assets(git_docs, CAPTURE_COMMIT, record['path'])
            capture_source = artifact(node, record['path'], 'Exact later source displayed for the browser capture', CAPTURE_COMMIT)
            manifest = artifact(node, capture_manifest_path, 'Actual browser capture timestamps and source paths; captured later than the historical runs')
            if name == 'recorded-replays':
                figures = [capture_source]
                provenance = artifact(node, 'visuals/provenance.json', 'Later static rendition provenance; original replay is not rerun', CAPTURE_COMMIT)
                raw = raw + [provenance]
                poster = json.loads(git_docs.read(CAPTURE_COMMIT, 'visuals/provenance.json'))['static_renders']['simulation']['posters']['crawler']
                if poster['image_sha256'] != digest(git_docs.read(CAPTURE_COMMIT, record['path'])):
                    raise ValueError('poster provenance image hash mismatch')
            screen = artifact(node, CAPTURE_DIR + '/' + name + '.jpg', 'Actual later browser screenshot. ' + INSPECTION[name])
            node['visuals'] = [{'kind': 'figure', 'artifact': figure,
                'alt': caption, 'caption': caption, 'raw_artifacts': raw} for figure in figures]
            context = ('Later committed report/poster appearance, not a new execution or hardware measurement. '
                       + INSPECTION[name])
            node['visuals'].append({'kind': 'screenshot', 'artifact': screen,
                'alt': 'Actual browser capture of ' + record['path'],
                'caption': context, 'raw_artifacts': list(dict.fromkeys(raw + [manifest, capture_source])),
                'capture': {'source': {'repository': DOCS_URL, 'commit': CAPTURE_COMMIT, 'path': record['path']},
                    'captured_at': record['captured_at'], 'method': 'browser-screenshot',
                    'tool': {'name': 'Codex CUA browser screenshot API', 'version': None,
                             'unknown_reason': 'Capture tool does not expose browser engine/API version'},
                    'context': context}})
            node['metadata_notes'] += ' Visual backfill: later browser capture and figure presentation retain original historical tool versions and artifact hashes. ' + INSPECTION[name]
            reports.append({'id': ident, 'capture_name': name, 'source_commit': CAPTURE_COMMIT,
                'source_path': record['path'], 'captured_at': record['captured_at'],
                'inspection': INSPECTION[name], 'source_and_assets': dependencies})

        ident = 'controller-command-replay-001'
        node = by_id[ident]
        old_manifest = json.loads(git_docs.read(EXP_ARCHIVE, 'review/screenshots/capture-manifest.json'))
        if old_manifest['source_commit'] != EXP_SOURCE:
            raise ValueError('archived EXP-001 capture manifest source changed')
        manifest = artifact(node, 'review/screenshots/capture-manifest.json', 'Archived actual screenshot manifest; source and screenshot hashes verified', EXP_ARCHIVE)
        render_manifest = artifact(node, 'controller/assets/results/render-manifest.json',
            'Later render environment and exact input/output hashes; separate from the original Node replay', EXP_SOURCE)
        rendering = json.loads(git_docs.read(EXP_SOURCE, render_manifest))
        original_raw = {a['path']: a['sha256'] for a in original[ident]['artifacts']}
        for entry in rendering['origin']['files'].values():
            if entry['sha256'] != original_raw[entry['source_path']]:
                raise ValueError('EXP-001 later rendering input does not match the original replay')
            if digest(git_lab.read(rendering['origin']['commit'], entry['source_path'])) != entry['sha256']:
                raise ValueError('EXP-001 render origin Git object hash mismatch')
        node['visuals'] = []
        for record in old_manifest['screenshots']:
            if record['category'] != 'Recorded EXP-001 trace':
                continue
            figure = artifact(node, record['source_path'], 'Later visualization of preserved EXP-001 host event rows: ' + record['label'], EXP_SOURCE)
            screen = artifact(node, 'review/screenshots/' + record['file'], 'Actual archived CUA browser screenshot: ' + record['label'], EXP_ARCHIVE)
            if (digest(git_docs.read(EXP_SOURCE, figure)) != record['source_sha256'] or
                    record['source_sha256'] != rendering['output_sha256'][Path(figure).name] or
                    digest(git_docs.read(EXP_ARCHIVE, screen)) != record['screenshot_sha256']):
                raise ValueError('archived EXP-001 capture/source hash mismatch')
            raw = ['results/controller_protocol/events.csv', 'results/controller_protocol/summary.json', render_manifest]
            caption = ('Recorded EXP-001 ' + record['label'] + ' host command-state trace; simulated time (ms), requested ESC pulse (microseconds), permit and state. No firmware, Wi-Fi, measured braking or physical stop validation.')
            node['visuals'].append({'kind': 'figure', 'artifact': figure, 'alt': caption,
                                    'caption': caption, 'raw_artifacts': raw})
            context = ('Actual later browser capture of the committed SVG, not a new host replay or hardware measurement. '
                       'captured_at is the archive capture-batch timestamp; per-image timestamps are not recorded.')
            node['visuals'].append({'kind': 'screenshot', 'artifact': screen,
                'alt': 'Actual archived browser capture of EXP-001 ' + record['label'],
                'caption': context, 'raw_artifacts': raw + [manifest, figure],
                'capture': {'source': {'repository': DOCS_URL, 'commit': EXP_SOURCE, 'path': figure},
                    'captured_at': old_manifest['captured_at'], 'method': 'browser-screenshot',
                    'tool': {'name': old_manifest['capture_tool'], 'version': None,
                             'unknown_reason': old_manifest['browser_engine_version']}, 'context': context}})
        node['metadata_notes'] += ' Visual backfill: eight later committed SVGs and actual archived screenshots document the original 466 host-event rows. Original Node.js 26.13.1 runtime, source commits and raw hashes are unchanged. Capture timestamps identify the later archive batch, not original execution.'
        reports.append({'id': ident, 'source_commit': EXP_SOURCE, 'screenshot_archive_commit': EXP_ARCHIVE,
                        'capture_manifest': manifest, 'visual_pairs': len(node['visuals']) // 2,
                        'source_and_assets': source_assets(git_docs, EXP_SOURCE, 'controller/results.html')})

        for ident in selected:
            node, old = by_id[ident], original[ident]
            assert node['artifacts'][:len(old['artifacts'])] == old['artifacts']
            assert node['software'] == old['software'] and node['sources'] == old['sources']
            patches[ident] = {key: node[key] for key in ('artifacts', 'visuals', 'metadata_notes')}

        sys.path.insert(0, str(plugin / 'scripts'))
        from model import validate
        from render import stage_page
        candidate_project = copy.deepcopy(project)
        candidate_project['visual_policy'] = {'schema_version': 1,
            'legacy_ids': [n['id'] for n in candidate['nodes']], 'required_ids': selected}
        validate(root, candidate_project, candidate)
        with tempfile.TemporaryDirectory(prefix='visual-migration-render-') as temporary:
            output = Path(temporary)
            for ident in selected:
                rendered = stage_page(root, by_id[ident], candidate, output)
                assert '<figure>' in rendered and '<img ' in rendered and 'Capture provenance:' in rendered
        current_nodes = {n['id']: n for n in json.loads(registry_path.read_bytes())['nodes']}
        if any(current_nodes.get(ident) != original[ident] for ident in selected):
            raise ValueError('a selected registry node changed during preparation; regenerate patches')
        for ident, patch in patches.items():
            write(destination / 'patches' / (ident + '.json'), patch)
        manifest = {'schema_version': 1, 'prepared_at': datetime.now(timezone.utc).isoformat(),
            'scope': 'Proposed additive legacy visual backfill; registry was not written or amended',
            'registry_input_sha256': digest(before), 'original_artifacts_verified': len(audited),
            'original_artifact_audit': audited, 'source_capture_audit': reports,
            'validation': {'schema_and_visual_gate': 'passed for all seven selected IDs in memory',
                           'actual_stage_renderer': 'seven stage pages generated in a temporary directory'},
            'application_order': selected,
            'amend_commands': [['python3', 'tools/research-workflow/scripts/research.py', '--root', '.',
                'amend', '--id', ident, '--patch',
                'research/evidence/visual-migration/patches/' + ident + '.json'] for ident in selected],
            'patches': [{'id': ident, 'path': 'research/evidence/visual-migration/patches/' + ident + '.json',
                'sha256': digest((destination / 'patches' / (ident + '.json')).read_bytes()),
                'original_node_sha256': digest(canonical(original[ident]))} for ident in selected],
            'integration': ['Verify each original_node_sha256 before amending to avoid stale array replacement.',
                'Backfill all seven IDs under their legacy exemptions using normal amend --patch.',
                'Only after all amendments validate should required_ids activate the seven records.',
                'Source captures document later appearance; preserve original software/source/artifact entries.',
                'Register the documentation checkout for check_research.py with --source-repo ' + DOCS_URL + '=' + str(docs)]}
        write(destination / 'migration-manifest.json', manifest)
        print(json.dumps({'patches': len(patches), 'original_artifacts_verified': len(audited),
                          'manifest': str(destination / 'migration-manifest.json')}, sort_keys=True))
    finally:
        git_docs.close()
        git_lab.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--docs', type=Path)
    parser.add_argument('--plugin', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    prepare(root, (args.docs or root.parent / 'autonomous-crawler').resolve(),
            (args.plugin or root.parent / '_tools/vehicle-research-plugins/plugins/research-workflow').resolve())

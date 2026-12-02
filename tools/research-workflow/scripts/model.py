"""Research registry contract. All paths are relative to an explicit project root."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
from datetime import datetime
from urllib.parse import unquote, urlsplit

STAGES = ('concept', 'requirements', 'research', 'design', 'simulation', 'layout',
          'fabrication', 'bench-test', 'field-test', 'analysis', 'decision')
STATUSES = ('planned', 'running', 'completed', 'failed', 'superseded')
KINDS = ('planned', 'documentation', 'simulation', 'bench', 'field')
RELATIONS = ('informs', 'prerequisite_for', 'validates', 'refutes', 'superseded_by')
SECTIONS = ('Question', 'Hypothesis', 'Inputs and assumptions', 'Procedure',
            'Observations and raw results', 'Failures and exclusions',
            'Interpretation', 'Limitations', 'Next steps')
ID = re.compile(r'^[a-z][a-z0-9-]{0,79}$')
LINK = re.compile(r'!?\[[^\]]*\]\(([^\s)]+)(?:\s+"[^"]*")?\)')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
    atomic_bytes(path, (json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))


def atomic_bytes(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.research-', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def within(root, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError(f'invalid relative path: {value!r}')
    target = (root / value).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f'path escapes project root: {value}')
    return target


def web_url(value):
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    return parsed.scheme in ('https', 'http') and bool(parsed.netloc) and not parsed.username


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_source(source, ident):
    if not isinstance(source, dict) or not web_url(source.get('repository')) or not source.get('path'):
        raise ValueError(f'{ident}: source repository URL and path required')
    if not re.fullmatch(r'[0-9a-f]{40}', source.get('commit', '')):
        raise ValueError(f'{ident}: source commit must be a full 40-character SHA')
    if not re.fullmatch(r'[A-Za-z0-9_./-]+', source['path']) or '..' in Path(source['path']).parts or source['path'].startswith('/'):
        raise ValueError(f'{ident}: unsafe source path')


def source_url(source):
    return source['repository'].removesuffix('.git').rstrip('/') + '/blob/' + source['commit'] + '/' + source['path']


def raw_url(artifact):
    """Direct immutable image bytes, rather than a repository HTML viewer."""
    repository = artifact['repository'].removesuffix('.git').rstrip('/')
    parsed = urlsplit(repository)
    if parsed.netloc == 'github.com':
        return 'https://raw.githubusercontent.com' + parsed.path + '/' + artifact['commit'] + '/' + artifact['path']
    if parsed.netloc == 'gitlab.com':
        return repository + '/-/raw/' + artifact['commit'] + '/' + artifact['path']
    raise ValueError('remote visuals require a GitHub/GitLab repository or a local artifact')


def visual_policy(project, nodes):
    if 'visual_policy' not in project:
        return None
    policy = project['visual_policy']
    if not isinstance(policy, dict) or policy.get('schema_version') != 1:
        raise ValueError('visual_policy requires schema_version 1')
    for key in ('legacy_ids', 'required_ids'):
        ids = policy.get(key)
        if (not isinstance(ids, list) or any(not isinstance(i, str) or not ID.fullmatch(i) for i in ids)
                or len(ids) != len(set(ids))):
            raise ValueError(f'visual_policy {key} must be a unique array of IDs')
    if set(policy['legacy_ids']) - {n.get('id') for n in nodes}:
        raise ValueError('visual_policy legacy_ids must identify existing records')
    return policy


def visual_required(policy, node):
    return bool(policy is not None and
                (node['id'] not in policy['legacy_ids'] or node['id'] in policy['required_ids']))


def visual_gaps(node):
    if (node['status'] not in ('completed', 'failed', 'superseded') or
            node['evidence_kind'] not in ('simulation', 'bench', 'field')):
        return []
    kinds = {v['kind'] for v in node.get('visuals', [])}
    return [kind for kind in ('figure', 'screenshot') if kind not in kinds]


def validate_visuals(root, node, policy, enforce_policy):
    ident = node['id']
    visuals = node.get('visuals', [])
    if not isinstance(visuals, list):
        raise ValueError(f'{ident}: visuals must be an array')
    artifacts = {}
    for artifact in node['artifacts']:
        artifacts.setdefault(artifact['path'], []).append(artifact)

    def reference(path, image=False, screenshot=False):
        matches = artifacts.get(path, []) if isinstance(path, str) else []
        if len(matches) != 1:
            raise ValueError(f'{ident}: visual must reference one hashed artifact: {path}')
        artifact = matches[0]
        if image:
            extension = Path(path).suffix.lower()
            if extension not in (('.png', '.jpg', '.jpeg', '.webp') if screenshot else
                                 ('.png', '.jpg', '.jpeg', '.webp', '.svg')):
                raise ValueError(f'{ident}: visual image format unsupported: {path}')
        if 'repository' in artifact:
            if image:
                raw_url(artifact)
        elif image and screenshot:
            data = within(root, path).read_bytes()
            if not (data.startswith(b'\x89PNG\r\n\x1a\n') or data.startswith(b'\xff\xd8\xff') or
                    (data.startswith(b'RIFF') and data[8:12] == b'WEBP')):
                raise ValueError(f'{ident}: screenshot must contain actual raster image bytes')

    for visual in visuals:
        if not isinstance(visual, dict) or visual.get('kind') not in ('diagram', 'figure', 'screenshot'):
            raise ValueError(f'{ident}: visual kind must be diagram, figure or screenshot')
        for key in ('alt', 'caption'):
            if not isinstance(visual.get(key), str) or not visual[key].strip():
                raise ValueError(f'{ident}: visual {key} must be a nonempty string')
        if (node['status'] == 'planned' or node['evidence_kind'] == 'planned') and visual['kind'] != 'diagram':
            raise ValueError(f'{ident}: planned work permits diagrams only; no result visuals')
        reference(visual.get('artifact'), image=True, screenshot=visual['kind'] == 'screenshot')
        raw = visual.get('raw_artifacts', [])
        if not isinstance(raw, list) or (visual['kind'] in ('figure', 'screenshot') and not raw):
            raise ValueError(f'{ident}: result visual requires raw_artifacts array')
        for path in raw:
            if path == visual['artifact']:
                raise ValueError(f'{ident}: visual raw evidence must differ from its image')
            reference(path)
        if visual['kind'] == 'screenshot':
            capture = visual.get('capture')
            if not isinstance(capture, dict):
                raise ValueError(f'{ident}: screenshot capture provenance required')
            validate_source(capture.get('source'), ident)
            if not isinstance(capture.get('captured_at'), str):
                raise ValueError(f'{ident}: capture timestamp required')
            stamp(capture['captured_at'])
            for key in ('method', 'context'):
                if not isinstance(capture.get(key), str) or not capture[key].strip():
                    raise ValueError(f'{ident}: capture {key} required')
            if capture['method'] not in ('browser-screenshot', 'desktop-screenshot', 'application-screenshot'):
                raise ValueError(f'{ident}: capture method must identify an actual screenshot')
            tool = capture.get('tool')
            if not isinstance(tool, dict) or not isinstance(tool.get('name'), str) or not tool['name'].strip():
                raise ValueError(f'{ident}: capture tool name required')
            version = tool.get('version')
            if version is None:
                if not isinstance(tool.get('unknown_reason'), str) or not tool['unknown_reason'].strip():
                    raise ValueError(f'{ident}: unexposed capture tool version requires unknown_reason')
            elif (not isinstance(version, str) or not version.strip() or
                  version.lower() in ('unknown', 'latest', 'main', 'stable', 'tbd', 'nightly') or
                  re.search(r'[<>~^*]|\b[xX]\b', version)):
                raise ValueError(f'{ident}: capture tool version must be exact or explicitly unexposed')
        elif 'capture' in visual:
            raise ValueError(f'{ident}: capture provenance belongs to screenshots')
    figure_hashes = {artifacts[v['artifact']][0]['sha256'] for v in visuals if v['kind'] == 'figure'}
    screenshot_hashes = {artifacts[v['artifact']][0]['sha256'] for v in visuals if v['kind'] == 'screenshot'}
    if figure_hashes & screenshot_hashes:
        raise ValueError(f'{ident}: figure and screenshot must be distinct artifacts')
    if enforce_policy and visual_required(policy, node) and visual_gaps(node):
        raise ValueError(f'{ident}: visual policy requires figure and screenshot before publishing finished experiments')


def visual_audit(project, registry):
    policy = visual_policy(project, registry['nodes'])
    return {'policy_enabled': policy is not None, 'nodes': [
        {'id': n['id'], 'required': visual_required(policy, n), 'missing': visual_gaps(n),
         'remote_hashes_require_audit': [v['artifact'] for v in n.get('visuals', [])
            if any(a['path'] == v['artifact'] and 'repository' in a for a in n['artifacts'])]}
        for n in registry['nodes']]}


def heading_slug(title):
    return re.sub(r'[^a-z0-9 -]', '', title.lower()).replace(' ', '-')


def stamp(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('timestamp needs timezone')
    return parsed


def load(root):
    project = read_json(within(root, 'research/project.json'))
    registry = read_json(within(root, 'research/registry.json'))
    return project, registry


def order_nodes(nodes, edges):
    """Kahn ordering; independent nodes are stable by date and ID."""
    by_id = {n['id']: n for n in nodes}
    incoming = {i: 0 for i in by_id}
    children = {i: [] for i in by_id}
    for edge in edges:
        a, b = edge['from'], edge['to']
        if a not in by_id or b not in by_id:
            raise ValueError(f'edge references missing node: {a} -> {b}')
        incoming[b] += 1
        children[a].append(b)
    ready = [i for i, count in incoming.items() if count == 0]
    result = []
    while ready:
        ready.sort(key=lambda i: (stamp(by_id[i]['created_at']), i), reverse=True)
        current = ready.pop()
        result.append(by_id[current])
        for child in children[current]:
            incoming[child] -= 1
            if incoming[child] == 0:
                ready.append(child)
    if len(result) != len(nodes):
        raise ValueError('research progression graph contains a cycle')
    return result


def notebook_links(root, notebook):
    for match in LINK.finditer(notebook.read_text(encoding='utf-8')):
        href = match.group(1).strip('<>')
        parsed = urlsplit(href)
        if parsed.scheme or parsed.netloc:
            if not web_url(href):
                raise ValueError(f'unsafe notebook link URL: {href}')
            continue
        if parsed.path.startswith('/'):
            raise ValueError(f'use relative notebook link paths: {href}')
        target = (notebook.parent / unquote(parsed.path)).resolve() if parsed.path else notebook
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            raise ValueError(f'broken or escaping notebook link: {href}')
        if parsed.fragment and target.suffix == '.md':
            headings = re.findall(r'^#{1,6} (.+)$', target.read_text(encoding='utf-8'), re.M)
            if unquote(parsed.fragment) not in {heading_slug(title.strip()) for title in headings}:
                raise ValueError(f'broken notebook link fragment: {href}')
        yield href, target


def validate(root, project, registry, enforce_visual_policy=True):
    errors = []
    if not isinstance(project, dict) or not isinstance(registry, dict):
        raise ValueError('project and registry must be JSON objects')
    if project.get('schema_version') != 1 or registry.get('schema_version') != 1:
        errors.append('project and registry require schema_version 1')
    if not project.get('name'):
        errors.append('project name is required')
    output = within(root, project.get('output', 'research-site'))
    research = within(root, 'research')
    if output == root.resolve() or output.is_relative_to(research) or research.is_relative_to(output):
        errors.append('output path must be separate from research sources')
    for repository in project.get('repositories', []):
        if not web_url(repository.get('url')):
            errors.append('project repository URL must be HTTP(S)')
    nodes, edges = registry.get('nodes'), registry.get('edges')
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError('registry nodes and edges must be arrays')
    if any(not isinstance(node, dict) for node in nodes) or any(not isinstance(edge, dict) for edge in edges):
        raise ValueError('registry nodes and edges must contain JSON objects')
    try:
        policy = visual_policy(project, nodes)
    except ValueError as error:
        errors.append(str(error))
        policy = None
    seen, notebooks = set(), set()
    for node in nodes:
        try:
            ident = node.get('id', '')
            if not ID.fullmatch(ident) or ident in seen:
                raise ValueError(f'invalid or duplicate ID: {ident}')
            seen.add(ident)
            for key in ('title', 'question', 'outcome', 'next_steps', 'metadata_notes'):
                if not isinstance(node.get(key), str) or not node[key].strip():
                    raise ValueError(f'{ident}: {key} must be a nonempty string')
            for key, choices in [('stage', STAGES), ('status', STATUSES), ('evidence_kind', KINDS)]:
                if node.get(key) not in choices:
                    raise ValueError(f'{ident}: invalid {key}')
            if stamp(node['updated_at']) < stamp(node['created_at']):
                raise ValueError(f'{ident}: updated_at predates created_at')
            notebook = within(root, node['notebook'])
            notebook_dir = within(root, 'research/notebooks')
            if not notebook.is_relative_to(notebook_dir) or notebook.suffix != '.md':
                raise ValueError(f'{ident}: notebook path must be under research/notebooks with .md suffix')
            if notebook in notebooks:
                raise ValueError(f'{ident}: notebook already registered')
            notebooks.add(notebook)
            text = notebook.read_text(encoding='utf-8')
            for section in SECTIONS:
                if f'## {section}\n' not in text + '\n':
                    raise ValueError(f'{ident}: notebook missing section: {section}')
            list(notebook_links(root, notebook))
            terminal = node['status'] in ('completed', 'failed', 'superseded')
            experimental = node['evidence_kind'] in ('simulation', 'bench', 'field')
            if terminal and node['evidence_kind'] == 'planned':
                raise ValueError(f'{ident}: finished work requires an actual evidence_kind')
            for field in ('software', 'parts', 'sources', 'artifacts'):
                if not isinstance(node.get(field), list):
                    raise ValueError(f'{ident}: {field} must be an array')
            if terminal and experimental:
                for field in ('software', 'sources', 'artifacts'):
                    if not node[field]:
                        raise ValueError(f'{ident}: {field} required for finished experiments')
            for tool in node['software']:
                if not isinstance(tool, dict):
                    raise ValueError(f'{ident}: software entries must be objects')
                if not tool.get('name') or not tool.get('role') or not tool.get('evidence'):
                    raise ValueError(f'{ident}: software needs name, role and version evidence')
                version = tool.get('version')
                unknown = (not isinstance(version, str) or version.lower() in
                           ('', 'unknown', 'latest', 'main', 'stable', 'tbd', 'nightly') or
                           bool(re.search(r'[<>~^*]|\b[xX]\b', version)))
                if unknown and (terminal or not tool.get('unknown_reason')):
                    raise ValueError(f'{ident}: software version must be exact, or explicitly unknown in draft')
            for source in node['sources']:
                validate_source(source, ident)
            for link in node.get('links', []):
                if not isinstance(link, dict) or not link.get('label') or not web_url(link.get('url')):
                    raise ValueError(f'{ident}: related links require label and HTTP(S) URL')
            for part in node['parts']:
                if not isinstance(part, dict):
                    raise ValueError(f'{ident}: parts entries must be objects')
                if not part.get('name') or not part.get('revision'):
                    raise ValueError(f'{ident}: part name and revision required')
                for field in ('product_url', 'manual_url'):
                    if not web_url(part.get(field)):
                        raise ValueError(f'{ident}: part {field} must be an HTTP(S) URL')
            for artifact in node['artifacts']:
                if not isinstance(artifact, dict):
                    raise ValueError(f'{ident}: artifacts entries must be objects')
                if not re.fullmatch(r'[0-9a-f]{64}', artifact.get('sha256', '')):
                    raise ValueError(f'{ident}: artifact requires exact SHA-256 hash')
                if 'repository' in artifact:
                    validate_source(artifact, ident)
                    if 'local_mirror' in artifact:
                        mirror = within(root, artifact['local_mirror'])
                        if mirror.is_relative_to(output):
                            raise ValueError(f'{ident}: local mirror must not be inside generated output')
                        if not mirror.is_file() or sha256(mirror) != artifact['sha256']:
                            raise ValueError(f'{ident}: artifact local mirror missing or hash mismatch: {artifact["local_mirror"]}')
                else:
                    if 'local_mirror' in artifact:
                        raise ValueError(f'{ident}: local_mirror applies only to repository artifacts')
                    path = within(root, artifact['path'])
                    if path.is_relative_to(output):
                        raise ValueError(f'{ident}: artifact path must not be inside generated output')
                    if not path.is_file() or sha256(path) != artifact.get('sha256'):
                        raise ValueError(f'{ident}: artifact missing or hash mismatch: {artifact["path"]}')
                if not artifact.get('description'):
                    raise ValueError(f'{ident}: artifact description required')
            validate_visuals(root, node, policy, enforce_visual_policy)
        except (ValueError, KeyError, TypeError, OSError) as error:
            errors.append(str(error))
    registered = {p.resolve() for p in research.joinpath('notebooks').rglob('*.md')}
    for orphan in sorted(registered - notebooks):
        errors.append(f'unregistered notebook: {orphan.relative_to(root)}')
    seen_edges = set()
    by_id = {n.get('id'): n for n in nodes}
    for edge in edges:
        try:
            key = (edge['from'], edge['to'], edge['relation'])
            if key in seen_edges:
                raise ValueError('duplicate graph edge')
            seen_edges.add(key)
            if edge['relation'] not in RELATIONS or not edge.get('rationale'):
                raise ValueError('edge requires a supported relation and rationale')
            a, b = by_id[edge['from']], by_id[edge['to']]
            if stamp(a['created_at']) > stamp(b['created_at']):
                raise ValueError('edge points backward in research chronology')
        except (ValueError, KeyError, TypeError) as error:
            errors.append(f'edge: {error}')
    try:
        order_nodes(nodes, edges)
    except (ValueError, KeyError, TypeError) as error:
        errors.append(str(error))
    if errors:
        raise ValueError('\n'.join(errors))
    return order_nodes(nodes, edges)

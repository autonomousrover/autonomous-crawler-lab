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


def validate(root, project, registry):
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
                else:
                    path = within(root, artifact['path'])
                    if path.is_relative_to(output):
                        raise ValueError(f'{ident}: artifact path must not be inside generated output')
                    if not path.is_file() or sha256(path) != artifact.get('sha256'):
                        raise ValueError(f'{ident}: artifact missing or hash mismatch: {artifact["path"]}')
                if not artifact.get('description'):
                    raise ValueError(f'{ident}: artifact description required')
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

#!/usr/bin/env python3
"""Validate software usage, preserve showcase editions and render presentation views."""
import argparse
import copy
from datetime import datetime
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote, unquote, urlsplit

ID = re.compile(r'[a-z][a-z0-9-]{0,79}')
ACTUAL = {'running', 'completed', 'failed', 'superseded'}
DISPLAY_OPTIONAL = ('scope_label', 'results_page')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def encoded(data):
    return (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()


def local(root, value):
    require(unquote(value) == value, 'Metadata paths must use unencoded filesystem spelling')
    url = urlsplit(value)
    path = Path(unquote(url.path))
    require(not url.scheme and not url.netloc and not url.query and not url.fragment
            and path.parts and not path.is_absolute() and '..' not in path.parts,
            'Expected project-relative file path: ' + value)
    target = (root / path).resolve()
    require(target.is_relative_to(root) and target.is_file(), 'Missing or escaping file: ' + value)
    return target


def web(value):
    url = urlsplit(value)
    require(url.scheme in {'http', 'https'} and url.netloc and not url.username and not url.password,
            'Expected public HTTP(S) reference')


def source(value):
    web(value['repository'])
    require(re.fullmatch(r'[a-f0-9]{40}', value['commit']), 'Source needs full commit')
    path = Path(value['path'])
    require(path.parts and not path.is_absolute() and '..' not in path.parts, 'Unsafe source path')


def artifact(root, value):
    target = local(root, value['path'])
    require(hashlib.sha256(target.read_bytes()).hexdigest() == value['sha256'], 'Artifact hash mismatch: ' + value['path'])


def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(result.tzinfo is not None, 'Timestamp needs timezone')
    return result


def load(root):
    root = Path(root).resolve()
    return root, read(root / 'research/registry.json'), read(root / 'research/software.json'), read(root / 'research/showcase.json')


def executed(node):
    """Count recorded tool execution without promoting design evidence to bench."""
    if node['status'] not in ACTUAL:
        return False
    if node['evidence_kind'] in {'simulation', 'bench', 'field'}:
        return True
    return (node['evidence_kind'] == 'documentation'
            and node.get('stage') in {'design', 'layout', 'analysis'}
            and bool(node.get('sources')) and bool(node.get('artifacts'))
            and bool(node.get('software'))
            and all(t.get('version') and t.get('evidence') for t in node['software']))


def presentation(root, cards):
    """Stable display identity; a frozen replay may relocate without changing source."""
    root = Path(root).resolve()
    result = []
    for card in cards:
        viewer = card['interactive']
        source(viewer['source'])
        digest = viewer.get('sha256') or hashlib.sha256(local(root, viewer['path']).read_bytes()).hexdigest()
        require(re.fullmatch(r'[a-f0-9]{64}', digest), 'Invalid viewer fingerprint')
        for field in DISPLAY_OPTIONAL:
            require(card.get(field) is None or (isinstance(card[field], str) and card[field].strip()), 'Invalid display field: ' + field)
        result.append({key: copy.deepcopy(card[key]) for key in
                       ['node_id', 'title', 'caption', 'why_featured', 'preview', 'experiment_page']}
                      | {field: copy.deepcopy(card.get(field)) for field in DISPLAY_OPTIONAL}
                      | {'interactive': {'source': copy.deepcopy(viewer['source']), 'sha256': digest}})
    return result


def edition_presentation(root, edition):
    """Recover omitted legacy display fields only from immutable frozen cards."""
    cards = copy.deepcopy(edition.get('presentation', edition['cards']))
    frozen = {card['node_id']: card for card in edition['cards']}
    for card in cards:
        for field in DISPLAY_OPTIONAL:
            if field not in card and field in frozen[card['node_id']]:
                card[field] = copy.deepcopy(frozen[card['node_id']][field])
    return presentation(root, cards)


def fingerprint(cards):
    return hashlib.sha256(encoded(cards)).hexdigest()


def plan_publication(root, proposal):
    """Read-only publication gate, never an assertion that deployment occurred."""
    root, registry, _, _, editions, usage = context(root)
    nodes = {n['id']: n for n in registry['nodes']}
    cards = proposal['cards']
    # Reuse card/evidence checks without constructing a publication event.
    require(3 <= len(cards) <= 4, 'Showcase requires 3–4 distinct experiments')
    require(len({c['node_id'] for c in cards}) == len(cards), 'Duplicate featured experiment')
    for card in cards:
        require(card['node_id'] in nodes, 'Unknown experiment node')
        node = nodes[card['node_id']]
        require(executed(node), 'Showcase must reference actual executed work')
        require(node.get('software') and all(t.get('version') and t.get('evidence') for t in node['software']), 'Featured experiment needs exact software provenance')
        require(all(card[key].strip() for key in ['title', 'caption', 'why_featured']), 'Card needs headline, scope caption and selection rationale')
        artifact(root, card['preview'])
        require(any(a['path'] == card['preview']['path'] and a['sha256'] == card['preview']['sha256'] for a in node['artifacts']), 'Preview must be registered experiment evidence')
        local(root, card['experiment_page'])
        if card.get('results_page') is not None:
            local(root, card['results_page'])
        viewer = local(root, card['interactive']['path'])
        if card['interactive'].get('sha256'):
            artifact(root, card['interactive'])
        require(viewer.suffix.lower() == '.html', 'Interactive viewer must be HTML')
    proposed = presentation(root, cards)
    current = proposal['current_confirmed']
    outgoing = presentation(root, current['cards'])
    changed = []
    if [c['node_id'] for c in outgoing] != [c['node_id'] for c in proposed]:
        changed.append('selection-or-order')
    for field in ['title', 'caption', 'why_featured', 'preview', 'experiment_page', 'scope_label', 'results_page', 'interactive']:
        if [c[field] for c in outgoing] != [c[field] for c in proposed]:
            changed.append(field)
    preserved = next((e for e in editions if e['id'] == current['edition_id']
                      and edition_presentation(root, e) == outgoing), None)
    required = []
    seen = set()
    for publication in proposal['publication_experiments']:
        ident = publication['node_id']
        require(ident in nodes, 'Unknown publication experiment: ' + ident)
        require(ident not in seen and type(publication['major']) is bool, 'Duplicate publication experiment or invalid major flag')
        seen.add(ident)
        if publication.get('interactive') is not None:
            local(root, publication['interactive']['path'])
            source(publication['interactive']['source'])
            if publication['major']:
                required.append(ident)
    reviews = {}
    featured = {c['node_id'] for c in cards}
    for review in proposal['reviews']:
        ident = review['node_id']
        require(ident in required and ident not in reviews, 'Unknown or duplicate showcase review')
        require(review['rationale'].strip(), 'Showcase review needs rationale')
        decision = 'feature' if ident in featured else 'retain-current'
        require(review['decision'] == decision, 'Review decision must be ' + decision)
        reviews[ident] = review
    require(type(proposal['software_reconciled']) is bool, 'Software reconciliation must be explicit boolean')
    blockers = ['showcase-review:' + ident for ident in sorted(set(required) - reviews.keys())]
    if not proposal['software_reconciled']:
        blockers.append('software-reconciliation')
    preservation_required = bool(outgoing and changed)
    if preservation_required and preserved is None:
        blockers.append('preserve-current-confirmed')
    return {'schema_version': 1, 'state': 'prepared', 'published': False,
            'proposed_fingerprint': fingerprint(proposed), 'current_fingerprint': fingerprint(outgoing),
            'changed_fields': changed, 'review_required': sorted(required), 'software_usage': usage,
            'preservation_required': preservation_required,
            'preserved_edition': preserved['id'] if preserved else None,
            'blockers': blockers, 'ready': not blockers}


def software_usage(registry, catalog):
    require(catalog['schema_version'] == 1, 'Unsupported software catalog schema')
    tools = catalog['tools']
    require(len({t['id'] for t in tools}) == len(tools), 'Duplicate catalog tool ID')
    aliases, usage = {}, {}
    for tool in tools:
        require(ID.fullmatch(tool['id']) and tool['name'].strip() and tool['matches'], 'Invalid catalog identity')
        for key in ['repository_url', 'documentation_url', 'license_evidence']:
            web(tool[key])
        usage[tool['id']] = []
        for alias in tool['matches']:
            require(alias.strip() and alias not in aliases, 'Duplicate/empty software alias')
            aliases[alias] = tool['id']
    exclusions = catalog.get('excluded_software', {})
    require(all(k.strip() and v.strip() for k, v in exclusions.items()), 'Software exclusion needs reason')
    require(not set(exclusions) & set(aliases), 'Software cannot be both cataloged and excluded')
    for node in registry['nodes']:
        for tool in node.get('software', []):
            name = tool['name']
            require(name in aliases or name in exclusions, 'Software missing from catalog: ' + name)
            if name in aliases and executed(node):
                for snapshot in node.get('sources', []):
                    source(snapshot)
                require(tool.get('version') and tool.get('evidence'), 'Actual software usage requires version/evidence: ' + name)
                usage[aliases[name]].append(node['id'])
    return {key: sorted(set(value)) for key, value in usage.items()}


def edition_valid(root, edition, nodes, previous):
    require(edition.get('publication_status', 'confirmed' if edition['published_at'] else 'recovered') in {'confirmed', 'recovered'}, 'A prepared edition is not a publication; use plan-publication')
    if edition.get('publication_status') == 'confirmed':
        require(edition['published_at'] is not None, 'Confirmed publication needs publication time')
    if 'presentation' in edition:
        canonical = presentation(root, edition['presentation'])
        for normalized, stored in zip(canonical, edition['presentation']):
            for field in DISPLAY_OPTIONAL:
                if field not in stored:
                    normalized.pop(field)
        require(canonical == edition['presentation'], 'Noncanonical presentation fingerprint')
        require([c['node_id'] for c in edition['presentation']] == [c['node_id'] for c in edition['cards']], 'Presentation selection differs from archive')
        displayed = edition_presentation(root, edition)
        archived = presentation(root, edition['cards'])
        for display, replay in zip(displayed, archived):
            display['preview'].pop('path', None)
            replay['preview'].pop('path', None)
        require(displayed == archived, 'Presentation claims/source/content differ from archive')
    require(ID.fullmatch(edition['id']), 'Invalid edition ID')
    require(edition['replaces'] == (previous['id'] if previous else None), 'Edition predecessor must be the previous edition')
    recorded = timestamp(edition['recorded_at'])
    if edition['published_at'] is not None:
        published = timestamp(edition['published_at'])
        require(published <= recorded, 'Publication cannot follow archival recording')
        if previous and previous['published_at'] is not None:
            require(timestamp(previous['published_at']) <= published, 'Showcase chronology runs earlier to later')
    require(edition['date_evidence'].strip() and edition['change_summary'].strip(), 'Date evidence/recovery boundary and change summary required')
    source(edition['source'])
    artifact(root, edition['homepage_snapshot'])
    require(Path(edition['homepage_snapshot']['path']).suffix.lower() == '.html', 'Homepage snapshot must be HTML')
    for item in edition['assets']:
        artifact(root, item)
    cards = edition['cards']
    if 'legacy_import' in edition:
        require(edition['legacy_import'].strip(), 'Legacy recovery requires disclosed gaps')
    else:
        require(3 <= len(cards) <= 4, 'Showcase requires 3–4 distinct experiments')
    require(len({c['node_id'] for c in cards}) == len(cards), 'Duplicate featured experiment')
    for card in cards:
        require(card['node_id'] in nodes, 'Unknown experiment node')
        frozen = card['experiment_snapshot']
        require(frozen['id'] == card['node_id'] and executed(frozen), 'Showcase must reference actual executed work')
        require(frozen.get('software') and all(t.get('version') and t.get('evidence') for t in frozen['software']), 'Featured experiment needs exact software provenance')
        require(card['title'].strip() and card['caption'].strip() and card['why_featured'].strip(), 'Card needs headline, scope caption and selection rationale')
        artifact(root, card['preview'])
        require(Path(card['preview']['path']).suffix.lower() in {'.svg', '.png', '.jpg', '.jpeg', '.webp'}, 'Unsupported preview format')
        original = next((c['preview'] for c in edition.get('presentation', []) if c['node_id'] == card['node_id']), card['preview'])
        require(any(a['path'] == original['path'] and a['sha256'] == card['preview']['sha256'] for a in frozen['artifacts']), 'Preview must be registered experiment evidence')
        local(root, card['experiment_page'])
        if card.get('results_page') is not None:
            local(root, card['results_page'])
        local(root, card['interactive']['path'])
        source(card['interactive']['source'])
        artifact(root, card['interactive'])


def context(root):
    root, registry, catalog, config = load(root)
    require(config['schema_version'] == 1, 'Unsupported showcase schema')
    nodes = {n['id']: n for n in registry['nodes']}
    require(len(nodes) == len(registry['nodes']), 'Duplicate experiment node')
    usage = software_usage(registry, catalog)
    local(root, config['research_graph'])
    editions, ids = [], set()
    for reference in config['editions']:
        artifact(root, reference)
        edition = read(local(root, reference['path']))
        require(reference['path'] == f'research/showcases/{edition["id"]}.json', 'Noncanonical edition path')
        require(edition['id'] not in ids, 'Duplicate showcase edition')
        edition_valid(root, edition, nodes, editions[-1] if editions else None)
        ids.add(edition['id'])
        editions.append(edition)
    check_history(editions)
    check_inputs(root, config, editions)
    return root, registry, catalog, config, editions, usage


def check_history(editions):
    last_known = None
    modern_seen = False
    for edition in editions:
        if 'legacy_import' in edition:
            require(not modern_seen, 'Legacy imports precede modern editions')
        else:
            modern_seen = True
        if edition['published_at'] is not None:
            known = timestamp(edition['published_at'])
            require(last_known is None or last_known <= known, 'Showcase chronology contradicts earlier known publication')
            last_known = known


def check_inputs(root, config, editions):
    output = (root / config['output']).resolve()
    paths = ['research/registry.json', 'research/software.json', 'research/showcase.json', config['research_graph']]
    paths.extend(ref['path'] for ref in config['editions'])
    for edition in editions:
        paths.append(edition['homepage_snapshot']['path'])
        paths.extend(asset['path'] for asset in edition['assets'])
        for card in edition['cards']:
            paths.extend([card['preview']['path'], card['interactive']['path'], card['experiment_page']])
    require(not any(local(root, path).is_relative_to(output) for path in paths), 'Evidence input overlaps generated output')


def validate(root):
    _, _, _, _, editions, usage = context(root)
    return {'editions': len(editions), 'current': editions[-1]['id'] if editions else None, 'usage': usage}


def record(root, draft):
    root, registry, catalog, config, editions, _ = context(root)
    edition = copy.deepcopy(draft)
    nodes = {n['id']: n for n in registry['nodes']}
    for card in edition['cards']:
        require(card['node_id'] in nodes, 'Unknown experiment node')
        card['experiment_snapshot'] = copy.deepcopy(nodes[card['node_id']])
        viewer = local(root, card['interactive']['path'])
        card['interactive']['sha256'] = hashlib.sha256(viewer.read_bytes()).hexdigest()
    edition['software_catalog_snapshot'] = catalog
    edition['presentation'] = presentation(root, edition.get('presentation', edition['cards']))
    edition_valid(root, edition, nodes, editions[-1] if editions else None)
    check_history(editions + [edition])
    check_inputs(root, config, editions + [edition])
    require(edition['id'] not in {e['id'] for e in editions}, 'Edition already recorded')
    relative = f'research/showcases/{edition["id"]}.json'
    destination = root / relative
    require(destination.parent.resolve().is_relative_to(root), 'Edition destination escapes project')
    destination.parent.mkdir(parents=True, exist_ok=True)
    data = encoded(edition)
    reference = {'path': relative, 'sha256': hashlib.sha256(data).hexdigest()}
    config['editions'].append(reference)
    temporary = root / 'research/showcase.json.tmp'
    require(not temporary.exists() and not temporary.is_symlink(), 'Pending showcase write exists')
    local(root, 'research/showcase.json')
    created = False
    try:
        with destination.open('xb') as stream:
            created = True
            stream.write(data)
        with temporary.open('xb') as stream:
            stream.write(encoded(config))
        os.replace(temporary, root / 'research/showcase.json')
    except Exception:
        # Only remove a file created by this operation, never an existing edition.
        if created and reference not in read(root / 'research/showcase.json')['editions']:
            destination.unlink()
        temporary.unlink(missing_ok=True)
        raise
    return {'recorded': edition['id'], 'sha256': reference['sha256']}


def rendered(root, registry, catalog, config, editions, usage):
    output = root / config['output']
    def href(path):
        return escape(quote(os.path.relpath(root / path, output).replace(os.sep, '/'), safe='/'), quote=True)
    def cards(edition):
        result = []
        for card in edition['cards']:
            node = card['experiment_snapshot']
            result.append(f'<article><a href="{href(card["experiment_page"])}"><img src="{href(card["preview"]["path"])}" alt="{escape(card["title"], quote=True)}"><h3>{escape(card["title"])}</h3></a>'
                          f'<p>{escape(node["evidence_kind"].title())} · {escape(node["status"])}</p><p>{escape(card["caption"])}</p>'
                          f'<a href="{href(card["interactive"]["path"])}">Recorded interactive demonstration</a> · '
                          f'<a href="{href(card["experiment_page"])}">Experiment notebook</a> · '
                          f'<a href="{href(config["research_graph"])}">Research graph ({escape(card["node_id"])})</a></article>')
        return '<div class="gallery">' + ''.join(result) + '</div>'
    routes = {c['node_id']: c['experiment_page'] for e in editions for c in e['cards']}
    project = read(root / 'research/project.json') if (root / 'research/project.json').is_file() else {'output': 'history'}
    rows = []
    for tool in catalog['tools']:
        uses = ', '.join(f'<a href="{href(routes.get(ident, project["output"] + "/stages/" + ident + ".html"))}">{escape(ident)}</a>' for ident in usage[tool['id']]) or 'N/A'
        for ident in usage[tool['id']]:
            local(root, routes.get(ident, project['output'] + '/stages/' + ident + '.html'))
        rows.append(f'<tr><th scope="row">{escape(tool["name"])}</th><td><a href="{escape(tool["repository_url"], quote=True)}">Repository</a> · <a href="{escape(tool["documentation_url"], quote=True)}">Documentation</a></td><td>{uses}</td></tr>')
    software = '<section id="simulation-software"><h2>Open source engineering tools</h2><table><thead><tr><th>Software</th><th>Repository / documentation</th><th>Used in experiments</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></section>'
    history = '<section id="showcase-history"><h1>How the project progressed</h1>'
    for i, edition in enumerate(editions):
        published = edition['published_at'] or 'Publication date unknown'
        history += f'<section id="{escape(edition["id"])}"><h2>{escape(edition["id"])} · {escape(published)}</h2><p>{escape(edition["change_summary"])}</p><p>{escape(edition["date_evidence"])}</p>'
        if 'legacy_import' in edition:
            history += '<p>Recovered legacy showcase: ' + escape(edition['legacy_import']) + '</p>'
        if i:
            history += f'<a href="#{escape(editions[i-1]["id"])}">← Previous showcase</a> · '
        if i + 1 < len(editions):
            history += f'<a href="#{escape(editions[i+1]["id"])}">Next showcase →</a> · '
        history += f'<a href="{href(edition["homepage_snapshot"]["path"])}">Preserved homepage</a>' + cards(edition) + '</section>'
    history += '</section><section id="research-history"><h2>Full historical evidence graph</h2>' + f'<a href="{href(config["research_graph"])}">Open full research graph</a><iframe title="Full historical evidence graph" src="{href(config["research_graph"])}"></iframe></section>'
    edges = [{'from': a['id'], 'to': b['id'], 'relation': 'replaced_by'} for a, b in zip(editions, editions[1:])]
    graph = {'current': editions[-1]['id'] if editions else None, 'nodes': [{'id': e['id'], 'published_at': e['published_at']} for e in editions], 'edges': edges}
    mermaid = 'graph LR\n' + ''.join(f'  {e["id"]}["{e["id"]}"]\n' for e in editions) + ''.join(f'  {e["from"]} -->|replaced by| {e["to"]}\n' for e in edges)
    graph_nav = '<nav aria-label="Showcase progression">' + ' → '.join(f'<a href="#{e["id"]}">{e["id"]}</a>' for e in editions) + '</nav>'
    def page(title, body):
        return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>' + title + '</title><style>body{font:18px system-ui;max-width:1100px;margin:2rem auto;padding:1rem}a{color:#0757ad}.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1.5rem}img{width:100%;height:190px;object-fit:contain}td,th{text-align:left;padding:.7rem;border-bottom:1px solid #ccc}iframe{width:100%;height:700px;border:0}section{margin:2rem 0}</style><main>' + body + '</main></html>').encode()
    return {'index.html': page('Project showcase', '<h1>Explore the latest demonstrations</h1>' + (cards(editions[-1]) if editions else '<p>No published showcase yet.</p>') + software),
            'software.html': page('Open source engineering tools', software), 'history.html': page('Project showcase history', graph_nav + history),
            'graph.json': encoded(graph), 'graph.mmd': mermaid.encode()}


def build(root, check=False):
    root, registry, catalog, config, editions, usage = context(root)
    relative = Path(config['output'])
    require(relative.parts and not relative.is_absolute() and '..' not in relative.parts, 'Unsafe showcase output')
    require(relative.parts[0] not in {'research', 'docs', 'tools', 'plugins', '.git', '.codex', '.agents'}, 'Output overlaps sources')
    output = (root / relative).resolve()
    require(output.is_relative_to(root) and output != root, 'Output escapes project')
    marker = output / '.showcase-generated'
    require(not output.exists() or marker.is_file(), 'Refusing unrelated output directory')
    expected = rendered(root, registry, catalog, config, editions, usage)
    expected['.showcase-generated'] = b'engineering-story showcase output\n'
    require(not any((output / p).is_symlink() for p in expected), 'Output member is a symlink')
    if check:
        require(all((output / p).is_file() and (output / p).read_bytes() == data for p, data in expected.items()), 'Showcase output is stale')
    else:
        output.mkdir(parents=True, exist_ok=True)
        for path, data in expected.items():
            (output / path).write_bytes(data)
    return {'output': str(relative), 'editions': len(editions), 'tools': len(catalog['tools'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('validate')
    planner = commands.add_parser('plan-publication')
    planner.add_argument('--proposal', required=True, type=Path)
    planner.add_argument('--check', action='store_true', help='Exit nonzero when publication is blocked')
    recorder = commands.add_parser('record')
    recorder.add_argument('--draft', required=True, type=Path)
    builder = commands.add_parser('build')
    builder.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'plan-publication':
            result = plan_publication(args.root, read(args.proposal))
            print(json.dumps(result, sort_keys=True))
            if args.check and not result['ready']:
                sys.exit(1)
            return
        result = record(args.root, read(args.draft)) if args.command == 'record' else build(args.root, args.check) if args.command == 'build' else validate(args.root)
        print(json.dumps(result, sort_keys=True))
    except (ValueError, KeyError, TypeError, OSError) as error:
        print('error: ' + str(error), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()

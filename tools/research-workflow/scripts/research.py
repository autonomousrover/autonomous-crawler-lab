#!/usr/bin/env python3
"""Manage research notebooks and a GitHub Pages research DAG; Python 3.11+."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from model import (ID, RELATIONS, STAGES, atomic_bytes, load, read_json, validate, visual_audit, within, write_json)
from render import build

PLUGIN = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def commit_change(root, registry, action, record):
    """Preserve prior journal bytes and roll back the registry on write errors.

    Each replacement is atomic. Git remains the recovery mechanism for a process
    or machine crash between replacements; shared writes must be serialized.
    """
    ledger = within(root, 'research/events.jsonl')
    registry_path = within(root, 'research/registry.json')
    old_events = ledger.read_bytes()  # Preflight before mutating the registry.
    old_registry = registry_path.read_bytes()
    addition = (json.dumps({'at': now(), 'action': action, 'record': record}, sort_keys=True) + '\n').encode('utf-8')
    write_json(registry_path, registry)
    try:
        atomic_bytes(ledger, old_events + addition)
    except Exception:
        atomic_bytes(registry_path, old_registry)
        raise


def initialize(root, name):
    research = within(root, 'research')
    output = within(root, 'research-site')
    if research.exists() or output.exists():
        raise ValueError('research or research-site already exists; initialization refuses replacement')
    research.joinpath('notebooks').mkdir(parents=True)
    write_json(research / 'project.json', {'schema_version': 1, 'name': name,
               'output': 'research-site', 'repositories': []})
    write_json(research / 'registry.json', {'schema_version': 1, 'nodes': [], 'edges': []})
    research.joinpath('events.jsonl').touch()


def create_node(root, args):
    project, registry = load(root)
    validate(root, project, registry)
    if not ID.fullmatch(args.id):
        raise ValueError('ID must be lowercase letters, numbers and hyphens, starting with a letter')
    ids = {n['id'] for n in registry['nodes']}
    if args.id in ids:
        raise ValueError(f'duplicate node ID: {args.id}')
    if args.after and args.after not in ids:
        raise ValueError(f'missing predecessor: {args.after}')
    notebook = within(root, f'research/notebooks/{args.id}.md')
    if notebook.exists():
        raise ValueError('notebook already exists; use register to import it')
    timestamp = now()
    node = {'id': args.id, 'title': args.title, 'stage': args.stage, 'status': 'planned',
            'evidence_kind': 'planned', 'created_at': timestamp, 'updated_at': timestamp,
            'question': args.question or 'Research question has not yet been specified.',
            'outcome': 'Planned; no execution or physical validation claimed.',
            'notebook': str(notebook.relative_to(root)), 'software': [], 'parts': [],
            'sources': [], 'artifacts': [],
            'metadata_notes': 'Planned stage; toolchain, exact versions and applicable parts/manuals await selection.',
            'next_steps': 'Specify hypothesis, acceptance criteria, environment and source snapshots before execution.'}
    registry['nodes'].append(node)
    if args.after:
        registry['edges'].append({'from': args.after, 'to': args.id, 'relation': 'informs',
                                  'rationale': args.rationale or 'Explicitly selected predecessor for this planned stage.'})
    content = (PLUGIN / 'templates/notebook.md').read_text(encoding='utf-8')
    notebook.write_text(content.replace('{{TITLE}}', args.title).replace('{{QUESTION}}', node['question']), encoding='utf-8')
    try:
        validate(root, project, registry)
        commit_change(root, registry, 'create', node)
    except Exception:
        notebook.unlink()
        raise


def register(root, record_path):
    project, registry = load(root)
    records = read_json(Path(record_path))
    records = records if isinstance(records, list) else [records]
    registry['nodes'].extend(records)
    validate(root, project, registry)
    commit_change(root, registry, 'register', records)


def amend(root, ident, patch_path):
    project, registry = load(root)
    patch = read_json(Path(patch_path))
    if not isinstance(patch, dict) or {'id', 'created_at', 'notebook'} & patch.keys():
        raise ValueError('patch must be an object; id, created_at and notebook are immutable')
    node = next((n for n in registry['nodes'] if n['id'] == ident), None)
    if node is None:
        raise ValueError(f'missing node: {ident}')
    before = dict(node)
    node.update(patch)
    node['updated_at'] = now()
    validate(root, project, registry)
    commit_change(root, registry, 'amend', {'before': before, 'after': node})


def link(root, args):
    project, registry = load(root)
    edge = {'from': args.earlier, 'to': args.later, 'relation': args.relation, 'rationale': args.rationale}
    registry['edges'].append(edge)
    validate(root, project, registry)
    commit_change(root, registry, 'link', edge)


def install_agents(root):
    source = PLUGIN / 'agents'
    destination = within(root, '.codex/agents')
    files = sorted(source.glob('*.toml'))
    conflicts = [p.name for p in files if (destination / p.name).exists() or (destination / p.name).is_symlink()]
    if conflicts:
        raise ValueError('existing agents would be overwritten: ' + ', '.join(conflicts))
    destination.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for path in files:
            target = destination / path.name
            with target.open('xb') as stream:
                created.append(target)
                stream.write(path.read_bytes())
    except Exception:
        for path in created:
            path.unlink()
        raise
    print(f'Installed {len(files)} custom agents in {destination}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path, help='Explicit documentation/project root')
    commands = parser.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init', help='Initialize a fresh research directory without overwriting files')
    init.add_argument('--name', required=True)
    new = commands.add_parser('new', help='Create and register a planned notebook')
    new.add_argument('--id', required=True)
    new.add_argument('--title', required=True)
    new.add_argument('--stage', choices=STAGES, required=True)
    new.add_argument('--question')
    new.add_argument('--after')
    new.add_argument('--rationale')
    reg = commands.add_parser('register', help='Register existing notebooks from a complete JSON record or array')
    reg.add_argument('--record', required=True, type=Path)
    change = commands.add_parser('amend', help='Validate a metadata patch and append a history event')
    change.add_argument('--id', required=True)
    change.add_argument('--patch', required=True, type=Path)
    edge = commands.add_parser('link', help='Connect earlier work to later work')
    edge.add_argument('--earlier', required=True)
    edge.add_argument('--later', required=True)
    edge.add_argument('--relation', choices=RELATIONS, required=True)
    edge.add_argument('--rationale', required=True)
    commands.add_parser('validate', help='Validate records, notebooks, links, hashes and DAG')
    commands.add_parser('build', help='Validate and generate a static research site')
    commands.add_parser('visual-audit', help='Read-only JSON coverage report, including legacy visual gaps')
    commands.add_parser('install-agents', help='Explicitly install project-scoped Codex custom agent TOMLs')
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error('--root must be an existing directory')
    try:
        if args.command == 'init':
            initialize(root, args.name)
        elif args.command == 'new':
            create_node(root, args)
        elif args.command == 'register':
            register(root, args.record)
        elif args.command == 'amend':
            amend(root, args.id, args.patch)
        elif args.command == 'link':
            link(root, args)
        elif args.command == 'install-agents':
            install_agents(root)
        else:
            project, registry = load(root)
            nodes = validate(root, project, registry, enforce_visual_policy=args.command != 'visual-audit')
            if args.command == 'visual-audit':
                print(json.dumps(visual_audit(project, registry), indent=2))
            elif args.command == 'build':
                print(f'Built {len(nodes)} stage pages in {build(root, project, registry, nodes)}')
            else:
                print(f'Valid: {len(nodes)} nodes, {len(registry["edges"])} edges')
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

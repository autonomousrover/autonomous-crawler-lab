#!/usr/bin/env python3
"""Validate engineering milestone overlays and publish reader-facing system views."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit,unquote

ID=re.compile(r'[a-z][a-z0-9-]{0,79}')
LEVELS={'product':0,'system':1,'subsystem':2}
KINDS={'evidence','integration','reference','breadcrumb'}
EVIDENCE={'documentation':0,'simulation':1,'bench':2,'field':3}
PLUGIN=Path(__file__).resolve().parents[1]


def require(condition,message):
    if not condition:raise ValueError(message)


def validate(registry,hierarchy):
    require(hierarchy.get('schema_version')==1,'Unsupported hierarchy schema')
    records=registry['nodes'];nodes={n['id']:n for n in records}
    require(len(nodes)==len(records),'Duplicate evidence ID')
    require(all(isinstance(ident,str) and ID.fullmatch(ident) for ident in nodes),'Invalid evidence node ID')
    entries=hierarchy['milestones'];milestones={m['id']:m for m in entries}
    require(entries and len(milestones)==len(entries),'Duplicate or empty milestone IDs')
    require(not set(nodes)&set(milestones),'Milestone and evidence ID collision')
    roots=[m for m in entries if m['parent'] is None]
    require(len(roots)==1 and roots[0]['level']=='product','Exactly one product root required')
    classifications=hierarchy['classifications']
    require(set(classifications)==set(nodes),'Every registry node needs exactly one classification')
    for ident,classification in classifications.items():
        require(classification['kind'] in KINDS,'Unknown classification kind: '+ident)
        targets=classification['milestones']
        require(isinstance(targets,list) and targets and len(set(targets))==len(targets),'Empty/duplicate milestone associations: '+ident)
        require(set(targets)<=set(milestones),'Unknown classification milestone: '+ident)
        require(bool(classification['rationale'].strip()),'Classification rationale required: '+ident)
    for m in entries:
        ident=m['id'];level=m['level'];parent=m['parent']
        require(bool(ID.fullmatch(ident)) and level in LEVELS,'Invalid milestone identity/level')
        require(ident not in {'index','graph','evidence'},'Milestone ID collides with a navigation page')
        require(bool(m['title'].strip()) and bool(m['goal'].strip()),'Milestone title and goal required')
        require(isinstance(m['order'],int) and not isinstance(m['order'],bool),'Explicit integer navigation order required')
        for view in m.get('views',[]):
            url=urlsplit(view['path']);path=Path(unquote(url.path))
            require(not url.scheme and not url.netloc and path.parts and not path.is_absolute() and '..' not in path.parts,'Unsafe visual reference path')
            require(view['kind'] in {'image','page'} and view['label'].strip() and view['description'].strip(),'Visual reference needs kind, label and scope')
            if view['kind']=='image':require(path.suffix.lower() in {'.svg','.png','.jpg','.jpeg','.webp'},'Unsupported visual image format')
        if parent is not None:
            require(parent in milestones,'Missing milestone parent: '+ident)
            require(LEVELS[level]==LEVELS[milestones[parent]['level']]+1,'Hierarchy levels must progress product → system → subsystem')
        require(m['acceptance'],'Milestone acceptance gates required: '+ident)
        gate_ids=set()
        for gate in m['acceptance']:
            require(bool(ID.fullmatch(gate['id'])) and gate['id'] not in gate_ids,'Duplicate/invalid acceptance gate')
            gate_ids.add(gate['id'])
            require(gate['criterion'].strip() and gate['rationale'].strip(),'Gate criterion and rationale required')
            require(gate['minimum_evidence'] in EVIDENCE and gate['verdict'] in {'pending','pass','fail'},'Invalid acceptance gate')
            evidence=gate['evidence']
            require(isinstance(evidence,list) and len(set(evidence))==len(evidence) and set(evidence)<=set(nodes),'Unknown/duplicate gate evidence')
            require(all(ident in classifications[e]['milestones'] for e in evidence),'Gate evidence must be associated with its milestone')
            if gate['verdict']=='pass':
                require(evidence and all(classifications[e]['kind'] in {'evidence','integration'} and nodes[e]['status']=='completed' and EVIDENCE.get(nodes[e]['evidence_kind'],-1)>=EVIDENCE[gate['minimum_evidence']] for e in evidence),'Passed gate requires completed evidence of the declared kind: '+ident)
        if level in {'system','product'}:
            minimum=3 if level=='product' else 2
            require(any(EVIDENCE[g['minimum_evidence']]>=minimum for g in m['acceptance']),'Product requires field acceptance; systems require physical acceptance evidence')
    # The strict adjacent-level rule also excludes cycles and disconnected second roots.
    return milestones


def assess(registry,hierarchy):
    milestones=validate(registry,hierarchy);states={};classifications=hierarchy['classifications']
    for m in sorted(milestones.values(),key=lambda m:-LEVELS[m['level']]):
        children=[x['id'] for x in milestones.values() if x['parent']==m['id']]
        gates=m['acceptance'];passed=sum(g['verdict']=='pass' for g in gates)
        support=[n for n,c in hierarchy['classifications'].items() if m['id'] in c['milestones']]
        if any(g['verdict']=='fail' for g in gates) or any(states[c]['status']=='blocked' for c in children):status='blocked'
        elif passed==len(gates) and all(states[c]['status']=='complete' for c in children):status='complete'
        elif passed or any(n['id'] in support and classifications[n['id']]['kind'] in {'evidence','integration'} and n['status'] in {'completed','running'} for n in registry['nodes']) or any(states[c]['status']!='planned' for c in children):status='in-progress'
        else:status='planned'
        states[m['id']]={'status':status,'passed_gates':passed,'total_gates':len(gates),'supporting_records':support,'children':children}
    return states


def load(root):
    read=lambda p:json.loads((root/p).read_text())
    return read('research/registry.json'),read('research/hierarchy.json'),read('research/project.json')


def build(root,check=False):
    from milestone_render import render
    root=Path(root).resolve();registry,hierarchy,project=load(root);states=assess(registry,hierarchy)
    relative=Path(hierarchy['output'])
    require(not relative.is_absolute() and relative.parts and all(p not in {'.','..'} for p in relative.parts),'Unsafe output path')
    require(relative.parts[0] not in {'research','tools','plugins','docs','.git','.codex','.agents'},'Output overlaps research sources')
    output=(root/relative).resolve()
    require(output.is_relative_to(root) and output!=root,'Output escapes project')
    history=(root/project['output']).resolve()
    require(history.is_relative_to(root) and history!=root,'Unsafe history output')
    if 'home_page' in project:
        url=urlsplit(project['home_page']);home=(root/unquote(url.path)).resolve()
        require(not url.scheme and not url.netloc and home.is_relative_to(root) and home.is_file(),'Unsafe or missing project homepage')
    require(not output.is_relative_to(history) and not history.is_relative_to(output),'Milestone output overlaps history output')
    for m in hierarchy['milestones']:
        for view in m.get('views',[]):
            target=(root/unquote(urlsplit(view['path']).path)).resolve()
            require(target.is_relative_to(root) and target.exists(),'Missing or escaping visual reference: '+view['path'])
    marker=output/'.engineering-story-generated'
    require(not output.exists() or marker.is_file(),'Refusing unrelated existing output directory')
    expected=render(registry,hierarchy,project,states)
    expected['.engineering-story-generated']=b'engineering-story generated output\n'
    expected['generated-files.json']=(json.dumps(sorted(expected),indent=2)+'\n').encode()
    previous=json.loads((output/'generated-files.json').read_text()) if (output/'generated-files.json').is_file() else []
    for path in set(previous)|set(expected):
        require(Path(path).name==path and not (output/path).is_symlink(),'Unsafe generated output member')
    if check:
        require(all((output/p).is_file() and (output/p).read_bytes()==v for p,v in expected.items()),'Milestone output is stale')
        require(not any((output/p).exists() for p in set(previous)-set(expected)),'Stale generated milestone page')
    else:
        output.mkdir(parents=True,exist_ok=True)
        for p in set(previous)-set(expected):(output/p).unlink(missing_ok=True)
        for p,v in expected.items():(output/p).write_bytes(v)
    return {'milestones':len(states),'classified_records':len(registry['nodes']),'complete_milestones':sum(s['status']=='complete' for s in states.values()),'output':str(relative)}


def install_agents(root):
    root=Path(root).resolve();destination=(root/'.codex/agents').resolve();files=sorted((PLUGIN/'agents').glob('*.toml'))
    require(destination.is_relative_to(root),'Agent destination escapes project root')
    require(not any((destination/p.name).exists() or (destination/p.name).is_symlink() for p in files),'Existing custom agent conflict; preserve local definitions')
    destination.mkdir(parents=True,exist_ok=True)
    created=[]
    try:
        for p in files:
            target=destination/p.name
            with target.open('xb') as stream:created.append(target);stream.write(p.read_bytes())
    except Exception:
        for p in created:p.unlink()
        raise
    return {'installed_agents':[p.stem for p in files],'destination':str(destination)}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',required=True,type=Path)
    commands=parser.add_subparsers(dest='command',required=True)
    commands.add_parser('validate');builder=commands.add_parser('build');builder.add_argument('--check',action='store_true')
    commands.add_parser('install-agents')
    args=parser.parse_args();root=args.root.resolve()
    try:
        if args.command=='install-agents':result=install_agents(root)
        elif args.command=='build':result=build(root,args.check)
        else:
            registry,hierarchy,_=load(root);states=assess(registry,hierarchy)
            result={'milestones':len(states),'classified_records':len(registry['nodes']),'readiness':states}
        print(json.dumps(result,sort_keys=True))
    except (ValueError,KeyError,TypeError,OSError) as error:
        print('error: '+str(error),file=sys.stderr);sys.exit(1)


if __name__=='__main__':main()

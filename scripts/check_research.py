#!/usr/bin/env python3
"""Verify graph coverage and every pinned historical artifact against local Git objects."""
import argparse
from contextlib import ExitStack
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/research-workflow/scripts'))
from model import load,validate


class GitBatch:
    """One binary-safe cat-file reader for an explicit local repository."""
    def __init__(self,root):
        self.root=root
        self.process=subprocess.Popen(['git','cat-file','--batch'],cwd=root,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)

    def __enter__(self):
        return self

    def __exit__(self,*exception):
        self.close()

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        finally:
            self.process.stdout.close()

    def read(self,commit,path):
        reference=f'{commit}:{path}'
        if '\n' in reference or '\r' in reference or '\0' in reference:
            raise ValueError('Invalid Git batch reference')
        self.process.stdin.write(reference.encode('utf-8')+b'\n')
        self.process.stdin.flush()
        header=self.process.stdout.readline()
        if header.endswith(b' missing\n'):
            raise ValueError('Git object missing: '+reference)
        fields=header.split()
        if len(fields)!=3 or not fields[2].isdigit():
            raise ValueError('Invalid Git batch response: '+reference)
        remaining=int(fields[2])
        chunks=[]
        while remaining:
            chunk=self.process.stdout.read(remaining)
            if not chunk:
                raise ValueError('Truncated Git object: '+reference)
            chunks.append(chunk)
            remaining-=len(chunk)
        if self.process.stdout.read(1)!=b'\n':
            raise ValueError('Invalid Git object terminator: '+reference)
        if fields[1]!=b'blob':
            # git show pretty-prints trees; preserve its existing behavior for
            # non-file references while batching the ordinary artifact blobs.
            return subprocess.check_output(['git','show',reference],cwd=self.root)
        return b''.join(chunks)


def check(root=ROOT,source_repos=None):
    project,registry=load(root)
    validate(root,project,registry)
    own=subprocess.check_output(['git','remote','get-url','origin'],cwd=root,text=True).strip().removesuffix('.git')
    repos={own:root}
    repos.update(source_repos or {})
    # Owner transfers preserve historical source identities and Git objects.
    # Only aliases explicitly declared by this project may share a checkout.
    for historical,current in project.get('repository_aliases',{}).items():
        if current in repos: repos.setdefault(historical,repos[current])
    verified=0
    with ExitStack() as stack:
        readers={}
        @lru_cache(maxsize=None)
        def content(repository,commit,path):
            repository=repository.removesuffix('.git')
            if repository not in repos:
                raise ValueError('Source repository checkout required: '+repository)
            if repository not in readers:
                readers[repository]=stack.enter_context(GitBatch(repos[repository]))
            return readers[repository].read(commit,path)
        for node in registry['nodes']:
            for source in node['sources']:
                content(source['repository'],source['commit'],source['path'])
            for artifact in node['artifacts']:
                if 'repository' not in artifact:
                    continue
                actual=hashlib.sha256(content(artifact['repository'],artifact['commit'],artifact['path'])).hexdigest()
                if actual!=artifact['sha256']:
                    raise ValueError(f'Historical artifact hash mismatch: {node["id"]} {artifact["path"]}')
                verified+=1
    source_map=json.loads((root/'research/source-map.json').read_text())['sources']
    ids={n['id'] for n in registry['nodes']}
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
    required={p for p in tracked if (p.startswith('notes/') and p.endswith('.md')) or
              (p.startswith(('experiments/','pcb/')) and p.endswith(('.py','.mjs')))}
    if required-set(source_map):
        raise ValueError('Unregistered research sources: '+str(sorted(required-set(source_map))))
    for path,owners in source_map.items():
        if not (root/path).is_file() or not owners or set(owners)-ids:
            raise ValueError('Invalid research source mapping: '+path)
    runtime=root/'tools/research-workflow'
    provenance=json.loads((runtime/'PROVENANCE.json').read_text())
    plugin_versions={}
    for plugin in sorted((root/'tools').iterdir()):
        if not (plugin/'PROVENANCE.json').is_file():continue
        snapshot=json.loads((plugin/'PROVENANCE.json').read_text())
        plugin_versions[plugin.name]=snapshot['version']
        for path,expected in snapshot['files'].items():
            if hashlib.sha256((plugin/path).read_bytes()).hexdigest()!=expected:
                raise ValueError('Vendored plugin runtime differs from pinned source: '+plugin.name+'/'+path)
    manifest_path=root/'results/run-manifest.json'
    if manifest_path.is_file():
        manifest=json.loads(manifest_path.read_text())
        for path,expected in manifest['input_sha256'].items():
            if hashlib.sha256((root/path).read_bytes()).hexdigest()!=expected:
                raise ValueError('Numerical source changed since recorded run: '+path)
    return {'nodes':len(registry['nodes']),'edges':len(registry['edges']),
            'verified_artifacts':verified,'covered_sources':len(source_map),
            'runtime_version':provenance['version'],'plugin_versions':plugin_versions}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-repo',action='append',default=[],metavar='URL=PATH')
    args=parser.parse_args()
    try:
        repos={url.removesuffix('.git'):Path(path).resolve() for url,path in (value.split('=',1) for value in args.source_repo)}
        print(json.dumps(check(source_repos=repos),sort_keys=True))
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as error:
        print('error: '+str(error),file=sys.stderr)
        sys.exit(1)

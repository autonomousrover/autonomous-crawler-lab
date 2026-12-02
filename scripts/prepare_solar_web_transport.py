#!/usr/bin/env python3
"""Create lossless gzip hosting copies of frozen023/028 native CAD artifacts.

Original scientific files/manifests are never changed. The manifest is supplemental
publication transport, not a new CAD or numerical experiment.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import platform
import re
import shutil
import subprocess
import tempfile
import zlib

ROOT=Path(__file__).resolve().parents[1]
SOURCE='8bd0ac97dd452be9d1249516aef95590d5153730'
GENERATOR='scripts/prepare_solar_web_transport.py'
MANIFEST='results/solar-web-transport/manifest.json'
REPOSITORY='https://github.com/pwdel/autonomous-crawler-lab'
STUDIES=('solar-service-revision','solar-routed-clearance')
CASES=tuple(f'revision-{panel}-{pose}' for panel in ('P126','P105') for pose in ('camera100-upright','camera50-upright','camera100-folded'))


def digest(data):return hashlib.sha256(data).hexdigest()


def git_blob(root,commit,path):
    if not re.fullmatch(r'[a-f0-9]{40}',commit):raise ValueError('Explicit full source commit required')
    relative=PurePosixPath(path)
    if relative.is_absolute() or '..' in relative.parts or '\n' in path or '\r' in path:raise ValueError('Unsafe source path')
    return subprocess.check_output(['git','show',commit+':'+path],cwd=root)


def artifact_paths(root=None,source_commit=SOURCE):
    prefixes=[f'results/{study}/{case}/' for study in STUDIES for case in CASES]
    required={prefix+name for prefix in prefixes for name in ('assembly-meshes.json','assembly.glb','assembly.step')}
    if root is None:return sorted(required)
    paths={value.decode() for value in subprocess.check_output(['git','ls-tree','-rz','--name-only',source_commit],cwd=root).split(b'\0') if value}
    if not required<=paths:raise ValueError('Frozen native CAD snapshot is missing required artifacts: '+str(sorted(required-paths)))
    steps={path for path in paths if path.lower().endswith('.step') and any(path.startswith(prefix) for prefix in prefixes)}
    return sorted(required|steps)


def safe_target(root,relative):
    part=Path(relative)
    if part.is_absolute() or '..' in part.parts:raise ValueError('Escaping transport path: '+relative)
    path=root/part
    for node in (path,*path.parents):
        if node==root:break
        if node.is_symlink():raise ValueError('Refusing symlink transport path/ancestor: '+relative)
    if not path.resolve().is_relative_to(root):raise ValueError('Escaping transport path: '+relative)
    return path


def prepare(root=ROOT,source_commit=SOURCE):
    root=Path(root).resolve()
    generator_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    generator=safe_target(root,GENERATOR)
    frozen_generator=git_blob(root,generator_commit,GENERATOR)
    if generator.read_bytes()!=frozen_generator or frozen_generator!=Path(__file__).read_bytes():
        raise RuntimeError('Transport generator must match the committed source before creation')
    paths=artifact_paths(root,source_commit);entries=[]
    with tempfile.TemporaryDirectory(prefix='solar-web-transport-') as directory:
        staging=Path(directory)
        for relative in paths:
            original=git_blob(root,source_commit,relative)
            if safe_target(root,relative).read_bytes()!=original:raise ValueError('Original working artifact differs from immutable source snapshot: '+relative)
            compressed=gzip.compress(original,compresslevel=9,mtime=0)
            if gzip.decompress(compressed)!=original:raise ValueError('Lossless gzip roundtrip failed: '+relative)
            output=relative+'.gz';target=staging/output;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(compressed)
            entries.append({'original_path':relative,'source_commit':source_commit,'original_sha256':digest(original),'original_bytes':len(original),
                            'compressed_path':output,'compressed_sha256':digest(compressed),'compressed_bytes':len(compressed)})
        manifest={'schema_version':1,'purpose':'Supplemental lossless publication transport; original CAD/numerical outputs and manifests unchanged.',
            'source_repository':REPOSITORY,'source_commit':source_commit,'case_count':len(STUDIES)*len(CASES),'file_count':len(entries),
            'generator':{'path':GENERATOR,'source_commit':generator_commit,'sha256':digest(frozen_generator)},
            'runtime':{'python':platform.python_version(),'gzip':'Python standard library','zlib_compile':zlib.ZLIB_VERSION,'zlib_runtime':zlib.ZLIB_RUNTIME_VERSION},
            'encoding':{'format':'gzip','compression_level':9,'gzip_mtime':0,'decoded_bytes':'Exact original Git blob; no JSON/STEP/GLB reserialization'},
            'original_bytes_total':sum(entry['original_bytes'] for entry in entries),'compressed_bytes_total':sum(entry['compressed_bytes'] for entry in entries),'files':entries}
        encoded=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode();(staging/'manifest.json').write_bytes(encoded)
        pending=[(entry['compressed_path'],staging/entry['compressed_path']) for entry in entries]+[(MANIFEST,staging/'manifest.json')]
        # Check every destination before publishing any new file. Existing bytes
        # may be reused idempotently; unrelated contents are never overwritten.
        for relative,source in pending:
            destination=safe_target(root,relative)
            if destination.is_symlink() or destination.exists() and (not destination.is_file() or destination.read_bytes()!=source.read_bytes()):
                raise FileExistsError('Existing transport output differs; preserve it: '+relative)
        created=[]
        try:
            for relative,source in pending:
                destination=safe_target(root,relative)
                if destination.exists():continue
                destination.parent.mkdir(parents=True,exist_ok=True)
                with destination.open('xb') as stream:stream.write(source.read_bytes())
                created.append(destination)
                if digest(destination.read_bytes())!=digest(source.read_bytes()):raise ValueError('Transport write verification failed: '+relative)
        except Exception:
            for destination in reversed(created):destination.unlink(missing_ok=True)
            raise
    return manifest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=ROOT);parser.add_argument('--source-commit',default=SOURCE)
    args=parser.parse_args();result=prepare(args.root,args.source_commit)
    print(json.dumps({'manifest':MANIFEST,'source_commit':result['source_commit'],'files':result['file_count'],'original_bytes':result['original_bytes_total'],'compressed_bytes':result['compressed_bytes_total']},sort_keys=True))

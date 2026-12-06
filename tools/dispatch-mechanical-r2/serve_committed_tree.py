"""Serve only immutable committed Git blobs on loopback, without hydration."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
import os
from pathlib import Path, PurePosixPath
import subprocess
from urllib.parse import unquote, urlsplit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--commit', required=True)
parser.add_argument('--port', type=int, required=True)
args = parser.parse_args()
git = 'git'
env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1')
command = [git, '-C', str(args.repo), '-c', 'gc.auto=0']
commit = subprocess.check_output(command + ['rev-parse', '--verify', args.commit + '^{commit}'], env=env, text=True).strip()

class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.serve(False)

    def do_GET(self):
        self.serve(True)

    def serve(self, body):
        name = unquote(urlsplit(self.path).path).lstrip('/')
        if not name or name.endswith('/'):
            name += 'index.html'
        p = PurePosixPath(name)
        if p.as_posix() != name or any(x in ('', '.', '..') for x in name.split('/')) or any(ord(x) < 32 or x in '\\:' for x in name):
            self.send_error(400)
            return
        obj = commit + ':' + name
        try:
            meta = subprocess.check_output(command + ['cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)'], input=(obj + '\n').encode(), env=env, stderr=subprocess.DEVNULL).decode().strip().split()
            if len(meta) != 3 or meta[1] != 'blob':
                raise ValueError('Missing blob')
            size = int(meta[2])
        except (ValueError, subprocess.CalledProcessError):
            self.send_error(404)
            return
        kind = {'.glb':'model/gltf-binary', '.js':'text/javascript', '.csv':'text/csv', '.gz':'application/gzip', '.txt':'application/octet-stream'}.get(p.suffix) or mimetypes.guess_type(name)[0] or 'application/octet-stream'
        if kind.startswith('text/') or kind in ('application/json', 'image/svg+xml'):
            kind += '; charset=utf-8'
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(size))
        self.send_header('ETag', '"' + meta[0] + '"')
        self.send_header('X-Source-Commit', commit)
        self.end_headers()
        if body:
            process = subprocess.Popen(command + ['cat-file', 'blob', obj], stdout=subprocess.PIPE, env=env)
            try:
                while chunk := process.stdout.read(1024 * 1024):
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                process.stdout.close()
                process.wait()

print('Serving immutable commit ' + commit + ' on http://127.0.0.1:' + str(args.port), flush=True)
ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()

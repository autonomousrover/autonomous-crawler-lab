"""Local Git fixtures exercise audit byte fidelity, failure and process lifetime."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('research_batch_audit', ROOT / 'scripts/check_research.py')
AUDIT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AUDIT)


class ResearchBatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'primary'
        self.external = Path(self.temp.name) / 'external'
        self.primary_url = 'https://example.invalid/primary'
        self.external_url = 'https://example.invalid/external'
        self.payloads = [b'primary\x00\nheader-looking bytes blob 99\n', b'external\xff\x00\n']
        self.commits = []
        for directory, url, payload in zip((self.root, self.external),
                (self.primary_url, self.external_url), self.payloads):
            directory.mkdir()
            self.git(directory, 'init', '-q')
            self.git(directory, 'remote', 'add', 'origin', url + '.git')
            (directory / 'data').mkdir()
            (directory / 'data/same.bin').write_bytes(payload)
            (directory / 'data/path with spaces.bin').write_bytes(payload + b' spaced')
            self.git(directory, 'add', 'data')
            self.git(directory, '-c', 'user.name=Audit Test', '-c', 'user.email=audit@example.invalid',
                     'commit', '-qm', 'Binary audit fixture')
            self.commits.append(self.git(directory, 'rev-parse', 'HEAD').decode().strip())
        research = self.root / 'research'
        (research / 'notebooks').mkdir(parents=True)
        from model import SECTIONS
        (research / 'notebooks/fixture.md').write_text('# Fixture\n' +
            '\n'.join('## ' + section + '\nFixture.' for section in SECTIONS))
        sources = [{'repository': url, 'commit': commit, 'path': 'data/same.bin'}
            for url, commit in zip((self.primary_url, self.external_url), self.commits)]
        artifacts = [dict(source, description='Binary fixture', sha256=hashlib.sha256(payload).hexdigest())
            for source, payload in zip(sources, self.payloads)]
        # Duplicate references are counted as evidence entries, while object reads may be cached.
        artifacts.append(copy.deepcopy(artifacts[0]))
        self.registry = {'schema_version': 1, 'edges': [], 'nodes': [{
            'id': 'fixture', 'title': 'Fixture', 'stage': 'research', 'status': 'completed',
            'evidence_kind': 'documentation', 'created_at': '2026-01-01T00:00:00Z',
            'updated_at': '2026-01-01T00:00:00Z', 'question': 'Fixture?', 'outcome': 'Fixture.',
            'next_steps': 'Fixture.', 'metadata_notes': 'Synthetic fixture only.',
            'notebook': 'research/notebooks/fixture.md', 'software': [], 'parts': [],
            'sources': sources, 'artifacts': artifacts}]}
        (research / 'project.json').write_text(json.dumps({'schema_version': 1,
            'name': 'Fixture', 'output': 'research-site', 'repositories': []}))
        (research / 'source-map.json').write_text(json.dumps({'sources': {}}))
        runtime = self.root / 'tools/research-workflow'
        runtime.mkdir(parents=True)
        (runtime / 'PROVENANCE.json').write_text(json.dumps({'version': 'fixture', 'files': {}}))
        self.save()

    def git(self, root, *args):
        return subprocess.check_output(['git', *args], cwd=root)

    def save(self):
        (self.root / 'research/registry.json').write_text(json.dumps(self.registry))

    def track_processes(self):
        processes = []
        original = subprocess.Popen
        def start(*args, **kwargs):
            process = original(*args, **kwargs)
            if process.args[:3] == ['git', 'cat-file', '--batch']:
                processes.append((Path(kwargs['cwd']), process))
            return process
        return processes, patch.object(AUDIT.subprocess, 'Popen', side_effect=start)

    def assert_closed(self, processes):
        self.assertEqual({root for root, _ in processes}, {self.root, self.external})
        self.assertEqual(len(processes), 2)
        for _, process in processes:
            self.assertIsNotNone(process.poll())
            self.assertTrue(process.stdin.closed)
            self.assertTrue(process.stdout.closed)

    def test_audit_preserves_git_show_hashes_counts_and_uses_one_process_per_repository(self):
        expected = [self.git(directory, 'show', commit + ':data/same.bin')
            for directory, commit in zip((self.root, self.external), self.commits)]
        self.assertEqual(expected, self.payloads)
        processes, recording = self.track_processes()
        with recording:
            report = AUDIT.check(self.root, {self.external_url: self.external})
        self.assertEqual(report['verified_artifacts'], 3)
        self.assertEqual(report['nodes'], 1)
        self.assert_closed(processes)

    def test_reader_preserves_spaced_paths_binary_contents_and_framing_after_missing_blob(self):
        self.assertTrue(hasattr(AUDIT, 'GitBatch'), 'Batch reader is not implemented')
        with AUDIT.GitBatch(self.root) as reader:
            self.assertEqual(reader.read(self.commits[0], 'data/path with spaces.bin'), self.payloads[0] + b' spaced')
            with self.assertRaisesRegex(ValueError, 'missing.*does-not-exist'):
                reader.read(self.commits[0], 'does-not-exist')
            self.assertEqual(reader.read(self.commits[0], 'data/same.bin'), self.payloads[0])
            # Preserve git-show semantics for directory references too.
            self.assertEqual(reader.read(self.commits[0], 'data'), self.git(self.root, 'show', self.commits[0] + ':data'))
        self.assertIsNotNone(reader.process.poll())
        self.assertTrue(reader.process.stdin.closed)
        self.assertTrue(reader.process.stdout.closed)

    def test_hash_mismatch_still_fails_and_closes_all_repository_processes(self):
        self.registry['nodes'][0]['artifacts'][1]['sha256'] = '0' * 64
        self.save()
        processes, recording = self.track_processes()
        with recording:
            with self.assertRaisesRegex(ValueError, 'Historical artifact hash mismatch: fixture data/same.bin'):
                AUDIT.check(self.root, {self.external_url: self.external})
        self.assert_closed(processes)

    def test_missing_source_blob_still_fails_and_closes_all_repository_processes(self):
        self.registry['nodes'][0]['sources'][1]['path'] = 'missing-file.bin'
        self.save()
        processes, recording = self.track_processes()
        with recording:
            with self.assertRaisesRegex((ValueError, subprocess.CalledProcessError), 'missing-file.bin'):
                AUDIT.check(self.root, {self.external_url: self.external})
        self.assert_closed(processes)


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Admit and supervise one bounded command on this macOS/Linux execution host."""
import argparse
import contextlib
import fcntl
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

MIB = 1024 ** 2
GIB = 1024 ** 3
POLICY_PATH = Path(__file__).resolve().parents[1] / 'references/dispatch-policy.json'
BOUNDS = {'min_free_disk_gib': (0, 1000000),
          'min_available_memory_mib': (0, 1000000000),
          'max_concurrent_jobs': (1, 64), 'memory_limit_mib': (1, 1000000000),
          'scratch_limit_mib': (0.001, 1000000000), 'timeout_seconds': (0.05, 86400),
          'poll_seconds': (0.01, 60), 'output_limit_mib': (0.001, 64)}


class AdmissionDenied(ValueError):
    """A fresh capacity check or active reservation prevents this launch."""


def load_policy(path=None):
    policy = json.loads(POLICY_PATH.read_text())
    if path is not None:
        supplied = json.loads(Path(path).read_text())
        if not isinstance(supplied, dict) or set(supplied) - set(policy):
            raise ValueError('Policy must be an object containing only supported keys')
        policy.update(supplied)
    if type(policy.get('schema_version')) is not int or policy['schema_version'] != 1:
        raise ValueError('Unsupported policy schema_version')
    for key, (low, high) in BOUNDS.items():
        value = policy[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError('Invalid policy value: ' + key)
    if type(policy['max_concurrent_jobs']) is not int:
        raise ValueError('max_concurrent_jobs must be an integer')
    return policy


def _capture(command):
    return subprocess.run(command, check=True, capture_output=True, text=True,
                          timeout=3).stdout


def telemetry(workspace):
    """Return host observations; macOS reclaimable-memory estimate is labelled."""
    result = {'disk_free_bytes': None, 'memory_available_bytes': None,
              'memory_total_bytes': None, 'memory_source': None,
              'memory_is_estimate': False, 'memory_pressure': 'unknown', 'errors': []}
    try:
        result['disk_free_bytes'] = shutil.disk_usage(workspace).free
    except OSError as error:
        result['errors'].append('disk: ' + str(error))
    try:
        if sys.platform.startswith('linux'):
            rows = dict(re.findall(r'^(\w+):\s+(\d+) kB$',
                                   Path('/proc/meminfo').read_text(), re.M))
            available, total = int(rows['MemAvailable']) * 1024, int(rows['MemTotal']) * 1024
            if total <= 0 or available < 0 or available > total:
                raise ValueError('Invalid Linux memory counts')
            result.update(memory_available_bytes=available,
                          memory_total_bytes=total,
                          memory_source='/proc/meminfo', memory_pressure='normal')
        elif sys.platform == 'darwin':
            text = _capture(['/usr/bin/memory_pressure', '-Q'])
            match = re.search(r'System-wide memory free percentage:\s*(\d+)%', text)
            if match is None or not 0 <= int(match[1]) <= 100:
                raise ValueError('memory_pressure did not report a valid free percentage')
            total = int(_capture(['/usr/sbin/sysctl', '-n', 'hw.memsize']).strip())
            if total <= 0:
                raise ValueError('Invalid physical memory size')
            result.update(memory_available_bytes=total * int(match[1]) // 100,
                          memory_total_bytes=total, memory_source='memory_pressure -Q + hw.memsize',
                          memory_is_estimate=True,
                          memory_pressure='estimated_low' if int(match[1]) < 5 else 'estimated_normal')
        else:
            raise ValueError('Only macOS and Linux memory telemetry is supported')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        result['errors'].append('memory: ' + str(error))
    return result


def admission_reasons(snapshot, policy, jobs=(), include_new=True):
    reasons = []
    if snapshot.get('memory_pressure') not in ('normal', 'estimated_normal'):
        reasons.append('memory pressure unknown or elevated')
    if snapshot.get('process_rss_available') is False:
        reasons.append('process memory observation unavailable')
    disk = snapshot.get('disk_free_bytes')
    memory = snapshot.get('memory_available_bytes')
    count = len(jobs) + int(include_new)
    if count > policy['max_concurrent_jobs']:
        reasons.append('concurrent job limit')
    disk_reserve = sum(job['scratch_reservation_bytes'] for job in jobs)
    memory_reserve = sum(job['memory_reservation_bytes'] for job in jobs)
    if include_new:
        disk_reserve += int(policy['scratch_limit_mib'] * MIB)
        memory_reserve += int(policy['memory_limit_mib'] * MIB)
    if disk is None or disk < policy['min_free_disk_gib'] * GIB + disk_reserve:
        reasons.append('disk unavailable or below floor plus reservations')
    if memory is None or memory < policy['min_available_memory_mib'] * MIB + memory_reserve:
        reasons.append('memory unavailable or below floor plus reservations')
    return reasons


def _snapshot(workspace, state, probe_processes=False):
    result = dict(telemetry(workspace))
    result['errors'] = list(result.get('errors', []))
    result['disk_filesystems'] = [{'path': str(workspace),
                                  'free_bytes': result['disk_free_bytes']}]
    try:
        state_free = shutil.disk_usage(state).free
        result['disk_filesystems'].append({'path': str(state), 'free_bytes': state_free})
        if result['disk_free_bytes'] is not None:
            result['disk_free_bytes'] = min(result['disk_free_bytes'], state_free)
    except OSError as error:
        result['disk_free_bytes'] = None
        result['errors'].append('state/scratch disk: ' + str(error))
    if probe_processes:
        try:
            group_rss_bytes(os.getpgrp())
            result['process_rss_available'] = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result['process_rss_available'] = False
            result['errors'].append('process memory: ' + str(error))
    return result


def default_state_root():
    base = Path(os.environ.get('XDG_STATE_HOME', str(Path.home() / '.local/state')))
    return base / 'autonomousrover-dispatch'


def _safe_directory(path):
    path = Path(path).absolute()
    # Reject symlinks in the state path, allowing only the OS /var -> /private/var alias.
    for item in [*reversed(path.parents), path]:
        if item.is_symlink() and str(item) != '/var':
            raise ValueError('State path contains a symlink: ' + str(item))
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not path.is_dir() or path.stat().st_uid != os.getuid():
        raise ValueError('State directory must be a directory owned by this user')
    if path.stat().st_mode & 0o077:
        raise ValueError('State directory must be private (chmod 700)')
    return path


def _atomic(path, value):
    if path.is_symlink():
        raise ValueError('Refusing symlink state file')
    fd, name = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, sort_keys=True); stream.write('\n')
            stream.flush(); os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@contextlib.contextmanager
def _locked(state):
    state = _safe_directory(state)
    flags = os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(state / 'dispatch.lock', flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        host_path = state / 'host.json'
        if host_path.is_symlink():
            raise ValueError('Refusing symlink host identity')
        if host_path.exists():
            if json.loads(host_path.read_text()) != {'hostname': socket.gethostname()}:
                raise ValueError('State belongs to a different host; use host-local state')
        else:
            _atomic(host_path, {'hostname': socket.gethostname()})
        yield state
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN); os.close(fd)


def _pid_alive(pid):
    try:
        if type(pid) is not int or pid <= 0:
            raise ValueError('Invalid reservation owner PID')
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return None


def _group_alive(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return None
    try:
        rows = _capture(['/bin/ps', '-axo', 'pgid=,state='])
        states = [fields[1] for row in rows.splitlines()
                  if len(fields := row.split()) == 2 and int(fields[0]) == pgid]
        return any(not value.startswith('Z') for value in states)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _active(state):
    path = state / 'active.json'
    if path.is_symlink():
        raise ValueError('Refusing symlink reservation file')
    jobs = json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(jobs, dict):
        raise ValueError('Invalid reservation state')
    # Old timestamps are never evidence of death. Unknown liveness keeps the slot.
    retained = {}
    for name, job in jobs.items():
        owner_alive = _pid_alive(job['owner_pid'])
        group_alive = _group_alive(job['process_group']) if job.get('process_group') else False
        if owner_alive is not False or group_alive is not False:
            retained[name] = job
    return retained


def inspect_jobs(state):
    with _locked(state) as state:
        jobs = _active(state)
        _atomic(state / 'active.json', jobs)
        return list(jobs.values())


def _job_id(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value):
        raise ValueError('job-id must be 1-64 letters/digits/underscores/hyphens')


@contextlib.contextmanager
def reservation(state, workspace, policy, job_id, snapshot):
    _job_id(job_id)
    with _locked(state) as state:
        jobs = _active(state)
        fresh = snapshot() if callable(snapshot) else snapshot
        reasons = admission_reasons(fresh, policy, list(jobs.values()))
        if job_id in jobs:
            reasons.append('job-id already reserved')
        if reasons:
            raise AdmissionDenied('; '.join(reasons))
        jobs[job_id] = {'job_id': job_id, 'owner_pid': os.getpid(),
                        'heartbeat_at': time.time(), 'workspace': str(workspace),
                        'scratch_reservation_bytes': int(policy['scratch_limit_mib'] * MIB),
                        'memory_reservation_bytes': int(policy['memory_limit_mib'] * MIB)}
        _atomic(state / 'active.json', jobs)
    try:
        yield jobs[job_id]
    finally:
        with _locked(state) as state:
            jobs = _active(state)
            if job_id in jobs and jobs[job_id]['owner_pid'] == os.getpid():
                pgid = jobs[job_id].get('process_group')
                if not pgid or _group_alive(pgid) is False:
                    del jobs[job_id]
            _atomic(state / 'active.json', jobs)


def _heartbeat(state, job_id, process_group=None):
    with _locked(state) as state:
        jobs = _active(state)
        if job_id not in jobs or jobs[job_id]['owner_pid'] != os.getpid():
            raise ValueError('Lost owned reservation')
        jobs[job_id]['heartbeat_at'] = time.time()
        if process_group is not None:
            jobs[job_id]['process_group'] = process_group
        _atomic(state / 'active.json', jobs)


def group_rss_bytes(pgid):
    text = _capture(['/bin/ps', '-axo', 'pgid=,rss='])
    return sum(int(fields[1]) * 1024 for line in text.splitlines()
               if len(fields := line.split()) == 2 and int(fields[0]) == pgid)


def _scratch_bytes(path):
    if path.is_symlink():
        raise ValueError('Owned scratch directory was replaced by a symlink')
    total = 0
    for root, directories, files in os.walk(path, followlinks=False):
        directories[:] = [d for d in directories if not (Path(root) / d).is_symlink()]
        for filename in files:
            item = Path(root) / filename
            try:
                total += item.lstat().st_size
            except FileNotFoundError:
                pass
    return total


def _terminate_group(process):
    # start_new_session=True makes this group exclusively owned by this launch.
    try:
        # Confirm the child's session/group identity before signaling it.
        if process.poll() is None and os.getpgid(process.pid) != process.pid:
            raise RuntimeError('Child process group is not owned by this launcher')
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + 0.5
    while time.monotonic() < deadline:
        process.poll()
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.02)
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_job(workspace, state, policy, job_id, command):
    _job_id(job_id)
    workspace = Path(workspace).resolve(strict=True)
    if not workspace.is_dir() or not command or not all(isinstance(s, str) and s for s in command):
        raise ValueError('An existing workspace and nonempty argument list are required')
    state = _safe_directory(state)
    jobs_root = _safe_directory(state / 'jobs')
    job_root = jobs_root / job_id
    job_root.mkdir(mode=0o700)  # Refuse an existing run rather than overwrite its evidence.
    checkpoint = job_root / 'checkpoint.json'
    record = {'schema_version': 1, 'job_id': job_id, 'status': 'checking',
              'checkpoint': str(checkpoint), 'workspace': str(workspace),
              'started_at': time.time(), 'command': command, 'exit_code': None,
              'scratch_path': None, 'reason': None, 'policy': policy}
    _atomic(checkpoint, record)
    process = None
    selector = None
    scratch = None
    lease = None
    admitted = False
    stopped = [False]
    old_handlers = {}
    def interrupt(signum, frame):
        stopped[0] = True
    try:
        first = _snapshot(workspace, state, probe_processes=True)
        record['telemetry'] = first
        lease = reservation(state, workspace, policy, job_id, lambda: _snapshot(workspace, state, probe_processes=True))
        lease.__enter__()
        admitted = True
        # Freshness and admission are serialized with all other launches.
        scratch = Path(tempfile.mkdtemp(prefix='scratch-', dir=job_root))
        record['scratch_path'] = str(scratch)
        environment = dict(os.environ, TMPDIR=str(scratch), TMP=str(scratch), TEMP=str(scratch))
        for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                         'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']:
            environment[variable] = '1'
        if __import__('threading').current_thread() is __import__('threading').main_thread():
            for signum in (signal.SIGINT, signal.SIGTERM):
                old_handlers[signum] = signal.signal(signum, interrupt)
        process = subprocess.Popen(command, cwd=workspace, env=environment,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        record.update(status='running', process_group=process.pid)
        _heartbeat(state, job_id, process.pid)
        _atomic(checkpoint, record)
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        start = time.monotonic(); next_check = start
        reason = None; written = 0; limit = int(policy['output_limit_mib'] * MIB)
        with (job_root / 'output.log').open('xb') as output:
            while True:
                now = time.monotonic()
                if stopped[0]:reason = 'interrupted'
                elif now - start >= policy['timeout_seconds']:reason = 'timeout'
                if now >= next_check:
                    snap = _snapshot(workspace, state); record['telemetry'] = snap
                    if admission_reasons(snap, policy, include_new=False):reason = reason or 'capacity_lost'
                    try:
                        rss = group_rss_bytes(process.pid)
                        record['group_rss_bytes'] = rss
                        if rss > policy['memory_limit_mib'] * MIB:reason = reason or 'memory_limit'
                    except (OSError, ValueError, subprocess.SubprocessError):
                        reason = reason or 'memory_telemetry_lost'
                    if _scratch_bytes(scratch) > policy['scratch_limit_mib'] * MIB:
                        reason = reason or 'scratch_limit'
                    record['heartbeat_at'] = time.time()
                    _heartbeat(state, job_id); _atomic(checkpoint, record)
                    next_check = now + policy['poll_seconds']
                for key, events in selector.select(timeout=min(policy['poll_seconds'], 0.1)):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if chunk:
                        allowed = min(len(chunk), max(0, limit - written))
                        output.write(chunk[:allowed]); output.flush(); written += allowed
                        if allowed < len(chunk):reason = reason or 'output_limit'
                    else:selector.unregister(key.fileobj)
                if reason is not None:
                    _terminate_group(process); break
                if process.poll() is not None:
                    # The leader can exit with background descendants still alive.
                    _terminate_group(process)
                    if not selector.get_map():break
            selector.close()
        process.wait(timeout=3)
        record.update(exit_code=process.returncode, reason=reason,
                      status=('interrupted' if reason == 'interrupted' else 'terminated') if reason
                      else ('succeeded' if process.returncode == 0 else 'failed'))
    except AdmissionDenied as error:
        record.update(status='denied', reason=str(error))
    except BaseException as error:
        record.update(status='failed', reason=type(error).__name__ + ': ' + str(error))
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            record.update(status='interrupted', reason='interrupted')
    finally:
        try:
            if selector is not None:
                selector.close()
            if process is not None:
                try:
                    _terminate_group(process)
                    process.wait(timeout=3)
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    record.update(status='failed', reason='cleanup_failed', cleanup_error=str(error))
                if process.stdout is not None:
                    process.stdout.close()
            if scratch is not None:
                if scratch.is_symlink() or scratch.parent != job_root:
                    record.update(status='failed', reason='unsafe_scratch_cleanup')
                else:
                    try:
                        shutil.rmtree(scratch)
                    except OSError as error:
                        record.update(status='failed', reason='scratch_cleanup_failed', cleanup_error=str(error))
            record['finished_at'] = time.time()
            try:
                _atomic(checkpoint, record)
            except OSError as error:
                record.update(status='failed', reason='checkpoint_write_failed', checkpoint_error=str(error))
        finally:
            for signum, previous in old_handlers.items():
                signal.signal(signum, previous)
            # Release only if the owned process group is demonstrably gone.
            # A live or unobservable orphan keeps its reservation for inspection.
            if admitted:
                try:
                    lease.__exit__(None, None, None)
                except (OSError, ValueError, KeyError) as error:
                    record.update(status='failed', reason='reservation_cleanup_failed', reservation_error=str(error))
                    try:
                        _atomic(checkpoint, record)
                    except OSError:
                        pass
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('status', 'check', 'run'):
        current = sub.add_parser(action)
        current.add_argument('--workspace', type=Path, required=True)
        current.add_argument('--policy', type=Path)
        current.add_argument('--state-root', type=Path, default=default_state_root())
        if action == 'run':
            current.add_argument('--job-id', required=True)
            current.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    try:
        policy = load_policy(args.policy)
        if args.action == 'run':
            command = args.command[1:] if args.command[:1] == ['--'] else args.command
            result = run_job(args.workspace, args.state_root, policy, args.job_id, command)
            code = 0 if result['status'] == 'succeeded' else 2
        else:
            with _locked(args.state_root) as state:
                jobs = list(_active(state).values()); snap = _snapshot(args.workspace, state, probe_processes=True)
                reasons = admission_reasons(snap, policy, jobs)
            result = {'status': 'ready' if not reasons else 'denied', 'telemetry': snap,
                      'active_jobs': jobs, 'reasons': reasons, 'policy': policy,
                      'state_root': str(args.state_root)}
            code = 0 if args.action == 'status' or not reasons else 2
        print(json.dumps(result, sort_keys=True))
        return code
    except (OSError, ValueError, KeyError) as error:
        print(json.dumps({'status': 'error', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())

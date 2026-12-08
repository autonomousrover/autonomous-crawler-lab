/* Playwright 1.65.2 detaches browser children on POSIX. Keep this executable
 * in the dispatcher's group for RSS accounting and terminal cleanup. */
const childProcess = require('node:child_process');
const path = require('node:path');

const executable = process.env.MECHANICAL_R2_OWNED_BROWSER;
if (!executable || !path.isAbsolute(executable)) {
  throw new Error('An exact absolute path for the owned browser is required');
}

const spawn = childProcess.spawn;
const kill = process.kill;
const browserPids = new Set();

childProcess.spawn = function spawnInOwnedGroup(command, args, options) {
  if (command !== executable) return spawn.apply(this, arguments);
  const child = spawn.call(this, command, args, {...options, detached: false});
  if (child.pid) {
    browserPids.add(child.pid);
    child.once('exit', () => browserPids.delete(child.pid));
  }
  return child;
};

process.kill = function killOwnedBrowser(pid, signal) {
  // Playwright uses a negative PID to force-close its normally detached
  // browser. The dispatcher's final cleanup owns the full process group.
  return kill.call(this, browserPids.has(-pid) ? -pid : pid, signal);
};

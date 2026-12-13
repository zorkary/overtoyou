import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


CLI = [sys.executable, str(Path(__file__).resolve().with_name("overtoyou-gpu"))]
ARGUMENT_MARKER = "sample-argument-only"
WORKER = """
from pathlib import Path
import sys

root = Path.cwd().parent
with (root / 'exclusive').open('x'):
    with (root / 'order').open('a') as log:
        print(Path.cwd().name, file=log)
    sys.stdin.read(1)
(root / 'exclusive').unlink()
"""


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.queue = self.root / "queue"
        self.env = dict(PATH=os.defpath, HOME=str(self.root), TMPDIR=str(self.root),
                        OVERTOYOU_GPU_DIR=str(self.queue), PYTHONDONTWRITEBYTECODE="1")

    def cli(self, *args):
        return subprocess.run(CLI + list(args), cwd=self.root, env=self.env,
                              capture_output=True, text=True, timeout=2)

    def expect(self, *workers):
        expected = [(p.cwd_name, "waiting" if i else "running", p.pid)
                    for i, p in enumerate(workers)]
        deadline = time.monotonic() + 1.5
        while True:
            result = self.cli("status", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(ARGUMENT_MARKER, result.stdout + result.stderr)
            rows = json.loads(result.stdout)
            actual = [(r["label"], r["state"], r["pid"]) for r in rows]
            if actual == expected or time.monotonic() >= deadline:
                self.assertEqual(actual, expected)
                return
            time.sleep(0.02)

    @staticmethod
    def cleanup_worker(p):
        if p.poll() is None:
            p.kill()
        p.wait(timeout=1)
        p.stdin.close()

    def start(self, name, script=WORKER):
        cwd = self.root / name
        cwd.mkdir()
        p = subprocess.Popen(CLI + ["--label", name, "--", sys.executable,
                                    "-c", script, ARGUMENT_MARKER],
                             cwd=cwd, env=self.env, stdin=subprocess.PIPE)
        p.cwd_name = name
        self.addCleanup(self.cleanup_worker, p)
        return p

    def release(self, p):
        p.stdin.close()
        self.assertEqual(p.wait(timeout=1), 0)

    def test_fifo_across_directories_and_privacy(self):
        a = self.start("Raster")
        self.expect(a)
        b = self.start("Lens")
        self.expect(a, b)
        c = self.start("Slate")
        self.expect(a, b, c)
        status = self.cli("status")
        self.assertEqual(status.returncode, 0, status.stderr)
        for label in ("Raster", "Lens", "Slate"):
            self.assertIn(label, status.stdout)
        self.assertNotIn(ARGUMENT_MARKER, status.stdout + status.stderr)
        for path in self.queue.rglob("*"):
            self.assertNotIn(ARGUMENT_MARKER, path.name)
            if path.is_file():
                self.assertNotIn(ARGUMENT_MARKER.encode(), path.read_bytes())

        self.release(a)
        self.expect(b, c)
        self.release(b)
        self.release(c)
        self.expect()
        self.assertEqual((self.root / "order").read_text().splitlines(),
                         ["Raster", "Lens", "Slate"])

    def test_cancel_and_timeout(self):
        a = self.start("Raster")
        self.expect(a)
        b = self.start("Lens")
        self.expect(a, b)
        b.terminate()
        b.wait(timeout=1)
        self.expect(a)
        for seconds in ("0", "1"):
            before = time.monotonic()
            result = self.cli("--timeout", seconds, "--", "/usr/bin/true")
            elapsed = time.monotonic() - before
            self.assertEqual(result.returncode, 75, result.stderr)
            if seconds == "0":
                self.assertLess(elapsed, 0.8)
            else:
                self.assertGreaterEqual(elapsed, 0.95)
            self.expect(a)
        self.release(a)
        self.expect()

    def test_killed_worker_releases_next(self):
        a = self.start("Raster", "import sys; print('ready', file=open('ready','w')); sys.stdin.read()")
        ready = self.root / "Raster" / "ready"
        deadline = time.monotonic() + 1.5
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(ready.exists())
        b = self.start("Slate")
        self.expect(a, b)
        a.kill()
        a.wait(timeout=1)
        self.release(b)
        self.expect()

    def test_argv_cwd_and_exit_code(self):
        args = ["  two words  ", "", "a\tb\nc", "--timeout", "$HOME *"]
        script = "import os,sys,json; print(json.dumps([os.getcwd(),sys.argv[1:]])); sys.exit(37)"
        result = self.cli("--timeout", "0", "--", sys.executable, "-c", script, *args)
        self.assertEqual(result.returncode, 37, result.stderr)
        self.assertEqual(json.loads(result.stdout), [str(self.root), args])

    def test_nested_invocation(self):
        result = self.cli("--", *CLI, "--", sys.executable, "-c", "print('nested')")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "nested")

    def test_status_does_not_write(self):
        self.assertEqual(self.cli("status", "--json").stdout.strip(), "[]")
        self.assertFalse(self.queue.exists())
        self.assertEqual(self.cli("--", "/usr/bin/true").returncode, 0)
        before = {p.name: p.read_bytes() for p in self.queue.iterdir()}
        self.assertEqual(self.cli("status", "--json").stdout.strip(), "[]")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.queue.iterdir()})

    def test_invalid_options_and_exit_codes(self):
        for args in [("true",), ("--timeout", "nan", "--", "true"),
                     ("--timeout", "-1", "status"), ("--label", "token=" + ARGUMENT_MARKER, "--", "true"),
                     ("--label", "one\ntwo", "--", "true"), ("--",), ("--unknown=" + ARGUMENT_MARKER,)]:
            result = self.cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(ARGUMENT_MARKER, result.stderr)
        self.assertFalse(self.queue.exists())
        result = self.cli("--", str(self.root / ARGUMENT_MARKER))
        self.assertEqual(result.returncode, 127)
        self.assertNotIn(ARGUMENT_MARKER, result.stderr)
        self.assertEqual(self.cli("--", str(self.root)).returncode, 126)

    def test_interrupted_ticket_and_unrelated_file(self):
        self.queue.mkdir(mode=0o700)
        unrelated = self.queue / "job-not-a-ticket.json"
        unrelated.touch(mode=0o600)
        stale = self.queue / ("job-" + "0" * 18 + "-" + "a" * 16 + ".json")
        stale.touch(mode=0o600)
        stale.write_text("{")
        self.assertEqual(self.cli("--", "true").returncode, 0)
        self.assertFalse(stale.exists())
        self.assertTrue(unrelated.exists())
        self.assertFalse(any(p.stat().st_mode & 0o077 for p in self.queue.iterdir()))

    def test_private_gate_and_timeout(self):
        self.queue.mkdir(mode=0o700)
        gate = self.queue / "gate"
        gate.touch(mode=0o600)
        with gate.open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.cli("--timeout", "0", "--", "true").returncode, 75)
        gate.chmod(0o644)
        self.assertEqual(self.cli("status").returncode, 126)
        gate.unlink()
        gate.symlink_to(self.root)
        self.assertEqual(self.cli("--", "true").returncode, 126)
        self.queue.chmod(0o755)
        self.assertEqual(self.cli("status").returncode, 126)

    def test_status_rejects_invalid_live_data(self):
        self.queue.mkdir(mode=0o700)
        (self.queue / "gate").touch(mode=0o600)
        job = self.queue / ("job-" + "1" * 18 + "-" + "a" * 16 + ".json")
        job.touch(mode=0o600)
        with job.open("w") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            json.dump(dict(pid=42, since=0, state="running", label="\x1b" + ARGUMENT_MARKER), stream)
            stream.flush()
            result = self.cli("status", "--json")
        self.assertEqual(result.returncode, 126)
        self.assertNotIn(ARGUMENT_MARKER, result.stdout + result.stderr)

    def test_nested_child_with_parent_holding_ticket(self):
        script = "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"
        result = self.cli("--", sys.executable, "-c", script, *CLI, "--timeout", "0", "--", "true")
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()

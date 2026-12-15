"""Contract tests for the sibling overtoyou executable."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import runpy
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

CLI = Path(__file__).resolve().with_name("overtoyou")
BASE, HEAD, OTHER = ("a" * 40, "b" * 40, "c" * 40)
CLAIM = ("claim", "build", "--branch", "feature", "--base", BASE)
REFS = ("--base", BASE, "--head", HEAD)
CHECK = ("check", "build", *REFS)


class OverToYouTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.store = self.root / "tasks"
        self.store.mkdir(mode=0o700)
        self.env = dict(PATH=os.defpath, HOME=str(self.root), TMPDIR=str(self.root),
                        OVERTOYOU_DIR=str(self.store), PYTHONDONTWRITEBYTECODE="1")

    def invoke(self, *args, agent="raster", project="demo", cwd=None):
        return subprocess.run(
            [sys.executable, str(CLI), "--project", project, "--as", agent, "--json", *args],
            cwd=cwd or self.root, env=self.env, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=4)

    def cli(self, *args, fail=False, **kwargs):
        result = self.invoke(*args, **kwargs)
        assertion = self.assertGreater if fail else self.assertEqual
        assertion(result.returncode, 0, result)
        if not fail:
            return json.loads(result.stdout)

    def task(self, **expected):
        row, = self.cli("status")["tasks"]
        self.assertEqual(row["task"], "build")
        for key, value in expected.items():
            self.assertEqual(row[key], value, key)
        return row

    def test_read_only_and_project_isolation(self):
        status = self.cli("status")
        self.assertEqual((status["tasks"], status["unread"]), ([], 0))
        self.assertEqual(self.cli("inbox"), [])
        self.assertEqual(list(self.store.iterdir()), [])
        self.cli(*CLAIM)
        self.cli("send", "slate", "review", "--task", "build")
        self.assertEqual(self.cli("status", project="other", agent="slate")["tasks"], [])
        self.assertEqual(self.cli("inbox", project="other", agent="slate"), [])
        self.cli(*CLAIM, project="other", agent="slate")
        self.task(owner="raster")

    def test_concurrent_claim(self):
        agents = ("raster", "lens", "slate")
        start = threading.Barrier(len(agents), timeout=3)

        def compete(agent):
            cwd = self.root / agent
            cwd.mkdir(mode=0o700)
            start.wait()
            return self.invoke(*CLAIM, agent=agent, cwd=cwd)

        with ThreadPoolExecutor(max_workers=len(agents)) as pool:
            results = list(pool.map(compete, agents))
        codes = [r.returncode for r in results]
        self.assertEqual(codes.count(0), 1, results)
        self.assertGreaterEqual(min(codes), 0)
        self.task(owner=agents[codes.index(0)], state="active")

    def test_claim_and_lifecycle(self):
        self.cli(*CLAIM)
        self.cli(*CLAIM)
        self.cli(*CLAIM, agent="lens", fail=True)
        self.cli(*CLAIM[:-1], OTHER, fail=True)
        self.cli("claim", "build", "--branch", "changed", "--base", BASE, fail=True)
        self.task(owner="raster", branch="feature", base=BASE, state="active")
        self.cli("block", "build", "waiting", agent="slate", fail=True)
        self.cli("block", "build", "waiting")
        self.task(state="blocked", reason="waiting")
        self.cli("resume", "build", agent="lens", fail=True)
        self.cli("resume", "build")
        self.task(state="active")
        self.cli("done", "build", agent="slate", fail=True)
        self.cli("done", "build")
        self.assertEqual(self.cli("status")["tasks"], [])
        done, = self.cli("status", "--all")["tasks"]
        self.assertEqual((done["task"], done["state"]), ("build", "done"))

    def test_inbox(self):
        self.cli(*CLAIM)
        self.cli("send", "lens", "review", "--task", "build")
        msg, = self.cli("inbox", agent="lens")
        self.assertEqual([msg[k] for k in ("sender", "recipient", "body", "task")],
                         ["raster", "lens", "review", "build"])
        self.assertEqual(self.cli("inbox"), [])
        self.cli("ack", str(msg["id"]), agent="slate", fail=True)
        self.assertEqual(self.cli("status", agent="lens")["unread"], 1)
        self.assertEqual(self.cli("inbox", agent="lens"), [msg])
        self.cli("ack", str(msg["id"]), agent="lens")
        self.assertEqual(self.cli("inbox", agent="lens"), [])
        self.assertEqual(self.cli("status", agent="lens")["unread"], 0)

    def test_merge_gate_and_handoff(self):
        self.cli(*CLAIM)
        self.cli(*CHECK, fail=True)
        self.cli("ready", "build", *REFS, agent="slate", fail=True)
        self.cli("ready", "build", *REFS, "--pr", "42")
        self.cli(*CHECK)
        self.cli(*CHECK, agent="lens", fail=True)
        for base, head in [(OTHER, HEAD), (BASE, OTHER), (BASE[:8], HEAD), (BASE, HEAD[:8])]:
            self.cli("check", "build", "--base", base, "--head", head, fail=True)
        before = self.task(state="ready", base=BASE, head=HEAD)
        self.assertEqual(str(before["pr"]), "42")
        self.cli("handoff", "build", "lens", "take over")
        self.cli(*CHECK, fail=True)
        self.cli(*CHECK, agent="lens", fail=True)
        msg, = self.cli("inbox", agent="lens")
        self.assertEqual((msg["kind"], msg["task"], msg["body"]), ("handoff", "build", "take over"))
        self.cli("ack", str(msg["id"]), agent="lens", fail=True)
        self.cli("accept", "build", agent="slate", fail=True)
        self.task(owner="raster", pending="lens", state="ready")
        self.assertEqual(self.cli("inbox", agent="lens"), [msg])
        self.cli("accept", "build", agent="lens")
        self.task(owner="lens", pending=before["pending"], state="ready",
                  branch="feature", base=BASE, head=HEAD, pr=before["pr"])
        self.assertEqual(self.cli("inbox", agent="lens"), [])
        self.cli(*CHECK, fail=True)
        self.cli(*CHECK, agent="lens")
        self.cli("done", "build", agent="lens")
        self.cli(*CHECK, agent="lens", fail=True)


    def test_watch_and_cancel(self):
        self.cli(*CLAIM)
        self.cli("watch", "build", agent="slate")
        self.cli("block", "build", "slow tests")
        msg, = self.cli("inbox", agent="slate")
        self.assertEqual((msg["kind"], msg["body"]), ("update", "block: slow tests"))
        self.cli("unwatch", "build", agent="slate")
        self.cli("resume", "build")
        self.cli("handoff", "build", "lens", "take over")
        self.cli("cancel", "build")
        self.cli("accept", "build", agent="lens", fail=True)
        self.task(owner="raster", pending=None)
        self.assertEqual(self.cli("inbox", agent="slate"), [msg])

    def test_private_store(self):
        self.cli(*CLAIM)
        self.cli("claim", "other", "--branch", "feature", fail=True)
        for text in ["token=canary", "https://example.invalid", "/Users/example/data", "x\ny"]:
            self.cli("send", "slate", text, fail=True)
        db, = self.store.iterdir()
        self.assertFalse(db.stat().st_mode & 0o077)
        self.store.chmod(0o755)
        self.cli("status", fail=True)

    def test_join_and_empty_views(self):
        self.assertEqual(self.cli("agents"), [])
        self.assertFalse(any(self.cli("summary").values()))
        self.cli("thread", "missing", fail=True)
        self.assertEqual(list(self.store.iterdir()), [])
        for _ in range(2):
            self.assertIn("summary", self.cli("join", agent="new.7")["next"])
        self.cli("claim", "plan", agent="unlisted")
        self.assertEqual(self.cli("agents"), ["new.7"])
        self.assertEqual(self.cli("agents", project="elsewhere"), [])

    def test_legacy(self):
        path = self.store / "demo.sqlite3"
        path.touch(mode=0o600)
        db = sqlite3.connect(path)
        try:
            db.executescript("""
                CREATE TABLE tasks(task TEXT PRIMARY KEY,owner TEXT,state TEXT,pending TEXT,
                    branch TEXT,base TEXT,head TEXT,pr INTEGER,reason TEXT,updated TEXT);
                CREATE TABLE messages(id INTEGER PRIMARY KEY,sender TEXT,recipient TEXT,
                    task TEXT,kind TEXT,body TEXT,created TEXT,seen TEXT);
                CREATE TABLE watches(task TEXT,agent TEXT,PRIMARY KEY(task,agent));
                INSERT INTO tasks(task,owner,state,pending,updated)
                    VALUES('build','old','active','new','then');
                INSERT INTO messages VALUES(7,'old','new','build','handoff','review','then',NULL);
            """)
        finally:
            db.close()
        before = path.read_bytes()
        self.assertEqual(self.cli("agents"), [])
        self.assertEqual(self.cli("thread", "build")["history"], [])
        self.assertEqual(self.cli("summary", agent="new")["accept"][0]["task"], "build")
        self.assertEqual(path.read_bytes(), before)
        self.cli("accept", "build", agent="new")
        self.task(owner="new", pending=None)
        view = self.cli("thread", "build", agent="new")
        self.assertEqual(view["history"][0]["action"], "accept")
        self.assertEqual(view["messages"][0]["id"], 7)
        self.assertIsNotNone(view["messages"][0]["seen"])

    def test_dependency(self):
        claim = ("claim", "build", "--after", "plan")
        self.cli(*claim, fail=True)
        self.cli("claim", "plan", "--after", "plan", fail=True)
        self.cli("claim", "plan")
        self.cli(*claim, "--after", "plan", fail=True)
        self.cli(*claim)
        self.cli(*claim)
        self.cli("claim", "build", fail=True)
        self.cli("ready", "plan", *REFS)
        self.cli("ready", "build", *REFS, fail=True)
        self.cli("handoff", "build", "ivy", "continue")
        self.cli("accept", "build", agent="ivy")
        self.cli("done", "build", agent="ivy", fail=True)
        self.assertEqual(self.cli("summary")["waiting"][0]["after"], "plan")
        self.cli("done", "plan")
        self.assertEqual(self.cli("summary")["active"][0]["task"], "build")
        self.cli("ready", "build", *REFS, agent="ivy")
        self.assertEqual(self.cli("summary")["ready"][0]["task"], "build")
        self.cli("done", "build", agent="ivy")
        self.assertEqual(self.cli("thread", "build")["after_state"], "done")

    def test_thread_scope(self):
        self.cli(*CLAIM)
        self.cli(*CLAIM)
        self.cli("claim", "other")
        self.cli("send", "ivy", "elsewhere", "--task", "other")
        self.cli("send", "ivy", "general")
        self.cli("send", "third", "private", "--task", "build")
        self.cli("send", "ivy", "visible", "--task", "build")
        self.cli("block", "build", "waiting on review")
        self.assertEqual(self.cli("summary")["blocked"][0]["reason"], "waiting on review")
        self.cli("resume", "build")
        self.cli("handoff", "build", "third", "restricted")
        self.cli("cancel", "build")
        self.cli("done", "build")
        view = self.cli("thread", "build", agent="ivy")
        self.assertEqual([m["body"] for m in view["messages"]], ["visible"])
        self.assertEqual([h["action"] for h in view["history"]],
                         ["claim", "block", "resume", "handoff", "cancel", "done"])
        self.assertEqual(len(self.cli("inbox", agent="ivy")), 3)
        self.cli("ack", "4", agent="ivy")
        self.assertIsNotNone(self.cli("thread", "build", agent="ivy")["messages"][0]["seen"])

    def test_pending_race(self):
        self.cli(*CLAIM)
        self.cli("ready", "build", *REFS)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda to: self.invoke("handoff", "build", to, "review"),
                                    ("ivy", "ash")))
        self.assertEqual(sorted(r.returncode for r in results), [0, 1])
        who = self.task()["pending"]
        self.assertEqual(len(self.cli("summary")["outgoing"]), 1)
        self.assertFalse(self.cli("summary")["ready"])
        self.assertEqual(len(self.cli("summary", agent=who)["accept"]), 1)
        msg, = self.cli("inbox", agent=who)
        self.cli("ack", str(msg["id"]), agent=who, fail=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            cancel = pool.submit(self.invoke, "cancel", "build")
            accept = pool.submit(self.invoke, "accept", "build", agent=who)
        self.assertEqual(sorted([cancel.result().returncode, accept.result().returncode]), [0, 1])
        self.task(owner=who if not accept.result().returncode else "raster", pending=None)
        self.assertFalse(self.cli("summary", agent=who)["accept"])

    def test_sensitive_arguments(self):
        secret = "ghp_synthetic"
        for args in [("claim", "work", "--branch", "topic/"+secret),
                     ("claim", "work", "--branch", "topic/Users/example"),
                     ("claim", "work", "--after", secret), ("thread", secret),
                     ("join", secret)]:
            result = self.invoke(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(secret, result.stdout + result.stderr)
        self.cli("join", agent=secret, fail=True)
        self.assertEqual(list(self.store.iterdir()), [])

    def test_foreground_wait(self):
        self.cli(*CLAIM)
        with ThreadPoolExecutor(max_workers=1) as executor:
            wait = executor.submit(self.invoke, "wait", "--timeout", "3", agent="lens")
            threading.Event().wait(0.35)
            self.cli("send", "lens", "ready for review")
            result = wait.result(timeout=3)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)[0]["body"], "ready for review")
        self.cli("ack", "1", agent="lens")
        self.assertEqual(json.loads(self.invoke("wait", "--timeout", "0", agent="lens").stdout), [])

    def test_replaced_offer_and_pending_guards(self):
        self.cli(*CLAIM)
        self.cli("handoff", "build", "raster", "loop", fail=True)
        self.cli("handoff", "build", "ivy", "first")
        for args in [("block", "build", "hold"), ("ready", "build", *REFS),
                     ("done", "build"), CLAIM, ("resume", "build", "--base", OTHER)]:
            self.cli(*args, fail=True)
        self.cli("cancel", "build", agent="ivy", fail=True)
        self.cli("cancel", "build", "--offer", "1")
        self.cli("handoff", "build", "ivy", "second")
        self.cli("cancel", "build", "--offer", "1", fail=True)
        self.cli("accept", "build", "--offer", "1", agent="ivy", fail=True)
        self.cli("accept", "build", "--offer", "3", agent="ivy")
        self.task(owner="ivy", pending=None)

    def test_rebase_and_atomic_completion(self):
        self.cli(*CLAIM)
        changed = ("--base", OTHER, "--head", HEAD)
        self.cli("ready", "build", *changed, fail=True)
        self.cli("ready", "build", *REFS, "--pr", "7")
        self.cli("ready", "build", *changed, fail=True)
        self.cli("block", "build", "new base")
        self.task(state="blocked", head=None, pr=None)
        self.cli("done", "build", fail=True)
        self.cli("resume", "build", "--base", OTHER)
        self.cli(*CHECK, fail=True)
        self.cli("ready", "build", *changed)
        self.cli("done", "build", *REFS, fail=True)
        self.cli("done", "build", "--base", OTHER, "--head", BASE, fail=True)
        self.cli("done", "build", *changed)
        self.cli("resume", "build", "--base", BASE, fail=True)
        self.cli("claim", "reuse", "--branch", "feature")

    def test_failed_branch_claim_rolls_back_dependency(self):
        self.cli(*CLAIM)
        self.cli("claim", "review", "--branch", "feature", "--after", "build", fail=True)
        self.cli("claim", "review")
        self.assertIsNone(self.cli("thread", "review")["after"])

    def test_interrupted_transaction(self):
        self.cli(*CLAIM)
        # Cut the process after all transition SQL and before commit.
        driver = """
import os, runpy, sys
entry = runpy.run_path(sys.argv[1])['main']
execute = entry.__globals__['execute']
def stop(db, args):
    execute(db, args)
    os._exit(73)
entry.__globals__['execute'] = stop
sys.argv = sys.argv[1:]
entry()
"""
        result = subprocess.run([sys.executable, "-c", driver, str(CLI), "--project", "demo",
                                 "--as", "raster", "handoff", "build", "ivy", "review"],
                                cwd=self.root, env=self.env, capture_output=True, timeout=4)
        self.assertEqual(result.returncode, 73)
        self.cli("join")
        self.task(pending=None, owner="raster")
        self.assertEqual(self.cli("inbox", agent="ivy"), [])
        self.assertEqual(len(self.cli("thread", "build")["history"]), 1)

    def test_wait_is_read_only(self):
        self.store.rmdir()
        self.assertEqual(self.cli("wait", "--timeout", "0"), [])
        self.assertFalse(self.store.exists())
        self.cli("join")
        before = {p.name: p.read_bytes() for p in self.store.iterdir()}
        self.assertEqual(self.cli("wait", "--timeout", "1"), [])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.store.iterdir()})

    def test_input_errors_do_not_touch_disk(self):
        for args in [("wait", "--timeout", "-1"), ("wait", "--timeout", "3601"),
                     ("ack", str(2**100)), ("ready", "build", *REFS, "--pr", "0"),
                     ("claim", "build", "--branch", "bad//branch"),
                     ("claim", "build", "--branch", "a", "--branch", "b"),
                     ("done", "build", "--base", BASE), ("--as", "new", "join"),
                     ("send", "ivy", "test@example.invalid")]:
            self.assertEqual(self.invoke(*args).returncode, 2)
        self.assertEqual(list(self.store.iterdir()), [])

    def test_links_and_modes(self):
        self.cli(*CLAIM)
        db, = self.store.iterdir()
        db.chmod(0o640)
        self.cli("status", fail=True)
        db.chmod(0o600)
        copy = self.store / "copy"
        db.rename(copy)
        db.symlink_to(copy)
        self.cli("status", fail=True)
        db.unlink()
        os.link(copy, db)
        self.cli("status", fail=True)
        alias = self.root / "alias"
        alias.symlink_to(self.store)
        self.env["OVERTOYOU_DIR"] = str(alias)
        self.cli("join", fail=True)

    def test_data_stays_data(self):
        body = "$(touch marker) <b>review</b> 'quoted'"
        self.cli("send", "ivy", body)
        self.assertEqual(self.cli("inbox", agent="ivy")[0]["body"], body)
        self.assertFalse((self.root / "marker").exists())
        db, = self.store.iterdir()
        with sqlite3.connect(db) as conn:
            conn.execute("UPDATE messages SET body=?", ("a\x1b[2J\nb\u202e",))
        conn.close()
        result = subprocess.run([sys.executable, str(CLI), "--project", "demo", "--as", "ivy", "inbox"],
                                env=self.env, capture_output=True, text=True, timeout=4, check=True)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertNotIn("\x1b", result.stdout)
        self.assertNotIn("\u202e", result.stdout)




    def monitor(self, *extra):
        result = subprocess.run([sys.executable, str(CLI), "--project", "demo", "--json",
                                 "monitor", *extra], env=self.env, cwd=self.root,
                                capture_output=True, text=True, timeout=4, check=True)
        return json.loads(result.stdout)

    def test_monitor_no_identity_or_mutation(self):
        self.store.rmdir()
        view = self.monitor()
        self.assertEqual(view["tasks"], [])
        self.assertNotIn("queue", view)
        self.assertNotIn("title", view)
        self.assertFalse(self.store.exists())
        self.cli("join")
        self.cli(*CLAIM)
        self.cli("handoff", "build", "ivy", "restricted note")
        self.cli("send", "ivy", "restricted message")
        self.cli("claim", "review", "--after", "build")
        self.cli("block", "review", "restricted blocker")
        db, = self.store.iterdir()
        before = db.read_bytes()
        view = self.monitor()
        self.assertEqual(db.read_bytes(), before)
        self.assertEqual(view["agents"], ["raster"])
        tasks = {item["task"]: item for item in view["tasks"]}
        self.assertEqual(tasks["review"]["after"], "build")
        self.assertEqual(tasks["build"]["pending"], "ivy")
        self.assertEqual(tasks["build"]["events"][0]["action"], "handoff")
        self.assertEqual(len(self.cli("inbox", agent="ivy")), 2)
        self.assertNotIn("restricted", json.dumps(view))
        self.assertNotIn("feature", json.dumps(view))
        self.assertNotIn(BASE, json.dumps(view))
        self.cli("accept", "build", agent="ivy")
        self.cli("done", "build", agent="ivy")
        tasks = {item["task"]: item for item in self.monitor()["tasks"]}
        self.assertIsNone(tasks["review"]["after"])
        self.assertEqual(tasks["build"]["owner"], "ivy")
        self.assertEqual(tasks["build"]["state"], "done")

    def test_monitor_title_is_read_only_and_separate_from_project(self):
        self.cli(*CLAIM)
        db, = self.store.iterdir()
        before = db.read_bytes()
        title = "Fictional Project " + "x" * 46
        self.assertEqual(len(title), 64)
        view = self.monitor("--title", title)
        self.assertEqual((view["project"], view["title"]), ("demo", title))
        self.assertEqual(view["tasks"][0]["task"], "build")
        self.assertEqual(db.read_bytes(), before)
        self.assertNotIn("title", self.monitor())

    def test_monitor_title_rejects_invalid_or_duplicate_input(self):
        for options in (("--title", ""), ("--title", "   "), ("--title", "x" * 65),
                        ("--title", "Line\nbreak"), ("--title", "Hidden\u202e"),
                        ("--title", "https://example.invalid"),
                        ("--title", "Alpha", "--title", "Beta")):
            with self.subTest(options=options):
                result = self.invoke("monitor", *options)
                self.assertGreater(result.returncode, 0)
                self.assertEqual(result.stdout, "")
        self.cli("status", "--title", "Alpha", fail=True)

    def test_monitor_queue_is_optional(self):
        queue = self.root / "jobs"
        self.env["OVERTOYOU_GPU_DIR"] = str(queue)
        self.assertEqual(self.monitor("--gpu")["queue"], {"running": 0, "waiting": 0, "jobs": []})
        self.assertFalse(queue.exists())
        queue.mkdir(mode=0o700)
        queue.chmod(0o755)
        self.assertNotIn("queue", self.monitor())
        self.assertIsNone(self.monitor("--gpu")["queue"])

    def test_monitor_queue_order_elapsed_and_privacy(self):
        self.env["OVERTOYOU_GPU_DIR"] = str(self.root / "jobs")
        tool = str(CLI.with_name("overtoyou-gpu"))
        labels = ["Map preview", "<b>Labels", "Controls"]
        workers = []

        def wait_for(expected):
            deadline = time.monotonic() + 5
            while True:
                queue = self.monitor("--gpu")["queue"]
                actual = [(j["label"], j["state"]) for j in queue["jobs"]]
                if actual == expected or time.monotonic() >= deadline:
                    self.assertEqual(actual, expected)
                    return queue
                time.sleep(0.05)

        try:
            expected = []
            for label in labels:
                workers.append(subprocess.Popen(
                    [sys.executable, tool, "--label", label, "--", sys.executable,
                     "-c", "import sys; sys.stdin.read()", "hidden-argument"],
                    cwd=self.root, env=self.env, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL))
                expected.append((label, "waiting" if len(workers) > 1 else "running"))
                queue = wait_for(expected)
            self.assertNotIn("queue", self.monitor())
            self.assertEqual((queue["running"], queue["waiting"]), (1, 2))
            self.assertNotIn("hidden-argument", json.dumps(queue))
            for job in queue["jobs"]:
                self.assertEqual(set(job), {"state", "label", "seconds"})
                self.assertGreaterEqual(job["seconds"], 0)
            time.sleep(1)
            later = wait_for(expected)
            for old, new in zip(queue["jobs"], later["jobs"]):
                self.assertGreater(new["seconds"], old["seconds"])
            workers[1].terminate()
            workers[1].wait(timeout=3)
            wait_for([expected[0], expected[2]])
            workers[0].terminate()
            workers[0].wait(timeout=3)
            wait_for([(labels[2], "running")])
        finally:
            for worker in workers:
                if worker.poll() is None:
                    worker.terminate()
                worker.wait(timeout=3)
                worker.stdin.close()

    def test_browser_monitor_reports_only_recent_observed_running_disappearances(self):
        run_monitor = runpy.run_path(str(CLI))["monitor"]
        scope = run_monitor.__globals__

        def job(pid, label, state="running"):
            return dict(pid=pid, label=label, state=state, seconds=0, ticket="not public")

        first = job(101, "Tile")
        second = job(102, "Tile")
        third = job(103, "Lights")
        # Each frame is (monotonic time, GPU rows or read failure, expected release).
        frames = [
            (0, [first, job(104, "Cancelled", "waiting")], None),
            (2, [first], None),
            (4, [second], "Tile"),  # Same label, different PID.
            (6, [third], "Tile"),
            (8, [], "Lights"),
            (14, [], "Lights"),
            (18, [], "Lights"),
            (20, [], None),
            (22, [third], None),
            (24, None, None),  # GPU status unavailable.
            (26, [], None),
            (28, [first], None),
            (30, False, None),  # Board unavailable.
            (32, [], None),
            (34, [second], None),
            (43, [], None),  # Gap exceeds the stale timeout.
        ]
        samples = iter(frames)
        frame = next(samples)

        def sleep(seconds):
            nonlocal frame
            self.assertEqual(seconds, 2)
            frame = next(samples)

        def transact(*args, **kwargs):
            if frame[1] is False:
                raise sqlite3.OperationalError("fictional board read error")
            return {"project": "demo", "tasks": [], "agents": []}

        def status(*args, **kwargs):
            if frame[1] is None:
                raise subprocess.TimeoutExpired("fictional GPU status", 1)
            return SimpleNamespace(stdout=json.dumps(frame[1]))

        clock = SimpleNamespace(sleep=sleep, monotonic=lambda: frame[0], time=lambda: frame[0])
        views = []
        with patch.dict(scope, time=clock, transact=transact,
                        publish=lambda folder, view: views.append(view)), \
                patch.object(scope["signal"], "signal"), patch.object(subprocess, "run", status), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with self.assertRaises(StopIteration):
                run_monitor(SimpleNamespace(json=False, gpu=True, title=None))

        self.assertEqual(len(views), len(frames))
        for (now, rows, release), view in zip(frames, views):
            with self.subTest(now=now):
                if rows is False:
                    self.assertEqual(view, {"unavailable": True})
                    continue
                queue = view["queue"]
                if rows is None:
                    self.assertIsNone(queue)
                    continue
                self.assertEqual(queue.get("released"), release)
                self.assertEqual(set(queue), {"running", "waiting", "jobs"} |
                                 ({"released"} if release is not None else set()))
                for item in queue["jobs"]:
                    self.assertEqual(set(item), {"label", "state", "seconds"})

    def test_private_monitor_cleanup_and_escaping(self):
        from urllib.parse import unquote, urlparse
        self.cli(*CLAIM)
        db, = self.store.iterdir()
        with sqlite3.connect(db) as conn:
            conn.execute("UPDATE tasks SET owner=?", ('</script><b>"quoted"</b>',))
        conn.close()
        with subprocess.Popen([sys.executable, str(CLI), "--project", "demo", "monitor",
                               "--title", "<b>Fictional</b>"],
                              env=self.env, cwd=self.root, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as worker:
            try:
                url = urlparse(worker.stdout.readline().strip())
                self.assertEqual(url.scheme, "file")
                page = Path(unquote(url.path))
                self.assertEqual(page.parent.parent, self.root)
                self.assertFalse(page.parent.stat().st_mode & 0o077)
                for path in page.parent.iterdir():
                    self.assertFalse(path.stat().st_mode & 0o077)
                script = (page.parent / "snapshot.js").read_text()
                self.assertNotIn("<", script)
                self.assertNotIn("feature", script)
                self.assertNotIn(str(self.root), script)
                data = json.loads(json.loads(script.strip()[len("receive("):-1]))
                self.assertEqual((data["project"], data["title"]), ("demo", "<b>Fictional</b>"))
                self.assertNotIn("queue", data)
                self.assertIn("</script>", data["tasks"][0]["owner"])
            finally:
                worker.terminate()
                worker.wait(timeout=3)
        self.assertFalse(page.parent.exists())


if __name__ == "__main__":
    unittest.main()

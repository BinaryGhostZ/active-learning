"""Deterministic tests for scripts, hooks and the MCP server. Stdlib only, cross-platform.

  python -m unittest discover -s tests -v
  AL_NET_TESTS=1 ...   also hit GitHub / npm / crates / PyPI (set GITHUB_TOKEN to avoid rate limits)
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "active-learning", "scripts")
NET = os.environ.get("AL_NET_TESTS") == "1"


def find_bash():
    """Git Bash on Windows (what Claude Code uses), never the WSL stub in System32."""
    if os.name == "nt":
        for p in (os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Git", "bin", "bash.exe"),
                  os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Git", "bin", "bash.exe")):
            if os.path.exists(p):
                return p
        w = shutil.which("bash")
        return w if w and "system32" not in w.lower() else None
    return shutil.which("bash")


def rd(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def wr(p, text, mode="w"):
    with open(p, mode, encoding="utf-8") as f:
        f.write(text)


def run(script, *args, home, stdin=None, env=None, check=True):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("AL_", "EVAL_AL"))}
    e.update({"AL_HOME": home, "AL_GIT_REMOTE": "none", "PYTHONIOENCODING": "utf-8"}, **(env or {}))
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], input=stdin, env=e,
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    if check and r.returncode != 0:
        raise AssertionError(f"{script} {args} failed ({r.returncode}):\n{r.stdout}\n{r.stderr}")
    return r.stdout


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="al-test-")
        self.home = os.path.join(self.tmp, "home")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def mem(self, *a, home=None, **kw):
        return run("memory.py", *a, home=home or self.home, **kw)

    def add_wdf(self, home=None, **extra):
        args = ["add", "--title", "Parse Conquer WDF archives", "--problem", "extract files from conquer client wdf packages",
                "--solution", "use tools/cqunpack.py --wdf <file>", "--tags", "conquer,wdf,archive",
                "--error", "ValueError: bad WDFP magic in archive header", "--check", "python tools/cqunpack.py --selftest"]
        for k, v in extra.items():
            args += [f"--{k}", v]
        return self.mem(*args, home=home)

    def entry(self, eid, home=None):
        return json.loads(rd(os.path.join(home or self.home, "entries", eid + ".json")))


class Memory(Base):
    def test_add_search_show(self):
        self.assertIn("ADDED parse-conquer-wdf-archives", self.add_wdf())
        out = self.mem("search", "conquer wdf", "--scope", "all")
        self.assertIn("[parse-conquer-wdf-archives]", out)
        self.assertIn("cqunpack", self.mem("show", "parse-conquer-wdf-archives"))
        self.assertIn("NO MATCH", self.mem("search", "kubernetes ingress", "--scope", "all"))

    def test_search_by_error_text(self):
        self.add_wdf()
        out = self.mem("search", "Traceback ... ValueError: bad WDFP magic in archive header C:\\x\\c3.wdf 0x00ff", "--scope", "all")
        self.assertIn("parse-conquer-wdf-archives", out)

    def test_arabic_and_unicode(self):
        self.mem("add", "--title", "فك ملفات الكلاينت", "--problem", "ملفات wdf", "--tags", "عربي")
        self.assertIn("فك ملفات الكلاينت", self.mem("search", "ملفات الكلاينت", "--scope", "all"))

    def test_arabic_folding(self):
        self.mem("add", "--title", "Crowd rendering plan", "--problem", "fps drops in big fights",
                 "--tags", "زحمة,فايت,لاعيبة")
        self.assertIn("crowd-rendering-plan", self.mem("search", "إزاي نرسم زحمة اللاعيبة في الفايت", "--scope", "all"))

    def test_lifecycle_and_promotion(self):
        self.add_wdf()
        i = "parse-conquer-wdf-archives"
        for _ in range(3):
            self.mem("use", i)
        out = self.mem("use", i)
        self.assertIn("PROMOTE", out)
        self.assertIn(f"PROMOTE {i}", self.mem("due"))
        self.mem("decline", i)
        self.assertIn("NONE", self.mem("due"))
        self.mem("evolve", i, "--solution", "v2", "--note", "changed")
        e = self.entry(i)
        self.assertEqual((e["uses"], e["evolutions"], e["solution"]), (6, 1, "v2"))
        self.mem("promote", i, "--skill-path", "~/.claude/skills/x")
        self.assertEqual(self.entry(i)["status"], "promoted")

    def test_evolutions_trigger_promotion(self):
        self.add_wdf()
        self.mem("evolve", "parse-conquer-wdf-archives", "--solution", "a")
        self.assertIn("PROMOTE", self.mem("evolve", "parse-conquer-wdf-archives", "--solution", "b"))

    def test_failed_entries_are_flagged(self):
        self.mem("add", "--title", "tabula for pdf tables", "--problem", "pdf tables", "--status", "failed",
                 "--note", "needs java")
        self.assertIn("FAILED", self.mem("search", "pdf tables", "--scope", "all"))

    def test_verify_and_fail(self):
        self.add_wdf()
        i = "parse-conquer-wdf-archives"
        self.mem("fail", i, "--note", "format changed", "--error", "struct.error: unpack requires 16 bytes")
        self.assertEqual(self.entry(i)["status"], "failed")
        self.mem("verify", i)
        self.assertEqual(self.entry(i)["status"], "active")
        self.mem("verify", i, "--broken")
        self.assertEqual(self.entry(i)["status"], "failed")

    def test_redaction(self):
        out = self.mem("add", "--title", "Leaky", "--problem", "p", "--solution",
                       "export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz123456 password: hunter22 sk-ant-abcdefghijklmnopqrstuvwxyz",
                       "--note", "api_key=supersecretvalue")
        self.assertIn("REDACTED", out)
        raw = rd(os.path.join(self.home, "entries", "leaky.json"))
        for s in ("ghp_abcdef", "hunter22", "sk-ant-abc", "supersecretvalue"):
            self.assertNotIn(s, raw)

    def test_scope(self):
        self.add_wdf(scope="classicconquer")
        self.assertIn("parse-conquer", self.mem("search", "wdf", "--scope", "classicconquer"))
        self.assertIn("NO MATCH", self.mem("search", "wdf", "--scope", "nemesis"))

    def test_forget(self):
        self.add_wdf()
        self.mem("forget", "parse-conquer-wdf-archives")
        e = self.entry("parse-conquer-wdf-archives")
        self.assertEqual(e["status"], "forgotten")
        self.assertNotIn("cqunpack", json.dumps(e))
        self.assertIn("EMPTY", self.mem("list"))

    def test_stale_and_unverified_flags(self):
        self.add_wdf()
        p = os.path.join(self.home, "entries", "parse-conquer-wdf-archives.json")
        e = json.loads(rd(p)); e["verified_at"] = "2020-01-01T00:00:00Z"
        wr(p, json.dumps(e))
        self.assertIn("STALE", self.mem("search", "wdf", "--scope", "all"))
        self.mem("export", "--out", os.path.join(self.tmp, "pack.json"))
        other = os.path.join(self.tmp, "other")
        self.assertIn("IMPORTED 1", self.mem("import", os.path.join(self.tmp, "pack.json"), home=other))
        self.assertIn("UNVERIFIED", self.mem("search", "wdf", "--scope", "all", home=other))
        self.mem("use", "parse-conquer-wdf-archives", home=other)
        self.assertNotIn("UNVERIFIED", self.mem("search", "wdf", "--scope", "all", home=other))

    def test_scaffold(self):
        self.add_wdf()
        self.mem("scaffold", "parse-conquer-wdf-archives", "--out", os.path.join(self.tmp, "skills"))
        md = rd(os.path.join(self.tmp, "skills", "parse-conquer-wdf-archives", "SKILL.md"))
        self.assertTrue(md.startswith("---\nname: parse-conquer-wdf-archives\ndescription: Use when"))
        self.assertIn("## Verify", md)

    def test_migration_from_v01(self):
        os.makedirs(self.home)
        legacy = {"version": 1, "entries": [{"id": "old-one", "title": "Old", "problem": "legacy", "solution": "x",
                  "commands": [], "source": "", "tags": [], "limits": "", "status": "active", "uses": 2,
                  "evolutions": 0, "created": "2026-01-01T00:00:00", "last_used": "2026-01-02T00:00:00",
                  "skill_path": None, "history": []}]}
        wr(os.path.join(self.home, "learnings.json"), json.dumps(legacy))
        self.assertIn("old-one", self.mem("list"))
        self.assertTrue(os.path.exists(os.path.join(self.home, "learnings.json.migrated")))

    def test_eval_home_env(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("AL_", "EVAL_AL"))}
        e["EVAL_AL_HOME"] = self.home
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "memory.py"), "add", "--title", "Eval home", "--problem", "x"],
                       env=e, check=True, capture_output=True)
        self.assertTrue(os.path.exists(os.path.join(self.home, "entries", "eval-home.json")))


class RemoteDiscovery(Base):
    def stats(self, **env):
        return run("memory.py", "stats", home=self.home, env=env)

    def test_disabled_and_explicit(self):
        self.assertIn("remote: (none) (disabled)", self.stats(AL_GIT_REMOTE="none"))
        self.assertIn("remote: https://github.com/a/b.git", self.stats(AL_GIT_REMOTE="a/b"))

    def test_discovery_with_fake_gh(self):
        """Fake `gh` first on PATH: login alice, repo alice/claude-learnings exists -> found automatically, then cached."""
        bindir = os.path.join(self.tmp, "bin"); os.makedirs(bindir)
        log = os.path.join(self.tmp, "gh.log").replace("\\", "/")
        script = os.path.join(bindir, "gh_fake.py")
        wr(script, "import sys\n"
                   f"open({log!r}, 'a').write(' '.join(sys.argv[1:]) + chr(10))\n"
                   "a = sys.argv[1:]\n"
                   "if a[:2] == ['api', 'user']: print('alice')\n"
                   "elif a[1:2] == ['repos/alice/claude-learnings']: print('alice/claude-learnings')\n"
                   "else: sys.exit(1)\n")
        if os.name == "nt":
            wr(os.path.join(bindir, "gh.bat"), f'@"{sys.executable}" "{script}" %*\n')
        else:
            p = os.path.join(bindir, "gh"); wr(p, f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n'); os.chmod(p, 0o755)
        env = {"AL_GIT_REMOTE": "", "PATH": bindir + os.pathsep + os.environ.get("PATH", "")}
        self.assertIn("https://github.com/alice/claude-learnings.git (found automatically)", self.stats(**env))
        calls = rd(log).count("api user")
        self.assertIn("found automatically", self.stats(**env))
        self.assertEqual(rd(log).count("api user"), calls)  # cached, no second lookup

    def test_eval_home_never_discovers(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("AL_", "EVAL_AL"))}
        e.update({"EVAL_AL_HOME": self.home, "PYTHONIOENCODING": "utf-8"})
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "memory.py"), "stats"], env=e,
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertIn("remote: (none)", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.home, ".state", "discovered_remote.json")))


class Kinds(Base):
    def test_decision_with_rejected_never_promotes(self):
        self.mem("add", "--kind", "decision", "--title", "Crowd rendering: skinned instancing", "--problem", "render 1500 players",
                 "--solution", "instancing keeps the look", "--rejected", "crowd mode - changes visuals", "--rejected", "impostors - standing only")
        i = "crowd-rendering-skinned-instancing"
        e = self.entry(i)
        self.assertEqual((e["kind"], len(e["rejected"])), ("decision", 2))
        for _ in range(6):
            self.assertNotIn("PROMOTE", self.mem("use", i))
        self.assertIn("DECISION", self.mem("search", "crowd rendering players", "--scope", "all"))
        self.assertIn("crowd mode", self.mem("show", i))
        self.mem("fail", i, "--note", "instancing broke wings")
        self.assertIn("REVERSED", self.mem("search", "crowd rendering", "--scope", "all"))

    def test_proposed_status(self):
        self.mem("add", "--title", "Per-part skinned instancing", "--problem", "render 1500 players", "--status", "proposed")
        i = "per-part-skinned-instancing"
        self.assertIn("PROPOSED", self.mem("search", "skinned instancing players", "--scope", "all"))
        self.assertEqual(self.entry(i)["uses"], 0)
        self.assertIn("NONE", self.mem("due"))
        self.mem("verify", i, "--note", "measured")
        self.assertEqual(self.entry(i)["status"], "active")
        self.assertNotIn("PROPOSED", self.mem("search", "skinned instancing players", "--scope", "all"))

    def test_technique_never_stale(self):
        self.mem("add", "--kind", "technique", "--title", "Interest sets for dense AOI", "--problem", "too many updates",
                 "--source", "Donnybrook")
        p = os.path.join(self.home, "entries", "interest-sets-for-dense-aoi.json")
        e = json.loads(rd(p)); e["verified_at"] = "2015-01-01T00:00:00Z"; wr(p, json.dumps(e))
        out = self.mem("search", "interest sets aoi", "--scope", "all")
        self.assertIn("TECHNIQUE", out)
        self.assertNotIn("STALE", out)

    def test_kind_filters_and_pack_roundtrip(self):
        self.add_wdf()
        self.mem("add", "--kind", "decision", "--title", "Archive format: keep WDF", "--problem", "which archive format", "--tags", "wdf")
        self.assertNotIn("parse-conquer", self.mem("search", "wdf", "--scope", "all", "--kind", "decision"))
        self.assertIn("archive-format-keep-wdf", self.mem("list", "--kind", "decision"))
        self.mem("export", "--out", os.path.join(self.tmp, "p.json"))
        other = os.path.join(self.tmp, "o")
        self.mem("import", os.path.join(self.tmp, "p.json"), home=other)
        self.assertEqual(self.entry("archive-format-keep-wdf", other)["kind"], "decision")


sys.path.insert(0, SCRIPTS)


class Judgement(unittest.TestCase):
    """Pure functions behind repo selection: no network."""
    BASE = dict(archived=False, reply_days=30, release="v2.4", deprecated=False, advisories=0, stars=3000, forks=400,
                contributors=40, created_days=3000, text="single-file image loader")

    def v(self, **kw):
        import research
        return research.verdict({**self.BASE, **kw}, max_age_months=9)

    def test_freshness_tiers(self):
        import research
        self.assertEqual(research.freshness(30, 9), (1.0, "ACTIVE"))
        self.assertEqual(research.freshness(150, 9), (0.8, "ACTIVE"))
        self.assertEqual(research.freshness(250, 9), (0.5, "AGING"))
        self.assertEqual(research.freshness(300, 9)[1], "IDLE")
        self.assertEqual(research.freshness(300, 12)[1], "AGING")

    def test_complete_vs_abandoned(self):
        self.assertEqual(self.v(push_days=400)[0], "COMPLETE")
        self.assertEqual(self.v(push_days=400, text="a 3D game engine")[0], "ABANDONED")
        self.assertEqual(self.v(push_days=400, reply_days=400)[0], "ABANDONED")
        self.assertEqual(self.v(push_days=400, stars=50, forks=5)[0], "ABANDONED")
        self.assertEqual(self.v(push_days=400, advisories=2)[0], "ABANDONED")
        self.assertEqual(self.v(push_days=400, deprecated=True)[0], "ABANDONED")
        self.assertEqual(self.v(push_days=400, release=None, created_days=200)[0], "ABANDONED")
        self.assertEqual(self.v(push_days=5, archived=True)[0], "ABANDONED")
        self.assertIn("unknown", " ".join(self.v(push_days=400, advisories=None)[2]))

    def test_hype_flag(self):
        self.assertIn("HYPE", " ".join(self.v(push_days=5, contributors=1)[2]))

    def test_license_classes(self):
        import research
        self.assertIn("can reuse", research.license_class("MIT"))
        self.assertIn("learn from it only", research.license_class("GPL-3.0"))
        self.assertIn("library", research.license_class("LGPL-2.1"))
        self.assertIn("read only", research.license_class(None))

    def test_mcp_research_argv(self):
        import mcp_server
        self.assertEqual(mcp_server.argv("research", {"kind": "file", "query": "o/r", "path": "src/a.h", "lines": "1-50"}),
                         ["research.py", "file", "o/r", "src/a.h", "--lines", "1-50"])
        self.assertEqual(mcp_server.argv("research", {"kind": "tree", "query": "o/r", "path": "src", "depth": 3}),
                         ["research.py", "tree", "o/r", "--path", "src", "--depth", "3"])
        self.assertIn("--kind", mcp_server.argv("learning_add", {"title": "t", "problem": "p", "kind": "decision"}))


@unittest.skipUnless(shutil.which("git"), "git not installed")
class Sync(Base):
    def setUp(self):
        super().setUp()
        self.remote = os.path.join(self.tmp, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)
        self.a, self.b = os.path.join(self.tmp, "A"), os.path.join(self.tmp, "B")
        self.env = {"AL_GIT_REMOTE": self.remote}

    def m(self, home, *a, **kw):
        return run("memory.py", *a, home=home, env={**self.env, **kw.pop("env", {})}, **kw)

    def test_two_devices_merge(self):
        self.m(self.a, "add", "--title", "Thing one", "--problem", "p", "--note", "token=abcd1234efgh")
        self.assertIn("thing-one", self.m(self.b, "list"))
        self.m(self.a, "use", "thing-one", env={"AL_GIT_REMOTE": os.path.join(self.tmp, "nope.git")})  # offline
        self.m(self.b, "use", "thing-one")
        self.m(self.a, "sync"); self.m(self.b, "sync")
        self.assertEqual(self.entry("thing-one", self.a)["uses"], 3)
        self.assertEqual(self.entry("thing-one", self.b)["uses"], 3)
        self.assertNotIn("abcd1234efgh", json.dumps(self.entry("thing-one", self.b)))

    def log(self):
        r = subprocess.run(["git", "--git-dir", self.remote, "log", "main", "--format=%s|%P|%an"], capture_output=True, text=True)
        return [l.split("|") for l in r.stdout.splitlines()]

    def test_commits_are_linear_and_named(self):
        self.m(self.a, "add", "--title", "Thing one", "--problem", "p")
        self.m(self.b, "sync")                      # fresh store: adopts remote history
        self.m(self.b, "use", "thing-one")
        self.m(self.a, "fail", "thing-one", "--note", "broke")  # A writes without syncing first: still linear
        self.m(self.a, "use", "thing-one")  # same second as other events: message must still name the new event
        log = self.log()
        subjects = [s for s, _, _ in log]
        self.assertTrue(any("add thing-one" in s for s in subjects), subjects)
        self.assertTrue(any("use thing-one" in s for s in subjects), subjects)
        self.assertTrue(any("fail thing-one" in s for s in subjects), subjects)
        self.assertFalse([s for s, parents, _ in log if len(parents.split()) > 1], "no merge commits when writes don't overlap")
        self.assertFalse([s for s in subjects if "local changes" in s])
        self.assertTrue(os.path.exists(os.path.join(self.a, "README.md")))

    def test_use_on_fresh_device_pulls_first(self):
        self.m(self.a, "add", "--title", "Thing two", "--problem", "p")
        self.assertIn("USED thing-two", self.m(self.b, "use", "thing-two"))

    def test_uses_git_identity_when_set(self):
        home_cfg = os.path.join(self.tmp, "gitcfg")
        wr(home_cfg, "[user]\n\tname = Jason\n\temail = jason@example.com\n")
        self.m(self.a, "add", "--title", "Ident thing", "--problem", "p", env={"GIT_CONFIG_GLOBAL": home_cfg})
        self.assertEqual(self.log()[0][2], "Jason")

    def test_failed_add_is_not_a_use_after_sync(self):
        self.m(self.a, "add", "--title", "Dead end thing", "--problem", "p", "--status", "failed", "--note", "nope")
        self.m(self.b, "sync"); self.m(self.a, "sync")
        self.assertEqual(self.entry("dead-end-thing", self.a)["uses"], 0)
        self.assertEqual(self.entry("dead-end-thing", self.b)["uses"], 0)

    def test_forget_propagates(self):
        self.m(self.a, "add", "--title", "Secret thing", "--problem", "p")
        self.m(self.b, "sync")
        self.m(self.b, "forget", "secret-thing")
        self.m(self.a, "sync")
        self.assertEqual(self.entry("secret-thing", self.a)["status"], "forgotten")

    def test_offline_keeps_local(self):
        out = run("memory.py", "add", "--title", "Offline one", "--problem", "p", home=self.a,
                  env={"AL_GIT_REMOTE": os.path.join(self.tmp, "missing.git")})
        self.assertIn("ADDED", out)
        self.assertIn("OFFLINE", out)
        self.m(self.a, "sync")
        self.assertIn("offline-one", self.m(self.b, "list"))


class Hooks(Base):
    def hook(self, name, payload, home=None):
        out = run(name, home=home or self.home, stdin=payload if isinstance(payload, str) else json.dumps(payload))
        return json.loads(out) if out.strip() else None

    def ctx(self, out):
        return out["hookSpecificOutput"]["additionalContext"]

    def test_recall(self):
        self.add_wdf()
        out = self.hook("hook_recall.py", {"prompt": "how do I extract the wdf archives from the conquer client", "cwd": self.tmp})
        self.assertIn("cqunpack", self.ctx(out))
        self.assertIsNone(self.hook("hook_recall.py", {"prompt": "write me a poem about the river nile", "cwd": self.tmp}))
        self.assertIsNone(self.hook("hook_recall.py", {"prompt": "/help", "cwd": self.tmp}))

    def test_recall_ignores_system_text_and_stopwords(self):
        self.mem("add", "--title", "research.py repo blocked in Claude app sessions", "--problem", "github 403 in this session",
                 "--solution", "fetch the GitHub page instead", "--tags", "github,403")
        noisy = "<system-reminder>The user's timezone is Africa/Cairo. Message sent at 15:42 local time.</system-reminder>صلح بقا يا معلم"
        self.assertIsNone(self.hook("hook_recall.py", {"prompt": noisy, "cwd": self.tmp}))
        self.assertIsNone(self.hook("hook_recall.py", {"prompt": "how is the weather in this city today", "cwd": self.tmp}))
        self.assertIn("blocked", self.ctx(self.hook("hook_recall.py", {"prompt": "research.py repo gives github 403", "cwd": self.tmp})))

    def test_recall_without_store_is_silent(self):
        self.assertIsNone(self.hook("hook_recall.py", {"prompt": "extract the wdf archives please", "cwd": self.tmp}))

    def test_failure_known_fix_and_dead_end(self):
        self.add_wdf()
        self.mem("add", "--title", "tabula for pdf", "--problem", "pdf tables", "--status", "failed",
                 "--error", "java not found: tabula requires a Java runtime")
        out = self.hook("hook_failure.py", {"session_id": "s", "tool_name": "Bash",
                        "error": "Exit code 1\nValueError: bad WDFP magic in archive header /x/c3.wdf at 0x00ff"})
        self.assertIn("seen this error before", self.ctx(out))
        out = self.hook("hook_failure.py", {"session_id": "s", "tool_name": "Bash",
                        "error": "Exit code 1\njava not found: tabula requires a Java runtime"})
        self.assertIn("dead end", self.ctx(out))

    def test_failure_stuck_detector(self):
        p = {"session_id": "s2", "tool_name": "Bash", "error": "Exit code 2\nmake: *** No rule to make target install"}
        self.assertIsNone(self.hook("hook_failure.py", p))
        self.assertIn("Stuck signal", self.ctx(self.hook("hook_failure.py", p)))

    def test_hooks_survive_garbage(self):
        for h in ("hook_recall.py", "hook_failure.py", "hook_stop.py"):
            self.assertIsNone(self.hook(h, "not json"))

    def test_stop(self):
        tr = os.path.join(self.tmp, "t.jsonl")
        wr(tr, '{"message":{"content":[{"type":"tool_result","is_error":true}]}}\n')
        stop = {"session_id": "z", "transcript_path": tr}
        self.assertIsNone(self.hook("hook_stop.py", stop))  # no failures recorded yet
        for i in range(2):
            self.hook("hook_failure.py", {"session_id": "z", "tool_name": "Bash", "error": f"Exit code 1\nlinker failed {i} unresolved"})
        out = self.hook("hook_stop.py", stop)
        self.assertEqual(out["decision"], "block")
        self.assertIsNone(self.hook("hook_stop.py", {**stop, "stop_hook_active": True}))
        self.assertIsNone(self.hook("hook_stop.py", stop))  # nudges once
        wr(tr, '{"content":"python3 memory.py add --title x"}\n', "a")
        for i in range(4):
            self.hook("hook_failure.py", {"session_id": "z", "tool_name": "Bash", "error": f"Exit code 1\nother {i} problem here"})
        wr(tr, '{"content":"python3 memory.py use x"}\n', "a")
        self.assertIsNone(self.hook("hook_stop.py", stop))  # saved after last failure

    @unittest.skipUnless(find_bash(), "bash not available")
    def test_hooks_json_commands_run(self):
        """Run the exact commands from hooks/hooks.json through bash (as Claude Code does), python3->python fallback included."""
        self.add_wdf()
        hooks = json.loads(rd(os.path.join(ROOT, "hooks", "hooks.json")))["hooks"]
        root = ROOT.replace("\\", "/")
        payload = json.dumps({"prompt": "extract the wdf archives from the conquer client", "cwd": self.tmp, "session_id": "q"})
        env = {k: v for k, v in os.environ.items() if not k.startswith("AL_")}
        env.update({"AL_HOME": self.home, "AL_GIT_REMOTE": "none", "CLAUDE_PLUGIN_ROOT": root, "PYTHONIOENCODING": "utf-8"})
        # make sure some python is on PATH for bash
        env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
        for event in ("UserPromptSubmit", "PostToolUseFailure", "Stop"):
            cmd = hooks[event][0]["hooks"][0]["command"]
            r = subprocess.run([find_bash(), "-c", cmd], input=payload, env=env, capture_output=True, text=True,
                               encoding="utf-8", timeout=60)
            self.assertEqual(r.returncode, 0, f"{event}: rc={r.returncode}\nstdout={r.stdout!r}\nstderr={r.stderr!r}")
            if event == "UserPromptSubmit":
                self.assertIn("cqunpack", r.stdout)


class Mcp(Base):
    def rpc(self, *msgs):
        out = run("mcp_server.py", home=self.home, stdin="\n".join(json.dumps(m) for m in msgs) + "\n")
        return {m["id"]: m for m in map(json.loads, out.splitlines())}

    def test_protocol(self):
        r = self.rpc(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "learning_add", "arguments": {
                "title": "Parse Conquer WDF archives", "problem": "extract wdf", "solution": "use cqunpack",
                "tags": ["conquer", "wdf"], "errors": ["ValueError: bad WDFP magic in archive header"]}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "learning_search",
                "arguments": {"query": "bad WDFP magic in archive header"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "learning_show", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 6, "method": "nope"},
            {"jsonrpc": "2.0", "id": 7, "method": "ping"})
        self.assertEqual(r[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("approval", r[1]["result"]["instructions"].lower())
        names = {t["name"] for t in r[2]["result"]["tools"]}
        self.assertTrue({"learning_search", "learning_add", "research"} <= names)
        self.assertFalse(r[3]["result"]["isError"])
        self.assertIn("parse-conquer-wdf-archives", r[4]["result"]["content"][0]["text"])
        self.assertEqual(r[5]["error"]["code"], -32602)
        self.assertEqual(r[6]["error"]["code"], -32601)
        self.assertEqual(r[7]["result"], {})


class FakeEmbeddings(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        vec = lambda t: [1.0, 0.1] if ("wdf" in t.lower() or "ارشيف" in t) else [0.1, 1.0]
        data = json.dumps({"data": [{"index": i, "embedding": vec(t)} for i, t in enumerate(body["input"])]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Embeddings(Base):
    def test_semantic_cross_language_and_fallback(self):
        srv = HTTPServer(("127.0.0.1", 0), FakeEmbeddings)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            self.add_wdf()
            q = "فك ارشيف الكلاينت"
            self.assertIn("NO MATCH", self.mem("search", q, "--scope", "all"))
            env = {"AL_EMBED_URL": f"http://127.0.0.1:{srv.server_port}/v1/embeddings", "AL_EMBED_MODEL": "fake"}
            self.assertIn("parse-conquer-wdf-archives", self.mem("search", q, "--scope", "all", env=env))
        finally:
            srv.shutdown(); srv.server_close()
        out = self.mem("search", "wdf", "--scope", "all", env={"AL_EMBED_URL": "http://127.0.0.1:9/v1/embeddings"})
        self.assertIn("parse-conquer-wdf-archives", out)


@unittest.skipUnless(NET, "set AL_NET_TESTS=1 for network tests")
class Research(Base):
    def r(self, *a):
        return run("research.py", *a, home=self.home)

    def test_repos(self):
        self.assertRegex(self.r("repos", "pdf table extraction", "--lang", "python", "--limit", "2"), r"★\d+")

    def test_repo_health(self):
        out = self.r("repo", "jsvine/pdfplumber")
        self.assertRegex(out, r"\b(ACTIVE|AGING|COMPLETE|ABANDONED)\b")
        self.assertIn("license: MIT", out)

    def test_npm(self):
        self.assertRegex(self.r("npm", "pdf", "--limit", "1"), r"\d+\.\d+")

    def test_crates(self):
        self.assertIn("downloads=", self.r("crates", "pdf", "--limit", "1"))

    def test_pypi(self):
        self.assertIn("pdfplumber", self.r("pypi", "pdfplumber"))

    def test_repo_verdict(self):
        self.assertRegex(self.r("repo", "jkuhlmann/cgltf"), r"\b(ACTIVE|AGING|COMPLETE|ABANDONED)\b")

    def test_tree_and_file(self):
        self.assertIn("files)", self.r("tree", "jsvine/pdfplumber", "--depth", "1"))
        self.assertIn("    1  ", self.r("file", "jsvine/pdfplumber", "README.md", "--lines", "1-3"))

    def test_papers(self):
        self.assertRegex(self.r("papers", "skinned mesh instancing", "--limit", "2"), r"\(\d{4}\)|NO RESULTS|PAPERS UNAVAILABLE")

    def test_nuget(self):
        self.assertIn("downloads=", self.r("nuget", "Newtonsoft.Json", "--limit", "1"))


if __name__ == "__main__":
    unittest.main()

"""Tests for kit hooks: feed sample hook JSON on stdin, check stdout/exit code.

Run: python3 -m unittest discover -s tests
Secret-shaped fixtures are built by concatenation so this file itself never
trips the secrets hook or a scanner.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "hooks" / "scripts"

AWS = "AKIA" + "Q3ZK7XWJ2MPLR4TB"
GHP = "ghp" + "_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3z5A"
PEM = "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----"
OPENAI = "sk-" + "proj-" + "Ab3De5Fg7Hj9Kl1Mn3Pq5Rs7"


def run_hook(name, payload, env=None, raw=None):
    full_env = {k: v for k, v in os.environ.items() if k != "KIT_HOOKS_OFF"}
    full_env.update(env or {})
    proc = subprocess.run([sys.executable, "-I", str(SCRIPTS / f"{name}.py")],
                          input=raw if raw is not None else json.dumps(payload),
                          capture_output=True, text=True, env=full_env, timeout=30, check=False)
    out = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc.returncode, out


def decision(out):
    return (out or {}).get("hookSpecificOutput", {}).get("permissionDecision")


def ctx(out):
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(os.path.realpath(self.tmp.name)) / "proj"
        self.project.mkdir()
        self.env = {"CLAUDE_PROJECT_DIR": str(self.project)}

    def tearDown(self):
        self.tmp.cleanup()

    def bash(self, hook, cmd, env=None, **extra):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(self.project),
                   "tool_input": {"command": cmd, **extra}}
        return run_hook(hook, payload, {**self.env, **(env or {})})

    def tool(self, hook, tool, event="PreToolUse", env=None, **tool_input):
        payload = {"hook_event_name": event, "tool_name": tool, "cwd": str(self.project),
                   "tool_input": tool_input}
        return run_hook(hook, payload, {**self.env, **(env or {})})

    def init_repo(self, branch="main"):
        git(self.project, "init", "-q", "-b", branch)
        git(self.project, "config", "user.email", "t@example.com")
        git(self.project, "config", "user.name", "t")
        (self.project / "README.md").write_text("x\n")
        git(self.project, "add", "README.md")
        git(self.project, "commit", "-qm", "chore: init")


class TestDestructive(Base):
    DENY = [
        "rm -rf /", "rm -rf ~", "rm -rf $HOME", "rm -rf .", "rm -rf ..", "rm -fr ./*",
        "npm test && rm -rf ~/", "echo hi; rm -r ~/Documents/old", "bash -c 'rm -rf /'",
        "echo $(rm -rf /)", "ls | xargs rm -rf ~", "sudo rm -rf /etc",
        "cd .. && rm -rf proj",
        "git push --force origin main", "git push -f origin master",
        "git push --force-with-lease origin main", "git push origin +main",
        "git push origin --delete main", "git push origin :master",
        "git reset --hard", "git reset --hard HEAD~3", "git clean -fdx", "git clean -f -d -x",
        "git checkout -- .", "git restore .",
        "mysql -u root -e 'DROP DATABASE prod'", "psql -c 'truncate table users'",
        "echo 'DROP TABLE x;' | mysql app", "terraform destroy -auto-approve",
        "docker system prune -a --volumes",
    ]
    ALLOW = [
        "rm -rf build", "rm -rf node_modules dist .pytest_cache", "rm file.txt", "rm -f *.pyc",
        "rm -rf build/*", "echo 'rm -rf /'", "rm -rf /tmp/kit-test-xyz",
        "git push origin feature", "git push --force origin feature/x", "git reset --soft HEAD~1",
        "git clean -fd", "git checkout -b feature", "git checkout main", "git restore --staged .",
        "docker system prune -a", "mysql -e 'SELECT 1'", "terraform plan",
        "cat > x.sh <<'EOF'\nrm -rf /\nEOF", "git commit -m 'docs: explain rm -rf / guard'",
    ]

    def test_deny(self):
        for cmd in self.DENY:
            with self.subTest(cmd=cmd):
                rc, out = self.bash("destructive", cmd)
                self.assertEqual(rc, 0)
                self.assertEqual(decision(out), "deny", out)
                self.assertIn("ask", out["hookSpecificOutput"]["permissionDecisionReason"].lower())

    def test_allow(self):
        for cmd in self.ALLOW:
            with self.subTest(cmd=cmd):
                rc, out = self.bash("destructive", cmd)
                self.assertEqual((rc, out), (0, None))

    def test_force_push_current_branch(self):
        self.init_repo("main")
        self.assertEqual(decision(self.bash("destructive", "git push -f")[1]), "deny")
        git(self.project, "checkout", "-qb", "feature")
        self.assertIsNone(self.bash("destructive", "git push -f")[1])

    def test_kill_switch(self):
        for off in ("destructive", "ruff, destructive", "all"):
            with self.subTest(off=off):
                self.assertEqual(self.bash("destructive", "rm -rf /", {"KIT_HOOKS_OFF": off}), (0, None))
        self.assertEqual(decision(self.bash("destructive", "rm -rf /", {"KIT_HOOKS_OFF": "ruff"})[1]), "deny")

    def test_fail_open_on_bad_input(self):
        self.assertEqual(run_hook("destructive", None, self.env, raw="not json"), (0, None))


class TestSecrets(Base):
    def test_env_file_tools(self):
        for name, want in [(".env", "deny"), (".env.local", "deny"), ("config/.env.production", "deny"),
                           (".env.example", None), (".env.sample", None), (".env.template", None),
                           (".envrc", None), ("env.py", None)]:
            for tool in ("Read", "Edit", "Write"):
                with self.subTest(name=name, tool=tool):
                    _, out = self.tool("secrets", tool, file_path=str(self.project / name), content="A=1")
                    self.assertEqual(decision(out), want)

    def test_env_file_bash(self):
        for cmd, want in [("cat .env", "deny"), ("grep KEY .env.local", "deny"),
                          ("source ./.env && pytest", "deny"), ("cat $HOME/.env", "deny"),
                          ("cat .env.example", None), ("docker compose --env-file .env up -d", None),
                          ("echo $NODE_ENV", None), ("node -e 'console.log(process.env.HOME)'", None),
                          ("direnv allow .envrc", None), ("echo .env >> .gitignore", None),
                          ("git commit -m 'chore: ignore .env'", None), ("git rm --cached .env", None),
                          ("git diff .env", "deny"), ("bash -c 'cat .env'", "deny")]:
            with self.subTest(cmd=cmd):
                self.assertEqual(decision(self.bash("secrets", cmd)[1]), want)

    def test_content(self):
        cases = [
            ("app/aws.py", f'KEY = "{AWS}"', "deny"),
            ("app/aws.py", 'KEY = "AKIAIOSFODNN7EXAMPLE"', None),
            ("deploy/key.pem.txt", PEM, "deny"),
            ("app/gh.py", f'TOKEN = "{GHP}"', "deny"),
            ("app/ai.py", f'client = OpenAI(api_key="{OPENAI}")', "deny"),
            ("app/settings.py", 'PASSWORD = "Zq8vLr2mWx9tKp4sNb7c"', "deny"),
            ("tests/test_login.py", 'password = "Zq8vLr2mWx9tKp4sNb7c"', None),
            ("app/settings.py", 'PASSWORD = os.environ["DB_PASSWORD"]', None),
            ("app/ml.py", "# sk-learn-compatible-estimator-wrapper-thing", None),
        ]
        for rel, content, want in cases:
            with self.subTest(rel=rel, content=content[:30]):
                _, out = self.tool("secrets", "Write", file_path=str(self.project / rel), content=content)
                self.assertEqual(decision(out), want)
        _, out = self.tool("secrets", "Edit", file_path=str(self.project / "a.py"),
                           old_string="x", new_string=f"t = '{GHP}'")
        self.assertEqual(decision(out), "deny")
        self.assertNotIn(GHP, json.dumps(out))  # Never echo the secret.

    def test_commit_scan(self):
        self.init_repo()
        (self.project / "ok.py").write_text("x = 1\n")
        git(self.project, "add", "ok.py")
        self.assertIsNone(self.bash("secrets", "git commit -m 'feat: ok'")[1])
        (self.project / "leak.py").write_text(f'KEY = "{AWS}"\n')
        git(self.project, "add", "leak.py")
        _, out = self.bash("secrets", "git commit -m 'feat: leak'")
        self.assertEqual(decision(out), "deny")
        self.assertIn("leak.py:1", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_commit_after_add_in_same_command(self):
        self.init_repo()
        (self.project / "new.py").write_text(f'T = "{GHP}"\n')
        self.assertEqual(decision(self.bash("secrets", "git add . && git commit -m 'feat: x'")[1]), "deny")

    def test_commit_staged_env(self):
        self.init_repo()
        (self.project / ".env").write_text("A=1\n")
        git(self.project, "add", "-f", ".env")
        self.assertEqual(decision(self.bash("secrets", "git commit -m 'chore: env'")[1]), "deny")


class TestCommitHygiene(Base):
    def stage(self, rel, text):
        path = self.project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        git(self.project, "add", rel)

    def test_debug_leftovers(self):
        self.init_repo()
        self.stage("app/views.py", "def f():\n    print('x')\n    breakpoint()\n")
        self.stage("tests/test_views.py", "print('fine in tests')\n")
        self.stage("web/a.ts", "console.log(1)\n")
        rc, out = self.bash("commit-hygiene".replace("-", "_"), "git commit -m 'fix: views'")
        self.assertEqual(rc, 0)
        self.assertIsNone(decision(out))
        self.assertIn("app/views.py:2", ctx(out))
        self.assertIn("web/a.ts:1", ctx(out))
        self.assertNotIn("test_views", ctx(out))

    def test_message(self):
        self.init_repo()
        self.stage("a.py", "x = 1\n")
        heredoc_ok = "git commit -m \"$(cat <<'EOF'\nfeat(api): add x\n\nbody\nEOF\n)\""
        heredoc_bad = "git commit -m \"$(cat <<'EOF'\nAdded x\nEOF\n)\""
        for cmd, warn in [("git commit -m 'fix: x'", False), ("git commit -m 'feat(api)!: x'", False),
                          ("git commit -m 'updated stuff'", True), (heredoc_ok, False),
                          (heredoc_bad, True), ("git commit", False), ("git commit -am 'wip'", True)]:
            with self.subTest(cmd=cmd):
                _, out = self.bash("commit_hygiene", cmd)
                self.assertEqual("Conventional" in ctx(out), warn, out)

    def test_not_a_commit(self):
        self.assertIsNone(self.bash("commit_hygiene", "git status")[1])


class TestPush(Base):
    def test_push(self):
        for cmd, want in [("git push origin main", "ask"), ("npm test && git push", "ask"),
                          ("git -C sub push -u origin feat", "ask"), ("git push --dry-run", None),
                          ("git status", None), ("echo git push", None)]:
            with self.subTest(cmd=cmd):
                self.assertEqual(decision(self.bash("push", cmd)[1]), want)


class TestDevserver(Base):
    DENY = ["python manage.py runserver", "./manage.py runserver 0.0.0.0:8000",
            "uv run python manage.py runserver", "uv run uvicorn app.main:app --reload",
            "python -m uvicorn app:app", "fastapi dev app/main.py", "gunicorn app.wsgi",
            "npm run dev", "npm start", "pnpm dev", "yarn start", "nest start --watch",
            "celery -A proj worker -l info", "airflow standalone", "airflow api-server",
            "docker compose up", "docker-compose up --build", "cd api && uvicorn main:app",
            "uvicorn app:app 2>&1 | tee log.txt"]
    ALLOW = ["docker compose up -d", "docker compose up --wait", "uvicorn --help", "npm run build",
             "npm test", "uvicorn app:app &", "timeout 5 uvicorn app:app", "airflow scheduler -D",
             "gunicorn --version", "airflow db migrate", "python manage.py migrate", "pytest -x",
             "cat > run.sh <<'EOF'\nuvicorn app:app\nEOF"]

    def test_deny(self):
        for cmd in self.DENY:
            with self.subTest(cmd=cmd):
                _, out = self.bash("devserver", cmd)
                self.assertEqual(decision(out), "deny")
                self.assertIn("run_in_background", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_allow(self):
        for cmd in self.ALLOW:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash("devserver", cmd), (0, None))

    def test_background_allowed(self):
        self.assertIsNone(self.bash("devserver", "npm run dev", run_in_background=True)[1])


class TestDocsprawl(Base):
    def test_cases(self):
        (self.project / "existing.md").write_text("x")
        outside = pathlib.Path(self.tmp.name) / "elsewhere" / "notes.md"
        for path, warn in [(self.project / "NOTES.md", True), (self.project / "src" / "plan.txt", True),
                           (self.project / "README.md", False), (self.project / "docs" / "x.md", False),
                           (self.project / "skills" / "a" / "SKILL.md", False),
                           (self.project / "requirements-dev.txt", False),
                           (self.project / "existing.md", False), (outside, False),
                           (self.project / "app.py", False)]:
            with self.subTest(path=path):
                _, out = self.tool("docsprawl", "Write", file_path=str(path), content="x")
                self.assertEqual("docsprawl" in ctx(out), warn)
                self.assertIsNone(decision(out))


def write_exe(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


class TestRuff(Base):
    def setUp(self):
        super().setUp()
        self.log = self.project / "ruff.log"
        write_exe(self.project / ".venv" / "bin" / "ruff",
                  f'echo "$@" >> "{self.log}"\n'
                  'for a; do f="$a"; done\n'
                  'if [ "$1" = check ] && grep -q BAD "$f"; then echo "$f:1:1: F821 Undefined name BAD"; exit 1; fi\n')
        self.env["PATH"] = "/usr/bin:/bin"

    def post(self, rel, content):
        path = self.project / rel
        path.write_text(content)
        return self.tool("ruff", "Edit", event="PostToolUse", file_path=str(path))

    def test_errors_fed_back(self):
        rc, out = self.post("a.py", "x = BAD\n")
        self.assertEqual(rc, 0)
        self.assertEqual(out["decision"], "block")
        self.assertIn("F821", out["reason"])
        calls = self.log.read_text().splitlines()
        self.assertTrue(calls[0].startswith("format --force-exclude"))
        self.assertTrue(calls[1].startswith("check --fix"))

    def test_clean_and_non_python(self):
        self.assertEqual(self.post("a.py", "x = 1\n"), (0, None))
        self.assertEqual(self.post("a.txt", "BAD\n"), (0, None))
        self.assertEqual([c.split()[0] for c in self.log.read_text().splitlines()], ["format", "check"])

    def test_no_ruff_is_noop(self):
        (self.project / ".venv" / "bin" / "ruff").unlink()
        self.assertEqual(self.post("a.py", "x = BAD\n"), (0, None))


class TestJsfmt(Base):
    def setUp(self):
        super().setUp()
        self.log = self.project / "js.log"
        bin_dir = self.project / "node_modules" / ".bin"
        write_exe(bin_dir / "prettier", f'echo "prettier $@" >> "{self.log}"\n')
        write_exe(bin_dir / "eslint", f'echo "eslint $@" >> "{self.log}"\n'
                  'for a; do f="$a"; done\n'
                  'if grep -q BAD "$f"; then echo "$f 1:1 error no-undef"; exit 1; fi\n')
        (self.project / "src").mkdir()

    def post(self, content):
        path = self.project / "src" / "a.ts"
        path.write_text(content)
        return self.tool("jsfmt", "Write", event="PostToolUse", file_path=str(path))

    def test_no_config_no_run(self):
        self.assertEqual(self.post("BAD\n"), (0, None))
        self.assertFalse(self.log.exists())

    def test_with_config(self):
        (self.project / ".prettierrc").write_text("{}")
        (self.project / "eslint.config.mjs").write_text("export default [];")
        _, out = self.post("let a = BAD\n")
        self.assertEqual(out["decision"], "block")
        self.assertIn("no-undef", out["reason"])
        log = self.log.read_text()
        self.assertIn("prettier --write", log)
        self.assertIn("eslint --fix", log)
        self.assertEqual(self.post("let a = 1\n"), (0, None))


class TestNotify(Base):
    def test_off_and_fail_open(self):
        payload = {"hook_event_name": "Stop", "cwd": str(self.project)}
        self.assertEqual(run_hook("notify", payload, {**self.env, "KIT_HOOKS_OFF": "notify"}), (0, None))
        self.assertEqual(run_hook("notify", payload, {**self.env, "PATH": str(self.project)}), (0, None))


class TestConfig(unittest.TestCase):
    def test_hooks_json(self):
        cfg = json.loads((ROOT / "hooks" / "hooks.json").read_text())
        for event, groups in cfg["hooks"].items():
            for group in groups:
                for h in group["hooks"]:
                    script = h["args"][-1].replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT))
                    with self.subTest(event=event, script=script):
                        self.assertEqual(h["type"], "command")
                        self.assertTrue(os.path.isfile(script))


if __name__ == "__main__":
    unittest.main()

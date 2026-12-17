"""guard_secrets가 놓치던 것: 터미널 명령으로 쓰기, `.env.production` 같은 이름 (2026-12-16 플레이북 리뷰).

명령은 실행하지 않는다 — hook에 넣어 판정만 본다.
실행: python3 -m unittest discover -s tests
"""
import json
import re
import unittest
from pathlib import Path

from test_guards import HOOKS, bash, make_project, run_hook, write
from test_guards import tearDownModule  # noqa: F401


class Base(unittest.TestCase):
    def setUp(self):
        self.p = make_project("build")

    def verdict(self, payload, cwd=None):
        return run_hook("guard_secrets.py", payload, cwd or self.p)

    def blocks(self, *cmds):
        for c in cmds:
            with self.subTest(cmd=c):
                self.assertEqual(self.verdict(bash(c))[0], "deny")

    def passes(self, *cmds):
        for c in cmds:
            with self.subTest(cmd=c):
                self.assertIsNone(self.verdict(bash(c))[0])


class Names(Base):
    def test_more_secret_names(self):
        for f in (".env.production", ".env.staging", ".env.bak", ".dev.vars", ".dev.vars.production", "id_rsa",
                  "keys/id_ed25519", "credentials.json", "client_secret_123.json", ".netrc", ".aws/credentials", "a.pfx"):
            with self.subTest(f=f):
                self.assertEqual(self.verdict(write(self.p / f))[0], "deny")

    def test_templates_and_lookalikes_pass(self):
        for f in (".env.example", ".env.sample", ".env.template", ".env.production.example", ".dev.vars.example", ".env.test",
                  "id_rsa.pub", "src/credentials.ts", "docs/credentials.md", "tokens.ts", ".envrc.md", "deck.key"):
            with self.subTest(f=f):
                self.assertIsNone(self.verdict(write(self.p / f))[0])


class Terminal(Base):
    def test_hook_is_wired_to_bash(self):
        cfg = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
        m = next(g["matcher"] for g in cfg["hooks"]["PreToolUse"] if "guard_secrets" in g["hooks"][0]["command"])
        for tool in ("Bash", "Write", "Edit", "NotebookEdit"):
            self.assertTrue(re.fullmatch(m, tool), tool)

    def test_redirects(self):
        self.blocks("echo KEY=1 > .env", "echo KEY=1>>.env", "cat > .env <<'EOF'\nKEY=1\nEOF", "printf x >| .env.production",
                    "echo a; echo KEY=1 > \"config/.env\"", "ls\necho KEY=1 > .env", "(cd sub && echo KEY=1 > .env)",
                    "bash -c 'echo KEY=1 > .env'", "gen 2>&1 > secrets.json", "gen &> .dev.vars")

    def test_copy_move_edit(self):
        self.blocks("cp ~/real.env .env", "cp .env .env.production", "mv tmp.txt .env", "echo K=1 | tee -a .env",
                    "cp ~/keys/id_rsa keys/", "sed -i '' 's/a/b/' .env", "perl -pi -e 's/a/b/' .env", "dd if=x of=.env")

    def test_tools_that_write_a_file(self):
        self.blocks("curl -s https://x.test/e -o .env", "wget -O .env https://x.test/e", "openssl genrsa -out key.pem 2048",
                    "ssh-keygen -t ed25519 -f ./id_ed25519 -N ''", "npx vercel env pull", "npx -y vercel@latest env pull", "vercel env pull .env.production")

    def test_interpreter_one_liners(self):
        self.blocks("python3 -c \"open('.env','w').write('K=1')\"", "python3 - <<'E'\nfrom pathlib import Path\nPath('.env').write_text('K')\nE",
                    "node -e \"require('fs').writeFileSync('.env','K=1')\"")

    def test_reading_deleting_and_permissions_pass(self):
        self.passes("cat .env", "grep '>' .env", "grep -c KEY .env > count.txt", "source .env && npm run dev", "rm .env",
                    "chmod 600 .env", "test -f .env && echo yes", "git check-ignore .env", "ssh-keygen -y -f id_rsa",
                    "python3 -c \"print(open('.env').read())\"", "cp .env ~/backup/", "npx vercel env ls")

    def test_text_that_only_mentions_it_passes(self):
        self.passes("git commit -m 'echo > .env 를 막는다'", "echo '> .env'", "echo ok # > .env",
                    "cat > notes.md <<'EOF'\necho K=1 > .env\nopen('.env','w')\nEOF", "echo .env >> .gitignore")

    def test_template_copy_passes(self):
        self.passes("cp .env.example .env", "cp -n .env.example .env.local", "cp .env .env.example")

    def test_only_inside_gate_project(self):
        other = make_project(None)
        self.assertIsNone(self.verdict(bash("echo K=1 > .env"), other)[0])
        self.passes(f"echo K=1 > {other}/.env", f"cd {other} && echo K=1 > .env")
        self.assertEqual(self.verdict(bash(f"echo K=1 > {self.p}/.env"), other)[0], "deny")
        self.assertEqual(self.verdict(bash(f"cd {self.p} && echo K=1 > .env"), other)[0], "deny")

    def test_copy_that_excludes_the_secret_passes(self):
        # Rootstock에서 실제로 쓴 형태: 비밀 파일을 빼고 임시 폴더로 복사
        self.passes("S=sub && mkdir -p $S && rsync -a --exclude node_modules --exclude .env.local --exclude '*.pdf' apps $S/",
                    "rsync -a --exclude=.env src/ out/")
        self.blocks("rsync -a --exclude dist .env.local out/")

    def test_variable_set_in_the_same_command(self):
        other = make_project(None)
        self.passes(f"S={other} && echo K=1 > $S/.env", f"S={other}; cp .env ${{S}}/")
        self.blocks(f"S={self.p}/sub; echo K=1 > \"$S/.env\"", "F=.env.production; echo K=1 > $F")

    def test_message_names_file_not_value(self):
        out = self.verdict(bash("echo KEY=topsecret123 > .env"))
        self.assertIn(".env", str(out))
        self.assertNotIn("topsecret123", str(out))


if __name__ == "__main__":
    unittest.main()

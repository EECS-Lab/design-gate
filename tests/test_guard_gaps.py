"""guard_external이 놓치던 명령 형태 (2026-12-16 플레이북 리뷰, 관찰 #19).

입력은 가드의 패턴이 아니라 실제 세션에서 쓴 명령과 흔한 다른 표기에서 가져왔다.
명령은 실행하지 않는다 — hook에 넣어 판정만 본다.
실행: python3 -m unittest discover -s tests
"""
import json
import re
import unittest

from test_external053 import ext, mcp
from test_guards import ROOT, make_project
from test_guards import tearDownModule  # noqa: F401


class Base(unittest.TestCase):
    def setUp(self):
        self.p = make_project("build")

    def asks(self, *cmds):
        for c in cmds:
            with self.subTest(cmd=c):
                self.assertEqual(ext(self.p, c)[0], "ask")

    def passes(self, *cmds):
        for c in cmds:
            with self.subTest(cmd=c):
                self.assertIsNone(ext(self.p, c)[0])


class Deploy(Base):
    def test_real_wrangler_deploy(self):
        # 실제 사례: 이 형태로 여섯 번 배포됐고 기록이 남지 않았다
        self.asks("npx wrangler deploy 2>&1 | tail -20", "cd server && npx wrangler deploy", "npx wrangler secret put KEY")

    def test_runners(self):
        self.asks("npx -y wrangler@latest deploy", "pnpm dlx vercel --prod", "bunx netlify deploy", "npm run deploy",
                  "./node_modules/.bin/wrangler deploy", "CI=1 npx wrangler deploy")

    def test_dry_run_and_reads_pass(self):
        self.passes("npx wrangler deploy --dry-run --outdir out", "npx wrangler secret list", "npx wrangler tail",
                    "npx tsc --noEmit", "npm run build", "npm run deploy-docs-check")

    def test_wording_names_the_tool(self):
        self.assertIn("wrangler 로 배포", ext(self.p, "npx wrangler deploy")[1])


class Delete(Base):
    def test_other_spellings_of_rm(self):
        self.asks("/bin/rm -rf build", "\\rm -rf build", "time rm -rf build", "if true; then rm -rf build; fi",
                  "for f in a b; do rm $f; done", "FOO=1 rm x", "ls | xargs -n 1 rm", "{ rm x; }")

    def test_rm_on_a_later_line(self):
        self.asks("ls\nrm -rf build", "# don't worry\nrm -rf build")

    def test_inside_shell_string(self):
        self.asks("bash -c 'rm -rf build'", "sh -lc \"cd x && rm -rf build\"", "eval 'rm x'")

    def test_find(self):
        self.asks("find . -name '*.o' -delete", "find . -type f -exec rm {} +", "find . -exec /bin/rm -f {} \\;")
        self.passes("find . -name '*.o'", "find . -exec grep rm {} +")

    def test_find_inside_scratch_passes_like_rm(self):
        d = self.p / "_scratch" / "fxcheck"
        d.mkdir(parents=True)
        self.passes("find _scratch/fxcheck -mindepth 1 -delete")
        self.asks("find _scratch/fxcheck . -delete", "find _scratch/../design -delete", "find -delete")

    def test_git_discards(self):
        self.asks("git checkout -- .", "git checkout HEAD -- a.py", "git checkout .", "git restore .", "git restore a.py",
                  "git restore --staged --worktree a.py", "git stash drop", "git stash clear")
        self.passes("git checkout main", "git checkout -b x", "git restore --staged a.py", "git stash", "git stash list")


class Send(Base):
    def test_curl(self):
        self.asks("curl --json '{}' https://x.io", "curl --request POST https://x.io", "curl --request=DELETE https://x.io",
                  "curl -sXPOST https://x.io", "curl -sd '{}' https://x.io")
        self.passes("curl -sSL https://x.io", "curl -o out.txt https://x.io", "curl --request GET https://x.io")

    def test_gh(self):
        self.asks("gh api -X DELETE repos/a/b", "gh api --method PATCH repos/a/b", "gh api repos/a/b/issues -f title=x",
                  "gh repo delete a/b --yes", "gh release delete v1", "gh issue create -t x -b y", "gh pr comment 1 -b hi",
                  "gh api graphql -f query='mutation { x }'")
        self.passes("gh api repos/a/b", "gh pr view 1", "gh pr list", "gh issue list", "gh release view v1",
                    "gh api graphql -f query='query { viewer { login } }'", "gh api -X GET search/issues -f q=x")

    def test_gh_wording(self):
        self.assertIn("gh repo delete", ext(self.p, "gh repo delete a/b --yes")[1].splitlines()[0])


class NotCommands(Base):
    """글자만 있고 실행되지 않는 것은 묻지 않는다."""

    def test_heredoc_body_is_data(self):
        self.passes("python3 - <<'EOF'\ns='a; rm x'\nEOF", "cat > run.sh <<'EOF'\n#!/bin/bash\nrm -rf build\nEOF")

    def test_multiline_quoted_text(self):
        self.passes('git commit -m "정리\nrm old stuff"')

    def test_heredoc_run_by_a_shell_still_asks(self):
        self.asks("bash <<'EOF'\nrm -rf build\nEOF", "ssh host bash -s <<'EOF'\nrm -rf build\nEOF")

    def test_command_after_heredoc_still_asks(self):
        self.asks("cat > a <<'EOF'\nx\nEOF\nrm -rf build", "cat <<< foo\nrm -rf build", "echo $((1<<3))\nrm -rf build")


class Mcp(Base):
    ASK = [("mcp__x__send_email", {}), ("mcp__x__post_message", {}), ("mcp__x__reply_comment", {}),
           ("mcp__x__create_pull_request", {}), ("mcp__claude-artifacts__edit_version", {}),
           ("mcp__cal__respond_to_event", {}), ("mcp__cal__create_event", {"attendees": [{"email": "a@b.c"}]})]

    def test_hook_is_wired_and_asks(self):
        wired = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]["matcher"]
        for tool, ti in self.ASK:
            with self.subTest(tool=tool):
                self.assertTrue(re.fullmatch(wired, tool))
                self.assertEqual(mcp(self.p, tool, ti)[0], "ask")

    def test_event_without_guests_passes(self):
        self.assertIsNone(mcp(self.p, "mcp__cal__create_event", {"summary": "x", "attendees": []})[0])

    def test_reads_are_not_wired(self):
        wired = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]["matcher"]
        for tool in ("mcp__x__get_thread", "mcp__cal__list_events", "mcp__mail__create_draft"):
            self.assertIsNone(re.fullmatch(wired, tool), tool)

    def test_wording(self):
        self.assertIn("초대", ext_first(mcp(self.p, *self.ASK[-1])))
        self.assertIn("PR", ext_first(mcp(self.p, "mcp__x__create_pull_request", {})))


def ext_first(result):
    return result[1].splitlines()[0]


if __name__ == "__main__":
    unittest.main()

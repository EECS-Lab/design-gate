"""설계 게이트 hooks 테스트 (강제 3개, §4.4 1차).

각 guard에 대해 "막아야 할 입력에서 실제로 막히는지"와 "막지 말아야 할 입력은 통과하는지"를 본다.
실행: python3 -m unittest discover -s tests   (플러그인 루트에서)
"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "hooks"
APP_MAKER_GUARD = Path(os.environ.get("APP_MAKER_GUARD", "/nonexistent"))
# v0.3.0: 세션↔프로젝트 등록부(~/.claude/design-gate)를 테스트 동안 임시 폴더로
os.environ["DESIGN_GATE_HOME"] = tempfile.mkdtemp(prefix="dg-home-")


def run_hook(script, payload, project):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(project), CLAUDE_PLUGIN_ROOT=str(ROOT))
    p = subprocess.run(
        ["python3", str(HOOKS / script)],
        input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=10,
    )
    decision = None
    if p.stdout.strip():
        try:
            decision = json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"]
        except (ValueError, KeyError):
            decision = "BAD_JSON"
    if p.returncode == 2:
        decision = "deny"
    return decision, p


_TMP = []


def tearDownModule():
    import shutil
    for d in _TMP:
        shutil.rmtree(d, ignore_errors=True)


def make_project(phase=None, gate_log=""):
    d = Path(tempfile.mkdtemp(prefix="dg-test-"))
    _TMP.append(d)
    if phase is not None:
        (d / "design" / "verify").mkdir(parents=True)
        (d / "design" / "STATE").write_text(f"phase={phase}\nlevel=L2\n")
        (d / "design" / "GATE-LOG.md").write_text(gate_log)
        (d / "design" / "verify" / "test_a1.py").write_text("# A1-1\n")
    return d


def write(path):
    return {"hook_event_name": "PreToolUse", "tool_name": "Write",
            "tool_input": {"file_path": str(path), "content": "x"}}


def edit(path):
    return {"hook_event_name": "PreToolUse", "tool_name": "Edit",
            "tool_input": {"file_path": str(path), "old_string": "a", "new_string": "b"}}


def bash(cmd):
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": cmd}}


class GuardVerify(unittest.TestCase):
    """강제 1: 착수 합의 후(phase=build) 검증 코드 수정 금지, 해제 기록이 있으면 통과."""

    def test_blocks_edit_in_build(self):
        p = make_project("build")
        self.assertEqual(run_hook("guard_verify.py", edit(p / "design/verify/test_a1.py"), p)[0], "deny")

    def test_blocks_write_new_file_in_build(self):
        p = make_project("build")
        self.assertEqual(run_hook("guard_verify.py", write(p / "design/verify/new.py"), p)[0], "deny")

    def test_blocks_relative_path_in_build(self):
        p = make_project("build")
        self.assertEqual(run_hook("guard_verify.py", edit("design/verify/test_a1.py"), p)[0], "deny")

    def test_blocks_bash_write_in_build(self):
        p = make_project("build")
        for cmd in ["echo x > design/verify/test_a1.py", "sed -i '' 's/a/b/' design/verify/test_a1.py",
                    "rm design/verify/test_a1.py", "cat foo | tee design/verify/x.py"]:
            self.assertEqual(run_hook("guard_verify.py", bash(cmd), p)[0], "deny", cmd)




    # 해제(unlock)는 v0.3.0부터 승인 원장으로만 — tests/test_ledger.py VerifyIntegrity



class GuardExternal(unittest.TestCase):
    """강제 2: 되돌릴 수 없는 외부 행동(삭제·배포·전송) 전 사용자 확인(ask)."""

    ASK = ["rm -rf build", "rm old.txt", "git push origin main", "git push -f", "git reset --hard HEAD~1",
           "git clean -fd", "npm publish", "vercel --prod", "firebase deploy", "fastlane release",
           "curl -X POST https://api.example.com/x", "curl -d '{}' https://x.io", "scp a.txt host:/tmp",
           "gh release create v1", "docker push img", "cd sub && rm a"]
    PASS = ["ls -la", "git status", "git commit -m 'x'", "python3 test.py", "curl https://example.com",
            "grep -r rm src", "echo 'firmware'", "npm test", "git log --format=%h"]

    def test_asks_on_external(self):
        p = make_project("build")
        for cmd in self.ASK:
            self.assertEqual(run_hook("guard_external.py", bash(cmd), p)[0], "ask", cmd)

    def test_passes_normal(self):
        p = make_project("build")
        for cmd in self.PASS:
            self.assertIsNone(run_hook("guard_external.py", bash(cmd), p)[0], cmd)

    def test_asks_on_mcp_send(self):
        p = make_project("design")
        payload = {"hook_event_name": "PreToolUse", "tool_name": "mcp__a95c__send_message", "tool_input": {}}
        self.assertEqual(run_hook("guard_external.py", payload, p)[0], "ask")

    def test_inactive_without_design_dir(self):
        p = make_project(None)
        self.assertIsNone(run_hook("guard_external.py", bash("rm -rf x"), p)[0])


class GuardSecrets(unittest.TestCase):
    """강제 3: 비밀 정보 파일 쓰기 차단 (app-maker guard-secrets 정규식 재사용)."""

    BLOCK = [".env", "config/.env.local", "key.pem", "GoogleService-Info.plist", "secrets.json",
             "service-account-prod.json", "AuthKey.p8"]
    PASS = ["README.md", "src/env.py", "environment.md", "design/BRIEF.md"]

    def test_blocks(self):
        p = make_project("design")
        for f in self.BLOCK:
            self.assertEqual(run_hook("guard_secrets.py", write(p / f), p)[0], "deny", f)

    def test_passes(self):
        p = make_project("design")
        for f in self.PASS:
            self.assertIsNone(run_hook("guard_secrets.py", write(p / f), p)[0], f)

    def test_inactive_without_design_dir(self):
        p = make_project(None)
        self.assertIsNone(run_hook("guard_secrets.py", write(p / ".env"), p)[0])

    @unittest.skipUnless(APP_MAKER_GUARD.exists(), "app-maker-harness 없음")
    def test_regex_in_sync_with_app_maker(self):
        theirs = re.search(r"^SECRET_RE='(.*)'$", APP_MAKER_GUARD.read_text(), re.M).group(1)
        src = (HOOKS / "guard_secrets.py").read_text()
        ours = re.search(r'^SECRET_RE = r"(.*)"$', src, re.M).group(1)
        self.assertEqual(ours, theirs)


class OtherProjectDir(unittest.TestCase):
    """v0.1.1 결함 수정: 세션 폴더(CLAUDE_PROJECT_DIR)와 작업 폴더가 다를 때도 작업 폴더의 design/을 찾는다.

    실제 사례 (2026-11-12): 세션을 연 폴더와 다른 폴더에서
    작업했더니 세 hook 모두 작동하지 않았다 (rm -rf 가 확인 없이 실행됨).
    """

    def setUp(self):
        self.work = make_project("build")      # design/ 이 있는 작업 폴더
        self.session = make_project(None)      # design/ 이 없는 세션 폴더

    def run_in_session(self, script, payload):
        payload = dict(payload, cwd=str(self.session))
        return run_hook(script, payload, self.session)[0]

    def test_verify_write_by_absolute_path(self):
        self.assertEqual(self.run_in_session("guard_verify.py", edit(self.work / "design/verify/test_a1.py")), "deny")

    def test_verify_write_in_subfolder_finds_parent_design(self):
        (self.work / "design/verify/sub").mkdir()
        self.assertEqual(self.run_in_session("guard_verify.py", write(self.work / "design/verify/sub/x.py")), "deny")

    def test_verify_bash_absolute_path(self):
        cmd = f"echo x > {self.work}/design/verify/test_a1.py"
        self.assertEqual(self.run_in_session("guard_verify.py", bash(cmd)), "deny")

    def test_verify_bash_cd_then_relative(self):
        cmd = f"cd {self.work} && rm design/verify/test_a1.py"
        self.assertEqual(self.run_in_session("guard_verify.py", bash(cmd)), "deny")


    def test_external_rm_absolute_path(self):
        # v0.5.3 AL1: _scratch/ 안 삭제(정해진 모양)는 묻지 않는다. 그 밖은 세션 폴더가 달라도 묻는다
        self.assertIsNone(self.run_in_session("guard_external.py", bash(f"rm -rf {self.work}/_scratch/x")))
        self.assertEqual(self.run_in_session("guard_external.py", bash(f"rm -rf {self.work}/data")), "ask")

    def test_external_cd_then_rm(self):
        self.assertEqual(self.run_in_session("guard_external.py", bash(f"cd {self.work} && rm -rf _scratch")), "ask")

    def test_external_git_c_push(self):
        self.assertEqual(self.run_in_session("guard_external.py", bash(f"git -C {self.work} push")), "ask")

    def test_external_quoted_path_with_space(self):
        spaced = self.work / "a b"
        spaced.mkdir()
        self.assertEqual(self.run_in_session("guard_external.py", bash(f'rm -rf "{spaced}/x"')), "ask")

    def test_secrets_absolute_path(self):
        self.assertEqual(self.run_in_session("guard_secrets.py", write(self.work / ".env")), "deny")


    def test_design_dir_without_state_is_not_a_gate_project(self):
        other = make_project(None)
        (other / "design").mkdir()          # 우연히 design/ 이름만 같은 폴더
        self.assertIsNone(self.run_in_session("guard_external.py", bash(f"rm -rf {other}/x")))


class HooksJson(unittest.TestCase):
    def test_hooks_json_points_to_existing_scripts(self):
        cfg = json.loads((HOOKS / "hooks.json").read_text())
        cmds = [h["command"] for groups in cfg["hooks"].values() for g in groups for h in g["hooks"]]
        self.assertTrue(cmds)
        for c in cmds:
            script = c.split("${CLAUDE_PLUGIN_ROOT}/")[1].strip('"')
            self.assertTrue((ROOT / script).exists(), script)


if __name__ == "__main__":
    unittest.main()

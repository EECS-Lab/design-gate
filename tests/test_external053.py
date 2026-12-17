"""v0.5.3 되돌리기 어려운 실행의 승인.

AL1 등급 — 묻지 않음은 _scratch/ 안 삭제(정해진 모양)뿐 / AL2 문구 — 무엇을, 왜 / AL3 합의 대조 — 목록과 맞는 단순한 push만 통과
AL4 기록·알림 / 실패하면 묻는다
실행: python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from test_guards import HOOKS, ROOT, bash, make_project, run_hook
from test_guards import tearDownModule  # noqa: F401
from test_ledger import card, new_project

sys.path.insert(0, str(HOOKS))
import ledger  # noqa: E402
import old_ledger  # noqa: E402

GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")


def sh(cwd, *args):
    r = subprocess.run(list(args), cwd=str(cwd), capture_output=True, text=True, env=GIT_ENV)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def ext(p, cmd, cwd=None, env=None):
    """guard_external 실행 → (결정, 문구)."""
    payload = dict(bash(cmd), cwd=str(cwd or p))
    e = dict(os.environ, CLAUDE_PROJECT_DIR=str(cwd or p), CLAUDE_PLUGIN_ROOT=str(ROOT), **(env or {}))
    r = subprocess.run([sys.executable, str(HOOKS / "guard_external.py")], input=json.dumps(payload), capture_output=True,
                       text=True, env=e, timeout=15)
    if not r.stdout.strip():
        return None, ""
    out = json.loads(r.stdout)["hookSpecificOutput"]
    return out["permissionDecision"], out["permissionDecisionReason"]


def mcp(p, tool, ti):
    payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti, "cwd": str(p)}
    d, proc = run_hook("guard_external.py", payload, p)
    return d, (json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if proc.stdout.strip() else "")


def repo_project(phase="build", external=None, branch="review-1"):
    """git 저장소 + 원격(bare) + 설계 게이트 프로젝트. external 이 있으면 착수 승인으로 고정된 목록."""
    p = make_project(phase)
    remote = make_project(None) / "remote.git"
    sh(p, "git", "init", "-q", "-b", "main")
    sh(p, "git", "init", "-q", "--bare", str(remote))
    (p / "src").mkdir()
    (p / "src" / "a.py").write_text("a\n")
    (p / "src" / "b.py").write_text("b\n")
    (p / ".gitignore").write_text("build/\n")
    sh(p, "git", "add", "src", ".gitignore")
    sh(p, "git", "commit", "-q", "-m", "init")
    sh(p, "git", "remote", "add", "origin", str(remote))
    sh(p, "git", "push", "-q", "origin", "main")
    sh(p, "git", "checkout", "-q", "-b", branch)
    (p / "src" / "c.py").write_text("c\n")
    sh(p, "git", "add", "src/c.py")
    sh(p, "git", "commit", "-q", "-m", "c")
    if external is not None:
        text = external.replace("URL", str(remote))
        (p / "design" / "verify" / "EXTERNAL").write_text(text)
    old_ledger.ensure_init(p, "s")
    if phase in ("build", "done"):
        old_ledger.append(p, {"kind": "approve", "card": "kickoff", "verify": ledger.verify_hashes(p)})
        old_ledger.append(p, {"kind": "phase", "phase": "build", "by": "kickoff"})
    return p, remote


LIST = "push: URL review-* — 검토 브랜치\nsend: someone@example.com — 최종본 메일\n"


class ScratchPass(unittest.TestCase):
    """AL1: 묻지 않는 것은 _scratch/ 안 삭제, 정해진 모양일 때만."""

    def setUp(self):
        self.p = make_project("build")
        (self.p / "_scratch" / "x").mkdir(parents=True)
        (self.p / "_scratch" / "x" / "t.txt").write_text("t")

    def test_passes_inside_scratch(self):
        for cmd in (f"rm -rf {self.p}/_scratch/x", "rm -rf _scratch/x", f"cd {self.p} && rm -f _scratch/x/t.txt",
                    "rm _scratch/x/t.txt ; rm -rf _scratch/x"):
            self.assertIsNone(ext(self.p, cmd)[0], cmd)

    def test_logged(self):
        ext(self.p, "rm -rf _scratch/x")
        rec = json.loads((self.p / "design/.gate/external.jsonl").read_text().splitlines()[-1])
        self.assertEqual((rec["처리"], rec["등급"]), ("통과", "묻지 않음"))

    def test_asks_outside_shape(self):
        (self.p / "_scratch" / "link").symlink_to(self.p / "design")
        (self.p / "_scratch" / "repo" / ".git").mkdir(parents=True)
        other = make_project(None)
        for cmd in ("rm -rf _scratch", "rm -rf _scratch/link", "rm -rf _scratch/repo", "rm -rf _scratch/x/../../design",
                    "ls _scratch | xargs rm", "sudo rm -rf _scratch/x", "(rm -rf _scratch/x)",
                    f"pushd {other} && rm -rf _scratch/x", "rm -rf _scratch/*", "rm -rf $D/_scratch/x", "rm -rf '_scratch/x'",
                    "rm -rf _scratch/x && rm notes.txt", "rm -rf -- _scratch/x", "rm"):
            self.assertEqual(ext(self.p, cmd)[0], "ask", cmd)


class DeleteWording(unittest.TestCase):
    """AL2: 삭제 문구 — 무엇을(수량·경로), 왜(git으로 되살릴 수 있나)."""

    def setUp(self):
        self.p, _ = repo_project()

    def test_first_line_has_level_and_what(self):
        (self.p / "notes.txt").write_text("n")
        d, text = ext(self.p, "rm notes.txt")
        first = text.splitlines()[0]
        self.assertEqual(d, "ask")
        self.assertIn("[설계 게이트] 로컬 복구 불가 — 파일 1개 삭제 (notes.txt)", first)
        self.assertIn("허락이 필요한 이유:", text)
        self.assertIn("git이 추적하지 않는 파일", text)
        self.assertIn("원문: rm notes.txt", text)

    def test_tracked_clean_is_recoverable_but_still_asks(self):
        d, text = ext(self.p, "rm -rf src")
        self.assertEqual(d, "ask")
        self.assertIn("되살릴 길 있음 — 파일 3개 삭제 (src)", text)
        self.assertIn("git checkout", text)

    def test_counts_untracked_ignored_and_modified(self):
        (self.p / "src" / "new.py").write_text("n")
        (self.p / "src" / "a.py").write_text("changed\n")
        d, text = ext(self.p, "rm -rf src")
        self.assertIn("로컬 복구 불가 — 파일 4개 삭제", text)
        self.assertIn("1개는 git이 추적하지 않는 파일", text)
        self.assertIn("1개는 커밋하지 않은 수정", text)

    def test_untracked_counted_even_if_config_hides_them(self):
        sh(self.p, "git", "config", "status.showUntrackedFiles", "no")
        (self.p / "src" / "new.py").write_text("n")
        self.assertIn("1개는 git이 추적하지 않는 파일", ext(self.p, "rm -rf src")[1])

    def test_repo_root_and_design_dir(self):
        text = ext(self.p, f"rm -rf {self.p}")[1]
        self.assertIn("저장소 기록(.git)", text)
        self.assertIn("설계 게이트가 꺼집니다", text)
        self.assertIn("설계 게이트가 꺼집니다", ext(self.p, "rm -rf design")[1])

    def test_outside_git(self):
        q = make_project("build")
        (q / "data").mkdir()
        (q / "data" / "x.csv").write_text("1")
        self.assertIn("git 저장소 밖", ext(q, "rm -rf data")[1])

    def test_unreadable_target_says_so(self):
        for cmd in ("rm -rf $OUT/build", "rm -rf src/*", "find . -name x | xargs rm"):
            d, text = ext(self.p, cmd)
            self.assertEqual(d, "ask", cmd)
            self.assertIn("대상을 확인하지 못함", text, cmd)
            self.assertIn("미리 읽지 못했습니다", text, cmd)

    def test_reset_hard_and_clean(self):
        (self.p / "src" / "a.py").write_text("changed\n")
        (self.p / "junk.txt").write_text("j")
        t1 = ext(self.p, "git reset --hard HEAD~1")[1]
        self.assertIn("HEAD~1 상태로 되돌리기", t1)
        self.assertIn("파일 1개의 변경이 사라지고", t1)
        self.assertIn("커밋 1개가 브랜치에서 떨어져", t1)
        n = sum(1 for l in sh(self.p, "git", "status", "--porcelain", "-uall").splitlines() if l.startswith("??"))
        self.assertIn(f"추적 안 된 파일 {n}개", ext(self.p, "git clean -fd")[1])

    def test_original_shows_dangerous_segment(self):
        long = "echo " + "a" * 300
        text = ext(self.p, f"{long} && git push --force origin main")[1]
        self.assertIn("원문: git push --force origin main", text)


class PushAgreement(unittest.TestCase):
    """AL3: 착수 때 합의한 목록과 맞는 단순한 push만 묻지 않는다."""

    def setUp(self):
        self.p, self.remote = repo_project(external=LIST)

    def test_agreed_simple_push_passes_and_is_logged(self):
        for cmd in ("git push origin review-1", "git push -u origin review-1", f"cd {self.p} && git push origin review-1",
                    f"git -C {self.p} push origin review-1"):
            self.assertIsNone(ext(self.p, cmd)[0], cmd)
        rec = json.loads((self.p / "design/.gate/external.jsonl").read_text().splitlines()[-1])
        self.assertEqual((rec["처리"], rec["종류"], rec["대상"], rec["합의"]), ("통과", "push", "review-1", 1))

    def test_other_shapes_ask(self):
        sh(self.p, "git", "branch", "review-2")
        for cmd in ("git push origin +review-1", "git push origin :review-1", "git push origin review-1:main",
                    "git push origin HEAD:main", "git push --force origin review-1", "git push -f origin review-1",
                    "git push --force-with-lease origin review-1", "git push --mirror origin", "git push --all origin",
                    "git push --tags origin", "git push -o ci.skip origin review-1",
                    "git -c remote.origin.mirror=true push origin review-1", "git push", "git push origin",
                    "git push origin review-1 review-2", "git push origin HEAD", "git push origin refs/heads/review-1",
                    f"git push {self.remote} review-1", "git push origin main", "git push origin feature-x",
                    'git commit -m "x" && git push origin review-1', "git push origin review-1 | cat",
                    "git push origin --delete review-1"):
            self.assertEqual(ext(self.p, cmd)[0], "ask", cmd)

    def test_reason_for_unagreed_branch(self):
        sh(self.p, "git", "branch", "feature-x")
        text = ext(self.p, "git push origin feature-x")[1]
        self.assertIn("밖으로 나감 · 올리기", text)
        self.assertIn("합의 여부: 합의에 없는 행동입니다", text)
        self.assertIn("나중에 되돌릴 수 있지만, 착수 때 합의한 목록에 없는 곳", text)
        self.assertIn("review-*", text)

    def test_reason_for_main(self):
        self.p2, _ = repo_project(external="push: URL * — 전부\n")
        text = ext(self.p2, "git push origin main")[1]
        self.assertIn("기본 브랜치", text)
        self.assertIn("합의했어도", text)
        self.assertIn("#1에 해당합니다", text)

    def test_force_push_wording(self):
        text = ext(self.p, "git push --force origin main")[1]
        self.assertIn("강제 push", text.splitlines()[0])
        self.assertIn("main 브랜치를 로컬 기록으로 덮어쓰기", text.splitlines()[0])
        self.assertIn("원격 기록을 덮어씁니다", text)

    def test_what_names_url_branch_and_commit_count(self):
        sh(self.p, "git", "branch", "feature-x")
        first = ext(self.p, "git push origin feature-x")[1].splitlines()[0]
        self.assertIn(str(self.remote), first)
        self.assertIn("새 브랜치 feature-x 만들어 올리기", first)
        self.assertNotIn("나중에 되돌릴 수 있지만", ext(self.p, "git push --force origin main")[1])
        (self.p / "src" / "d.py").write_text("d\n")
        sh(self.p, "git", "add", "src/d.py")
        sh(self.p, "git", "commit", "-q", "-m", "d")
        sh(self.p, "git", "checkout", "-q", "main")
        sh(self.p, "git", "merge", "-q", "review-1")
        self.assertIn("main 브랜치에 커밋 2개 올리기", ext(self.p, "git push origin main")[1].splitlines()[0])

    def test_remote_url_changed_asks(self):
        other = make_project(None) / "other.git"
        sh(self.p, "git", "init", "-q", "--bare", str(other))
        sh(self.p, "git", "remote", "set-url", "origin", str(other))
        d, text = ext(self.p, "git push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("합의에 없는 행동", text)

    def test_mirror_config_and_same_name_tag_ask(self):
        sh(self.p, "git", "tag", "review-1")
        d, text = ext(self.p, "git push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("태그", text)
        sh(self.p, "git", "tag", "-d", "review-1")
        sh(self.p, "git", "config", "remote.origin.mirror", "true")
        d, text = ext(self.p, "git push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("미러", text)

    def test_list_has_no_effect_before_kickoff_or_when_changed(self):
        q, _ = repo_project(phase="design", external=LIST)
        d, text = ext(q, "git push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("합의 목록 없음", text)
        f = self.p / "design/verify/EXTERNAL"
        f.write_text(f.read_text() + f"push: {self.remote} * — 넓힘\n")
        old_ledger.append(self.p, {"kind": "approve", "card": "unlock", "targets": ["design/verify/EXTERNAL"], "reason": "x"})
        d, text = ext(self.p, "git push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("착수 때 승인된 내용과 달라", text)

    def test_no_list_file(self):
        q, _ = repo_project(external=None)
        d, text = ext(q, "git push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("합의 목록 없음", text)

    def test_other_repo_does_not_use_this_projects_list(self):
        other, _ = repo_project(phase=None, external=None)
        (other / "design").rename(other / "nodesign") if (other / "design").exists() else None
        d, text = ext(self.p, f"git -C {other} push origin review-1")
        self.assertEqual(d, "ask")
        self.assertIn("프로젝트 밖", text)


class OtherExternal(unittest.TestCase):
    """AL2·AL3: 전송·공개·PR — 합의했어도 묻고, 이유가 다르다."""

    def setUp(self):
        self.p, _ = repo_project(external=LIST + "pr: owner/repo — 검토 PR\n")

    def test_agreed_send_still_asks_with_number(self):
        d, text = mcp(self.p, "mcp__claude_ai_Gmail__send_message",
                      {"to": ["someone@example.com"], "subject": "최종 제출본", "body": "…"})
        self.assertEqual(d, "ask")
        self.assertIn("밖으로 나감 · 전송 — Gmail 로 메시지 보내기 (받는 사람 1명: someone@example.com, 제목 \"최종 제출본\")", text)
        self.assertIn("#2에 해당합니다", text)
        self.assertIn("착수 때 합의한 행동입니다. 다만 보내면 회수할 수 없어", text)

    def test_unagreed_send(self):
        d, text = mcp(self.p, "mcp__claude_ai_Gmail__send_message", {"to": "other@example.com", "subject": "x"})
        self.assertIn("합의에 없는 대상이 있습니다: other@example.com", text)
        d, text = mcp(self.p, "mcp__claude_ai_Gmail__send_message",
                      {"to": ["someone@example.com", "b@example.com"], "subject": "x"})
        self.assertIn("합의에 없는 대상이 있습니다: b@example.com", text)        # 한 명만 합의돼 있으면 해당 아님
        self.assertNotIn("착수 때 합의한 행동입니다", text)

    def test_mcp_trash_and_delete_and_share(self):
        t = mcp(self.p, "mcp__claude_ai_Google_Drive__trash_file", {"file_id": "abc"})[1]
        self.assertIn("되살릴 길 있음", t)
        self.assertIn("휴지통", t)
        t = mcp(self.p, "mcp__claude_ai_Google_Calendar__delete_event", {"event_id": "e1"})[1]
        self.assertIn("되살릴 수 있는지는 hook이 확인하지 못했고", t)
        t = mcp(self.p, "mcp__claude_ai_Google_Drive__share_file", {"file_id": "abc", "email_address": "x@y.z"})[1]
        self.assertIn("x@y.z", t)

    def test_mcp_without_readable_input(self):
        d, text = mcp(self.p, "mcp__a95c__send_message", {})
        self.assertEqual(d, "ask")
        self.assertIn("받는 사람을 읽지 못함", text)

    def test_shell_kinds_have_what_and_why(self):
        cases = {"npm publish": "공개 레지스트리", "vercel --prod": "vercel 로 배포", "gh pr create --fill": "PR 만들기",
                 "gh pr merge 3": "PR 병합", "gh release create v1": "릴리스", "curl -X POST https://api.example.com/x": "https://api.example.com/x",
                 "scp a.txt host:/tmp": "host:/tmp", "docker push img": "도커 이미지"}
        for cmd, needle in cases.items():
            d, text = ext(self.p, cmd)
            self.assertEqual(d, "ask", cmd)
            self.assertIn(needle, text.splitlines()[0], cmd)
            self.assertEqual(text.splitlines()[1], "Claude의 설명 (hook이 확인한 것은 아님)", cmd)
            self.assertTrue(text.splitlines()[2].startswith("· 왜 필요한가: "), cmd)
            self.assertTrue(text.splitlines()[5].startswith("hook이 확인한 사실 — 허락이 필요한 이유: "), cmd)
            self.assertIn("합의 여부: ", text, cmd)

    def test_mixed_command_shows_top_and_rest(self):
        (self.p / "notes.txt").write_text("n")
        text = ext(self.p, "rm notes.txt && git push --force origin main")[1]
        self.assertIn("강제 push", text.splitlines()[0])
        self.assertIn("함께 실행되는 것: [로컬 복구 불가] 파일 1개 삭제", text)


class Purpose(unittest.TestCase):
    """왜 하려는지: Claude가 적은 설명을 '확인한 것은 아님' 표시와 함께 둘째 줄에 옮긴다."""

    def run_with(self, payload, p):
        d, proc = run_hook("guard_external.py", payload, p)
        return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"].splitlines()

    def test_three_answers_from_description(self):
        p = make_project("build")
        (p / "old.txt").write_text("o")
        payload = dict(bash("rm old.txt"), cwd=str(p))
        payload["tool_input"]["description"] = ("목적: 표를 새 형식으로 바꿔서 옛 표가 더는 쓰이지 않습니다 | 괜찮은 이유: 같은 내용이 new.txt에 있습니다 "
                                                "| 다른 방법: _scratch/로 옮길 수도 있지만 다시 볼 일이 없어 지웁니다")
        lines = self.run_with(payload, p)
        self.assertEqual(lines[1:5], ["Claude의 설명 (hook이 확인한 것은 아님)",
                                      "· 왜 필요한가: 표를 새 형식으로 바꿔서 옛 표가 더는 쓰이지 않습니다",
                                      "· 되돌릴 수 없어도 괜찮은 이유: 같은 내용이 new.txt에 있습니다",
                                      "· 되돌릴 수 있는 다른 방법: _scratch/로 옮길 수도 있지만 다시 볼 일이 없어 지웁니다"])
        self.assertTrue(lines[5].startswith("hook이 확인한 사실 — 허락이 필요한 이유: "))

    def test_missing_answers_say_so(self):
        p = make_project("build")
        (p / "old.txt").write_text("o")
        payload = dict(bash("rm old.txt"), cwd=str(p))
        lines = self.run_with(payload, p)
        self.assertEqual([("적지 않았습니다" in l) for l in lines[2:5]], [True, True, True])
        payload["tool_input"]["description"] = "옛 표 파일을 지웁니다"            # 표시 없는 설명 → '왜 필요한가'로만
        lines = self.run_with(payload, p)
        self.assertIn("왜 필요한가: 옛 표 파일을 지웁니다", lines[2])
        self.assertIn("괜찮은 이유: Claude가 적지 않았습니다", lines[3])
        self.assertIn("다른 방법: Claude가 적지 않았습니다", lines[4])

    def test_recoverable_action_asks_only_why(self):
        p, _ = repo_project()
        payload = dict(bash("rm -rf src"), cwd=str(p))
        payload["tool_input"]["description"] = "목적: 폴더 구조를 바꿉니다"
        lines = self.run_with(payload, p)
        self.assertIn("되살릴 길 있음", lines[0])
        self.assertIn("왜 필요한가: 폴더 구조를 바꿉니다", lines[1])
        self.assertTrue(lines[2].startswith("hook이 확인한 사실"))

    def test_mcp_uses_last_thing_claude_said_this_turn(self):
        p = make_project("build")
        tr = p / "transcript.jsonl"
        rows = [{"type": "assistant", "message": {"content": [{"type": "text", "text": "옛 차례의 말"}]}},
                {"type": "user", "message": {"content": "메일 보내줘"}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "교수님께 최종본을 보내 달라고 하셔서 메일을 보냅니다."}]}},
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "x"}]}}]
        tr.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
        payload = {"hook_event_name": "PreToolUse", "tool_name": "mcp__a__send_message", "tool_input": {"to": "a@b.c"},
                   "cwd": str(p), "transcript_path": str(tr)}
        self.assertIn("교수님께 최종본을 보내 달라고 하셔서 메일을 보냅니다.", self.run_with(payload, p)[2])
        rows.insert(3, {"type": "user", "message": {"content": "새 메시지"}})
        rows.pop(2)
        tr.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
        self.assertIn("Claude가 적지 않았습니다", self.run_with(payload, p)[2])     # 옛 차례의 말을 끌어오지 않는다


class FailClosed(unittest.TestCase):
    """실패하면 묻는다 — hook이 죽으면 Claude Code는 묻지 않고 실행한다."""

    def test_no_git_binary_still_asks(self):
        p, _ = repo_project(external=LIST)
        d, text = ext(p, "git push origin review-1", env={"PATH": "/nonexistent"})
        self.assertEqual(d, "ask")
        d, text = ext(p, "rm -rf src", env={"PATH": "/nonexistent"})
        self.assertEqual(d, "ask")
        self.assertIn("허락이 필요한 이유", text)

    def test_exception_inside_asks(self):
        p = make_project("build")
        (p / "design" / ".gate").mkdir(exist_ok=True)
        (p / "design" / ".gate" / "ledger.jsonl").write_text("[1, 2]\n")      # 원장 줄이 dict가 아님 → 예외
        d, text = ext(p, "npm publish")
        self.assertEqual(d, "ask")
        self.assertIn("허락이 필요한 이유", text)

    def test_inactive_without_design(self):
        p = make_project(None)
        self.assertIsNone(ext(p, "git push --force origin main")[0])


if __name__ == "__main__":
    unittest.main()

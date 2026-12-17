"""v1.0 얇은 핵심: hook은 둘뿐, 작업 폴더는 BRIEF·결정 기록·표시 파일, 원장이 없으면 외부 행동은 매번 묻는다."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "hooks"
sys.path.insert(0, str(HOOKS))
import ledger  # noqa: E402


def run_hook(script, payload):
    r = subprocess.run([sys.executable, str(HOOKS / script)], input=json.dumps(payload), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


class HooksAreTwo(unittest.TestCase):
    def test_only_external_and_secrets_registered(self):
        cfg = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(list(cfg["hooks"]), ["PreToolUse"])
        scripts = sorted(h["command"].split("/hooks/")[1].strip('"')
                         for g in cfg["hooks"]["PreToolUse"] for h in g["hooks"])
        self.assertEqual(scripts, ["guard_external.py", "guard_secrets.py"])

    def test_removed_hooks_are_gone(self):
        for name in ("guard_gate.py", "guard_verify.py", "on_prompt.py", "on_subagent_stop.py", "on_brief_write.py"):
            self.assertFalse((HOOKS / name).exists(), name)
        self.assertFalse((ROOT / "bin" / "gate-card.py").exists())


class NewDesign(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name) / "proj"
        self.proj.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def make(self):
        return subprocess.run(["bash", str(ROOT / "bin" / "new-design.sh"), str(self.proj), "시험 작업"],
                              capture_output=True, text=True)

    def test_creates_brief_log_and_marker(self):
        r = self.make()
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.proj / "design"
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["BRIEF.md", "FIELD.md", "GATE-LOG.md", "STATE"])
        self.assertTrue((self.proj / "_scratch").is_dir())
        brief = (d / "BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("시험 작업", brief)
        for part in ("## 목적", "## 완성 장면", "## 성공 기준", "## 우선순위", "## 제약", "## 맡기는 것",
                     "안 할 것", "## 밖으로 나가는 행동", "## 시작 전에 확정한 것", "## 만들면서 정할 것",
                     "## 개입 계획", "굳는 때", "첫 보여주기"):
            self.assertIn(part, brief)
        self.assertNotIn("phase=", (d / "STATE").read_text(encoding="utf-8"))

    def test_does_not_overwrite_existing_design(self):
        self.assertEqual(self.make().returncode, 0)
        (self.proj / "design" / "BRIEF.md").write_text("내 것", encoding="utf-8")
        self.assertNotEqual(self.make().returncode, 0)
        self.assertEqual((self.proj / "design" / "BRIEF.md").read_text(encoding="utf-8"), "내 것")

    def test_external_action_is_asked_in_new_project(self):
        self.make()
        entries, why = ledger.external_effective(self.proj)
        self.assertIsNone(entries)
        self.assertIn("매번 확인", why)
        rc, out, _ = run_hook("guard_external.py", {
            "tool_name": "Bash", "cwd": str(self.proj), "session_id": "s",
            "tool_input": {"command": "git push origin main", "description": "목적: 시험"}})
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_writes_outside_design_are_not_blocked_by_any_hook(self):
        self.make()
        rc, out, err = run_hook("guard_secrets.py", {
            "tool_name": "Write", "cwd": str(self.proj), "session_id": "s",
            "tool_input": {"file_path": str(self.proj / "src" / "app.py"), "content": "print(1)"}})
        self.assertEqual((rc, out.strip()), (0, ""), err)


class SkillIsThin(unittest.TestCase):
    def test_skill_size_and_core_rules(self):
        skill = (ROOT / "skills" / "gate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertLess(len(skill.encode("utf-8")), 9000)
        for part in ("뜻 맞추기", "독립 검증", "되돌릴 수 없는 행동", "목적: ", "괜찮은 이유: ", "다른 방법: ",
                     "같은 접근이 2번 실패", "미검증", "해석이 갈리면 묻는다", "방법은 Claude가 정한다"):
            self.assertIn(part, skill)
        for gone in ("gate-card", "phase=", "원장"):
            self.assertNotIn(gone, skill)

    def test_align_is_deep_and_build_is_free(self):
        align = (ROOT / "skills" / "gate" / "references" / "align.md").read_text(encoding="utf-8")
        for part in ("불확실 지도", "필수 확정", "만들면서 정할 것", "Claude가 정할 것", "최대 5개", "생각지 못했을 곳",
                     "그만 묻고 시작", "첫 보여주기", "보실 점", "최소로",
                     "기준 1. 바꾸는 비용", "기준 2. 항목 나누기", "기준 3. 창", "기준 4. 마디",
                     "기준 5. 제작 중 결정 사다리", "기준 6. 개입의 세 종류", "작업 이름으로", "놓친 창", "미리 해 본다", "센 것만", "기준끼리 깎는 조정", "따로 답할 것", "묶지 않는다"):
            self.assertIn(part, align)
        self.assertNotIn("최대 2라운드", align)
        skill = (ROOT / "skills" / "gate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("최대 2라운드", skill)
        self.assertIn("이것뿐", skill)

    def test_purpose_dialogue_and_stretch_goal(self):
        """목적 문답은 요소가 찰 때까지, 헛돈 답 두 번이면 칸을 멈춘다. 도전 목표에는 수치·조건·기한이 있다."""
        read = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")  # noqa: E731
        purpose = read("skills", "gate", "references", "purpose.md")
        for part in ("요소 11개", "헛돈 답", "멈춘 칸", "반드시 끝난다", "16개", "숫자만 채운 실패", "재는 법을 결과에 맞춰 바꾸지 않는다", "사용자가 먼저, 의견은 그다음", "제 의견: ",
                     "도전 목표: ", "최저선: ", "기한에 닿으면 멈춘다", "가장 어려운 것부터", "줄일 때 이유를 댄다"):
            self.assertIn(part, purpose)
        # 상한 계산이 표와 맞는가: 칸마다 (요소 수 + 1). 두 번째 헛돈 답이면 요소 하나 이상이 빈 채 멈춘다. 여기에 "불편 없음" 1
        rows = [l.split("|") for l in purpose.split("## 2.")[0].splitlines() if l.startswith("| ") and " / " in l or l.startswith("| 도전 그림")]
        elements = [len(r[2].split(" / ")) for r in rows]
        self.assertEqual((len(elements), sum(elements), sum(e + 1 for e in elements) + 1), (4, 11, 16))
        skill, align = read("skills", "gate", "SKILL.md"), read("skills", "gate", "references", "align.md")
        self.assertIn("references/purpose.md", skill)
        self.assertIn("`purpose.md`", align)
        for text in (skill, align, read("templates", "BRIEF-core.md")):
            self.assertNotIn("최대 7개", text)
            self.assertNotIn("충분선", text)
        for part in ("## 도전 목표와 기한", "지금 값", "끝난 이유"):
            self.assertIn(part, read("templates", "BRIEF-core.md"))
        self.assertIn("도전 목표", read("skills", "gate", "references", "completion.md"))
        self.assertIn("도전 목표", read("agents", "grader.md"))

    def test_first_real_run_fixes(self):
        """첫 실제 작업(2026-12-17)에서 드러난 여섯 가지: 지켜야 할 것은 채우는 칸으로 둔다."""
        read = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")  # noqa: E731
        refs = ("skills", "gate", "references")
        align, purpose, done = (read(*refs, n) for n in ("align.md", "purpose.md", "completion.md"))
        skill, brief, log = read("skills", "gate", "SKILL.md"), read("templates", "BRIEF-core.md"), read("templates", "GATE-LOG.md")
        summary = align.split("## 확인 요약")[1].split("```")[1]
        for part in ("결과를 가르는 숫자: ", "쓰는 동안 챙길 것: ", "첫 보여주기"):
            self.assertIn(part, summary)
        self.assertIn("| 숫자 | 근거 (원문 / 요약 / 짐작) |", brief)
        self.assertIn("쓰는 동안 챙길 것", brief)
        first = log.split("## #1")[1].split("<!--")[0]   # 주석이 아니라 실제로 생기는 칸이어야 한다
        for part in ("제작 시작 점검", "첫 보여주기: <", "원문이 아닌 숫자: <"):
            self.assertIn(part, first)
        for text in (skill, align, purpose):
            self.assertIn("빠진 것 / 대신한 것 / 잃는 것" if text is not align else "빠진 것: <", text)
        self.assertIn("합의와 달라진 것: ", done.split("## 4.")[1])
        self.assertIn("### 완료 뒤에 더한 것", done)
        self.assertIn("완료 뒤에 더한 것", read("agents", "grader.md"))
        self.assertIn("여러 날 걸리는 일만", purpose.split("## 6.")[1])
        for text in (summary, brief):
            line = next(l for l in text.splitlines() if "1/4" in l)
            self.assertIn("여러 날 걸리는 일만", line)

    def test_field_research(self):
        """분야 조사: 기준 → 사람 → 도구. 겨뤄서 고르고, 취향과 갈리면 사용자가 정하고, 막힌 출처는 부탁한다."""
        read = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")  # noqa: E731
        refs = ("skills", "gate", "references")
        field = read(*refs, "field.md")
        for part in ("결과물로 증명됐는가", "모두** 적는다", "개수는 정해 두지 않는다", "독립된 출처 3곳", "새로 3곳을 연달아", "반대 의견", "15%",
                     "막힌 출처: <", "비밀번호는 받지 않는다", "자동 접속 금지", "결과를 본 뒤 바꾸지 않는다", "공식 예제를 먼저 재현",
                     "사용자가 정한다", "고르기 전까지는 사용자의 방식으로", "먼저 묻는다", "~/.claude/design-gate/fields/", "원문을 옮기지 않고"):
            self.assertIn(part, field)
        for doc in (read("skills", "gate", "SKILL.md"), read(*refs, "align.md"), read(*refs, "purpose.md"), read(*refs, "completion.md")):
            self.assertIn("field.md", doc)
        self.assertIn("분야 조사: <", read(*refs, "align.md").split("## 확인 요약")[1].split("```")[1])
        recap = read(*refs, "purpose.md").split("## 4.")[1].split("```")[1]   # 깊게 볼 분야는 되짚기에서 목적과 함께 확인받는다
        self.assertIn("깊게 조사할 분야: <", recap)
        self.assertNotIn("깊게 볼 분야: <", field)
        self.assertIn("## 분야 조사", read("templates", "BRIEF-core.md"))
        second = read("templates", "GATE-LOG.md").split("## #2")[1].split("<!--")[0]   # 실제로 생기는 칸
        self.assertIn("이기는 조건 (결과를 보기 전에 적는다): <", second)
        self.assertIn("## 분야 조사 모드", read("agents", "researcher.md"))

    def test_fix_after_grading_is_regraded(self):
        """재채점 조건은 판정 이름이 아니라 결과물을 고쳤는가이다 (관찰 #20)."""
        read = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")  # noqa: E731
        done = read("skills", "gate", "references", "completion.md")
        self.assertNotIn("미충족이 나오면 Claude가 고치고", done)
        for part in ("판정이 무엇이었든", "고친 곳이 닿는 기준만", "실제 쓰이는 환경에서", "재채점 뒤에 또 고치면", "동작이 바뀌지 않는 수정"):
            self.assertIn(part, done)
        self.assertIn("고쳤으면 그 기준만 다시", read("skills", "gate", "SKILL.md"))
        self.assertIn("## 재채점", read("agents", "grader.md"))

    def test_tools_roles_and_handoff(self):
        tools = (ROOT / "skills" / "gate" / "references" / "tools.md").read_text(encoding="utf-8")
        for part in ("입구형", "실행 엔진형", "기법·도메인형", "검증형", "외부 행동형", "배경형", "섞인 스킬", "스킬 안에서 생기는 질문", "disable-model-invocation", "Stop(exit 2",
                     "위임 블록", "Decided:", "Stop:", "External:", "도구: ", "새 플러그인",
                     "grader", "TEST_CMD", "T-NNN"):
            self.assertIn(part, tools)
        self.assertFalse((ROOT / "skills" / "gate" / "references" / "handoff.md").exists())
        skill = (ROOT / "skills" / "gate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/tools.md", skill)
        self.assertIn("도구: ", skill)
        self.assertNotIn("handoff.md", skill)

    def test_referenced_files_exist(self):
        refs = ROOT / "skills" / "gate" / "references"
        for name in ("grading.md", "align.md", "purpose.md", "field.md", "completion.md", "tools.md", "arbiter-module.md",
                     "arbiter/derivation.md", "arbiter/grader-roles.md"):
            self.assertTrue((refs / name).is_file(), name)
        for name in ("BRIEF-core.md", "FIELD.md", "GATE-LOG.md", "BRIEF.md", "ARBITER.md", "CASE-TABLE.md"):
            self.assertTrue((ROOT / "templates" / name).is_file(), name)
        self.assertTrue((ROOT / "docs" / "1.0.0-thin-core.md").is_file())


if __name__ == "__main__":
    unittest.main()

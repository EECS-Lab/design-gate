"""공용 판정 도구 bin/judge.py — L4 정의서 원문 대조 (v0.4.0, grader §2-4 L4·§6-2 1단계, F8).

- 4칸 기준마다 출처 ID(R1…)가 있고 9칸 출처 목록에 있나, 그 출처의 원문 파일(파일 또는 파일#제목)이 있나
- 기준 원문이 그 원문 파일 안에 글자 그대로 있나 (번역이면 `원문: "…"` 부분을 대조), 출처 여럿이면 하나에만 있어도 됨
- 출처 종류 S6(추정)는 넣지 않는다 (F8)
- 역할 칸 = 도구 계산값(case-roles.json) 또는 "판단 분류 — 사용자 확인…" (X1)
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"

RESEARCH = """# 판정자 조사 원본
## C1 기준 원문
모집 공고: "지원 연구실의 연구 주제와 지원 동기가 구체적으로 연결되어야 한다"
## C2 기준 원문
교수 인터뷰: Students must show commitment to a six-week project.
"""
USER = "# 사용자의 판정자 정보\n- 심사자는 꼼꼼함을 가장 본다고 했다 (사용자 답)\n"

SPEC = """# 판정자 정의서
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 지원 연구실의 연구 주제와 지원 동기가 구체적으로 연결되어야 한다 | R1 · S2 · B | 필수 | 연구실 문단 | 표시 | R1 |
| C2 | 6주 과제를 해낼 의지 (원문: "Students must show commitment to a six-week project.") | R2 · S1 · A | 탁월 | 전체 | 표시 없음 | — |
| C3 | 심사자는 꼼꼼함을 가장 본다고 했다 | R3, R1 · 사용자 답 · C | 판단 분류 — 사용자 확인 2026-11-17 | 전체 | 표시 없음 | — |
## 9 출처 목록
| 출처 ID | 출처 | 링크·파일·날짜 | 원문 파일 | 누가 말했나 (S1~S5) | 증거 등급 (A~D + 하향 요인) |
|---|---|---|---|---|---|
| R1 | 모집 공고 | https://example.ac.kr/notice 2026-10 | design/agents/research.md#C1 기준 원문 | S2 | B |
| R2 | 교수 인터뷰 | 소식지 2024-05 | design/agents/research.md#C2 기준 원문 | S1 | A |
| R3 | 사용자 답 | 2026-11-12 대화 | design/agents/user-arbiter.md | 사용자 답 | C |
"""

ROLES = {"역할": {"C1": ["필수"], "C2": ["탁월"], "C3": ["미분류"]}}


def project(spec=SPEC, roles=ROLES):
    root = Path(tempfile.mkdtemp(prefix="js-"))
    a = root / "design" / "agents"
    a.mkdir(parents=True)
    (a / "research.md").write_text(RESEARCH, encoding="utf-8")
    (a / "user-arbiter.md").write_text(USER, encoding="utf-8")
    (a / "arbiter.md").write_text(spec, encoding="utf-8")
    if roles is not None:
        (a / "case-roles.json").write_text(json.dumps(roles, ensure_ascii=False), encoding="utf-8")
    return root


def check(spec=SPEC, roles=ROLES):
    root = project(spec, roles)
    return judge.check_spec(root / "design" / "agents" / "arbiter.md", root)


class Sources(unittest.TestCase):
    def test_good(self):
        r = check()
        self.assertEqual(r["문제"], [])
        self.assertEqual(r["기준 수"], 3)

    def test_paraphrase_fails(self):
        r = check(SPEC.replace("구체적으로 연결되어야 한다 |", "구체적으로 이어져야 한다 |"))
        self.assertEqual(len(r["문제"]), 1)
        self.assertIn("C1", r["문제"][0])
        self.assertIn("원문", r["문제"][0])

    def test_translation_checks_original_part(self):
        r = check(SPEC.replace("commitment to a six-week project.\")", "commitment to a project.\")"))
        self.assertTrue(any("C2" in p for p in r["문제"]))

    def test_found_in_any_listed_source(self):
        # C3은 R3, R1 중 R3에만 있음 → 통과 (위 test_good)
        r = check(SPEC.replace("| R3, R1 · 사용자 답 · C |", "| R1 · 사용자 답 · C |"))
        self.assertTrue(any("C3" in p for p in r["문제"]))

    def test_source_id_missing_or_unknown(self):
        r = check(SPEC.replace("| R1 · S2 · B |", "| S2 · B |"))
        self.assertTrue(any("C1" in p and "출처 ID" in p for p in r["문제"]))
        r = check(SPEC.replace("| R2 · S1 · A |", "| R9 · S1 · A |"))
        self.assertTrue(any("R9" in p for p in r["문제"]))

    def test_file_or_heading_missing(self):
        r = check(SPEC.replace("design/agents/user-arbiter.md", "design/agents/none.md"))
        self.assertTrue(any("파일 없음" in p for p in r["문제"]))
        r = check(SPEC.replace("research.md#C2 기준 원문", "research.md#없는 제목"))
        self.assertTrue(any("제목 없음" in p for p in r["문제"]))

    def test_s6_refused(self):
        r = check(SPEC.replace("| R1 · S2 · B |", "| R1 · S6 · D |"))
        self.assertTrue(any("S6" in p for p in r["문제"]))
        r = check(SPEC.replace("| S2 | B |", "| S6 | D |"))
        self.assertTrue(any("S6" in p for p in r["문제"]))

    def test_placeholder_text_fails(self):
        r = check(SPEC.replace("| 지원 연구실의 연구 주제와 지원 동기가 구체적으로 연결되어야 한다 |", "| <원문> |"))
        self.assertTrue(any("자리표시" in p for p in r["문제"]))

    def test_no_source_table(self):
        r = check(SPEC.split("## 9 출처 목록")[0])
        self.assertTrue(any("9칸" in p for p in r["문제"]))


class RoleCheck(unittest.TestCase):
    def test_tool_value_or_user_decision(self):
        self.assertEqual(check()["문제"], [])

    def test_waiting_cell(self):
        r = check(SPEC.replace("| R1 · S2 · B | 필수 |", "| R1 · S2 · B | 도구 계산 대기 |"))
        self.assertTrue(any("C1" in p and "역할" in p for p in r["문제"]))

    def test_hand_written_role(self):
        r = check(SPEC.replace("| R2 · S1 · A | 탁월 |", "| R2 · S1 · A | 필수 |"))
        self.assertTrue(any("C2" in p and "탁월" in p for p in r["문제"]))

    def test_judged_class_only_over_unclassified(self):
        # 도구가 필수로 계산한 기준을 "판단 분류"로 덮을 수 없다
        r = check(SPEC.replace("| R1 · S2 · B | 필수 |", "| R1 · S2 · B | 판단 분류 — 사용자 확인 |"))
        self.assertTrue(any("C1" in p for p in r["문제"]))

    def test_no_case_roles(self):
        r = check(roles=None)
        self.assertTrue(any("case-roles.json" in p for p in r["문제"]))


class Cli(unittest.TestCase):
    def run_cli(self, root, *extra):
        return subprocess.run([sys.executable, str(JUDGE), "spec-check", str(root), *extra], capture_output=True,
                              text=True, timeout=30)

    def test_pass_writes_record(self):
        root = project()
        p = self.run_cli(root)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L4 통과", p.stdout)
        rec = json.loads((root / "design" / "agents" / "spec-check.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["결과"], "통과")
        self.assertEqual(len(rec["정의서 해시"]), 64)

    def test_fail_exit_1(self):
        root = project(SPEC.replace("구체적으로 연결되어야 한다 |", "구체적으로 이어져야 한다 |"))
        p = self.run_cli(root)
        self.assertEqual(p.returncode, 1)
        self.assertIn("L4 실패", p.stdout)

    def test_fixed_spec_path(self):
        root = project()
        v = root / "design" / "verify"
        v.mkdir()
        (v / "arbiter.md").write_text(SPEC, encoding="utf-8")
        p = self.run_cli(root, str(v / "arbiter.md"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse((v / "spec-check.json").exists())          # 고정 폴더에는 쓰지 않는다
        self.assertTrue((root / "design" / "results" / "spec-check.json").exists())


if __name__ == "__main__":
    unittest.main()

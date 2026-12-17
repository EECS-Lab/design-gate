"""공용 판정 도구 bin/judge.py — L8 성공 기준 표 대조 (v0.4.0, P2 C1~C5, Z1~Z3).

BRIEF ② 표의 모든 행:
- C1 출처: A1 행은 정의서 4칸 기준 ID / A2·A4 행은 기준 ID 또는 `관문: …`·`제약: …`·"판정자 밖 기준 (사용자 선택)" / A3 행은 제외
- C2 이름: 정의서 기준에 연결된 행의 기준 이름은 정의서 원문의 일부 (번호 라벨 K1 = … 허용)
- C3 자리: A1 = 역할이 최고선(탁월·최고선)인 기준만, 미분류 불가, A1 기준 1~2개
- C4 지표: 판정자 유형이 측정 장치가 아니면 A1 지표에 "판정자 에이전트"
- C5: 판정자 밖 기준은 A1 불가
판정자 유형이 측정 장치면 C1~C5를 적용하지 않는다 (기준은 규격에서).
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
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

SPEC = """# 판정자 정의서
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 연구 주제와 지원 동기가 연결되어야 한다 | R1 · S2 · B | 필수 | 전체 | x | R1 |
| C2 | 활동 동기와 실천 계획 | R1 · S2 · B | 탁월 | 전체 | x | R1 |
| C3 | 지원 분야 이해도 20% | R1 · S2 · B | 판단 분류 — 사용자 확인 2026-11-17: 최고선 | 전체 | x | R1 |
| C4 | 기초 역량 40% | R1 · S2 · B | 미분류 | 성적증명서 | x | R1 |
| C5 | 실험 경험 | R1 · S2 · B | 필수 · 탁월 | 전체 | x | R1 |
"""

HEAD = """# BRIEF v1 — 시험
등급: L2 + 품질 강조 · 근거: x

### ① 목적
**판정자**: `판정자: 교수 — 판정: 선발 — 판정 시점: 3/15 — 출처: 공고`
판정자 유형: {kind}   관문(→ A4 최저선): 1쪽

### ② 성공 기준 (판정자 정의서에서만 — 기준 표 규칙 P2)
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
"""
ROWS = [
    "| A1-1 | 핵심 기준 (최고선) | C2 | K1 = 실천 계획 | 판정자 에이전트의 C2 기준 쌍 판정 | 비교 대상보다 위 | G2-a 4편 | 3 |",
    "| A2-1 | 신뢰도 | 제약: 사실 묶음 대조 | | 원자료와 다른 수치 | 0건 | design/facts.md | 4 |",
    "| A3-1 | 외부 증거 | | | 실제 판정 | 선발 | 측정 시점: 3/15 | |",
    "| A4-1 | 최저선 | C1 | 연구 주제와 지원 동기가 연결 | 연구실 이름 언급 | 1건 이상 | 출처: R1 | 4 |",
    "| A4-2 | 최저선 | 관문: 모집 공고 분량 | | 쪽 수 | 1쪽 | 출처: 공고 | 1 |",
    "| A4-3 | 충분선 | 판정자 밖 기준 (사용자 선택) | | 글꼴 | 11pt | 사용자 | 1 |",
]


def brief(rows=None, kind="판정자 에이전트"):
    return HEAD.format(kind=kind) + "\n".join(ROWS if rows is None else rows) + "\n\n### ④ 범위\n"


def project(text=None, spec=SPEC):
    root = Path(tempfile.mkdtemp(prefix="jk-"))
    (root / "design" / "agents").mkdir(parents=True)
    (root / "design" / "BRIEF.md").write_text(brief() if text is None else text, encoding="utf-8")
    if spec is not None:
        (root / "design" / "agents" / "arbiter.md").write_text(spec, encoding="utf-8")
    return root


def check(text=None, spec=SPEC):
    return judge.check_criteria(project(text, spec))


def swap(i, row):
    rows = list(ROWS)
    rows[i] = row
    return brief(rows)


class Good(unittest.TestCase):
    def test_good(self):
        r = check()
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertEqual(r["핵심 기준"], ["C2"])

    def test_allowed_top_roles(self):
        for crit, name in (("C3", "지원 분야 이해도"), ("C5", "실험 경험")):
            r = check(swap(0, f"| A1-1 | 핵심 기준 (최고선) | {crit} | {name} | 판정자 에이전트 쌍 판정 | 위 | G2-a | 3 |"))
            self.assertEqual(r["문제"], [], (crit, r["문제"]))

    def test_measuring_device_skips_rules(self):
        rows = ["| A1-1 | 핵심 기준 | | 응답 시간 | p95 지연 | 200ms | 규격 | 1 |"]
        r = check(brief(rows, kind="측정 장치"), spec=None)
        self.assertEqual(r["문제"], [])
        self.assertIn("측정 장치", r["적용"])


class Rules(unittest.TestCase):
    def assertRule(self, text, rule, row):
        probs = check(text)["문제"]
        self.assertTrue(any(p.startswith(f"[{rule}] {row}") for p in probs), probs)

    def test_c1_unknown_or_missing(self):
        self.assertRule(swap(3, ROWS[3].replace("| C1 |", "| C9 |")), "C1", "A4-1")
        self.assertRule(swap(1, "| A2-1 | 신뢰도 | | | 원자료와 다른 수치 | 0건 | 대조 | 4 |"), "C1", "A2-1")
        self.assertRule(swap(0, ROWS[0].replace("| C2 |", "| 관문: 공고 |")), "C1", "A1-1")

    def test_c2_name(self):
        self.assertRule(swap(0, ROWS[0].replace("K1 = 실천 계획", "진정성과 실천 계획")), "C2", "A1-1")
        self.assertRule(swap(3, ROWS[3].replace("| 연구 주제와 지원 동기가 연결 |", "| |")), "C2", "A4-1")

    def test_c3_role(self):
        self.assertRule(swap(0, "| A1-1 | 핵심 기준 | C1 | 연구 주제와 지원 동기 | 판정자 에이전트 판정 | 위 | G2-a | 3 |"),
                        "C3", "A1-1")
        self.assertRule(swap(0, "| A1-1 | 핵심 기준 | C4 | 기초 역량 | 판정자 에이전트 판정 | 위 | G2-a | 3 |"),
                        "C3", "A1-1")

    def test_c3_count(self):
        extra = ["| A1-2 | 핵심 기준 | C3 | 지원 분야 이해도 | 판정자 에이전트 판정 | 위 | G2-a | 3 |",
                 "| A1-3 | 핵심 기준 | C5 | 실험 경험 | 판정자 에이전트 판정 | 위 | G2-a | 3 |"]
        probs = check(brief(ROWS[:1] + extra + ROWS[1:]))["문제"]
        self.assertTrue(any(p.startswith("[C3] A1") and "1~2" in p for p in probs), probs)
        probs = check(brief(ROWS[1:]))["문제"]
        self.assertTrue(any("1~2" in p for p in probs), probs)

    def test_c4_metric(self):
        self.assertRule(swap(0, ROWS[0].replace("판정자 에이전트의 C2 기준 쌍 판정", "근거 붙은 문장 비율")), "C4", "A1-1")

    def test_c5_outside_spec_in_a1(self):
        self.assertRule(swap(0, "| A1-1 | 핵심 기준 | 판정자 밖 기준 (사용자 선택) | 글꼴 | 판정자 에이전트 판정 | 위 | G2-a | 3 |"),
                        "C5", "A1-1")

    def test_placeholder_template_fails(self):
        tpl = (ROOT / "templates" / "BRIEF.md").read_text(encoding="utf-8")
        r = check(tpl)
        self.assertTrue(r["문제"])

    def test_kind_undecided(self):
        probs = check(brief(kind="<측정 장치 / 판정자 에이전트>"))["문제"]
        self.assertTrue(any("판정자 유형" in p for p in probs), probs)

    def test_no_spec(self):
        probs = check(spec=None)["문제"]
        self.assertTrue(any("정의서" in p for p in probs), probs)

    def test_old_brief_shape(self):
        rows = ["| A1-1 | 핵심 차원: 적합성 근거의 구체성 | | | 근거가 붙은 비율 | 100% | 지난 자소서 | 4 |",
                "| A1-2 | 핵심 차원 | | | 연구실 연구 언급 | 각 1건 이상 | 지난 자소서 | 4 |"]
        probs = check(brief(rows))["문제"]
        for rule in ("C1", "C4"):
            self.assertTrue(any(p.startswith(f"[{rule}] A1-1") for p in probs), (rule, probs))


class CurrentSpec(unittest.TestCase):
    """초안(agents)과 고정본(verify)이 둘 다 있을 때 어느 정의서로 보나. 고정본에는 핵심 기준 C2가 없어 잘못 고르면 C1이 실패한다."""

    OTHER = SPEC.replace("| C2 |", "| C9 |")

    def both(self, state, newer):
        root = project()
        draft, fixed = root / "design/agents/arbiter.md", root / "design/verify/arbiter.md"
        fixed.parent.mkdir()
        fixed.write_text(self.OTHER, encoding="utf-8")
        if state is not None:
            (root / "design" / "STATE").write_text(state, encoding="utf-8")
        for f in (draft, fixed):
            os.utime(f, (2000, 2000) if f == {"초안": draft, "고정본": fixed}[newer] else (1000, 1000))
        return root

    def used(self, state, newer):
        root = self.both(state, newer)
        r = judge.check_criteria(root)
        self.assertEqual(r["결과"], "통과" if r["정의서"] == "design/agents/arbiter.md" else "실패", r)
        return r["정의서"]

    def test_v1_reads_the_one_written_last(self):
        v1 = "level=L2\n# v1.0: 표시 파일. 단계(phase)는 쓰지 않는다.\n"
        for state in (v1, None):
            self.assertEqual(self.used(state, "초안"), "design/agents/arbiter.md")
            self.assertEqual(self.used(state, "고정본"), "design/verify/arbiter.md")

    def test_old_projects_follow_phase_not_time(self):
        self.assertEqual(self.used("phase=design\nlevel=L2\n", "고정본"), "design/agents/arbiter.md")
        self.assertEqual(self.used("phase=build\nlevel=L2\n", "초안"), "design/verify/arbiter.md")


class Cli(unittest.TestCase):
    def test_exit_codes(self):
        root = project()
        p = subprocess.run([sys.executable, str(JUDGE), "criteria-check", str(root)], capture_output=True, text=True,
                           timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L8 통과", p.stdout)
        rec = json.loads((root / "design" / "agents" / "criteria-check.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["결과"], "통과")
        root = project(swap(0, ROWS[0].replace("K1 = 실천 계획", "진정성")))
        p = subprocess.run([sys.executable, str(JUDGE), "criteria-check", str(root)], capture_output=True, text=True,
                           timeout=30)
        self.assertEqual(p.returncode, 1)
        self.assertIn("[C2]", p.stdout)


if __name__ == "__main__":
    unittest.main()

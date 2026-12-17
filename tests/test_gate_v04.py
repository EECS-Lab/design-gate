"""v0.4.0 카드 전제 조건 (구현 6단계, B3 D3): v0.3.0 도출 검사·도출 비평 전제 → 판정 도구 결과.

direction (judge.direction_ready):
- L8 성공 기준 표 대조 통과 (Z1)
- 판정자 에이전트 유형이면: P2 §3-2 배점으로 1위가 정해지지 않을 때 지금 정의서로 낸 의견 결과(P2-핵심),
  지금 입력(정의서·목표·핵심 기준·사실 묶음·사례)으로 낸 P3 결과, "도달 가능"이 아니면 BRIEF P3 줄의
  "사용자 선택: <재료를 만든다 / 목표·기준을 바꾼다 / 그대로 간다 / 그만둔다>" (AA1 — 카드 승인으로 사용자가 정함)
- 카드 본문은 도구가 결과 파일에서 만든다 (메인이 옮겨 쓰지 않음)
completion (judge.completion_ready):
- L9 --done 통과 (P5 §63), design/results/status.json 있음·verify.json보다 새것 — 평가하지 않은 차원은 도구 목록 (D3)
실행: python3 -m unittest discover -s tests
"""
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
from test_judge_full import FAKE
import test_judge_p3 as p3

judge = p3.judge
CARD = ROOT / "bin" / "gate-card.py"
PURPOSE = "한 학기 동안 활동을 함께할 사람을 찾는다"
PICK = {"기준": "C2", "인용": PURPOSE, "이유": "x"}
WEAK = dict(p3.GOOD, 재료=[p3.mat("C2", "있음", ["F2"]), p3.mat("C3", "약함", ["F2"], "지원 분야 이해도 20%")])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jg6-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")

    def run_opinion(self, run, answers):
        (self.tmp / "a.json").write_text(json.dumps({"*": answers}, ensure_ascii=False), encoding="utf-8")
        old = dict(os.environ)
        os.environ.update(FAKE_ANSWERS=str(self.tmp / "a.json"))
        try:
            judge.execute(run, claude_cmd=f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}")
        finally:
            os.environ.clear()
            os.environ.update(old)

    def ready(self, p3_answers=p3.GOOD, core=True, run_p3=True):
        root, q1 = p3.project(models=("opus",))
        if core:
            run = root / "design" / "results" / "p2c"
            judge.make_p2_core_plan(run, root, q1)
            self.run_opinion(run, PICK)
            judge.aggregate_p2_core(run)
        if run_p3:
            run = root / "design" / "results" / "p3"
            judge.make_p3_plan(run, root, q1)
            self.run_opinion(run, p3_answers)
            judge.aggregate_p3(run)
        return root

    def probs(self, root):
        return judge.direction_ready(root)[0]


class Direction(Base):
    def test_all_done_passes_and_body_from_tool(self):
        root = self.ready()
        probs, body = judge.direction_ready(root)
        self.assertEqual(probs, [], probs)
        text = "\n".join(body)
        self.assertIn("L8", text)
        self.assertIn("C2", text)
        self.assertIn("도달 가능", text)

    def test_l8_failure_blocks(self):
        root = self.ready()
        b = root / "design" / "BRIEF.md"
        b.write_text(b.read_text(encoding="utf-8").replace("| A1-1 | 핵심 기준 | C2 | 실천 계획 |",
                                                           "| A1-1 | 핵심 기준 | C1 | 기초 역량 |"), encoding="utf-8")
        self.assertTrue(any("L8" in p and "C3" in p for p in self.probs(root)))

    def test_core_opinion_required_when_scores_do_not_decide(self):
        root = self.ready(core=False)
        self.assertTrue(any("P2 §3-2" in p for p in self.probs(root)))

    def test_p3_required_and_must_match_current_inputs(self):
        root = self.ready(run_p3=False)
        self.assertTrue(any("P3" in p for p in self.probs(root)))
        root = self.ready()
        f = root / "design" / "facts.md"
        f.write_text(f.read_text(encoding="utf-8").replace("기초 시험 62점", "기초 시험 91점"), encoding="utf-8")
        self.assertTrue(any("P3" in p for p in self.probs(root)))

    def test_not_reachable_needs_user_choice_line(self):
        root = self.ready(WEAK)
        self.assertTrue(any("사용자 선택" in p for p in self.probs(root)))
        b = root / "design" / "BRIEF.md"
        b.write_text(b.read_text(encoding="utf-8").replace(
            "### ④ 범위", "### 도달 가능성 (P3): 조건부 — C3 약함 → 사용자 선택: <재료를 만든다 / 그대로 간다>\n\n### ④ 범위"),
            encoding="utf-8")
        self.assertTrue(any("사용자 선택" in p for p in self.probs(root)))     # 템플릿 그대로는 선택이 아님
        b.write_text(b.read_text(encoding="utf-8").replace("<재료를 만든다 / 그대로 간다>", "그대로 간다"), encoding="utf-8")
        self.assertEqual(self.probs(root), [])
        self.assertIn("그대로 간다", "\n".join(judge.direction_ready(root)[1]))

    def test_measurement_device_needs_only_l8(self):
        root, _ = p3.project()
        b = root / "design" / "BRIEF.md"
        b.write_text(b.read_text(encoding="utf-8").replace("판정자 유형: 판정자 에이전트", "판정자 유형: 측정 장치"),
                     encoding="utf-8")
        self.assertEqual(self.probs(root), [])


class Completion(unittest.TestCase):
    def project(self):
        root = Path(tempfile.mkdtemp(prefix="jg6c-"))
        (root / "design" / "results").mkdir(parents=True)
        return root

    def test_needs_status_table(self):
        root = self.project()
        probs, _ = judge.completion_ready(root)
        self.assertTrue(any("status" in p for p in probs), probs)

    def test_status_older_than_verify_results(self):
        root = self.project()
        st = root / "design" / "results" / "status.json"
        st.write_text(json.dumps({"요약": "충족 0", "평가하지 않은 차원": []}, ensure_ascii=False), encoding="utf-8")
        v = root / "design" / "results" / "verify.json"
        v.write_text("{}", encoding="utf-8")
        os.utime(st, (time.time() - 100, time.time() - 100))
        self.assertTrue(any("오래" in p for p in judge.completion_ready(root)[0]))

    def test_body_lists_tool_unevaluated_and_ledger_must_be_done(self):
        root = self.project()
        (root / "design" / "results" / "status.json").write_text(json.dumps(
            {"요약": "부분 충족 1", "평가하지 않은 차원": [{"종류": "정의서 빈칸", "항목": "8-1", "이유": "x"}]},
            ensure_ascii=False), encoding="utf-8")
        probs, body = judge.completion_ready(root)
        self.assertEqual(probs, [])
        self.assertIn("[정의서 빈칸] 8-1", "\n".join(body))
        (root / "design" / "results" / "judgments" / "f1").mkdir(parents=True)        # 장부에 반영 안 된 전체 판정
        (root / "design" / "results" / "judgments" / "f1" / "plan.json").write_text(
            json.dumps({"종류": "전체", "실행": []}), encoding="utf-8")
        (root / "design" / "results" / "judgments" / "f1" / "result.json").write_text("{}", encoding="utf-8")
        self.assertTrue(any("L9" in p for p in judge.completion_ready(root)[0]))




if __name__ == "__main__":
    unittest.main()

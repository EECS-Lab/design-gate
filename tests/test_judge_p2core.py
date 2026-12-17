"""공용 판정 도구 bin/judge.py — P2 §3-2 핵심 기준 선택 (v0.4.0, Z4).

순서: ① 정의서 출처에 배점이 있으면 그 순서 (도구 계산) → ② 없으면 판정자 에이전트 의견 (목적 2칸 인용, 모델 과반)
→ ③ 사용자가 정한다 (방향 카드).
- 후보 = 정의서 역할이 최고선인 기준 (탁월·최고선·판단 분류 최고선). 미분류가 남았으면 §3-1 먼저 — 거부
- 배점 = 기준 원문 끝의 "n%" / "n점" (괄호 허용). 후보 전부가 같은 단위로 있어야 ①. 1위가 같으면 그 기준들만 ②
- p2-core-order: 순서 계산 → design/agents/p2-core-order.json / p2-core-plan → run → p2-core: 의견
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
from test_judge_full import FAKE
from test_judge_p1 import BRIEF

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"

PURPOSE = "한 학기 동안 활동을 함께할 사람을 찾는다"
SPEC = """# 판정자 정의서
## 2 판정자의 목적
- 왜 이 판정을 하나: "{purpose}" — R1
## 3 판정 상황
- 받는 것: 자기소개서 1쪽, 성적증명서 — R1
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | {c1} | R1 · S2 · B | 탁월 | 전체 | x | R1 |
| C2 | {c2} | R1 · S2 · B | 판단 분류 — 사용자 확인 2026-11-17: 최고선 | 전체 | x | R1 |
| C3 | 기초 역량 40% | R1 · S2 · B | 판단 분류 — 사용자 확인 2026-11-17: 최저선 | 성적증명서 | x | R1 |
| C4 | {c4} | R1 · S2 · B | {r4} | 전체 | x | R1 |
## 5 판정 경향
- "성적이 낮으면 면접에 부르지 않는다" — R1
"""


def spec(c1="지원 분야 이해도 20%", c2="활동 동기와 실천 계획", c4="전공 관련 경험", r4="필수 · 탁월",
         purpose=PURPOSE):
    return SPEC.format(c1=c1, c2=c2, c4=c4, r4=r4, purpose=purpose)


def project(text=None, trust="민감만 확인", models=("opus", "sonnet", "haiku")):
    root = Path(tempfile.mkdtemp(prefix="j2k-"))
    (root / "design" / "agents").mkdir(parents=True)
    (root / "design" / "results").mkdir()
    (root / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (root / "design" / "agents" / "arbiter.md").write_text(text or spec(), encoding="utf-8")
    q1 = root / "design" / "results" / "q1.json"
    q1.write_text(json.dumps({"신뢰 상태": trust, "쓸 모델": list(models), "α": 0.01}, ensure_ascii=False),
                  encoding="utf-8")
    return root, q1


def outer(inner):
    return json.dumps({"type": "result", "is_error": False,
                       "result": inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)},
                      ensure_ascii=False)


def pick(cid, quote=PURPOSE):
    return {"기준": cid, "인용": quote, "이유": "x"}


class Score(unittest.TestCase):
    def test_trailing_score_only(self):
        s = judge.criterion_score
        self.assertEqual(s("지원 분야 이해도 20%"), (20.0, "%"))
        self.assertEqual(s("기초 역량 (40점)"), (40.0, "점"))
        self.assertEqual(s("발표 7.5 %"), (7.5, "%"))
        self.assertIsNone(s("출석률 90% 이상"))                 # 끝이 아님 — 기준 안의 문턱 숫자
        self.assertIsNone(s("활동 동기와 실천 계획"))


class Order(unittest.TestCase):
    def order(self, **kw):
        return judge.core_order(spec(**kw))

    def test_candidates_are_top_roles(self):
        r = self.order()
        self.assertEqual(list(r["후보"]), ["C1", "C2", "C4"])          # C3 최저선 제외, "필수 · 탁월" 포함
        self.assertEqual(r["방법"], "의견")                              # C2·C4에 배점 없음
        self.assertEqual(r["의견 필요"], ["C1", "C2", "C4"])
        self.assertEqual(r["배점"]["C1"], "20%")
        self.assertIsNone(r["배점"]["C2"])

    def test_scores_give_order(self):
        r = self.order(c2="활동 동기와 실천 계획 30%", c4="전공 관련 경험 10%")
        self.assertEqual(r["방법"], "배점")
        self.assertEqual(r["순서"], [["C2"], ["C1"], ["C4"]])
        self.assertEqual(r["의견 필요"], [])

    def test_tied_top_needs_opinion_among_tied(self):
        r = self.order(c2="활동 동기와 실천 계획 20%", c4="전공 관련 경험 10%")
        self.assertEqual(r["순서"], [["C1", "C2"], ["C4"]])
        self.assertEqual(r["의견 필요"], ["C1", "C2"])

    def test_mixed_units_is_not_an_order(self):
        r = self.order(c2="활동 동기와 실천 계획 30점", c4="전공 관련 경험 10%")
        self.assertEqual(r["방법"], "의견")
        self.assertEqual(r["순서"], [])

    def test_single_candidate(self):
        text = spec(r4="필수").replace("판단 분류 — 사용자 확인 2026-11-17: 최고선", "판단 분류 — 사용자 확인 2026-11-17: 제외")
        r = judge.core_order(text)
        self.assertEqual((r["방법"], r["순서"], r["의견 필요"]), ("후보 하나", [["C1"]], []))

    def test_refusals(self):
        with self.assertRaises(ValueError) as cm:
            judge.core_order(spec(r4="미분류"))
        self.assertIn("미분류", str(cm.exception))
        text = (spec(r4="필수").replace("| 탁월 |", "| 필수 |")
                .replace("판단 분류 — 사용자 확인 2026-11-17: 최고선", "판단 분류 — 사용자 확인 2026-11-17: 제외"))
        with self.assertRaises(ValueError) as cm:
            judge.core_order(text)
        self.assertIn("최고선", str(cm.exception))

    def test_cli(self):
        root, _ = project()
        p = subprocess.run([sys.executable, str(JUDGE), "p2-core-order", str(root)], capture_output=True, text=True,
                           timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("의견", p.stdout)
        saved = json.loads((root / "design" / "agents" / "p2-core-order.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["의견 필요"], ["C1", "C2", "C4"])


class Parse(unittest.TestCase):
    def parse(self, ans):
        return judge.parse_p2_core_output(outer(ans), spec(), ["C1", "C2", "C4"])

    def test_valid(self):
        r = self.parse(pick("C2"))
        self.assertEqual((r["상태"], r["선택"], r["유효"]), ("판정", "C2", True))

    def test_quote_must_be_from_cell2(self):
        r = self.parse(pick("C2", "성적이 낮으면 면접에 부르지 않는다"))       # 5칸
        self.assertFalse(r["유효"])
        self.assertIn("2칸", r["무효 이유"])

    def test_not_a_candidate(self):
        r = self.parse(pick("C3"))
        self.assertFalse(r["유효"])

    def test_unsure_without_quote(self):
        r = self.parse({"기준": "판단 불가", "인용": "", "이유": "2칸에 기준 사이 무게가 없음"})
        self.assertEqual((r["선택"], r["유효"]), ("판단 불가", True))

    def test_shape(self):
        for bad in ("x", {"기준": ["C1", "C2"], "인용": PURPOSE}, {"기준": "C2", "인용": 3}):
            self.assertEqual(self.parse(bad)["상태"], "기술 실패", bad)


class RunAndAggregate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="j2kr-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")

    def go(self, answers, text=None):
        root, q1 = project(text)
        run = root / "design" / "results" / "p2c"
        judge.make_p2_core_plan(run, root, q1)
        (self.tmp / "a.json").write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
        old = dict(os.environ)
        os.environ.update(FAKE_ANSWERS=str(self.tmp / "a.json"), FAKE_LOG=str(self.tmp / "log.jsonl"))
        try:
            judge.execute(run, claude_cmd=f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}")
        finally:
            os.environ.clear()
            os.environ.update(old)
        return judge.aggregate_p2_core(run), run

    def test_majority(self):
        r, run = self.go({"opus": pick("C2"), "sonnet": pick("C2"), "haiku": pick("C1")})
        self.assertEqual((r["가장 크게 가르는 기준"], r["확신"]), ("C2", "확정"))
        self.assertEqual(r["표"], {"C2": 2, "C1": 1})
        self.assertEqual(len(r["근거"]), 3)
        self.assertTrue((run / "result.json").exists())
        prompt = json.loads((self.tmp / "log.jsonl").read_text(encoding="utf-8").splitlines()[0])["prompt"]
        cand = prompt.split("## 후보 기준")[1].split("## 할 일")[0]
        self.assertIn("C2: 활동 동기와 실천 계획", cand)
        self.assertNotIn("C3", cand)

    def test_split_and_invalid_do_not_count(self):
        r, _ = self.go({"opus": pick("C2"), "sonnet": pick("C1"), "haiku": pick("C4", "x")})
        self.assertEqual((r["가장 크게 가르는 기준"], r["확신"]), (None, "판정 갈림"))
        self.assertEqual(r["무효"], 1)

    def test_tied_top_asks_only_tied(self):
        text = spec(c2="활동 동기와 실천 계획 20%", c4="전공 관련 경험 10%")
        r, run = self.go({"*": pick("C1")}, text)
        self.assertEqual(list(r["후보"]), ["C1", "C2"])
        self.assertEqual(r["가장 크게 가르는 기준"], "C1")

    def test_refuses(self):
        root, q1 = project(trust="사용 불가", models=())                  # AG4: 의견은 Q1을 전제로 하지 않음 → 기본 모델
        plan = judge.make_p2_core_plan(root / "design" / "results" / "q0", root, q1)
        self.assertEqual(plan["모델"], list(judge.DEFAULT_MODELS))
        self.assertEqual(judge.make_p2_core_plan(root / "design" / "results" / "q2", root, None, ["haiku"])["모델"], ["haiku"])
        root, q1 = project(spec(c2="활동 동기와 실천 계획 30%", c4="전공 관련 경험 10%"))
        with self.assertRaises(ValueError) as cm:                        # 배점으로 정해짐 — 의견 불필요
            judge.make_p2_core_plan(root / "design" / "results" / "x", root, q1)
        self.assertIn("배점", str(cm.exception))
        root, q1 = project(spec().replace(f'- 왜 이 판정을 하나: "{PURPOSE}" — R1', "- 찾지 못함"))
        with self.assertRaises(ValueError) as cm:                        # 2칸이 비면 인용할 곳이 없음
            judge.make_p2_core_plan(root / "design" / "results" / "x", root, q1)
        self.assertIn("2칸", str(cm.exception))

    def test_cli(self):
        root, q1 = project()
        (self.tmp / "a.json").write_text(json.dumps({"*": pick("C2")}, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_ANSWERS": str(self.tmp / "a.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"}
        run = root / "design" / "results" / "p2c"
        for args in (["p2-core-plan", run, root, q1], ["run", run], ["p2-core", run]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("C2", p.stdout)


if __name__ == "__main__":
    unittest.main()

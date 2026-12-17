"""공용 판정 도구 bin/judge.py — P3 도달 가능성 (v0.4.0, AA1~AA4).

- 사실 묶음 design/facts.md: | ID | 사실 | 출처 | 바꿀 수 있나 | 사용자 확인 | — 모든 행 사용자 확인, 바꿀 수 있나 = 있음…/없음…
- p3-plan: L8 통과가 전제(핵심 기준 = L8), 최저선 = 정의서 역할(필수·금지·최저선), 사례 표의 긍정·부정 사례 원문,
  입력 = 정의서·목표·핵심·최저선·사실·사례 (메인 의견·초안 없음), 모델 = Q1 쓸 모델
- 판정자 에이전트: a 재료(있음·약함·없음·판단 불가) / b 걸림(걸림·안 걸림·판단 불가) / c 격차(긍정 사례 인용)
- 도구: 사실 ID·기준 ID·인용 확인(틀린 항목만 무효), 항목마다 계획한 모델의 과반, 격차는 같은 사례 문장이면 같은 격차,
  메울 수 있나 = 사실 묶음 "바꿀 수 있나" (판정자 에이전트 추측이 아님), 결과 표 §5, 비용 d = 고정 + N × 피드백 1회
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

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"

SPEC = """# 판정자 정의서
## 2 판정자의 목적
- "한 학기 동안 활동을 함께할 사람을 찾는다" — R1
## 3 판정 상황
- 받는 것: 자기소개서 1쪽, 성적증명서 — R1
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 기초 역량 40% | R1 · S2 · B | 필수 | 성적증명서 | x | R1 |
| C2 | 활동 동기와 실천 계획 | R1 · S2 · B | 탁월 | 전체 | x | R1 |
| C3 | 지원 분야 이해도 20% | R1 · S2 · B | 판단 분류 — 사용자 확인 2026-11-17: 최고선 | 전체 | x | R1 |
## 5 판정 경향
- "성적이 낮으면 면접에 부르지 않는다" — R1
"""

BRIEF = """# BRIEF v1 — 시험
등급: L2 + 품질 강조 · 근거: x

### ① 목적 (사용자 먼저)
지원자가 연구참여 선발 때문에 막막하다. 자기소개서로 교수가 선발하게 한다.

**판정자**: `판정자: 교수 — 판정: 선발 — 판정 시점: 3/15 — 출처: 공고`
판정자 유형: 판정자 에이전트

**목표**:
`교수`가 `서류 심사`에서 `자기소개서`를 보고 아래를 확인해 `선발`한다.
- G1. 연구실의 연구를 정확히 알고 왔다
- G2. 하겠다는 의지가 보인다

### ② 성공 기준
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
| A1-1 | 핵심 기준 | C2 | 실천 계획 | 판정자 에이전트의 C2 기준 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |
| A1-2 | 핵심 기준 | C3 | 지원 분야 이해도 | 판정자 에이전트의 C3 기준 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |
| A4-1 | 최저선 | C1 | 기초 역량 | 성적 | 기록 그대로 | R1 | 4 |

### ④ 범위
"""

FACTS = """# 사실 묶음
| ID | 사실 (한 줄) | 출처 (원자료 경로) | 바꿀 수 있나 (마감 전) | 사용자 확인 |
|---|---|---|---|---|
| F1 | 기초 시험 62점 | 성적증명서 | 없음 | ✔ |
| F2 | 설문 조사 과제 수행 | 과제 보고서 | 없음 | ✔ |
| F3 | 현장 경험 없음 | 사용자 답 | 있음 (다음 달 프로젝트) | ✔ |
"""

CASES = """## 사례
| 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |
|---|---|---|---|---|
| K1 | 긍정 | S1 | design/agents/cases.md#K1 | |
| K2 | 긍정 | S1 | design/agents/cases.md#K2 | |
| K3 | 부정 | S1 | design/agents/cases.md#K3 | |

## 사례 × 기준
| 기준 ID | K1 | K2 | K3 |
|---|---|---|---|
| C2 | 없음 | 없음 | 없음 |

## 탈락 이유
| 사례 ID | 기준 ID | 출처 인용 | 출처 위치 |
|---|---|---|---|

## 추가 요소 (기준 아님)
- 없음
"""
CASE_TEXT = """# 사례
## K1
현장 보조로 6개월 동안 실험을 했습니다. 연구실 논문을 읽었습니다.
## K2
현장 보조로 1년 동안 기록을 맡았습니다.
## K3
열심히 하겠습니다.
"""


def project(facts=FACTS, cases=True, trust="민감만 확인", models=("opus", "sonnet", "haiku"), brief=BRIEF):
    root = Path(tempfile.mkdtemp(prefix="j3-"))
    (root / "design" / "agents").mkdir(parents=True)
    (root / "design" / "results" / "q1").mkdir(parents=True)
    (root / "design" / "BRIEF.md").write_text(brief, encoding="utf-8")
    (root / "design" / "agents" / "arbiter.md").write_text(SPEC, encoding="utf-8")
    if facts is not None:
        (root / "design" / "facts.md").write_text(facts, encoding="utf-8")
    if cases:
        (root / "design" / "agents" / "case-table.md").write_text(CASES, encoding="utf-8")
        (root / "design" / "agents" / "cases.md").write_text(CASE_TEXT, encoding="utf-8")
    q1 = root / "design" / "results" / "q1" / "result.json"
    q1.write_text(json.dumps({"신뢰 상태": trust, "쓸 모델": list(models), "α": 0.01}, ensure_ascii=False),
                  encoding="utf-8")
    (root / "design" / "results" / "q1" / "plan.json").write_text(json.dumps({"실행 수": 96}), encoding="utf-8")
    try:                       # 지금 정의서·핵심 기준으로 낸 Q1 (방향 카드가 찾는 것, AH1)
        core = judge.check_criteria(root)["핵심 기준"]
    except (ValueError, OSError, KeyError):
        core = []
    (root / "design" / "results" / "q1" / "q1-plan.json").write_text(json.dumps(
        {"정의서 해시": judge._sha(SPEC), "핵심 기준 (L8)": core}, ensure_ascii=False), encoding="utf-8")
    return root, q1


def outer(inner):
    return json.dumps({"type": "result", "is_error": False,
                       "result": inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)},
                      ensure_ascii=False)


def mat(cid, ans, facts=(), quote=""):
    return {"기준": cid, "답": ans, "사실": list(facts), "인용": quote, "이유": "x"}


def block(cid, ans, facts=(), quote=""):
    return {"기준": cid, "답": ans, "사실": list(facts), "인용": quote}


def gap(el, cites, facts=()):
    return {"요소": el, "근거": [{"사례": k, "인용": q} for k, q in cites], "사실": list(facts)}


GAP = gap("현장 경험", [("K1", "현장 보조로 6개월 동안 실험을 했습니다."), ("K2", "현장 보조로 1년 동안 기록을 맡았습니다.")],
          ["F3"])
INPUTS = {"핵심": {"C2": "활동 동기와 실천 계획", "C3": "지원 분야 이해도 20%"}, "최저선": {"C1": "기초 역량 40%"},
          "사실": {"F1": "기초 시험 62점", "F2": "설문 조사 과제 수행", "F3": "현장 경험 없음"},
          "사례": {"K1": {"구분": "긍정", "글": "현장 보조로 6개월 동안 실험을 했습니다. 연구실 논문을 읽었습니다."},
                 "K2": {"구분": "긍정", "글": "현장 보조로 1년 동안 기록을 맡았습니다."},
                 "K3": {"구분": "부정", "글": "열심히 하겠습니다."}}}
GOOD = {"재료": [mat("C2", "있음", ["F2"]), mat("C3", "있음", ["F2"])],
        "걸림": [block("C1", "안 걸림")], "격차": []}


class Facts(unittest.TestCase):
    def test_read(self):
        f = judge.read_facts(FACTS)
        self.assertEqual(f["F3"], {"사실": "현장 경험 없음", "바꿀 수 있나": "있음", "바꿀 수 있나 원문": "있음 (다음 달 프로젝트)"})
        self.assertEqual(f["F1"]["바꿀 수 있나"], "없음")

    def test_unconfirmed_or_unknown_changeable(self):
        with self.assertRaises(ValueError) as cm:
            judge.read_facts(FACTS.replace("| 없음 | ✔ |\n| F2", "| 없음 | |\n| F2"))
        self.assertIn("F1", str(cm.exception))
        with self.assertRaises(ValueError):
            judge.read_facts(FACTS.replace("| 사용자 답 | 있음 (다음 달 프로젝트)", "| 사용자 답 | 아마"))
        with self.assertRaises(ValueError):
            judge.read_facts("# 사실 묶음\n")


class Parse(unittest.TestCase):
    def parse(self, ans):
        return judge.parse_p3_output(outer(ans), SPEC, INPUTS)

    def test_valid(self):
        r = self.parse(dict(GOOD, 격차=[GAP]))
        self.assertEqual(r["상태"], "판정")
        self.assertTrue(all(x["유효"] for x in r["재료"] + r["걸림"] + r["격차"]))

    def test_item_checks(self):
        r = self.parse({"재료": [mat("C2", "있음", ["F9"]),                        # 없는 사실
                                 mat("C3", "약함", ["F2"], "교수 연구에 대한 지식")],    # 정의서에 없는 인용
                        "걸림": [block("C2", "걸림", ["F1"], "성적이 낮으면 면접에 부르지 않는다")],  # 최저선 아님
                        "격차": [gap("x", [("K3", "열심히 하겠습니다.")]),                # 부정 사례
                                 gap("y", [("K1", "없는 문장")])]})
        self.assertEqual([x["유효"] for x in r["재료"]], [False, False])
        self.assertFalse(r["걸림"][0]["유효"])
        self.assertEqual([x["유효"] for x in r["격차"]], [False, False])

    def test_requirements_per_answer(self):
        r = self.parse({"재료": [mat("C2", "있음"), mat("C3", "없음")],               # 있음은 사실 ID가 필요
                        "걸림": [block("C1", "걸림", ["F1"])], "격차": []})             # 걸림은 정의서 인용이 필요
        self.assertEqual([x["유효"] for x in r["재료"]], [False, True])
        self.assertFalse(r["걸림"][0]["유효"])

    def test_shape(self):
        for bad in ("x", {"재료": "x", "걸림": [], "격차": []}, {"재료": [mat("C2", "많음")], "걸림": [], "격차": []}):
            self.assertEqual(self.parse(bad)["상태"], "기술 실패", bad)


class Verdict(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="j3r-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")

    def go(self, answers, **kw):
        root, q1 = project(**kw)
        run = root / "design" / "results" / "p3"
        judge.make_p3_plan(run, root, q1)
        (self.tmp / "a.json").write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
        old = dict(os.environ)
        os.environ.update(FAKE_ANSWERS=str(self.tmp / "a.json"), FAKE_LOG=str(self.tmp / "log.jsonl"))
        try:
            judge.execute(run, claude_cmd=f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}")
        finally:
            os.environ.clear()
            os.environ.update(old)
        return judge.aggregate_p3(run)

    def test_reachable(self):
        r = self.go({"*": GOOD})
        self.assertEqual(r["결과"], "도달 가능")
        self.assertEqual(r["재료"]["C2"]["답"], "있음")
        self.assertEqual(r["재료"]["C2"]["사실"], {"F2": "없음"})
        prompt = json.loads((self.tmp / "log.jsonl").read_text(encoding="utf-8").splitlines()[0])["prompt"]
        self.assertIn("F2: 설문 조사 과제 수행", prompt)
        self.assertIn("K1 (긍정)", prompt)
        self.assertNotIn("다음 달", prompt)                     # "바꿀 수 있나"는 도구만 쓴다

    def test_weak_is_conditional(self):
        ans = dict(GOOD, 재료=[mat("C2", "있음", ["F2"]), mat("C3", "약함", ["F2"], "지원 분야 이해도 20%")])
        self.assertEqual(self.go({"*": ans})["결과"], "조건부")

    def test_none_or_fixed_block_is_hard(self):
        ans = dict(GOOD, 재료=[mat("C2", "없음"), mat("C3", "있음", ["F2"])])
        self.assertEqual(self.go({"*": ans})["결과"], "도달 어려움")
        ans = dict(GOOD, 걸림=[block("C1", "걸림", ["F1"], "성적이 낮으면 면접에 부르지 않는다")])
        r = self.go({"*": ans})
        self.assertEqual(r["결과"], "도달 어려움")
        self.assertEqual(r["걸림"]["C1"]["바꿀 수 없는 사실"], ["F1"])

    def test_changeable_block_is_conditional(self):
        ans = dict(GOOD, 걸림=[block("C1", "걸림", ["F3"], "기초 역량 40%")])
        self.assertEqual(self.go({"*": ans})["결과"], "조건부")

    def test_gap_fillable_by_facts_column(self):
        r = self.go({"*": dict(GOOD, 격차=[GAP])})                    # F3 바꿀 수 있음 → 메울 수 있음
        self.assertEqual(r["결과"], "도달 가능")
        self.assertEqual(r["격차"][0]["메울 수"], "있음")
        self.assertEqual(r["격차"][0]["사례"], ["K1", "K2"])
        r = self.go({"*": dict(GOOD, 격차=[dict(GAP, 사실=[])])})       # 관련 사실 없음 → 사용자 확인, 보수적으로 조건부
        self.assertEqual((r["결과"], r["격차"][0]["메울 수"]), ("조건부", "모름 — 사실 묶음에 없음"))
        r = self.go({"*": dict(GOOD, 격차=[dict(GAP, 사실=["F2", "F3"])])})   # 바꿀 수 없음·있음이 섞임 → 사용자 확인
        self.assertEqual((r["결과"], r["격차"][0]["메울 수"]), ("조건부", "사실마다 다름 — 사용자 확인"))

    def test_gap_majority_by_same_case_sentence(self):
        other = gap("실험 경험", [("K1", "현장 보조로 6개월 동안 실험을 했습니다.")])
        r = self.go({"opus": dict(GOOD, 격차=[GAP]), "sonnet": dict(GOOD, 격차=[other]), "haiku": GOOD})
        self.assertEqual(r["격차"][0]["확신"], "확정")                 # 2/3, 같은 K1 문장
        r = self.go({"opus": dict(GOOD, 격차=[GAP]), "sonnet": GOOD, "haiku": GOOD})
        self.assertEqual((r["격차"][0]["확신"], r["결과"]), ("판정 갈림", "도달 가능"))

    def test_split_core_is_unsure(self):
        weak = dict(GOOD, 재료=[mat("C2", "약함", ["F2"], "활동 동기와 실천 계획"), mat("C3", "있음", ["F2"])])
        none = dict(GOOD, 재료=[mat("C2", "판단 불가"), mat("C3", "있음", ["F2"])])
        r = self.go({"opus": GOOD, "sonnet": weak, "haiku": none})
        self.assertEqual((r["결과"], r["재료"]["C2"]["확신"]), ("판단 불가", "판정 갈림"))

    def test_no_cases_means_no_gap_question(self):
        r = self.go({"*": GOOD}, cases=False)
        self.assertEqual(r["결과"], "도달 가능")
        prompt = json.loads((self.tmp / "log.jsonl").read_text(encoding="utf-8").splitlines()[-1])["prompt"]
        self.assertIn("사례 없음", prompt)

    def test_refusals(self):
        root, q1 = project(trust="사용 불가", models=())                  # AG4: Q1 사용 불가여도 의견은 기본 모델로
        self.assertEqual(judge.make_p3_plan(root / "design" / "results" / "q0", root, q1)["모델"], list(judge.DEFAULT_MODELS))
        for kw in ({"facts": None},
                   {"brief": BRIEF.replace("| A1-1 | 핵심 기준 | C2 | 실천 계획 |", "| A1-1 | 핵심 기준 | C1 | 기초 역량 |")}):
            root, q1 = project(**kw)
            with self.assertRaises(ValueError, msg=kw):
                judge.make_p3_plan(root / "design" / "results" / "x", root, q1)


class Cost(unittest.TestCase):
    def test_cost(self):
        root, q1 = project(models=("opus", "sonnet"))
        c = judge.p3_cost(root, q1, ["C2", "C3"])
        # α 1%, 모델 2 → 비교 원고 4 / 최종 순위 = 핵심 2 × 4 × 모델 2 × 순서 2 = 32 / 전체 판정 2
        self.assertEqual((c["비교 원고 수"], c["Q1"], c["최종 순위"], c["전체 판정"]), (4, 96, 32, 2))
        self.assertEqual((c["고정"], c["피드백 1회"]), (130, 5))
        self.assertEqual(judge.p3_cost(root, q1, ["C2"], feedback=3)["합계"], 96 + 16 + 2 + 3 * 5)


class Cli(unittest.TestCase):
    def test_cli(self):
        root, q1 = project(models=("opus",))
        tmp = Path(tempfile.mkdtemp(prefix="j3c-"))
        (tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        (tmp / "a.json").write_text(json.dumps({"*": GOOD}, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_ANSWERS": str(tmp / "a.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(tmp / 'fake.py'))}"}
        run = root / "design" / "results" / "p3"
        for args in (["p3-plan", run, root, q1], ["run", run], ["p3", run, "--feedback", "2"]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("도달 가능", p.stdout)
        self.assertIn("합계", p.stdout)

    def test_cli_without_q1(self):
        """v0.5.2: Q1을 미룬 프로젝트(앱 결과물 등)에서 p3 가 결과를 낸 뒤 비용 계산에서 멈추지 않는다."""
        root, _q1 = project(models=("opus",))
        tmp = Path(tempfile.mkdtemp(prefix="j3n-"))
        (tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        (tmp / "a.json").write_text(json.dumps({"*": GOOD}, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_ANSWERS": str(tmp / "a.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(tmp / 'fake.py'))}"}
        run = root / "design" / "results" / "p3"
        for args in (["p3-plan", run, root, "--models", "opus"], ["run", run], ["p3", run, "--feedback", "1"]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("도달 가능", p.stdout)
        self.assertIn("Q1 결과 없음", p.stdout)
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()

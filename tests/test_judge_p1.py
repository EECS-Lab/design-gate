"""공용 판정 도구 bin/judge.py — 의견 판정 공통 + P1 목표 판정 (v0.4.0, P1 Y1~Y4).

- p1-plan <실행 폴더> <프로젝트> <Q1 result.json>: BRIEF ① 목적 문장·목표 문장·G 요소(⚑ 표시 지움), 정의서, 모델 = Q1 쓸 모델
- 판정자 에이전트: 요소마다 연결(기준 / 목적·상황 / 정의서 밖 / 수단·제약), 빠진 목적(2칸 인용), 충분한가(인용)
- 도구: 인용 대조(기준 원문 / 2·3칸), 연결된 기준의 자리(최고선·최저선·미분류)는 정의서 역할에서,
  빠진 최고선 기준은 연결에서 계산, 항목마다 계획한 모델의 과반 → 확정 / 판정 갈림, 결과(맞음 / 고칠 것 있음 / 판단 불가)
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
## 2 판정자의 목적 (조사 A1·A2)
- 왜 이 판정을 하나: "한 학기 동안 활동을 함께할 사람을 찾는다" — R1
- 잘못 고르면 잃는 것: "지도 시간이 낭비된다" — R1
## 3 판정 상황
- 받는 것: 자기소개서 1쪽, 성적증명서 — R1
## 4 판정 기준
| ID | 기준 원문 | 출처 | 역할 | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 지원 분야 이해도 | R1 | 탁월 | 전체 | x | R1 |
| C2 | 사실과 다른 내용이 없다 | R1 | 필수 | 전체 | x | R1 |
| C3 | 활동 동기와 실천 계획 | R1 | 미분류 | 전체 | x | R1 |
| C4 | 교수 연구에 대한 지식 | R1 | 필수 · 탁월 | 전체 | x | R1 |
"""

BRIEF = """# BRIEF v1 — 자기소개서
등급: L2 + 품질 강조 · 근거: x

### ① 목적 (사용자 먼저)
지원자가 연구참여 선발 때문에 막막하다. 자기소개서로 교수가 선발하게 한다.
(목적에서 분리한 수단·제약 → ⑤ 제약 / A4 최저선: 1쪽)

**판정자**: `판정자: 교수 — 판정: 선발 — 판정 시점: 3/15 — 출처: 공고`

**목표** (사용자 먼저, "완성 장면"을 대신함):
`교수`가 `서류 심사`에서 `자기소개서`를 보고 아래를 확인해 `선발`한다.
- G1. 연구실의 연구를 정확히 알고 왔다
- G2. 직접 한 근거가 있다 (⚑ 메인 추가)
- G3. 사실만으로 썼다
P1 판정: <…>
"""


def project(brief=BRIEF, trust="민감만 확인", models=("opus", "sonnet", "haiku")):
    root = Path(tempfile.mkdtemp(prefix="j1-"))
    (root / "design" / "agents").mkdir(parents=True)
    (root / "design" / "results").mkdir()
    (root / "design" / "BRIEF.md").write_text(brief, encoding="utf-8")
    (root / "design" / "agents" / "arbiter.md").write_text(SPEC, encoding="utf-8")
    q1 = root / "design" / "results" / "q1.json"
    q1.write_text(json.dumps({"신뢰 상태": trust, "쓸 모델": list(models), "α": 0.01}, ensure_ascii=False),
                  encoding="utf-8")
    return root, q1


def el(gid, link, crit=None, quote=""):
    e = {"ID": gid, "연결": link, "인용": quote}
    if crit:
        e["기준"] = crit
    return e


GOOD = {"요소": [el("G1", "기준", "C1", "지원 분야 이해도"), el("G2", "기준", "C4", "교수 연구에 대한 지식"),
                el("G3", "목적·상황", quote="한 학기 동안 활동을 함께할 사람을 찾는다")],
        "빠진 목적": [], "충분": {"답": "예", "근거": "지원 분야 이해도", "이유": "x"}}


def outer(inner):
    return json.dumps({"type": "result", "is_error": False,
                       "result": inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)},
                      ensure_ascii=False)


class Read(unittest.TestCase):
    def test_goal_and_purpose(self):
        g = judge.read_goal(BRIEF)
        self.assertEqual(g["목적"], "지원자가 연구참여 선발 때문에 막막하다. 자기소개서로 교수가 선발하게 한다.")
        self.assertEqual(g["목표"], "교수가 서류 심사에서 자기소개서를 보고 아래를 확인해 선발한다.")
        self.assertEqual(g["요소"], {"G1": "연구실의 연구를 정확히 알고 왔다", "G2": "직접 한 근거가 있다",
                                     "G3": "사실만으로 썼다"})

    def test_template_refused(self):
        tpl = (ROOT / "templates" / "BRIEF.md").read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            judge.read_goal(tpl)


class Parse(unittest.TestCase):
    def setUp(self):
        self.spec = SPEC
        self.ids = ["G1", "G2", "G3"]

    def parse(self, ans):
        return judge.parse_p1_output(outer(ans), self.spec, self.ids)

    def test_valid_and_role_from_spec(self):
        r = self.parse(GOOD)
        self.assertEqual(r["상태"], "판정")
        self.assertEqual([e["자리"] for e in r["요소"]], ["최고선 C1", "최고선 C4", "목적·상황"])
        self.assertEqual(r["빠진 최고선"], [])

    def test_floor_unclassified_and_missing_top(self):
        ans = dict(GOOD, 요소=[el("G1", "기준", "C3", "활동 동기"), el("G2", "기준", "C2", "사실과 다른 내용이 없다"),
                             el("G3", "수단·제약")])
        r = self.parse(ans)
        self.assertEqual([e["자리"] for e in r["요소"]], ["미분류 C3", "최저선 C2", "수단·제약"])
        self.assertEqual(r["빠진 최고선"], ["C1", "C4"])

    def test_quote_checks(self):
        ans = dict(GOOD, 요소=[el("G1", "기준", "C1", "교수 연구에 대한 지식"),        # 다른 기준의 원문
                             el("G2", "목적·상황", quote="지어낸 목적"),
                             el("G3", "기준", "C9", "x")])
        r = self.parse(ans)
        self.assertEqual([e["유효"] for e in r["요소"]], [False, False, False])
        ans = dict(GOOD, **{"빠진 목적": [{"인용": "지도 시간이 낭비된다"}, {"인용": "자기소개서 1쪽"}]})   # 둘째는 3칸
        r = self.parse(ans)
        self.assertEqual([m["유효"] for m in r["빠진 목적"]], [True, False])

    def test_missing_and_unknown_elements(self):
        ans = dict(GOOD, 요소=GOOD["요소"][:2] + [el("G9", "정의서 밖")])
        r = self.parse(ans)
        self.assertEqual(r["판정 없는 요소"], ["G3"])
        self.assertFalse(r["요소"][2]["유효"])

    def test_sufficiency(self):
        r = self.parse(dict(GOOD, 충분={"답": "아니오", "근거": "지어낸 근거", "이유": "x"}))
        self.assertFalse(r["충분"]["유효"])
        r = self.parse(dict(GOOD, 충분={"답": "판단 불가", "근거": "", "이유": "빈칸"}))
        self.assertTrue(r["충분"]["유효"])

    def test_shape_errors(self):
        for bad in ({"요소": "x"}, dict(GOOD, 충분={"답": "글쎄"}), dict(GOOD, 요소=[{"ID": "G1", "연결": "느낌"}])):
            self.assertEqual(self.parse(bad)["상태"], "기술 실패", bad)


class Aggregate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="j1a-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")

    def run_p1(self, answers, models=("opus", "sonnet", "haiku"), brief=BRIEF):
        root, q1 = project(brief=brief, models=models)
        run = root / "design" / "results" / "p1"
        judge.make_p1_plan(run, root, q1)
        (self.tmp / "answers.json").write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
        old = dict(os.environ)
        os.environ.update(FAKE_ANSWERS=str(self.tmp / "answers.json"), FAKE_LOG=str(self.tmp / "log.jsonl"))
        try:
            judge.execute(run, claude_cmd=f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}")
        finally:
            os.environ.clear()
            os.environ.update(old)
        return judge.aggregate_p1(run), run

    def test_fits(self):
        r, run = self.run_p1({"*": GOOD})
        self.assertEqual(r["결과"], "맞음")
        self.assertEqual(r["요소"]["G1"], {"자리": "최고선 C1", "확신": "확정", "표": {"최고선 C1": 3}})
        self.assertTrue((run / "result.json").exists())

    def test_reopened_draft_is_used_not_the_old_fixed_copy(self):
        root, q1 = project()
        fixed = root / "design/verify/arbiter.md"
        fixed.parent.mkdir()
        fixed.write_text(SPEC + "\n옛 판\n", encoding="utf-8")
        os.utime(fixed, (1000, 1000))
        plan = judge.make_p1_plan(root / "design/results/p1", root, q1)
        self.assertEqual(plan["정의서"], "design/agents/arbiter.md")
        frozen = json.loads((root / "design/results/p1/texts.json").read_text(encoding="utf-8"))["정의서"]
        self.assertNotIn("옛 판", frozen)

    def test_prompt_blind(self):
        self.run_p1({"*": GOOD})
        prompt = json.loads((self.tmp / "log.jsonl").read_text(encoding="utf-8").splitlines()[0])["prompt"]
        self.assertIn("G2. 직접 한 근거가 있다", prompt)
        for word in ("⚑", "메인 추가", "BRIEF"):
            self.assertNotIn(word, prompt)

    def test_needs_fix(self):
        bad = dict(GOOD, 요소=[el("G1", "기준", "C1", "지원 분야 이해도"), el("G2", "정의서 밖"),
                             el("G3", "수단·제약")])
        r, _ = self.run_p1({"*": bad})
        self.assertEqual(r["결과"], "고칠 것 있음")
        self.assertIn("G2 정의서 밖", r["고칠 것"])
        self.assertIn("G3 수단·제약", r["고칠 것"])
        self.assertIn("빠진 최고선 C4", r["고칠 것"])

    def test_outside_spec_label_is_not_a_criterion(self):
        # "정의서 밖"은 띄어쓰기가 있어도 기준 자리가 아니다 (실제 시운전에서 나온 오류)
        self.assertIsNone(judge._place_crit("정의서 밖"))
        self.assertEqual(judge._place_crit("최고선 C4"), "C4")
        other = dict(GOOD, 요소=[el("G1", "정의서 밖")] + GOOD["요소"][1:])
        r, _ = self.run_p1({"opus": GOOD, "sonnet": other, "haiku": other})
        self.assertEqual(r["요소"]["G1"]["자리"], "정의서 밖")
        self.assertIn("빠진 최고선 C1", r["고칠 것"])

    def test_only_floor(self):
        floor = dict(GOOD, 요소=[el(g, "기준", "C2", "사실과 다른 내용이 없다") for g in ("G1", "G2", "G3")])
        r, _ = self.run_p1({"*": floor})
        self.assertIn("최저선에만 연결된 요소가 목표의 전부", r["고칠 것"])

    def test_split(self):
        other = dict(GOOD, 요소=[el("G1", "정의서 밖")] + GOOD["요소"][1:])
        third = dict(GOOD, 요소=[el("G1", "수단·제약")] + GOOD["요소"][1:])
        r, _ = self.run_p1({"opus": GOOD, "sonnet": other, "haiku": third})
        self.assertEqual(r["요소"]["G1"]["확신"], "판정 갈림")
        self.assertEqual(r["결과"], "판단 불가")

    def test_sufficiency_unknown(self):
        r, _ = self.run_p1({"*": dict(GOOD, 충분={"답": "판단 불가", "근거": "", "이유": "빈칸"})})
        self.assertEqual(r["결과"], "판단 불가")

    def test_single_model_note(self):
        r, _ = self.run_p1({"*": GOOD}, models=("opus",))
        self.assertIn("모델 1개 — 과반이 의미 없음", r["한계"])

    def test_failed_model_in_denominator(self):
        r, _ = self.run_p1({"opus": GOOD, "sonnet": "fail", "haiku": "fail"})
        self.assertEqual(r["요소"]["G1"]["확신"], "판정 갈림")      # 1/3 — 과반 아님


class Plan(unittest.TestCase):
    def test_refuses(self):
        root, q1 = project(trust="사용 불가", models=())                  # AG4: 의견은 Q1을 전제로 하지 않음 → 기본 모델
        plan = judge.make_p1_plan(root / "design" / "results" / "q0", root, q1)
        self.assertEqual(plan["모델"], list(judge.DEFAULT_MODELS))
        self.assertEqual(judge.make_p1_plan(root / "design" / "results" / "q2", root, None, ["haiku"])["모델"], ["haiku"])
        root, q1 = project(brief=BRIEF.replace("- G1. 연구실의 연구를 정확히 알고 왔다\n", "- G1. <판정자가 확인하는 것>\n"))
        with self.assertRaises(ValueError):
            judge.make_p1_plan(root / "design" / "results" / "p1", root, q1)

    def test_cli(self):
        root, q1 = project(models=("opus",))
        tmp = Path(tempfile.mkdtemp(prefix="j1c-"))
        (tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        (tmp / "answers.json").write_text(json.dumps({"*": GOOD}, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_ANSWERS": str(tmp / "answers.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(tmp / 'fake.py'))}"}
        run = root / "design" / "results" / "p1"
        for args in (["p1-plan", run, root, q1], ["run", run], ["p1", run]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("P1 판정: 맞음", p.stdout)
        self.assertIn("G1", p.stdout)


if __name__ == "__main__":
    unittest.main()

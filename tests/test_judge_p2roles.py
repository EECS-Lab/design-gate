"""공용 판정 도구 bin/judge.py — P2 §3-1 미분류 기준의 역할 (의견) + 사용자 확정 기록 (v0.4.0, Z4, X1).

- p2-roles-plan: 정의서 역할이 "미분류"인 기준만, 입력 = 정의서·목적·목표 (우리 쪽 사실·메인 제안 없음), 모델 = Q1 쓸 모델
- 판정자 에이전트: 기준마다 최악 테스트(부정 / 부정 아님 / 판단 불가) + 최고 테스트(더 좋아짐 / 문턱 / 판단 불가), 정의서 2·3·4·5칸 인용
- 도구: 인용이 그 칸에 있나, 분류표(부정+더 좋아짐 → 최고선 겸 최저선 / 부정+문턱 → 최저선 / 부정 아님+더 좋아짐 → 최고선 /
  부정 아님+문턱 → 제외 후보 / 판단 불가·무효가 있으면 판단 불가), 계획한 모델의 과반 → 확정, 아니면 판정 갈림
- p2-confirm: 사용자 확정을 도구가 정의서에 "판단 분류 — 사용자 확인 <날짜>: <자리>"로 (미분류 칸만), 응답 원문 기록
실행: python3 -m unittest discover -s tests
"""
import contextlib
import importlib.util
import io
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

SPEC = """# 판정자 정의서
## 2 판정자의 목적
- 왜 이 판정을 하나: "한 학기 동안 활동을 함께할 사람을 찾는다" — R1
## 3 판정 상황
- 받는 것: 자기소개서 1쪽, 성적증명서 — R1
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 지원 분야 이해도 20% | R1 · S2 · B | 탁월 | 전체 | x | R1 |
| C2 | 활동 동기와 실천 계획 | R1 · S2 · B | 미분류 | 전체 | x | R1 |
| C3 | 기초 역량 40% | R1 · S2 · B | 미분류 | 성적증명서 | x | R1 |
## 5 판정 경향
- "성적이 낮으면 면접에 부르지 않는다" — R1
## 9 출처 목록
| 출처 ID | 출처 | 링크·파일·날짜 | 원문 파일 | 누가 말했나 (S1~S5) | 증거 등급 (A~D + 하향 요인) |
|---|---|---|---|---|---|
| R1 | 공고 | 2026 | design/agents/research.md | S2 | B |
"""
RESEARCH = "지원 분야 이해도 20% / 활동 동기와 실천 계획 / 기초 역량 40%"


def project(spec=SPEC, trust="민감만 확인", models=("opus", "sonnet", "haiku")):
    root = Path(tempfile.mkdtemp(prefix="j2-"))
    (root / "design" / "agents").mkdir(parents=True)
    (root / "design" / "results").mkdir()
    (root / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (root / "design" / "agents" / "arbiter.md").write_text(spec, encoding="utf-8")
    (root / "design" / "agents" / "research.md").write_text(RESEARCH, encoding="utf-8")
    (root / "design" / "agents" / "case-roles.json").write_text(json.dumps(
        {"역할": {"C1": ["탁월"], "C2": ["미분류"], "C3": ["미분류"]}}, ensure_ascii=False), encoding="utf-8")
    q1 = root / "design" / "results" / "q1.json"
    q1.write_text(json.dumps({"신뢰 상태": trust, "쓸 모델": list(models), "α": 0.01}, ensure_ascii=False),
                  encoding="utf-8")
    return root, q1


def test(ans, cell, quote):
    return {"답": ans, "칸": cell, "인용": quote}


def crit(cid, worst, best):
    return {"ID": cid, "최악": worst, "최고": best}


W_NEG = test("부정", 5, "성적이 낮으면 면접에 부르지 않는다")
W_NO = test("부정 아님", 2, "한 학기 동안 활동을 함께할 사람을 찾는다")
B_UP = test("더 좋아짐", 2, "한 학기 동안 활동을 함께할 사람을 찾는다")
B_TH = test("문턱", 4, "기초 역량 40%")
ANS = {"기준": [crit("C2", W_NO, B_UP), crit("C3", W_NEG, B_TH)]}


def outer(inner):
    return json.dumps({"type": "result", "is_error": False,
                       "result": inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)},
                      ensure_ascii=False)


class Classify(unittest.TestCase):
    def test_table(self):
        c = judge.p2_role_class
        self.assertEqual(c("부정", "더 좋아짐"), "최고선 겸 최저선")
        self.assertEqual(c("부정", "문턱"), "최저선")
        self.assertEqual(c("부정 아님", "더 좋아짐"), "최고선")
        self.assertEqual(c("부정 아님", "문턱"), "제외 후보")
        self.assertEqual(c("판단 불가", "문턱"), "판단 불가")
        self.assertEqual(c("부정", None), "판단 불가")             # 무효 답


class Parse(unittest.TestCase):
    def parse(self, ans):
        return judge.parse_p2_roles_output(outer(ans), SPEC, ["C2", "C3"])

    def test_valid(self):
        r = self.parse(ANS)
        self.assertEqual(r["상태"], "판정")
        self.assertEqual({c["ID"]: c["분류"] for c in r["기준"]}, {"C2": "최고선", "C3": "최저선"})

    def test_quote_in_wrong_cell_invalid(self):
        ans = {"기준": [crit("C2", test("부정 아님", 3, "한 학기 동안 활동을 함께할 사람을 찾는다"), B_UP),
                      crit("C3", W_NEG, test("문턱", 5, "기초 역량 40%"))]}
        r = self.parse(ans)
        self.assertEqual([c["분류"] for c in r["기준"]], ["판단 불가", "판단 불가"])
        self.assertFalse(r["기준"][0]["최악"]["유효"])

    def test_unsure_without_quote_is_valid_unsure(self):
        r = self.parse({"기준": [crit("C2", test("판단 불가", None, ""), B_UP), crit("C3", W_NEG, B_TH)]})
        self.assertEqual(r["기준"][0]["분류"], "판단 불가")
        self.assertTrue(r["기준"][0]["최악"]["유효"])

    def test_unknown_or_missing_criterion(self):
        r = self.parse({"기준": [crit("C1", W_NEG, B_UP), crit("C3", W_NEG, B_TH)]})
        self.assertFalse(r["기준"][0]["유효"])
        self.assertEqual(r["판정 없는 기준"], ["C2"])

    def test_shape(self):
        for bad in ({"기준": "x"}, {"기준": [crit("C2", test("몰라", 2, "x"), B_UP)]},
                    {"기준": [crit("C2", test("부정", 7, "x"), B_UP)]}):
            self.assertEqual(self.parse(bad)["상태"], "기술 실패", bad)


class RunAndAggregate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="j2r-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")

    def go(self, answers, **kw):
        root, q1 = project(**kw)
        run = root / "design" / "results" / "p2r"
        judge.make_p2_roles_plan(run, root, q1)
        (self.tmp / "a.json").write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
        old = dict(os.environ)
        os.environ.update(FAKE_ANSWERS=str(self.tmp / "a.json"), FAKE_LOG=str(self.tmp / "log.jsonl"))
        try:
            judge.execute(run, claude_cmd=f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}")
        finally:
            os.environ.clear()
            os.environ.update(old)
        return judge.aggregate_p2_roles(run), root, run

    def test_majority(self):
        r, _, run = self.go({"*": ANS})
        self.assertEqual(r["기준"]["C2"], {"분류": "최고선", "확신": "확정", "표": {"최고선": 3}})
        self.assertEqual(r["기준"]["C3"]["분류"], "최저선")
        self.assertTrue((run / "result.json").exists())
        prompt = json.loads((self.tmp / "log.jsonl").read_text(encoding="utf-8").splitlines()[0])["prompt"]
        self.assertIn("C2", prompt)
        self.assertNotIn("| C1 | 지원 분야 이해도 20% | R1 · S2 · B | 탁월 |", prompt.split("## 물을 기준")[1])

    def test_split(self):
        other = {"기준": [crit("C2", W_NEG, B_UP), crit("C3", W_NEG, B_TH)]}
        third = {"기준": [crit("C2", W_NO, B_TH), crit("C3", W_NEG, B_TH)]}
        r, _, _ = self.go({"opus": ANS, "sonnet": other, "haiku": third})
        self.assertEqual(r["기준"]["C2"]["확신"], "판정 갈림")
        self.assertEqual(r["기준"]["C3"]["확신"], "확정")

    def test_refuses(self):
        root, q1 = project(trust="사용 불가", models=())                  # AG4: 의견은 Q1을 전제로 하지 않음 → 기본 모델
        plan = judge.make_p2_roles_plan(root / "design" / "results" / "q0", root, q1)
        self.assertEqual(plan["모델"], list(judge.DEFAULT_MODELS))
        self.assertEqual(judge.make_p2_roles_plan(root / "design" / "results" / "q2", root, None, ["haiku"])["모델"], ["haiku"])
        no_unclassified = SPEC.replace("| 미분류 | 전체 |", "| 필수 | 전체 |").replace("| 미분류 | 성적증명서 |", "| 필수 | 성적증명서 |")
        root, q1 = project(spec=no_unclassified)
        with self.assertRaises(ValueError) as cm:
            judge.make_p2_roles_plan(root / "design" / "results" / "x", root, q1)
        self.assertIn("미분류", str(cm.exception))


class Confirm(unittest.TestCase):
    def test_writes_only_unclassified_cells(self):
        root, _ = project()
        rec = judge.confirm_p2_roles(root, {"C2": "최고선", "C3": "최저선"}, "C2는 핵심, 성적은 조건으로 둬", date="2026-11-17")
        spec = (root / "design" / "agents" / "arbiter.md").read_text(encoding="utf-8")
        self.assertIn("| C2 | 활동 동기와 실천 계획 | R1 · S2 · B | 판단 분류 — 사용자 확인 2026-11-17: 최고선 |", spec)
        self.assertIn("| C3 | 기초 역량 40% | R1 · S2 · B | 판단 분류 — 사용자 확인 2026-11-17: 최저선 |", spec)
        self.assertEqual(rec["응답"], "C2는 핵심, 성적은 조건으로 둬")
        saved = json.loads((root / "design" / "agents" / "p2-confirm.json").read_text(encoding="utf-8"))
        self.assertEqual(saved[-1]["자리"], {"C2": "최고선", "C3": "최저선"})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(judge.check_spec(root / "design" / "agents" / "arbiter.md", root)["문제"], [])
        self.assertEqual(judge._role_place(judge.read_spec(spec)["기준"]["C2"]["역할"]), "최고선")

    def test_refusals(self):
        root, _ = project()
        with self.assertRaises(ValueError):
            judge.confirm_p2_roles(root, {"C1": "최저선"}, "x")                 # 도구가 계산한 기준
        with self.assertRaises(ValueError):
            judge.confirm_p2_roles(root, {"C2": "중요함"}, "x")                 # 모르는 자리
        with self.assertRaises(ValueError):
            judge.confirm_p2_roles(root, {"C2": "최고선"}, "")                  # 응답 원문 없음
        judge.confirm_p2_roles(root, {"C2": "제외"}, "C2는 빼")
        with self.assertRaises(ValueError):
            judge.confirm_p2_roles(root, {"C2": "최고선"}, "다시")              # 이미 확정된 칸

    def test_cli(self):
        root, q1 = project(models=("opus",))
        tmp = Path(tempfile.mkdtemp(prefix="j2c-"))
        (tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        (tmp / "a.json").write_text(json.dumps({"*": ANS}, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_ANSWERS": str(tmp / "a.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(tmp / 'fake.py'))}"}
        run = root / "design" / "results" / "p2r"
        for args in (["p2-roles-plan", run, root, q1], ["run", run], ["p2-roles", run],
                     ["p2-confirm", root, "C2=최고선", "C3=최저선", "--response", "그대로 확정"]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("C2", p.stdout)


if __name__ == "__main__":
    unittest.main()

"""공용 판정 도구 bin/judge.py — 전체 판정·약점 (v0.4.0, P4, 정의서 §4·§4-1, 입력 §3-2 G1-a).

- 정의서 읽기: 4칸 기준 ID·역할(최저선 = 필수·금지), 2·3·5칸이 비었나("찾지 못함")
- 전체 판정 계획: 우리 것 하나 + 동반 자료, 모델마다 1회 (피드백은 모델 1개·1회), 동등화 같은 규칙
- 출력 검사: 정해진 JSON(형식이 틀리면 기술 실패) / 항목마다 인용(결과물·동반 자료)·단계-종류-연결 일치·
  빈 칸 연결 금지 → 틀리면 그 항목만 무효 / 심각도 상한(탈락 사유 가능은 최저선 기준·5칸만, 그 밖은 순위를 낮춤까지)
- 같은 약점 = 연결이 같고 인용이 같은 문장에 걸침 (도구가 묶음), 확정 = 계획한 모델의 과반, 피드백은 모두 낮은 확신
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

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"

SPEC = """# 판정자 정의서
## 1 판정자
연구실 교수
## 2 판정자의 목적
활동을 함께할 사람을 뽑는다 — 출처 S1
## 3 판정 상황
- 받는 것: 자기소개서 1쪽, 성적증명서 — 출처 S1
## 4 판정 기준 (조사 C1·C2)
| ID | 기준 원문 | 출처 (S·A~D) | 역할 (도구 계산) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 연구실과의 적합성 | S1·B | 필수 | 연구실 문단 | 연구실 주제를 이름으로 언급 | S1 |
| C2 | 실천 계획 | S2·C | 탁월 | 전체 | 표시 없음 | — |
| C3 | 표절 | S1·B | 금지 | 전체 | 표시 없음 | — |
## 5 판정 경향
- 찾지 못함
## 7 판정 출력 (고정)
- 정해진 JSON으로만 답한다
"""
RESULT = "저는 도시 하천 생태에 관심이 있습니다. 귀 연구실의 논문을 읽었습니다.\n열심히 하겠습니다."
GRADES = "통계학 A+\n경제학 B0"

FAKE = r'''
import json, os, sys
args = sys.argv[1:]
model = args[args.index("--model") + 1]
log = os.environ.get("FAKE_LOG")
prompt = sys.stdin.read()
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"model": model, "prompt": prompt}, ensure_ascii=False) + "\n")
answers = json.load(open(os.environ["FAKE_ANSWERS"], encoding="utf-8"))
a = answers.get(model, answers.get("*"))
if a == "fail":
    sys.exit(1)
inner = a if isinstance(a, str) else json.dumps(a, ensure_ascii=False)
print(json.dumps({"type": "result", "is_error": False, "result": inner}, ensure_ascii=False))
'''


def weak(step, kind, link, quote, sev="순위를 낮춤", why="이유"):
    return {"단계": step, "종류": kind, "연결": link, "인용": quote, "이유": why, "심각도": sev}


def answer(weaknesses=(), verdict="긍정", per=None, none_steps=(3,)):
    return {"판정": verdict, "탈락 기준": [] if verdict != "부정" else ["C1"],
            "기준별": per if per is not None else [
                {"기준": "C1", "결과": "충족", "인용": "귀 연구실의 논문을 읽었습니다", "관찰 표시": "연구실 주제"},
                {"기준": "C2", "결과": "판단 불가", "인용": "", "관찰 표시": "표시 없음"}],
            "약점": list(weaknesses), "약점 없는 단계": list(none_steps)}


def outer(inner):
    return json.dumps({"type": "result", "is_error": False,
                       "result": inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)},
                      ensure_ascii=False)


class ReadSpec(unittest.TestCase):
    def test_criteria_roles_and_empty_cells(self):
        s = judge.read_spec(SPEC)
        self.assertEqual(list(s["기준"]), ["C1", "C2", "C3"])
        self.assertTrue(s["기준"]["C1"]["최저선"])
        self.assertFalse(s["기준"]["C2"]["최저선"])
        self.assertTrue(s["기준"]["C3"]["최저선"])
        self.assertEqual(s["빈 칸"], [5])

    def test_missing_section_is_empty(self):
        s = judge.read_spec(SPEC.replace("## 2 판정자의 목적\n활동을 함께할 사람을 뽑는다 — 출처 S1\n", ""))
        self.assertEqual(s["빈 칸"], [2, 5])

    def test_no_criteria_table(self):
        with self.assertRaises(ValueError):
            judge.read_spec("# 정의서\n## 4 판정 기준\n찾지 못함\n")


class ParseFull(unittest.TestCase):
    def setUp(self):
        self.spec = judge.read_spec(SPEC)
        self.texts = {"결과물": RESULT, "성적증명서": GRADES}

    def parse(self, inner):
        return judge.parse_full_output(outer(inner), self.texts, self.spec)

    def test_valid(self):
        r = self.parse(answer([weak(2, "기준 안", "C2", "열심히 하겠습니다")]))
        self.assertEqual(r["상태"], "판정")
        w = r["약점"][0]
        self.assertTrue(w["유효"])
        self.assertEqual(w["출처"], "결과물")
        self.assertEqual(r["기준별"][0]["유효"], True)

    def test_shape_errors_are_technical(self):
        bad = [answer(), answer(), answer(), answer()]
        del bad[0]["약점"]
        bad[1]["판정"] = "합격"
        bad[2]["약점"] = [{"단계": "둘", "종류": "기준 안", "연결": "C1", "인용": "x", "이유": "", "심각도": "영향 작음"}]
        bad[3]["약점"] = [weak(2, "기준 안", "C1", "x", sev="치명")]
        for b in bad:
            self.assertEqual(self.parse(b)["상태"], "기술 실패", b)
        self.assertEqual(judge.parse_full_output("not json", self.texts, self.spec)["상태"], "기술 실패")
        self.assertEqual(self.parse("앞말 " + json.dumps(answer()))["상태"], "기술 실패")

    def test_quote_from_companion(self):
        r = self.parse(answer([weak(4, "기준 밖", "3칸", "경제학 B0")]))
        self.assertEqual((r["약점"][0]["유효"], r["약점"][0]["출처"]), (True, "성적증명서"))

    def test_bad_quote_invalidates_item_only(self):
        r = self.parse(answer([weak(2, "기준 안", "C2", "없는 문장입니다"), weak(2, "기준 안", "C2", "열심히 하겠습니다")]))
        self.assertEqual(r["상태"], "판정")
        self.assertEqual([w["유효"] for w in r["약점"]], [False, True])
        self.assertIn("인용", r["약점"][0]["무효 이유"])

    def test_step_kind_link_must_agree(self):
        cases = [weak(3, "기준 밖", "C1", "열심히 하겠습니다"),       # 3단계는 5칸
                 weak(1, "기준 밖", "C1", "열심히 하겠습니다"),       # 1단계는 기준 안
                 weak(5, "기준 밖", "3칸", "열심히 하겠습니다"),      # 5단계는 2칸
                 weak(6, "정의서 밖", "2칸", "열심히 하겠습니다"),
                 weak(2, "기준 안", "C9", "열심히 하겠습니다")]       # 없는 기준
        r = self.parse(answer(cases))
        self.assertEqual([w["유효"] for w in r["약점"]], [False] * 5)

    def test_link_to_empty_cell_invalid(self):
        r = self.parse(answer([weak(3, "기준 밖", "5칸", "열심히 하겠습니다")]))
        self.assertFalse(r["약점"][0]["유효"])
        self.assertIn("빈 칸", r["약점"][0]["무효 이유"])

    def test_severity_cap(self):
        q = "열심히 하겠습니다"
        r = self.parse(answer([weak(1, "기준 안", "C1", q, "탈락 사유 가능"),
                               weak(1, "기준 안", "C3", q, "탈락 사유 가능"),
                               weak(2, "기준 안", "C2", q, "탈락 사유 가능"),
                               weak(4, "기준 밖", "3칸", q, "탈락 사유 가능"),
                               weak(6, "정의서 밖", "정의서 밖", q, "탈락 사유 가능")]))
        self.assertEqual([w["심각도"] for w in r["약점"]],
                         ["탈락 사유 가능", "탈락 사유 가능", "순위를 낮춤", "순위를 낮춤", "순위를 낮춤"])
        self.assertEqual([w["상한 적용"] for w in r["약점"]], [False, False, True, True, True])

    def test_per_criterion_checks(self):
        per = [{"기준": "C1", "결과": "충족", "인용": "없는 말", "관찰 표시": ""},
               {"기준": "C9", "결과": "충족", "인용": "열심히 하겠습니다", "관찰 표시": ""},
               {"기준": "C2", "결과": "미충족", "인용": "열심히 하겠습니다", "관찰 표시": ""}]
        r = self.parse(answer(per=per))
        self.assertEqual([c["유효"] for c in r["기준별"]], [False, False, True])


class Grouping(unittest.TestCase):
    def test_same_sentence_same_link(self):
        a = {"연결": "C2", "출처": "결과물", "인용": "도시 하천 생태에 관심이"}
        b = {"연결": "C2", "출처": "결과물", "인용": "생태에 관심이 있습니다. 귀 연구실"}
        c = {"연결": "C2", "출처": "결과물", "인용": "열심히 하겠습니다"}
        d = {"연결": "3칸", "출처": "결과물", "인용": "도시 하천"}
        groups = judge.group_weaknesses([a, b, c, d], {"결과물": RESULT})
        self.assertEqual(sorted(sorted(g) for g in groups), [[0, 1], [2], [3]])


class FullRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jf-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        self.spec = self.tmp / "arbiter.md"
        self.spec.write_text(SPEC, encoding="utf-8")
        self.result = self.tmp / "sop-v12-final.md"
        self.result.write_text("# 자기소개서 v12\n" + RESULT.replace("논문", "**논문**") + "\n", encoding="utf-8")
        self.grades = self.tmp / "grades.txt"
        self.grades.write_text("홍길동\n" + GRADES + "\n", encoding="utf-8")
        self.run_dir = self.tmp / "full"
        self.log = self.tmp / "log.jsonl"

    def plan(self, models=("opus", "sonnet", "haiku"), mode="완료"):
        return judge.make_full_plan(self.run_dir, self.spec, self.result, {"성적증명서": self.grades},
                                    list(models), mode=mode, personal={"홍길동": "[지원자]"})

    def run_with(self, answers):
        (self.tmp / "answers.json").write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
        old = dict(os.environ)
        os.environ.update(FAKE_ANSWERS=str(self.tmp / "answers.json"), FAKE_LOG=str(self.log))
        try:
            cmd = f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"
            return judge.execute(self.run_dir, claude_cmd=cmd)
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_plan_files_and_prompt(self):
        plan = self.plan()
        self.assertEqual(plan["종류"], "전체")
        self.assertEqual(len(plan["실행"]), 3)
        texts = json.loads((self.run_dir / "texts.json").read_text(encoding="utf-8"))
        self.assertEqual(texts["결과물"], "자기소개서\n" + RESULT)            # 동등화
        self.assertEqual(texts["동반 자료"]["성적증명서"], "[지원자]\n" + GRADES)   # 개인 정보도 같은 규칙
        self.run_with({"*": answer()})
        prompt = json.loads(self.log.read_text(encoding="utf-8").splitlines()[0])["prompt"]
        self.assertIn("## 동반 자료: 성적증명서", prompt)
        for word in ("sop-v12", "grades.txt", str(self.tmp), "홍길동"):
            self.assertNotIn(word, prompt)
        for step in ("단계 1", "단계 6"):
            self.assertIn(step, prompt)

    def test_feedback_needs_one_model(self):
        with self.assertRaises(ValueError):
            self.plan(models=("opus", "sonnet"), mode="피드백")
        with self.assertRaises(ValueError):
            judge.make_full_plan(self.tmp / "x", self.spec, self.result, {}, ["opus"], mode="순위")

    def test_majority_confirmation(self):
        self.plan()
        w1 = weak(2, "기준 안", "C2", "도시 하천 생태에 관심이", "탈락 사유 가능")
        w1b = weak(2, "기준 안", "C2", "생태에 관심이 있습니다", "영향 작음")
        w2 = weak(4, "기준 밖", "3칸", "경제학 B0")
        self.run_with({"opus": answer([w1, w2]), "sonnet": answer([w1b]), "haiku": answer([])})
        r = judge.aggregate_p4(self.run_dir)
        groups = {g["연결"]: g for g in r["약점"]}
        self.assertEqual(groups["C2"]["확신"], "확정")
        self.assertEqual(groups["C2"]["나온 실행 수"], 2)
        self.assertEqual(groups["C2"]["전체"], 3)
        self.assertEqual(groups["C2"]["심각도"], "순위를 낮춤")    # 탈락 사유 가능은 상한으로 낮아짐 (C2는 탁월)
        self.assertEqual(groups["3칸"]["확신"], "낮음")
        self.assertTrue((self.run_dir / "result.json").exists())
        self.assertIn("기준 밖 약점 검출은 시험되지 않음 (P4 §6)", r["한계"])
        self.assertEqual(r["판정"], {"opus": "긍정", "sonnet": "긍정", "haiku": "긍정"})
        self.assertEqual(r["기준별"]["C1"]["충족"], 3)

    def test_failed_run_counts_in_denominator(self):
        self.plan()
        w = weak(2, "기준 안", "C2", "열심히 하겠습니다")
        self.run_with({"opus": answer([w]), "sonnet": "fail", "haiku": answer([])})
        r = judge.aggregate_p4(self.run_dir)
        self.assertEqual(r["실행"]["실행 실패"], 1)
        self.assertEqual(r["약점"][0]["확신"], "낮음")      # 1/3 (실패한 모델도 분모에)

    def test_feedback_is_low_confidence(self):
        self.plan(models=("opus",), mode="피드백")
        self.run_with({"*": answer([weak(2, "기준 안", "C2", "열심히 하겠습니다")])})
        r = judge.aggregate_p4(self.run_dir)
        self.assertEqual(r["모드"], "피드백")
        self.assertEqual(r["약점"][0]["확신"], "낮음")

    def test_invalid_items_reported(self):
        self.plan()
        self.run_with({"*": answer([weak(2, "기준 안", "C2", "없는 문장")])})
        r = judge.aggregate_p4(self.run_dir)
        self.assertEqual(r["약점"], [])
        self.assertEqual(len(r["무효 약점"]), 3)

    def test_pair_tools_refuse_full_plan(self):
        self.plan()
        self.run_with({"*": answer()})
        with self.assertRaises(ValueError):
            judge.collect(self.run_dir)

    def test_cli(self):
        inp = self.tmp / "full-in.json"
        inp.write_text(json.dumps({"정의서": str(self.spec), "결과물": str(self.result),
                                   "동반 자료": {"성적증명서": str(self.grades)}, "모델": ["opus"],
                                   "모드": "피드백", "개인 정보": {"홍길동": "[지원자]"}}, ensure_ascii=False),
                       encoding="utf-8")
        (self.tmp / "answers.json").write_text(json.dumps(
            {"*": answer([weak(2, "기준 안", "C2", "열심히 하겠습니다")])}, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_ANSWERS": str(self.tmp / "answers.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"}
        for args in (["full-plan", self.run_dir, inp], ["run", self.run_dir], ["p4", self.run_dir]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("약점 1개", p.stdout)


if __name__ == "__main__":
    unittest.main()

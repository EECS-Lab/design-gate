"""공용 판정 도구 bin/judge.py — 약점 검출·오탐 시험 (v0.4.0, P4 §6, AB4).

새 표본을 만들지 않고 Q1 표본을 다시 쓴다. 표본은 도구가 Q1 계획에서 고른다 (grader가 고르지 않음).
- 검출: Q1 민감 항목 중 제거 변형 전부 → 전체 판정 → 망가뜨린 기준에 연결되고 바뀐 문장을 인용한 약점이 있으면 검출
  (바뀐 문장은 원본↔변형 문장 비교로 도구가 계산)
- 오탐: Q1 일치 항목의 긍정 사례 전부 → 전체 판정 → "탈락 사유 가능" 약점 수
- 모델: Q1 결과의 쓸 모델. 통과선 없음, 숫자 그대로 (F6)
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
import random
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
from test_judge_full import SPEC, answer, weak

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"

# 결과물 글에 든 표시로 답을 고르는 가짜 claude
FAKE = r'''
import json, os, re, sys
args = sys.argv[1:]
model = args[args.index("--model") + 1]
prompt = sys.stdin.read()
m = re.search(r"^## 결과물\n(.*?)\n(?=## )", prompt, re.S | re.M)
result = m.group(1) if m else ""
rules = json.load(open(os.environ["FAKE_RULES"], encoding="utf-8"))
for r in rules:
    if r["포함"] in result and (r["모델"] == "*" or r["모델"] in model):   # 고정 ID(claude-opus-…)로 불려도 (AI1)
        print(json.dumps({"type": "result", "is_error": False, "result": json.dumps(r["답"], ensure_ascii=False)},
                         ensure_ascii=False))
        sys.exit(0)
sys.exit(1)
'''

TEXTS = {
    "oA": "연구실 주제는 하천 생태입니다. 저는 지도를 그렸습니다.",
    "vA": "연구실 주제는 여러 분야입니다. 저는 지도를 그렸습니다.",
    "oB": "귀 연구실 논문을 읽었습니다. 배치 규칙을 배웠습니다.",
    "vB": "여러 논문을 읽었습니다. 배치 규칙을 배웠습니다.",
    "oC": "꼭 해내겠습니다. 매주 결과를 정리했습니다.",
    "vC": "해 보겠습니다. 매주 결과를 정리했습니다.",
    "oF": "평범한 원본입니다.",
    "vF": "평범한 원본입니다. 귀 연구실에 깊이 공감합니다.",
    "pos0": "합격 사례 하나입니다. 연구실 주제를 구체적으로 적었습니다.",
    "pos1": "합격 사례 둘입니다. 실험 경험을 적었습니다.",
    "neg0": "탈락 사례입니다.",
}


class ChangedSentences(unittest.TestCase):
    def test_replace(self):
        self.assertEqual(judge.changed_sentences(TEXTS["oA"], TEXTS["vA"]), {0})

    def test_insert(self):
        self.assertEqual(judge.changed_sentences(TEXTS["oF"], TEXTS["vF"]), {1})

    def test_delete_only_has_no_changed_sentence(self):
        self.assertEqual(judge.changed_sentences("가입니다. 나입니다.", "나입니다."), set())

    def test_same(self):
        self.assertEqual(judge.changed_sentences("가입니다.", "가입니다."), set())


class DetectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jd-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        spec = self.tmp / "arbiter.md"
        spec.write_text(SPEC, encoding="utf-8")
        cands = {}
        for cid, t in TEXTS.items():
            p = self.tmp / f"{cid}.md"
            p.write_text(t + "\n", encoding="utf-8")
            cands[cid] = p
        items = [
            {"용도": "민감", "질문": "기준", "기준": "C1", "후보": ["oA", "vA"], "원본": "oA", "변형": "제거"},
            {"용도": "민감", "질문": "기준", "기준": "C1", "후보": ["vB", "oB"], "원본": "oB", "변형": "제거"},
            {"용도": "민감", "질문": "기준", "기준": "C2", "후보": ["oC", "vC"], "원본": "oC", "변형": "제거"},
            {"용도": "민감", "질문": "기준", "기준": "C1", "후보": ["oF", "vF"], "원본": "oF", "변형": "채우기"},
            {"용도": "일치", "질문": "선호", "후보": ["neg0", "pos0"], "긍정": "pos0"},
            {"용도": "일치", "질문": "선호", "후보": ["neg0", "pos1"], "긍정": "pos1"},
        ]
        self.q1 = self.tmp / "q1"
        judge.make_plan(self.q1, spec, cands, items, ["opus", "haiku"], rng=random.Random(2))
        self.q1_result = self.q1 / "result.json"
        self.q1_result.write_text(json.dumps({"신뢰 상태": "민감만 확인", "쓸 모델": ["opus", "haiku"], "α": 0.01,
                                                     "모델 ID": {"opus": "claude-opus-5-5", "haiku": "claude-haiku-5-5"}},
                                             ensure_ascii=False), encoding="utf-8")
        self.dir = self.tmp / "p4test"

    def rules(self, rules):
        (self.tmp / "rules.json").write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")

    def run_all(self):
        old = dict(os.environ)
        os.environ["FAKE_RULES"] = str(self.tmp / "rules.json")
        try:
            return judge.execute_detection(
                self.dir, claude_cmd=f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}")
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_plan_picks_samples_from_q1(self):
        m = judge.make_detection_plan(self.dir, self.q1, self.q1_result)
        self.assertEqual([s["기준"] for s in m["검출"]], ["C1", "C1", "C2"])      # 채우기 변형은 빠짐
        self.assertEqual([s["사례"] for s in m["오탐"]], ["pos0", "pos1"])
        self.assertEqual(m["모델"], ["opus", "haiku"])
        self.assertEqual(m["검출"][0]["바뀐 문장"], [0])
        for s in m["검출"] + m["오탐"]:
            plan = json.loads((self.dir / s["폴더"] / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual((plan["종류"], plan["모드"], plan["모델"]), ("전체", "완료", ["opus", "haiku"]))
        with self.assertRaises(FileExistsError):
            judge.make_detection_plan(self.dir, self.q1, self.q1_result)

    def test_unusable_judge_refused(self):
        self.q1_result.write_text(json.dumps({"신뢰 상태": "사용 불가", "쓸 모델": []}), encoding="utf-8")
        with self.assertRaises(ValueError):
            judge.make_detection_plan(self.dir, self.q1, self.q1_result)

    def test_counts(self):
        judge.make_detection_plan(self.dir, self.q1, self.q1_result)
        self.rules([
            # vA: opus는 C1 + 바뀐 문장 인용 → 검출 / haiku는 약점 없음
            {"포함": "여러 분야입니다", "모델": "opus", "답": answer([weak(1, "기준 안", "C1", "여러 분야입니다")])},
            # vB: opus·haiku 모두 C1이지만 바뀌지 않은 문장 인용 → 기준만 맞음
            {"포함": "여러 논문을", "모델": "*", "답": answer([weak(2, "기준 안", "C1", "배치 규칙을 배웠습니다")])},
            # vC: 다른 기준에 연결 → 검출 아님
            {"포함": "해 보겠습니다", "모델": "*", "답": answer([weak(2, "기준 안", "C1", "해 보겠습니다")])},
            # pos0: opus가 탈락 사유 가능 1건 (C1은 필수라 상한 없음), pos1: 없음
            {"포함": "합격 사례 하나", "모델": "opus",
             "답": answer([weak(1, "기준 안", "C1", "합격 사례 하나입니다", "탈락 사유 가능")])},
            {"포함": "", "모델": "*", "답": answer([])},
        ])
        s = self.run_all()
        self.assertEqual(s["실행 실패"], 0)
        r = judge.aggregate_detection(self.dir)
        c1, c2 = r["검출"]["C1"], r["검출"]["C2"]
        self.assertEqual((c1["검출"], c1["기준만 맞음"], c1["전체"]), (1, 2, 4))
        self.assertEqual(c1["모델별"]["opus"], {"검출": 1, "기준만 맞음": 1, "전체": 2})
        self.assertEqual((c2["검출"], c2["전체"]), (0, 2))
        self.assertEqual(r["오탐"]["탈락 사유 지적"], 1)
        self.assertEqual(r["오탐"]["사례 수"], 2)
        self.assertEqual(r["오탐"]["실행 수"], 4)
        self.assertIn("통과선 없음 — 숫자 그대로 (F6)", r["한계"])
        self.assertIn("기준 밖 약점 검출은 시험되지 않음 (P4 §6)", r["한계"])
        self.assertTrue((self.dir / "result.json").exists())
        self.assertEqual(r["요약"], "약점 검출 1/6, 합격 사례에서 탈락 사유 지적 1건")

    def test_failed_runs_excluded_and_counted(self):
        judge.make_detection_plan(self.dir, self.q1, self.q1_result)
        self.rules([{"포함": "", "모델": "opus", "답": answer([])}])      # haiku는 모두 실패
        s = self.run_all()
        self.assertEqual(s["실행 실패"], 5)
        r = judge.aggregate_detection(self.dir)
        self.assertEqual(r["검출"]["C1"]["전체"], 2)
        self.assertEqual(r["검출"]["C1"]["실행 실패"], 2)

    def test_cli(self):
        self.rules([{"포함": "", "모델": "*", "답": answer([])}])
        env = {"PATH": "/usr/bin:/bin", "FAKE_RULES": str(self.tmp / "rules.json"),
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"}
        for args in (["p4-test-plan", self.dir, self.q1, self.q1_result], ["p4-test-run", self.dir],
                     ["p4-test", self.dir]):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=120)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("약점 검출 0/6", p.stdout)


if __name__ == "__main__":
    unittest.main()

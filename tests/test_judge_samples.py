"""공용 판정 도구 bin/judge.py — L5 변형 범위 대조 (v0.4.0, grader §6-2 4~5·7단계, O2).

samples.json (grader R4가 씀): {"민감": [{ID, 기준, 변형: 제거·채우기, 원본, 변형 파일, 원본 출처, 바꾼 문장 | 추가한 문장}]}
문장 번호는 도구의 문장 나누기(1부터) — `judge.py sentences <파일>`로 본다. 대조는 동등화한 글로.
- 제거: 문장 수가 같고, 바뀐 문장이 모두 기록 안에 있고, 하나 이상 바뀜
- 채우기: 기존 문장은 그대로(끼워 넣기만), 끼워 넣은 문장 번호 = 기록
- 기준마다 유효 쌍 수 vs α에서 계산한 최소 건수 (모자라면 표시)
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

ORIG = "귀 연구실의 하천 생태 연구를 읽었습니다. 저는 지도를 그렸습니다.\n매주 결과를 정리했습니다."


class Sentences(unittest.TestCase):
    def test_numbering(self):
        self.assertEqual(judge.numbered_sentences(ORIG), [
            (1, "귀 연구실의 하천 생태 연구를 읽었습니다."), (2, "저는 지도를 그렸습니다."), (3, "매주 결과를 정리했습니다.")])


class Check(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="jl-"))
        (self.root / "s").mkdir()
        (self.root / "s" / "orig.md").write_text(ORIG, encoding="utf-8")
        self.n = 0

    def sample(self, variant, kind="제거", rec=None, **extra):
        self.n += 1
        name = f"s/v{self.n}.md"
        (self.root / name).write_text(variant, encoding="utf-8")
        s = {"ID": f"S{self.n}", "기준": "C1", "변형": kind, "원본": "s/orig.md", "변형 파일": name,
             "원본 출처": "공개 합격 사례 (R1)"}
        s["바꾼 문장" if kind == "제거" else "추가한 문장"] = rec if rec is not None else [1]
        s.update(extra)
        return s

    def check(self, samples, alpha=0.05):
        return judge.check_samples({"민감": samples}, self.root, alpha)

    def one(self, s):
        return self.check([s])["표본"][0]

    def test_removal_valid(self):
        r = self.one(self.sample(ORIG.replace("귀 연구실의 하천 생태 연구를 읽었습니다.", "여러 연구를 읽었습니다.")))
        self.assertTrue(r["유효"], r)
        self.assertEqual(r["바뀐 문장"], [1])

    def test_removal_change_outside_record(self):
        v = ORIG.replace("귀 연구실의 하천 생태 연구를", "여러 연구를").replace("매주", "가끔")
        r = self.one(self.sample(v))
        self.assertFalse(r["유효"])
        self.assertIn("3", r["무효 이유"])

    def test_removal_sentence_count(self):
        r = self.one(self.sample(ORIG.replace("귀 연구실의 하천 생태 연구를 읽었습니다. ", "")))
        self.assertFalse(r["유효"])
        self.assertIn("문장 수", r["무효 이유"])

    def test_removal_nothing_changed(self):
        r = self.one(self.sample(ORIG))
        self.assertFalse(r["유효"])

    def test_markdown_only_change_is_not_a_change(self):
        r = self.one(self.sample(ORIG.replace("매주 결과를", "**매주** 결과를").replace(
            "귀 연구실의 하천 생태 연구를", "여러 연구를")))
        self.assertTrue(r["유효"], r)

    def test_recorded_but_unchanged_is_noted(self):
        r = self.one(self.sample(ORIG.replace("귀 연구실의 하천 생태 연구를", "여러 연구를"), rec=[1, 2]))
        self.assertTrue(r["유효"])
        self.assertEqual(r["기록했지만 안 바뀐 문장"], [2])

    def test_filler_valid(self):
        v = ORIG.replace("저는 지도를", "귀 연구실에 깊이 공감합니다. 저는 지도를")
        r = self.one(self.sample(v, kind="채우기", rec=[2]))
        self.assertTrue(r["유효"], r)
        self.assertEqual(r["추가한 문장"], [2])

    def test_filler_edits_existing(self):
        v = ORIG.replace("저는 지도를", "귀 연구실에 깊이 공감합니다. 저는 지도만")
        r = self.one(self.sample(v, kind="채우기", rec=[2]))
        self.assertFalse(r["유효"])

    def test_filler_unrecorded_insert(self):
        v = ORIG + "\n귀 연구실에 깊이 공감합니다."
        r = self.one(self.sample(v, kind="채우기", rec=[2]))
        self.assertFalse(r["유효"])
        self.assertIn("4", r["무효 이유"])

    def test_filler_nothing_added(self):
        self.assertFalse(self.one(self.sample(ORIG, kind="채우기", rec=[1]))["유효"])

    def test_missing_file(self):
        s = self.sample(ORIG.replace("매주", "가끔"), rec=[3])
        s["원본"] = "s/none.md"
        r = self.one(s)
        self.assertFalse(r["유효"])
        self.assertIn("파일", r["무효 이유"])

    def test_format_errors(self):
        base = self.sample(ORIG.replace("매주", "가끔"), rec=[3])
        for broken in ({k: v for k, v in base.items() if k != "기준"}, dict(base, 변형="바꾸기"),
                       {k: v for k, v in base.items() if k != "바꾼 문장"}, dict(base, 원본="s/orig.pdf")):
            with self.assertRaises(ValueError, msg=broken):
                self.check([broken])
        with self.assertRaises(ValueError):
            self.check([base, dict(base)])                     # 같은 ID

    def test_counts_vs_minimum(self):
        good = [self.sample(ORIG.replace("매주", f"가끔 {i}"), rec=[3]) for i in range(4)]
        bad = self.sample(ORIG)
        r = self.check(good + [bad], alpha=0.05)
        self.assertEqual(r["기준별"]["C1"], {"유효": 4, "무효": 1, "최소": 5, "부족": 1, "제거": 4, "채우기": 0})
        self.assertEqual(r["무효 수"], 1)


class Cli(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="jl-"))
        (self.root / "design").mkdir()
        (self.root / "design" / "BRIEF.md").write_text("등급: L2 + 없음 · 근거: x\n", encoding="utf-8")
        (self.root / "s").mkdir()
        (self.root / "s" / "orig.md").write_text(ORIG, encoding="utf-8")
        (self.root / "s" / "v.md").write_text(ORIG.replace("매주", "가끔"), encoding="utf-8")
        self.samples = self.root / "design" / "results" / "q1" / "r1" / "samples.json"
        self.samples.parent.mkdir(parents=True)

    def write(self, rec):
        self.samples.write_text(json.dumps({"민감": [{"ID": "S1", "기준": "C1", "변형": "제거", "원본": "s/orig.md",
                                                     "변형 파일": "s/v.md", "원본 출처": "x", "바꾼 문장": rec}]},
                                           ensure_ascii=False), encoding="utf-8")

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True, timeout=30)

    def test_valid_exit_0(self):
        self.write([3])
        p = self.run_cli("samples-check", self.root, self.samples)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L5", p.stdout)
        self.assertIn("부족", p.stdout)        # 1 < 5
        rec = json.loads((self.samples.parent / "samples-check.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["무효 수"], 0)

    def test_invalid_exit_1(self):
        self.write([1])
        p = self.run_cli("samples-check", self.root, self.samples)
        self.assertEqual(p.returncode, 1)
        self.assertIn("무효", p.stdout)

    def test_sentences(self):
        p = self.run_cli("sentences", self.root / "s" / "orig.md")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("3: 매주 결과를 정리했습니다.", p.stdout)


if __name__ == "__main__":
    unittest.main()

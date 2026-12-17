"""공용 판정 도구 bin/judge.py — L6 판정 설정 대조 (v0.4.0, grader §5 R6, N1~N3, G2·G3, AD3).

design/verify/judge-config.json (없으면 design/agents/judge-config.json)의 모든 값이 출처와 맞나:
정의서 해시, 판정 모델 = Q1 쓸 모델(사용 불가면 실패), Q1 α = BRIEF α, 우리 결과물 경로 ∈ 인터페이스 약속,
실제 긍정 사례 = 사례 표 긍정 사례, 통과 기준 경로 = 메타 점검(4개 모두 예 → G2-b, 아니면 G2-a),
비교 대상 수 ≥ 계산값(AD3: G2-b가 모자라면 G2-a를 더해 셈), 동반 자료 ∈ 정의서 3칸, 동등화 버전, 숫자·모르는 칸 없음(N1).
--run: 경로 파일이 모두 있어야 함 (판정 실행 직전).
실행: python3 -m unittest discover -s tests
"""
import copy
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

BRIEF = """# BRIEF
등급: L2 + 품질 강조 · 근거: x

**인터페이스 약속** (검증 코드가 기대는 것, 착수 합의에서 고정)
- 실행 방법: 없음 (문서)
- 입력 형식: 사실 묶음
- 출력 형식: output/sop.md (마크다운 1쪽)
"""
SPEC = """# 판정자 정의서
## 3 판정 상황 (조사 B1~B3)
- 받는 것: 자기소개서 1쪽, 성적증명서 — 출처 R1
## 4 판정 기준
| ID | 기준 원문 | 출처 | 역할 | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 적합성 | R1 | 탁월 | 전체 | x | R1 |
"""
CASES = """## 사례
| 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |
|---|---|---|---|---|
| K1 | 긍정 | S1 | design/agents/research.md | |
| K2 | 부정 | S1 | design/agents/research.md | |

## 사례 × 기준
| 기준 ID | K1 | K2 |
|---|---|---|
| C1 | 없음 | 없음 |

## 탈락 이유
| 사례 ID | 기준 ID | 출처 인용 | 출처 위치 |
|---|---|---|---|

## 추가 요소 (기준 아님)
- 없음
"""
META_ALL_YES = {k: {"결과": "예", "근거": "x"} for k in ("대표성", "최신성", "맥락 적합성", "독립성")}


def project():
    root = Path(tempfile.mkdtemp(prefix="jg-"))
    for d in ("design/verify", "design/agents", "design/results/q1", "output", "drafts"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (root / "design" / "verify" / "arbiter.md").write_text(SPEC, encoding="utf-8")
    (root / "design" / "agents" / "case-table.md").write_text(CASES, encoding="utf-8")
    (root / "design" / "agents" / "research.md").write_text("x", encoding="utf-8")
    (root / "design" / "results" / "q1" / "result.json").write_text(json.dumps(
        {"신뢰 상태": "민감만 확인", "쓸 모델": ["opus", "sonnet"], "α": 0.01}, ensure_ascii=False), encoding="utf-8")
    return root


def config(root):
    comps = [{"ID": f"c{i}", "경로": f"drafts/c{i}.md", "종류": "G2-a 비교 원고", "출처": f"drafts/c{i}-기록.md"}
             for i in range(4)]
    return {"정의서": {"경로": "design/verify/arbiter.md",
                     "해시": judge._sha((root / "design" / "verify" / "arbiter.md").read_text(encoding="utf-8"))},
            "Q1 결과": "design/results/q1/result.json", "판정 모델": ["sonnet", "opus"],
            "우리 결과물": {"경로": "output/sop.md", "출처": "인터페이스 약속"}, "비교 대상": comps,
            "통과 기준 경로": "G2-a", "동반 자료": [{"이름": "성적증명서", "경로": "drafts/grades.txt"}],
            "동등화": "eq-1", "개인 정보": {"홍길동": "[지원자]"}}


def write(root, cfg, where="verify"):
    p = root / "design" / where / "judge-config.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    return p


class Structure(unittest.TestCase):
    def probs(self, mutate=None, run=False):
        root = project()
        cfg = config(root)
        if mutate:
            mutate(cfg, root)
        write(root, cfg)
        return judge.check_config(root, run=run)

    def test_good(self):
        r = self.probs()
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertEqual(r["필요한 비교 대상 수"], 4)            # 모델 2, α 1%
        self.assertEqual(r["허용 동점"], 1)                      # 2 × 4 = 8, 최소 7 → 동점 1까지

    def assertProblem(self, mutate, needle, run=False):
        probs = self.probs(mutate, run)["문제"]
        self.assertTrue(any(needle in p for p in probs), (needle, probs))

    def test_spec_hash(self):
        self.assertProblem(lambda c, r: c["정의서"].update(해시="0" * 64), "해시")

    def test_models_must_match_q1(self):
        self.assertProblem(lambda c, r: c.update(**{"판정 모델": ["opus", "haiku"]}), "판정 모델")

    def test_q1_unusable(self):
        def m(c, r):
            (r / "design" / "results" / "q1" / "result.json").write_text(json.dumps(
                {"신뢰 상태": "사용 불가", "쓸 모델": [], "α": 0.01}), encoding="utf-8")
        self.assertProblem(m, "사용 불가")

    def test_alpha_mismatch(self):
        def m(c, r):
            (r / "design" / "results" / "q1" / "result.json").write_text(json.dumps(
                {"신뢰 상태": "민감만 확인", "쓸 모델": ["opus", "sonnet"], "α": 0.05}), encoding="utf-8")
        self.assertProblem(m, "α")

    def test_our_path_from_interface(self):
        self.assertProblem(lambda c, r: c["우리 결과물"].update(경로="output/other.md"), "인터페이스 약속")

    def test_too_few_comparators(self):
        self.assertProblem(lambda c, r: c.update(**{"비교 대상": c["비교 대상"][:3]}), "비교 대상 수")

    def test_real_case_must_be_positive_case(self):
        def m(c, r):
            c["비교 대상"].append({"ID": "k", "경로": "drafts/k.md", "종류": "실제 긍정 사례", "출처": "case:K2"})
        self.assertProblem(m, "case:K2")

    def test_g2b_needs_all_yes_meta(self):
        def m(c, r):
            c.update(**{"통과 기준 경로": "G2-b"})
        self.assertProblem(m, "메타 점검")

        def m2(c, r):
            meta = copy.deepcopy(META_ALL_YES)
            meta["독립성"]["결과"] = "아니오"
            (r / "design" / "agents" / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            c.update(**{"통과 기준 경로": "G2-b", "메타 점검": "design/agents/meta.json"})
        self.assertProblem(m2, "G2-a")

    def test_g2a_when_meta_all_yes_is_wrong(self):
        def m(c, r):
            (r / "design" / "agents" / "meta.json").write_text(json.dumps(META_ALL_YES, ensure_ascii=False),
                                                              encoding="utf-8")
            c["메타 점검"] = "design/agents/meta.json"
        self.assertProblem(m, "G2-b")

    def test_g2b_short_real_cases_filled_with_g2a(self):
        def m(c, r):
            (r / "design" / "agents" / "meta.json").write_text(json.dumps(META_ALL_YES, ensure_ascii=False),
                                                              encoding="utf-8")
            c.update(**{"통과 기준 경로": "G2-b", "메타 점검": "design/agents/meta.json"})
            c["비교 대상"] = c["비교 대상"][:3] + [
                {"ID": "k1", "경로": "drafts/k1.md", "종류": "실제 긍정 사례", "출처": "case:K1"}]
        self.assertEqual(self.probs(m)["문제"], [])

    def test_g2b_needs_at_least_one_real_case(self):
        def m(c, r):
            (r / "design" / "agents" / "meta.json").write_text(json.dumps(META_ALL_YES, ensure_ascii=False),
                                                              encoding="utf-8")
            c.update(**{"통과 기준 경로": "G2-b", "메타 점검": "design/agents/meta.json"})
        self.assertProblem(m, "실제 긍정 사례")

    def test_companion_from_spec_cell3(self):
        self.assertProblem(lambda c, r: c["동반 자료"].append({"이름": "추천서", "경로": "drafts/r.txt"}), "추천서")

    def test_equalize_version(self):
        self.assertProblem(lambda c, r: c.update(동등화="eq-0"), "동등화")

    def test_no_numbers_or_unknown_fields(self):
        self.assertProblem(lambda c, r: c.update(반복=3), "모르는 칸")
        self.assertProblem(lambda c, r: c["비교 대상"][0].update(가중치=0.5), "숫자")

    def test_duplicate_comparator_ids(self):
        self.assertProblem(lambda c, r: c["비교 대상"].append(dict(c["비교 대상"][0])), "겹침")

    def test_run_requires_files(self):
        r = self.probs(run=True)
        self.assertTrue(any("output/sop.md" in p for p in r["문제"]))
        self.assertTrue(any("drafts/c0.md" in p for p in r["문제"]))

    def test_run_with_files(self):
        def m(c, r):
            (r / "output" / "sop.md").write_text("x", encoding="utf-8")
            for comp in c["비교 대상"]:
                (r / comp["경로"]).write_text("x", encoding="utf-8")
                (r / comp["출처"]).write_text("x", encoding="utf-8")
            (r / "drafts" / "grades.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.probs(m, run=True)["문제"], [])

    def test_tie_allowance_reported(self):
        def m(c, r):
            c["비교 대상"].append({"ID": "c9", "경로": "drafts/c9.md", "종류": "G2-a 비교 원고", "출처": "drafts/c9-기록.md"})
        r = self.probs(m)
        self.assertEqual((r["필요한 비교 대상 수"], r["허용 동점"]), (4, 3))   # 2 × 5 = 10, 최소 7


class Cli(unittest.TestCase):
    def test_cli(self):
        root = project()
        write(root, config(root))
        p = subprocess.run([sys.executable, str(JUDGE), "config-check", str(root)], capture_output=True, text=True,
                           timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L6 통과", p.stdout)
        self.assertTrue((root / "design" / "results" / "config-check.json").exists())
        p = subprocess.run([sys.executable, str(JUDGE), "config-check", str(root), "--run"], capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(p.returncode, 1)
        self.assertIn("L6 실패", p.stdout)

    def test_draft_location(self):
        root = project()
        write(root, config(root), where="agents")
        r = judge.check_config(root)
        self.assertEqual(r["설정"], "design/agents/judge-config.json")


if __name__ == "__main__":
    unittest.main()

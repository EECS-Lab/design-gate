"""공용 판정 도구 bin/judge.py — 판정 설정에서 계획을 만든다 (v0.4.0, R5·R6 N2, Q4 §3, 입력 §6-1, G2·AD2·AD3, U3).

- q4-plan: L6(--run)·L8 통과가 전제. 핵심 기준(L8) × 비교 대상, 보정됨이면 전체 선호 더함.
  통과 기준 비교 대상 = G2-a면 G2-a 원고만 / G2-b면 실제 사례(모자라면 G2-a도, AD3), 나머지는 "진단"(통과 계산 밖).
  G2-a 원고는 우리와 같은 피드백 횟수 N을 받았어야 함 (U3, 입력 §6).
- final-plan: 완료 직전 전체 판정 — 우리 결과물 + 동반 자료 전부, 판정 모델 전부.
- feedback-plan: 피드백 판정 1회 — 대상(우리·비교 대상)·모델(판정 모델 중) 기록 → N 셈.
- L6: 비교 대상 수는 통과 기준 비교 대상만 센다.
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import random
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)

BRIEF = """# BRIEF
등급: L2 + 품질 강조 · 근거: x
판정자 유형: 판정자 에이전트   관문(→ A4 최저선): 1쪽

### ② 성공 기준
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
| A1-1 | 핵심 기준 (최고선) | C1 | 적합성 | 판정자 에이전트의 C1 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |

**인터페이스 약속** (검증 코드가 기대는 것)
- 출력 형식: output/sop.md
"""
SPEC = """# 판정자 정의서
## 3 판정 상황
- 받는 것: 자기소개서, 성적증명서 — 출처 R1
## 4 판정 기준
| ID | 기준 원문 | 출처 | 역할 | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 연구실 적합성 | R1 | 탁월 | 전체 | x | R1 |
"""
CASES = """## 사례
| 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |
|---|---|---|---|---|
| K1 | 긍정 | S1 | cases/K1.md | |
| K2 | 부정 | S1 | cases/K2.md | |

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


def project(trust="민감만 확인", n_comps=4, real=False, route="G2-a", meta=None):
    root = Path(tempfile.mkdtemp(prefix="jp-"))
    for d in ("design/verify", "design/agents", "design/results/q1", "output", "drafts", "cases"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (root / "design" / "verify" / "arbiter.md").write_text(SPEC, encoding="utf-8")
    (root / "design" / "agents" / "case-table.md").write_text(CASES, encoding="utf-8")
    (root / "cases" / "K1.md").write_text("합격 사례 원문입니다.", encoding="utf-8")
    (root / "design" / "results" / "q1" / "result.json").write_text(json.dumps(
        {"신뢰 상태": trust, "쓸 모델": ["opus", "sonnet"], "α": 0.01,
         "모델 ID": {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5"}}, ensure_ascii=False), encoding="utf-8")
    (root / "output" / "sop.md").write_text("# 자기소개서\n우리 원고입니다. 홍길동.\n", encoding="utf-8")
    (root / "drafts" / "grades.txt").write_text("홍길동 통계학 A+\n", encoding="utf-8")
    comps = []
    for i in range(n_comps):
        (root / "drafts" / f"c{i}.md").write_text(f"비교 원고 {i}번입니다.\n", encoding="utf-8")
        (root / "drafts" / f"c{i}-기록.md").write_text("생성 기록\n", encoding="utf-8")
        comps.append({"ID": f"c{i}", "경로": f"drafts/c{i}.md", "종류": "G2-a 비교 원고", "출처": f"drafts/c{i}-기록.md"})
    if real:
        comps.append({"ID": "k1", "경로": "cases/K1.md", "종류": "실제 긍정 사례", "출처": "case:K1"})
    cfg = {"정의서": {"경로": "design/verify/arbiter.md", "해시": judge._sha(SPEC)},
           "Q1 결과": "design/results/q1/result.json", "판정 모델": ["opus", "sonnet"],
           "우리 결과물": {"경로": "output/sop.md", "출처": "인터페이스 약속"}, "비교 대상": comps,
           "통과 기준 경로": route, "동반 자료": [{"이름": "성적증명서", "경로": "drafts/grades.txt"}],
           "동등화": "eq-1", "개인 정보": {"홍길동": "[지원자]"}}
    if meta is not None:
        (root / "design" / "agents" / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        cfg["메타 점검"] = "design/agents/meta.json"
    (root / "design" / "verify" / "judge-config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    return root


ALL_YES = {k: {"결과": "예", "근거": "x"} for k in ("대표성", "최신성", "맥락 적합성", "독립성")}


def give_feedback(root, target, n):
    """대상에게 피드백 판정 n회 (완료된 실행 기록까지)."""
    for i in range(n):
        d = root / "design" / "results" / "feedback" / f"{target}-{i}"
        judge.make_feedback_plan(d, root, target=target)
        (d / "runs").mkdir()
        (d / "runs" / "1.json").write_text(json.dumps({"번호": 1, "모델": "opus", "상태": "완료", "판정": {}}),
                                           encoding="utf-8")


class PassSet(unittest.TestCase):
    def test_l6_counts_only_pass_comparators(self):
        root = project(n_comps=3, real=True)               # G2-a: 실제 사례는 진단 → 3 < 4
        r = judge.check_config(root)
        self.assertTrue(any("비교 대상 수" in p for p in r["문제"]), r["문제"])
        self.assertEqual(r["진단 비교 대상"], ["k1"])

    def test_g2b_short_adds_g2a(self):
        root = project(n_comps=3, real=True, route="G2-b", meta=ALL_YES)
        r = judge.check_config(root)
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertEqual(r["통과 기준 비교 대상"], ["c0", "c1", "c2", "k1"])


class Q4Plan(unittest.TestCase):
    def plan(self, root):
        return judge.make_q4_plan(root / "design" / "results" / "q4", root, rng=random.Random(1))

    def test_items(self):
        root = project()
        plan = self.plan(root)
        self.assertEqual(len(plan["항목"]), 4)
        self.assertTrue(all(i["용도"] == "순위" and i["기준"] == "C1" and i["우리"] == "ours" for i in plan["항목"]))
        self.assertEqual(plan["실행 수"], 4 * 2 * 2)
        self.assertEqual(plan["모델"], ["opus", "sonnet"])
        texts = json.loads((root / "design" / "results" / "q4" / "texts.json").read_text(encoding="utf-8"))["후보"]
        self.assertEqual(texts["ours"], "자기소개서\n우리 원고입니다. [지원자].")       # 동등화·개인 정보
        rec = json.loads((root / "design" / "results" / "q4" / "q4-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["통과 기준 비교 대상"], ["c0", "c1", "c2", "c3"])
        self.assertEqual(rec["피드백 횟수"], {"ours": 0, "c0": 0, "c1": 0, "c2": 0, "c3": 0})

    def test_calibrated_adds_preference(self):
        plan = self.plan(project(trust="보정됨"))
        self.assertEqual(sum(1 for i in plan["항목"] if i["질문"] == "선호"), 4)

    def test_diagnostic_comparator_tagged(self):
        root = project(real=True)
        plan = self.plan(root)
        diag = [i for i in plan["항목"] if i.get("진단")]
        self.assertEqual([i["후보"][1] for i in diag], ["k1"])

    def test_refuses_when_l6_fails(self):
        root = project()
        (root / "drafts" / "c2.md").unlink()               # --run: 파일 없음
        with self.assertRaises(ValueError) as cm:
            self.plan(root)
        self.assertIn("L6", str(cm.exception))

    def test_refuses_when_l8_fails(self):
        root = project()
        b = root / "design" / "BRIEF.md"
        b.write_text(b.read_text(encoding="utf-8").replace("판정자 에이전트의 C1 쌍 판정", "근거 문장 비율"), encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            self.plan(root)
        self.assertIn("L8", str(cm.exception))

    def test_feedback_count_must_match(self):
        root = project()
        give_feedback(root, "ours", 2)
        for i in range(4):
            give_feedback(root, f"c{i}", 2 if i else 1)
        with self.assertRaises(ValueError) as cm:
            self.plan(root)
        self.assertIn("c0", str(cm.exception))
        self.assertIn("피드백", str(cm.exception))

    def test_feedback_count_equal_ok(self):
        root = project()
        for t in ("ours", "c0", "c1", "c2", "c3"):
            give_feedback(root, t, 1)
        rec_plan = self.plan(root)
        self.assertEqual(len(rec_plan["항목"]), 4)

    def test_aggregate_excludes_diagnostic(self):
        root = project(real=True)
        plan = self.plan(root)
        run = root / "design" / "results" / "q4"
        mapping = json.loads((run / "mapping.json").read_text(encoding="utf-8"))
        (run / "runs").mkdir()
        for r in plan["실행"]:
            it = plan["항목"][r["항목"]]
            win = it["후보"][1] if it.get("진단") else "ours"         # 진단(실제 사례)에는 짐
            label = next(l for l, c in mapping[str(r["번호"])].items() if c == win)
            (run / "runs" / f"{r['번호']}.json").write_text(json.dumps(
                {"번호": r["번호"], "모델": r["모델"], "항목": r["항목"], "상태": "완료",
                 "판정": {"선택": label, "유효": True}}), encoding="utf-8")
        res = judge.aggregate_q4(run, 0.01, root / "design" / "results" / "q1" / "result.json")
        self.assertEqual(res["A1"]["상태"], "부분 충족")
        self.assertEqual(res["기준별"]["C1"]["n"], 8)
        self.assertEqual(res["진단 비교"]["C1"]["k1"], {"승": 0, "패": 2, "동점": 0})
        self.assertEqual(res["비교 대상"], ["c0", "c1", "c2", "c3"])


class FinalAndFeedback(unittest.TestCase):
    def test_final_plan(self):
        root = project()
        plan = judge.make_final_plan(root / "design" / "results" / "final", root)
        self.assertEqual((plan["종류"], plan["모드"], plan["모델"]), ("전체", "완료", ["opus", "sonnet"]))
        texts = json.loads((root / "design" / "results" / "final" / "texts.json").read_text(encoding="utf-8"))
        self.assertEqual(texts["동반 자료"], {"성적증명서": "[지원자] 통계학 A+"})

    def test_feedback_plan(self):
        root = project()
        plan = judge.make_feedback_plan(root / "design" / "results" / "fb", root)
        self.assertEqual((plan["모드"], plan["모델"], plan["대상"]), ("피드백", ["opus"], "ours"))
        plan = judge.make_feedback_plan(root / "design" / "results" / "fb2", root, target="c1", model="sonnet")
        texts = json.loads((root / "design" / "results" / "fb2" / "texts.json").read_text(encoding="utf-8"))
        self.assertEqual(texts["결과물"], "비교 원고 1번입니다.")
        with self.assertRaises(ValueError):
            judge.make_feedback_plan(root / "design" / "results" / "fb3", root, target="c9")
        with self.assertRaises(ValueError):
            judge.make_feedback_plan(root / "design" / "results" / "fb4", root, model="haiku")
        with self.assertRaises(ValueError):
            judge.make_feedback_plan(root / "design" / "results" / "fb5", root, target="k1")


if __name__ == "__main__":
    unittest.main()

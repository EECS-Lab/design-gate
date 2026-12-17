"""공용 판정 도구 bin/judge.py — Q1 계획을 도구가 만든다 (v0.4.0, grader §6-2 1~7단계, O1·O2, J3).

q1-plan <실행 폴더> <프로젝트> <samples.json> [--models …]
- 먼저 L4(정의서)·L7(사례 표)·L5(변형) — L4·L7 실패면 거부, L5 무효 표본은 빼고 기록
- 민감 쌍 = L5 유효 표본만. 표본이 있는 기준의 유효 쌍이 최소(α) 미만이면 거부 ("더 만든다")
- 일치 쌍 = 사례 표의 긍정 사례 × 부정 사례 모든 조합, 글은 사례 원문 위치에서 (grader가 고르지 않음)
- 계획에 정의서 4칸 기준 목록을 남겨 q1 집계가 "시험 불가"를 스스로 계산
실행: python3 -m unittest discover -s tests
"""
import contextlib
import importlib.util
import io
import json
import os
import random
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

RESEARCH = """# 판정자 조사 원본
## 기준
모집 공고: "연구 주제와 지원 동기가 연결되어야 한다" / "실험을 꾸준히 기록한다" / "분량은 한 쪽"
## 사례 K1 (합격, 최우수)
연구 주제인 하천 생태와 제 동기를 이었습니다. 실험을 매주 기록했습니다.
## 사례 K2 (합격)
토양 연구 주제와 동기를 이었습니다.
## 사례 K3 (탈락)
열심히 하겠습니다.
"""

CASES = """## 사례
| 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |
|---|---|---|---|---|
| K1 | 상위 | S1·B | design/agents/research.md#사례 K1 (합격, 최우수) | "최우수" |
| K2 | 보통 | S1·B | design/agents/research.md#사례 K2 (합격) | 최우수 표기 없음 |
| K3 | 부정 | S1·B | design/agents/research.md#사례 K3 (탈락) | |

## 사례 × 기준
| 기준 ID | K1 | K2 | K3 |
|---|---|---|---|
| C1 | "하천 생태와 제 동기를 이었습니다" | 없음 | 없음 |
| C2 | "실험을 매주 기록했습니다" | 없음 | 없음 |
| C3 | 없음 | 없음 | 없음 |

## 탈락 이유
| 사례 ID | 기준 ID | 출처 인용 | 출처 위치 |
|---|---|---|---|

## 추가 요소 (기준 아님)
- 없음
"""

SPEC = """# 판정자 정의서
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 연구 주제와 지원 동기가 연결되어야 한다 | R1 · S2 · B | 도구 계산 대기 | 전체 | 연구 주제 이름 | K1 |
| C2 | 실험을 꾸준히 기록한다 | R1 · S2 · B | 도구 계산 대기 | 전체 | 표시 없음 | — |
| C3 | 분량은 한 쪽 | R1 · S2 · B | 도구 계산 대기 | 전체 | 표시 없음 | — |
## 9 출처 목록
| 출처 ID | 출처 | 링크·파일·날짜 | 원문 파일 | 누가 말했나 (S1~S5) | 증거 등급 (A~D + 하향 요인) |
|---|---|---|---|---|---|
| R1 | 모집 공고 | 2026-10 | design/agents/research.md#기준 | S2 | B |
"""

BRIEF = """# BRIEF
등급: L2 + 없음 · 근거: x
판정자 유형: 판정자 에이전트

### ② 성공 기준
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
| A1-1 | 핵심 기준 | C1 | 연구 주제와 지원 동기가 연결 | 판정자 에이전트의 C1 기준 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |
| A1-2 | 핵심 기준 | C2 | 실험을 꾸준히 기록한다 | 판정자 에이전트의 C2 기준 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |
"""

ORIG = "첫째 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다. 다섯째 문장입니다. 여섯째 문장입니다."
WORDS = ["첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째"]


def project(n_valid=5, invalid=True, spec=SPEC, cases=CASES):
    root = Path(tempfile.mkdtemp(prefix="jq-"))
    a = root / "design" / "agents"
    a.mkdir(parents=True)
    (root / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (a / "research.md").write_text(RESEARCH, encoding="utf-8")
    (a / "case-table.md").write_text(cases, encoding="utf-8")
    (a / "arbiter.md").write_text(spec, encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        judge._cases_cli(root)                    # L7 → case-roles.json, 역할 칸 채움
    s = root / "s"
    s.mkdir()
    (s / "orig.md").write_text(ORIG, encoding="utf-8")
    samples = []
    for i in range(n_valid):
        (s / f"v{i}.md").write_text(ORIG.replace(WORDS[i], "바꾼"), encoding="utf-8")
        samples.append({"ID": f"S{i}", "기준": "C1", "변형": "제거", "원본": "s/orig.md", "변형 파일": f"s/v{i}.md",
                        "원본 출처": "공개 사례 (R1)", "바꾼 문장": [i + 1]})
    if invalid:
        (s / "bad.md").write_text(ORIG.replace("첫째", "바꾼").replace("여섯째", "바꾼"), encoding="utf-8")
        samples.append({"ID": "SX", "기준": "C1", "변형": "제거", "원본": "s/orig.md", "변형 파일": "s/bad.md",
                        "원본 출처": "공개 사례 (R1)", "바꾼 문장": [1]})
    (s / "f.md").write_text(ORIG + " 실험을 꾸준히 기록합니다.", encoding="utf-8")
    samples.append({"ID": "F1", "기준": "C2", "변형": "채우기", "원본": "s/orig.md", "변형 파일": "s/f.md",
                    "원본 출처": "공개 사례 (R1)", "추가한 문장": [7]})
    sp = root / "design" / "results" / "q1" / "r1" / "samples.json"
    sp.parent.mkdir(parents=True)
    sp.write_text(json.dumps({"민감": samples}, ensure_ascii=False), encoding="utf-8")
    return root, sp


class Q1Plan(unittest.TestCase):
    def plan(self, root, sp, models=("haiku",), **kw):
        return judge.make_q1_plan(root / "design" / "results" / "q1" / "r1" / "run", root, sp, list(models),
                                  rng=random.Random(3), **kw)

    def test_refuses_short_criterion(self):
        # C1 유효 5 = 최소 5 (α 5%) 이면 됨, C2 채우기 1개 < 5 → 거부
        root, sp = project()
        with self.assertRaises(ValueError) as cm:
            self.plan(root, sp)
        self.assertIn("C2", str(cm.exception))
        self.assertIn("부족", str(cm.exception))

    def test_items_from_valid_samples_and_all_case_pairs(self):
        root, sp = project()
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]            # 채우기 1개 빼서 C2는 시험 불가로
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        plan = self.plan(root, sp, models=("opus", "haiku"))
        items = plan["항목"]
        sens = [i for i in items if i["용도"] == "민감"]
        agree = [i for i in items if i["용도"] == "일치"]
        self.assertEqual(len(sens), 5)                                            # SX(무효) 빠짐
        self.assertEqual(sorted(tuple(i["후보"]) for i in agree),
                         [("case:K3", "case:K1"), ("case:K3", "case:K2")])          # 긍정 2 × 부정 1
        self.assertEqual(plan["실행 수"], (5 + 2) * 2 * 2)
        self.assertEqual(plan["기준 목록"], ["C1", "C2"])                       # AG4: 핵심 기준(A1)만, C3은 시험 안 함
        run = root / "design" / "results" / "q1" / "r1" / "run"
        texts = json.loads((run / "texts.json").read_text(encoding="utf-8"))["후보"]
        self.assertEqual(texts["case:K2"], "토양 연구 주제와 동기를 이었습니다.")
        rec = json.loads((run / "q1-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["제외한 표본"], [{"ID": "SX", "이유": "기록 밖 문장이 바뀜: [6]"}])
        self.assertEqual(rec["일치 표본"], "사례 3개로 만든 2쌍")
        self.assertEqual(rec["모델"], ["opus", "haiku"])
        for k in ("정의서 해시", "사례 표 해시", "samples.json 해시"):
            self.assertEqual(len(rec[k]), 64)

    def test_aggregate_uses_criteria_list(self):
        root, sp = project()
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        plan = self.plan(root, sp)
        run = root / "design" / "results" / "q1" / "r1" / "run"
        mapping = json.loads((run / "mapping.json").read_text(encoding="utf-8"))
        (run / "runs").mkdir()
        for r in plan["실행"]:
            it = plan["항목"][r["항목"]]
            want = it.get("원본") or it.get("긍정")
            label = next(l for l, c in mapping[str(r["번호"])].items() if c == want)
            (run / "runs" / f"{r['번호']}.json").write_text(json.dumps(
                {"번호": r["번호"], "모델": r["모델"], "항목": r["항목"], "상태": "완료",
                 "판정": {"선택": label, "유효": True}}, ensure_ascii=False), encoding="utf-8")
        res = judge.aggregate_q1(run, 0.05)
        self.assertEqual(res["민감 시험 불가"], ["C2"])
        self.assertEqual(res["신뢰 상태"], "민감만 확인")                           # 일치 2쌍 < 5

    def test_refuses_when_l4_fails(self):
        root, sp = project(spec=SPEC.replace("연결되어야 한다 |", "이어져야 한다 |"))
        with self.assertRaises(ValueError) as cm:
            self.plan(root, sp)
        self.assertIn("L4", str(cm.exception))

    def test_refuses_when_l7_fails(self):
        root, sp = project()
        ct = root / "design" / "agents" / "case-table.md"
        ct.write_text(CASES.replace('"실험을 매주 기록했습니다"', '"지어낸 인용"'), encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            self.plan(root, sp)
        self.assertIn("L7", str(cm.exception))

    def test_no_agreement_pairs_without_negatives(self):
        root, sp = project(cases=CASES.replace("| K3 | 부정 | S1·B | design/agents/research.md#사례 K3 (탈락) | |",
                                               "| K3 | 보통 | S1·B | design/agents/research.md#사례 K3 (탈락) | 합격 |"))
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        plan = self.plan(root, sp)
        self.assertEqual([i for i in plan["항목"] if i["용도"] == "일치"], [])


class CoreOnly(unittest.TestCase):
    def test_non_core_samples_excluded_and_l8_required(self):
        root, sp = project()
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"] + [dict(data["민감"][0], ID="N1", 기준="C3")]
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        run = root / "design" / "results" / "q1" / "r1" / "run"
        judge.make_q1_plan(run, root, sp, ["haiku"], rng=random.Random(3))
        rec = json.loads((run / "q1-plan.json").read_text(encoding="utf-8"))
        self.assertIn({"ID": "N1", "이유": "핵심 기준이 아님 (C3) — Q1은 A1 기준만 (AG4)"}, rec["제외한 표본"])
        self.assertEqual(rec["시험 안 함 (핵심 아님)"], ["C3"])
        root, sp = project()
        (root / "design" / "BRIEF.md").write_text("등급: L2 + 없음 · 근거: x\n", encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            judge.make_q1_plan(root / "design" / "results" / "q1" / "r1" / "run", root, sp, ["haiku"])
        self.assertIn("AG4", str(cm.exception))


class CurrentSpec(unittest.TestCase):
    def test_reopened_draft_is_used_not_the_old_fixed_copy(self):
        root, sp = project()
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        draft, fixed = root / "design/agents/arbiter.md", root / "design/verify/arbiter.md"
        fixed.parent.mkdir()
        fixed.write_text(draft.read_text(encoding="utf-8") + "\n옛 판\n", encoding="utf-8")
        os.utime(fixed, (1000, 1000))
        run = root / "design" / "results" / "q1" / "r1" / "run"
        judge.make_q1_plan(run, root, sp, ["haiku"], rng=random.Random(3))
        used = json.loads((run / "q1-plan.json").read_text(encoding="utf-8"))["정의서"]
        self.assertEqual(Path(used).resolve(), draft.resolve())


class Cli(unittest.TestCase):
    def test_cli(self):
        root, sp = project()
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        run = sp.parent / "run"
        p = subprocess.run([sys.executable, str(JUDGE), "q1-plan", str(run), str(root), str(sp), "--models", "haiku"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("총 호출 14회", p.stdout)
        self.assertIn("제외 1", p.stdout)

    def test_cli_refusal_exit_1(self):
        root, sp = project()
        p = subprocess.run([sys.executable, str(JUDGE), "q1-plan", str(sp.parent / "run"), str(root), str(sp)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 1)
        self.assertIn("계획하지 않음", p.stdout)


if __name__ == "__main__":
    unittest.main()

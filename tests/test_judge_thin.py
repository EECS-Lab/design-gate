"""판정자 근거가 얇을 때 (v0.4.0 AF1~AF5) — 시험 1에서 막힌 곳.

- AF1 근거 점검: spec-check가 최고선·미분류 기준 수, 그중 관찰 표시가 있는 수, 사례 수 → 0이면 "Q1 불가 — 판정 근거 얇음"
- AG1 (AF3 대체): 추론 기준(`· 추론`)은 폐지. 기준은 평가 속성 — 같은 종류 판정자의 공개 평가 기준은 `· 같은 종류`, S2~S5,
  원문 그대로 (L4). AG2: 판정자 본인 자료(S1)는 관찰 표시에만 (표시의 출처 = S1 출처 ID)
- AF5 근거 없음: 정의서에 최고선·미분류 기준이 없고 BRIEF에 "판정자 근거 없음 — 위험 수용:" 줄이 있을 때만
  A1에 판정자 밖 기준 (L8), 상태는 최대 미검증
- 시험 1 결함: samples-check 빈 목록 Traceback, q1-plan 거부 문구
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

RESEARCH = """# 판정자 조사 원본
## 공고
선발방법: 담당자의 서류 심사(성적, 자기소개서)
지원자격: 재학 중인 사람 누구나
## 연구실 소개
Our lab develops simple methods for urban stream monitoring.
## 다른 대학 연구참여 평가표
평가 항목: 지원 분야 이해도 / 활동 실천 계획
"""
HEAD = """# 판정자 정의서
## 2 판정자의 목적
- 찾지 못함
## 4 판정 기준
| ID | 기준 원문 | 출처 (출처 ID · S · A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 담당자의 서류 심사(성적, 자기소개서) | R1 · S2 · B | {r1} | 전체 | 표시 없음 | 찾지 못함 |
| D1 | 재학 중인 사람 누구나 | R1 · S2 · B | {r2} | 찾지 못함 | 표시 없음 | 찾지 못함 |
"""
INFERRED = ("| C2 | 지원 분야 이해도 | R3 · {s} · B · {mark} | 미분류 | 자기소개서 |"
            " 충족: 지원자의 경험이 urban stream monitoring 연구(R2)와 구체적으로 이어진다 / 미충족: 이름만 나온다 | R2 |\n")
TAIL = """## 9 출처 목록
| 출처 ID | 출처 | 링크·파일·날짜 | 원문 파일 | 누가 말했나 (S1~S5) | 증거 등급 (A~D + 하향 요인) |
|---|---|---|---|---|---|
| R1 | 모집 공고 | 2026-10 | design/agents/research.md#공고 | S2 | B |
| R2 | 연구실 소개 | 2026-10 | design/agents/research.md#연구실 소개 | S1 | B |
| R3 | 다른 대학 평가표 | 2025 | design/agents/research.md#다른 대학 연구참여 평가표 | S5 | B |
"""


def spec(r1="미분류", r2="미분류", inferred=None, mark="같은 종류"):
    return HEAD.format(r1=r1, r2=r2) + (INFERRED.format(s=inferred, mark=mark) if inferred else "") + TAIL


def project(text, roles=None, cases=None):
    root = Path(tempfile.mkdtemp(prefix="jt-"))
    a = root / "design" / "agents"
    a.mkdir(parents=True)
    (a / "research.md").write_text(RESEARCH, encoding="utf-8")
    (a / "arbiter.md").write_text(text, encoding="utf-8")
    ids = [i for i in ("C1", "D1", "C2") if f"| {i} |" in text]
    (a / "case-roles.json").write_text(json.dumps(roles or {"역할": {i: ["미분류"] for i in ids}}, ensure_ascii=False),
                                       encoding="utf-8")
    return root


def l4(text, **kw):
    root = project(text, **kw)
    return judge.check_spec(root / "design" / "agents" / "arbiter.md", root)


class Evidence(unittest.TestCase):
    def test_trial1_shape_is_not_testable(self):
        r = l4(spec())
        self.assertEqual(r["문제"], [], r["문제"])
        e = r["판정 근거"]
        self.assertEqual((e["최고선·미분류"], e["관찰 표시 있음"], e["Q1 가능"]), (2, 0, False))
        self.assertEqual(e["같은 종류 기준"], [])

    def test_same_kind_criterion_makes_q1_possible(self):
        r = l4(spec(inferred="S5"))
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertEqual((r["판정 근거"]["관찰 표시 있음"], r["판정 근거"]["Q1 가능"]), (1, True))
        self.assertEqual(r["판정 근거"]["같은 종류 기준"], ["C2"])

    def test_cli_prints_choice(self):
        root = project(spec())
        p = subprocess.run([sys.executable, str(JUDGE), "spec-check", str(root)], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("Q1 불가", p.stdout)
        self.assertIn("같은 종류 판정자의 공개 평가 기준", p.stdout)
        self.assertIn("빠졌거나 이상한 기준", p.stdout)                          # AG3


class SameKind(unittest.TestCase):
    def test_inferred_marker_retired(self):
        r = l4(spec(inferred="S1", mark="추론"))
        self.assertTrue(any("추론 기준은 폐지" in p for p in r["문제"]), r["문제"])

    def test_same_kind_needs_s2_to_s5(self):
        r = l4(spec(inferred="S1"))
        self.assertTrue(any("같은 종류" in p and "S2~S5" in p for p in r["문제"]), r["문제"])

    def test_verbatim_still_checked(self):
        text = spec(inferred="S5").replace("| C2 | 지원 분야 이해도 |", "| C2 | 연구실과 잘 맞는 동기 |")
        self.assertTrue(any("C2" in p and "원문" in p for p in l4(text)["문제"]))

    def test_read_spec_marks_same_kind(self):
        self.assertTrue(judge.read_spec(spec(inferred="S5"))["기준"]["C2"]["같은 종류"])
        self.assertFalse(judge.read_spec(spec(inferred="S5"))["기준"]["C1"]["같은 종류"])


BRIEF = """# BRIEF
## "무엇"
### ① 목적
x
판정자 유형: 판정자 에이전트
{risk}
### ② 성공 기준
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
| A1-1 | 핵심 기준 | 판정자 밖 기준 (사용자 선택) | 연구실 연구와의 연결 | 판정자 에이전트의 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |
| A4-1 | 최저선 | D1 | 재학 중인 사람 누구나 | 자격 | 해당 | R1 | 4 |
"""
RISK = "판정자 근거 없음 — 위험 수용: \"교수 기준을 못 찾았으니 내가 고른 기준으로 간다\""


class NoBasis(unittest.TestCase):
    def l8(self, risk=RISK, roles=("필수", "필수")):
        root = project(spec(*roles))
        (root / "design" / "BRIEF.md").write_text(BRIEF.format(risk=risk), encoding="utf-8")
        return judge.check_criteria(root), root

    def test_allowed_with_risk_line_when_no_candidates(self):
        r, _ = self.l8()
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertTrue(r["근거 없음"])
        self.assertEqual(r["핵심 기준"], [])

    def test_needs_risk_line(self):
        r, _ = self.l8(risk="판정자 근거 없음 — 위험 수용: <사용자 응답 원문>")
        self.assertTrue(any("[C5]" in p for p in r["문제"]), r["문제"])

    def test_not_while_unclassified_remain(self):
        r, _ = self.l8(roles=("미분류", "필수"))
        self.assertTrue(any("[C5]" in p for p in r["문제"]), r["문제"])

    def test_direction_body_and_status_cap(self):
        _, root = self.l8()
        probs, body = judge.direction_ready(root)
        self.assertEqual(probs, [])
        self.assertIn("판정자 근거 없음", "\n".join(body))
        q4 = {"신뢰 상태": "민감만 확인", "기준별": {}, "전체 선호": None}
        row = judge._status_row({"ID": "A1-1", "정의서 기준 ID": "판정자 밖 기준 (사용자 선택)"}, {}, {}, q4, "q4.json")
        self.assertEqual((row["상태"], row["표시"]), ("미검증", "판정자 근거 없음 — 상한 미검증 (AF5)"))


class Trial1Defects(unittest.TestCase):
    def test_empty_samples_clean_message(self):
        root = project(spec())
        (root / "design" / "BRIEF.md").write_text("# BRIEF\n등급: L2 + 품질 강조 · 근거: x\n", encoding="utf-8")
        s = root / "samples.json"
        s.write_text('{"민감": []}', encoding="utf-8")
        p = subprocess.run([sys.executable, str(JUDGE), "samples-check", str(root), str(s)], capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        self.assertIn("표본 0개", p.stdout)


if __name__ == "__main__":
    unittest.main()


class RetryFailed(unittest.TestCase):
    """AG5: run --retry-failed — 실행 실패(기술 실패)만 다시, 이전 기록은 runs-failed/에, 판정이 나온 실행은 그대로."""

    def test_retry_only_failed(self):
        import os
        import shlex
        import test_judge_p1 as p1
        from test_judge_full import FAKE
        root, q1 = p1.project(models=("opus", "sonnet"))
        run = root / "design" / "results" / "p1"
        judge.make_p1_plan(run, root, q1)
        tmp = Path(tempfile.mkdtemp(prefix="jtr-"))
        (tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        cmd = f"{shlex.quote(sys.executable)} {shlex.quote(str(tmp / 'fake.py'))}"
        ans = tmp / "a.json"
        old = dict(os.environ)
        try:
            ans.write_text(json.dumps({"opus": p1.GOOD, "sonnet": "fail"}, ensure_ascii=False), encoding="utf-8")
            os.environ["FAKE_ANSWERS"] = str(ans)
            judge.execute(run, claude_cmd=cmd)
            states = {json.loads(f.read_text(encoding="utf-8"))["모델"]: json.loads(f.read_text(encoding="utf-8"))["상태"]
                      for f in (run / "runs").glob("*.json")}
            self.assertEqual(states["sonnet"], judge.FAILED)
            ans.write_text(json.dumps({"*": p1.GOOD}, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(judge.execute(run, claude_cmd=cmd)["건너뜀"], 2)           # 그냥 run은 다시 돌리지 않음
            r = judge.execute(run, claude_cmd=cmd, retry_failed=True)
            self.assertEqual((r["건너뜀"], r["완료"]), (1, 1))                           # 판정 나온 opus는 그대로
            hist = list((run / "runs-failed").glob("*.json"))
            self.assertEqual(len(hist), 1)
            self.assertEqual(json.loads(hist[0].read_text(encoding="utf-8"))[0]["상태"], judge.FAILED)
        finally:
            os.environ.clear()
            os.environ.update(old)

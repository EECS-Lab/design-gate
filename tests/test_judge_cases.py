"""공용 판정 도구 bin/judge.py — 사례 표 읽기·사례 인용 대조(L7)·역할 분류 (v0.4.0, grader §9-3~9-5, X1·X2).

형식: templates/CASE-TABLE.md (사례 / 사례 × 기준 / 탈락 이유 / 추가 요소)
- 형식이 틀리면 오류 (모르는 사례 ID, 칸이 "없음"도 인용도 아님, 구분 값, 상위·보통인데 구분 근거 없음 등)
- L7: 모든 인용이 그 사례의 원문(파일, 또는 파일#제목 절) 안에 글자 그대로 있나
- L7 통과 뒤에만 역할 분류 → design/agents/case-roles.json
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
## 사례 K1 (합격, 최우수)
지원 연구실의 하천 생태 연구를 이름으로 들고, 제 지도 경험과 이었습니다. 매주 실험 일지를 썼습니다.
## 사례 K2 (합격)
연구실의 토양 연구에 관심을 밝혔습니다. 매주 실험 일지를 썼습니다.
## 사례 K3 (탈락)
열심히 하겠습니다.
교수 면담 기록: 다른 지원서를 베낀 문단이 있어 탈락.
"""

TABLE = """# 사례 표 — 교수 / 연구참여 자기소개서

## 사례
| 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |
|---|---|---|---|---|
| K1 | 상위 | S1·B 합격 공지 | design/agents/research.md#사례 K1 (합격, 최우수) | "최우수" 표기 |
| K2 | 보통 | S1·B 합격 공지 | design/agents/research.md#사례 K2 (합격) | 최우수 표기 없음 |
| K3 | 부정 | S2·C 면담 기록 | design/agents/research.md#사례 K3 (탈락) | |

## 사례 × 기준
| 기준 ID | K1 | K2 | K3 |
|---|---|---|---|
| C1 | "하천 생태 연구를 이름으로 들고" | "토양 연구에 관심을 밝혔습니다" | 없음 |
| C2 | "제 지도 경험과 이었습니다" | 없음 | 없음 |
| C3 | 없음 | 없음 | 없음 |
| C4 | "매주 실험 일지를 썼습니다" | "매주 실험 일지를 썼습니다" / "실험 일지" | 없음 |

## 탈락 이유
| 사례 ID | 기준 ID | 출처 인용 | 출처 위치 |
|---|---|---|---|
| K3 | C3 | "다른 지원서를 베낀 문단이 있어 탈락" | |

## 추가 요소 (기준 아님)
- 없음
"""


def project(table=TABLE, research=RESEARCH):
    root = Path(tempfile.mkdtemp(prefix="jc-"))
    (root / "design" / "agents").mkdir(parents=True)
    (root / "design" / "agents" / "research.md").write_text(research, encoding="utf-8")
    (root / "design" / "agents" / "case-table.md").write_text(table, encoding="utf-8")
    return root


class Parse(unittest.TestCase):
    def test_good(self):
        t = judge.read_case_table(TABLE)
        self.assertEqual([c["ID"] for c in t["사례"]], ["K1", "K2", "K3"])
        self.assertEqual(t["사례"][0]["구분"], "상위")
        self.assertEqual(t["기준"], ["C1", "C2", "C3", "C4"])
        self.assertEqual(t["칸"]["C4"]["K2"], ["매주 실험 일지를 썼습니다", "실험 일지"])
        self.assertEqual(t["칸"]["C3"]["K1"], [])
        self.assertEqual(t["탈락 이유"], [{"사례": "K3", "기준": "C3", "인용": "다른 지원서를 베낀 문단이 있어 탈락",
                                          "위치": ""}])

    def test_zero_cases_all_unclassified(self):
        # 사례를 하나도 못 찾은 작업 (실제 사례: F1~F3 사례 수집 없음) — 표는 쓰고, 역할은 전부 미분류
        t = """## 사례
| 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |
|---|---|---|---|---|

## 사례 × 기준
| 기준 ID |
|---|
| C1 |
| C2 |

## 탈락 이유
| 사례 ID | 기준 ID | 출처 인용 | 출처 위치 |
|---|---|---|---|

## 추가 요소 (기준 아님)
- 없음
"""
        table = judge.read_case_table(t)
        self.assertEqual(table["사례"], [])
        self.assertEqual(judge.case_roles(table), {"C1": ["미분류"], "C2": ["미분류"]})

    def test_format_errors(self):
        bad = {
            "모르는 구분": TABLE.replace("| K2 | 보통 |", "| K2 | 합격 |"),
            "상위인데 근거 없음": TABLE.replace('| "최우수" 표기 |', "| |"),
            "칸이 인용도 없음도 아님": TABLE.replace('| "제 지도 경험과 이었습니다" |', "| 지도 경험 |"),
            "열에 없는 사례": TABLE.replace("| 기준 ID | K1 | K2 | K3 |", "| 기준 ID | K1 | K2 | K9 |"),
            "사례 열 빠짐": TABLE.replace("| 기준 ID | K1 | K2 | K3 |\n|---|---|---|---|",
                                       "| 기준 ID | K1 | K2 |\n|---|---|---|"),
            "탈락 이유가 부정 사례 아님": TABLE.replace("| K3 | C3 | \"다른", "| K1 | C3 | \"다른"),
            "탈락 이유 기준 없음": TABLE.replace("| K3 | C3 | \"다른", "| K3 | C9 | \"다른"),
            "절 없음": TABLE.replace("## 사례 × 기준", "## 표"),
            "같은 사례 ID": TABLE.replace("| K2 | 보통 |", "| K1 | 보통 |"),
        }
        for name, text in bad.items():
            with self.assertRaises(ValueError, msg=name):
                judge.read_case_table(text)


class QuoteCheck(unittest.TestCase):
    def check(self, table=TABLE, research=RESEARCH):
        root = project(table, research)
        return judge.check_case_quotes(judge.read_case_table(table), root)

    def test_good(self):
        self.assertEqual(self.check(), [])

    def test_quote_not_in_case(self):
        probs = self.check(TABLE.replace('"제 지도 경험과 이었습니다"', '"제 지도 경험을 살렸습니다"'))
        self.assertEqual(len(probs), 1)
        self.assertIn("C2", probs[0])
        self.assertIn("K1", probs[0])

    def test_quote_from_other_case_section_fails(self):
        # K2 칸에 K1 절에만 있는 문장 → 같은 파일이어도 절이 달라 실패
        probs = self.check(TABLE.replace('"토양 연구에 관심을 밝혔습니다"', '"하천 생태 연구를 이름으로 들고"'))
        self.assertEqual(len(probs), 1)

    def test_missing_file_or_heading(self):
        self.assertTrue(self.check(TABLE.replace("research.md#사례 K2 (합격)", "nofile.md")))
        self.assertTrue(self.check(TABLE.replace("#사례 K2 (합격)", "#없는 제목")))

    def test_rejection_reason_quote_checked(self):
        probs = self.check(TABLE.replace("다른 지원서를 베낀 문단이 있어 탈락", "표절로 탈락"))
        self.assertEqual(len(probs), 1)
        self.assertIn("탈락 이유", probs[0])

    def test_whole_file_location(self):
        t = TABLE.replace("research.md#사례 K3 (탈락)", "research.md")
        self.assertEqual(self.check(t), [])


class Roles(unittest.TestCase):
    def test_roles_from_table(self):
        roles = judge.case_roles(judge.read_case_table(TABLE))
        self.assertEqual(roles, {"C1": ["필수"], "C2": ["탁월"], "C3": ["금지"], "C4": ["필수"]})

    def test_untiered_positive(self):
        # 구분 근거가 없는 긍정 사례: 필수에는 들어가고, 그 사례에 있는 요소는 "상위에만"이라고 할 수 없다
        cases = [{"구분": "상위", "있음": {"C1", "C2"}, "탈락 이유": set()},
                 {"구분": "긍정", "있음": {"C1", "C2"}, "탈락 이유": set()},
                 {"구분": "부정", "있음": set(), "탈락 이유": set()}]
        r = judge.classify_roles(cases, ["C1", "C2"])
        self.assertEqual(r["C1"], ["필수"])
        cases[1]["있음"] = {"C1"}
        self.assertEqual(judge.classify_roles(cases, ["C1", "C2"])["C2"], ["탁월"])


SPEC_ROWS = """## 4 판정 기준
| ID | 기준 원문 | 출처 (S·A~D) | 역할 (도구 계산: 필수·탁월·금지 / 미분류) | 판정자가 보는 곳 | 관찰 표시 | 표시의 출처 |
|---|---|---|---|---|---|---|
| C1 | 적합성 | S1·B | 도구 계산 대기 | 연구실 문단 | 표시 | S1 |
| C2 | 연결 | S1·B | <도구 계산 대기> | 전체 | 표시 없음 | — |
| C3 | 표절 | S1·B | 탁월 | 전체 | 표시 없음 | — |
| C5 | 분량 | S1·B | 도구 계산 대기 | 전체 | 표시 없음 | — |
"""


class FillSpec(unittest.TestCase):
    def test_fills_only_waiting_cells(self):
        roles = {"C1": ["필수"], "C2": ["탁월"], "C3": ["금지"], "C4": ["필수"]}
        text, rep = judge.fill_spec_roles(SPEC_ROWS, roles)
        self.assertIn("| C1 | 적합성 | S1·B | 필수 |", text)
        self.assertIn("| C2 | 연결 | S1·B | 탁월 |", text)
        self.assertIn("| C3 | 표절 | S1·B | 탁월 |", text)              # 이미 채운 칸은 그대로
        self.assertEqual(rep["채움"], ["C1", "C2"])
        self.assertEqual(rep["다름"], [{"기준": "C3", "정의서": "탁월", "도구": "금지"}])
        self.assertEqual(rep["사례 표에 없음"], ["C5"])
        self.assertEqual(rep["정의서에 없음"], ["C4"])


class Cli(unittest.TestCase):
    def run_cli(self, root):
        return subprocess.run([sys.executable, str(JUDGE), "cases", str(root)], capture_output=True, text=True,
                              timeout=30)

    def test_writes_roles_when_quotes_pass(self):
        root = project()
        p = self.run_cli(root)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads((root / "design" / "agents" / "case-roles.json").read_text(encoding="utf-8"))
        self.assertEqual(out["역할"]["C2"], ["탁월"])
        self.assertEqual(out["사례 수"], {"상위": 1, "보통": 1, "긍정": 0, "부정": 1})
        self.assertEqual(len(out["사례 표 해시"]), 64)
        self.assertIn("C2", p.stdout)

    def test_fills_spec_when_present(self):
        root = project()
        spec = root / "design" / "agents" / "arbiter.md"
        spec.write_text("# 정의서\n" + SPEC_ROWS, encoding="utf-8")
        p = self.run_cli(root)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("| C1 | 적합성 | S1·B | 필수 |", spec.read_text(encoding="utf-8"))
        out = json.loads((root / "design" / "agents" / "case-roles.json").read_text(encoding="utf-8"))
        self.assertEqual(out["정의서 역할 칸"]["채움"], ["C1", "C2"])
        self.assertIn("다름", p.stdout)

    def test_no_roles_when_quotes_fail(self):
        root = project(TABLE.replace('"제 지도 경험과 이었습니다"', '"지어낸 인용"'))
        p = self.run_cli(root)
        self.assertEqual(p.returncode, 1)
        self.assertIn("L7", p.stdout)
        self.assertFalse((root / "design" / "agents" / "case-roles.json").exists())

    def test_format_error_exit_1(self):
        root = project(TABLE.replace("| K2 | 보통 |", "| K2 | 합격 |"))
        p = self.run_cli(root)
        self.assertEqual(p.returncode, 1)
        self.assertIn("형식", p.stdout)


if __name__ == "__main__":
    unittest.main()

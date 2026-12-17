"""공용 판정 도구 bin/judge.py — L2 검증 코드 ↔ 측정 명세, L3 공용 망가진 입력 (v0.4.0, grader §4 M1~M4, R1).

검증 코드 관례 (grader R1):
- 테스트 파일마다 `측정 명세 ID: A2-1` 줄, 통과값 상수 줄에 `통과값 A2-1` (같은 줄에 숫자)
- `design/verify/RUN` 한 줄 = 전체 실행 명령 (프로젝트 폴더에서)
- 환경 변수 DESIGN_GATE_TARGET(결과물 경로)·DESIGN_GATE_RESULTS(결과 파일 경로)를 따른다
L2: 명세 밖 ID 없음, 코드로 재는 명세 ID마다 테스트, 상수 숫자 = BRIEF 통과값 숫자, verify.json 통과값도 같음, RUN 있음
L3: 망가진 입력(빈 입력·무작위 문자·형식 깨짐·비교 대상 복사, grader §2-4)마다 실행 → 모든 ID가 통과하거나, 결과가 없거나
    ID가 빠지면 실패. ID 하나가 통과한 것은 목록으로만 (엄격성 판단은 design-critic, M4)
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

BRIEF = """# BRIEF
판정자 유형: 판정자 에이전트

### ② 성공 기준
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
| A1-1 | 핵심 기준 | C2 | 실천 계획 | 판정자 에이전트 쌍 판정 | 비교 대상보다 위 | G2-a | 3 |
| A2-1 | 신뢰도 | 제약: 대조 | | 연구실 이름 언급 | 1건 이상 | 원자료 | 4 |
| A4-2 | 최저선 | 관문: 공고 | | 글자 수 | 200자 이하 | 공고 | 1 |

### 측정 명세 (A1·A2·A4 지표마다)
| ID | 어떻게 | 도구 | 조건 | 누가 | 어디서 | 결과물 성격 | 허용 실패율·반복 | 미검증 시(A~D) | 담당 슬라이스 |
|---|---|---|---|---|---|---|---|---|---|
| A1-1 | 쌍 판정 | judge.py | | grader | | | | | |
| A2-1 | 문자열 찾기 | py | | grader | 로컬 | | | | |
| A4-2 | 글자 수 | py | | grader | 로컬 | | | | |
"""

RUN_ALL = r'''
import json, os, sys
target = os.environ.get("DESIGN_GATE_TARGET", "output/sop.md")
out = os.environ.get("DESIGN_GATE_RESULTS", "design/results/verify.json")
MIN_LAB = 1      # 통과값 A2-1
MAX_LEN = 200    # 통과값 A4-2
MODE = "{mode}"
try:
    text = open(target, encoding="utf-8").read()
except Exception as e:
    res = [{{"ID": i, "판정": "측정 불가", "측정값": None, "통과값": v, "실행 환경": "로컬", "로그": str(e)}}
           for i, v in (("A2-1", MIN_LAB), ("A4-2", MAX_LEN))]
else:
    n = text.count("연구실")
    a2 = "통과" if (n >= MIN_LAB or MODE == "weak") else "실패"
    a4 = "통과" if len(text) <= MAX_LEN else "실패"
    res = [{{"ID": "A2-1", "판정": a2, "측정값": n, "통과값": MIN_LAB, "실행 환경": "로컬", "로그": "x"}},
           {{"ID": "A4-2", "판정": a4, "측정값": len(text), "통과값": MAX_LEN, "실행 환경": "로컬", "로그": "x"}}]
    if MODE == "drop":
        res = res[:1]
if MODE != "crash":
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump({{"결과": res}}, open(out, "w", encoding="utf-8"), ensure_ascii=False)
'''


def project(mode="good", files=None, run=True):
    root = Path(tempfile.mkdtemp(prefix="jv-"))
    (root / "design" / "verify").mkdir(parents=True)
    (root / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (root / "output").mkdir()
    (root / "output" / "sop.md").write_text("귀 연구실의 하천 생태 연구를 읽었습니다.", encoding="utf-8")
    v = root / "design" / "verify"
    (v / "run_all.py").write_text(RUN_ALL.format(mode=mode), encoding="utf-8")
    default = {
        "test_a2.py": "# 측정 명세 ID: A2-1\n# 연구실 이름 언급 — run_all.py에서 판정\n",
        "test_a4.py": "# 측정 명세 ID: A4-2\n",
    }
    for name, body in (default if files is None else files).items():
        (v / name).write_text(body, encoding="utf-8")
    if run:
        (v / "RUN").write_text(f"{sys.executable} design/verify/run_all.py\n", encoding="utf-8")
    return root


class L2(unittest.TestCase):
    def probs(self, root):
        return judge.check_verify_code(root)["문제"]

    def test_good(self):
        root = project()
        r = judge.check_verify_code(root)
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertEqual(r["코드로 재는 ID"], ["A2-1", "A4-2"])

    def test_id_outside_spec(self):
        root = project()
        (root / "design" / "verify" / "test_x.py").write_text("# 측정 명세 ID: A9-1\n", encoding="utf-8")
        self.assertTrue(any("A9-1" in p and "명세에 없는" in p for p in self.probs(root)))

    def test_spec_id_without_test(self):
        root = project(files={"test_a2.py": "# 측정 명세 ID: A2-1\n"})
        self.assertTrue(any("A4-2" in p and "테스트 없는" in p for p in self.probs(root)))

    def test_constant_mismatch(self):
        root = project()
        f = root / "design" / "verify" / "run_all.py"
        f.write_text(f.read_text(encoding="utf-8").replace("MAX_LEN = 200", "MAX_LEN = 250"), encoding="utf-8")
        self.assertTrue(any("A4-2" in p and "통과값" in p for p in self.probs(root)))

    def test_constant_missing(self):
        root = project()
        f = root / "design" / "verify" / "run_all.py"
        f.write_text(f.read_text(encoding="utf-8").replace("# 통과값 A4-2", ""), encoding="utf-8")
        self.assertTrue(any("A4-2" in p and "상수" in p for p in self.probs(root)))

    def test_verify_json_pass_value(self):
        root = project()
        res = root / "design" / "results"
        res.mkdir(parents=True)
        (res / "verify.json").write_text(json.dumps({"결과": [
            {"ID": "A4-2", "판정": "통과", "측정값": 10, "통과값": 300, "실행 환경": "로컬", "로그": "x"}]}), encoding="utf-8")
        self.assertTrue(any("verify.json" in p and "A4-2" in p for p in self.probs(root)))

    def test_test_for_judge_measured_id(self):
        root = project()
        (root / "design" / "verify" / "test_a1.py").write_text("# 측정 명세 ID: A1-1\n", encoding="utf-8")
        self.assertTrue(any("A1-1" in p and "판정자 에이전트" in p for p in self.probs(root)))

    def test_run_file_required(self):
        self.assertTrue(any("RUN" in p for p in self.probs(project(run=False))))

    def test_main_measured_row_exempt(self):
        """v0.5.2: 측정 명세 '누가 = 메인'(예: 달력으로 재는 완성 날짜)은 검증 코드 파일·통과값 상수를 요구하지 않는다."""
        root = project()
        b = root / "design" / "BRIEF.md"
        text = b.read_text(encoding="utf-8")
        text = text.replace("| A4-2 | 최저선 | 관문: 공고 | | 글자 수 | 200자 이하 | 공고 | 1 |",
                            "| A4-2 | 최저선 | 관문: 공고 | | 글자 수 | 200자 이하 | 공고 | 1 |\n"
                            "| A4-3 | 충분선 | 제약: 자체 일정 | | 완성 시점 | 다음 주(~2026-11-28) | 사용자 | |")
        text = text.replace("| A4-2 | 글자 수 | py | | grader | 로컬 | | | | |",
                            "| A4-2 | 글자 수 | py | | grader | 로컬 | | | | |\n| A4-3 | 완성 날짜 | 달력 | | 메인 | | | | | |")
        b.write_text(text, encoding="utf-8")
        r = judge.check_verify_code(root)
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertNotIn("A4-3", r["코드로 재는 ID"])

    def test_date_pass_value_not_negative(self):
        """v0.5.2: '2026-11-28'의 '-'를 음수 부호로 읽지 않는다 (명세와 코드 상수가 같은 숫자가 되게)."""
        self.assertEqual(judge._numbers("다음 주(~2026-11-28)"), [11.0, 28.0, 2026.0])
        self.assertEqual(judge._numbers("2026-11-28"), judge._code_numbers("DUE = '2026-11-28'  # 통과값 A4-3", "A4-3"))
        self.assertEqual(judge._numbers("-0.5 이상"), [-0.5])


class L3(unittest.TestCase):
    def check(self, root, **kw):
        return judge.check_broken_inputs(root, ext=".md", **kw)

    def test_good_suite_rejects_broken_inputs(self):
        root = project()
        r = self.check(root)
        self.assertEqual(r["문제"], [], r["문제"])
        self.assertEqual(sorted(r["입력"]), ["무작위 문자", "빈 입력", "형식 깨짐"])
        self.assertEqual(r["입력"]["빈 입력"]["A2-1"], "실패")
        self.assertIn("A4-2", r["망가진 입력에서 통과한 ID"]["빈 입력"])     # 길이 검사는 빈 입력에서 통과 — 목록만

    def test_weak_suite_fails(self):
        root = project(mode="weak")
        r = self.check(root)
        self.assertTrue(any("빈 입력" in p and "모든 ID" in p for p in r["문제"]), r["문제"])

    def test_comparator_copy(self):
        root = project(mode="good")
        comp = root / "comp.md"
        comp.write_text("귀 연구실 비교 원고입니다.", encoding="utf-8")
        r = self.check(root, comparator=comp)
        self.assertIn("비교 대상 복사", r["입력"])
        self.assertTrue(any("비교 대상 복사" in p for p in r["문제"]))       # 비교 원고 그대로면 다 통과 → 잡아야 함

    def test_crash_or_missing_id(self):
        r = self.check(project(mode="crash"))
        self.assertTrue(any("결과" in p and "만들지 못함" in p for p in r["문제"]))
        r = self.check(project(mode="drop"))
        self.assertTrue(any("A4-2" in p and "빠짐" in p for p in r["문제"]))

    def test_does_not_touch_real_results(self):
        root = project()
        self.check(root)
        self.assertFalse((root / "design" / "results" / "verify.json").exists())


class Cli(unittest.TestCase):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, str(JUDGE), *map(str, a)], capture_output=True, text=True, timeout=120)

    def test_cli(self):
        root = project()
        p = self.run_cli("verify-check", root)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L2 통과", p.stdout)
        p = self.run_cli("broken-check", root, "--ext", ".md")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L3 통과", p.stdout)
        self.assertTrue((root / "design" / "results" / "broken-check.json").exists())
        root = project(mode="weak")
        p = self.run_cli("broken-check", root, "--ext", ".md")
        self.assertEqual(p.returncode, 1)
        self.assertIn("L3 실패", p.stdout)


if __name__ == "__main__":
    unittest.main()

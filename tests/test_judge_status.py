"""공용 판정 도구 bin/judge.py — 기준별 상태 표·평가하지 않은 차원 (v0.4.0, R2 §8-1~8-4, W1·W2).

- 채점 전: design/verify/ 해시가 착수 승인 기록(원장)과 같은가 — 다르면 채점하지 않는다 (unlock 승인 파일은 예외)
- 성공 기준 행마다 판정 출처: 측정(검증 코드 결과 verify.json) / 대리 판정(Q4 result.json) / 없음 → 상태
  검증 코드: 모두 통과 → 충족 (측정 명세 "어디서"와 실행 환경이 다르면 부분 충족), 실패 → 미충족, 측정 불가 → 미검증
  대리 판정: R2 §8-2 표 (최대 부분 충족)
- 평가하지 않은 차원: 재지 않은 정의서 기준 + 동반 자료 제외로 순위 판정에서 못 본 기준 + 정의서 빈칸 + 민감 시험 불가·일부만
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

from test_guards import ROOT, make_project
from test_guards import tearDownModule  # noqa: F401
from test_judge_full import SPEC

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
sys.path.insert(0, str(ROOT / "hooks"))
import ledger  # noqa: E402
import old_ledger  # noqa: E402

JUDGE = ROOT / "bin" / "judge.py"

BRIEF = """# BRIEF v1 — 시험
등급: L2 + 품질 강조 · 근거: x

### ② 성공 기준 (판정자 정의서에서만 — 기준 표 규칙 P2)
| ID | 칸 | 정의서 기준 ID | 기준 이름 (원문 그대로) | 지표 | 통과값 | 비교 대상 / 출처 | 객관성 단계 |
|---|---|---|---|---|---|---|---|
| A1-1 | 핵심 기준 (최고선) | C2 | 실천 계획 | 판정자 에이전트 쌍 판정 | 비교 대상보다 위 | G2-a 4편 | 3 |
| A2-1 | 신뢰도 | | | 원자료와 다른 수치 | 0건 | 원자료 대조 | 4 |
| A3-1 | 외부 증거 | | | 실제 판정 | 합격 | 3/15 | |
| A4-1 | 최저선 | C1 | 연구실과의 적합성 | 연구실 이름 언급 | 1건 이상 | 출처 S1 | 4 |
| A4-2 | 충분선 | | | 분량 | 1쪽 | 출처 공고 | 1 |

### 측정 명세 (A1·A2·A4 지표마다)
| ID | 어떻게 | 도구 | 조건 | 누가 | 어디서 | 결과물 성격 | 허용 실패율·반복 | 미검증 시(A~D) | 담당 슬라이스 |
|---|---|---|---|---|---|---|---|---|---|
| A2-1 | 대조 | py | | grader | 로컬 | | | | |
| A4-2 | 쪽 수 | pdf | | grader | 제출 PDF | | | | |
"""

FIXED_SPEC = SPEC.replace("| C3 | 표절 | S1·B | 금지 | 전체 |", "| C3 | 성적 | S1·B | 필수 | 성적증명서 |") + """
## 8 빈칸 목록
| 칸 — 항목 | 찾아본 곳 | 이 빈칸이 판정에 주는 영향 |
|---|---|---|
| 5 — 판정 경향 | 연구실 누리집, 공고 | 감점 경향을 반영하지 못함 |
"""

VERIFY = {"결과": [
    {"ID": "A2-1", "판정": "통과", "측정값": 0, "통과값": 0, "실행 환경": "로컬", "로그": "design/results/a2.log"},
    {"ID": "A4-1", "판정": "통과", "측정값": 2, "통과값": 1, "실행 환경": "로컬", "로그": "design/results/a4.log"},
    {"ID": "A4-2", "판정": "통과", "측정값": 1, "통과값": 1, "실행 환경": "HTML 미리보기", "로그": "design/results/p.log"},
]}


def setup(verify=VERIFY, q4=None):
    p = make_project("build")
    (p / "design" / "BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (p / "design" / "verify" / "arbiter.md").write_text(FIXED_SPEC, encoding="utf-8")
    old_ledger.append(p, {"kind": "approve", "card": "kickoff", "verify": ledger.verify_hashes(p)})
    res = p / "design" / "results"
    res.mkdir(parents=True, exist_ok=True)
    (res / "verify.json").write_text(json.dumps(verify, ensure_ascii=False), encoding="utf-8")
    q4dir, q1dir, full = res / "judgments" / "q4", res / "q1" / "r1", res / "judgments" / "full"
    for d in (q4dir, q1dir, full):
        d.mkdir(parents=True)
    (q4dir / "result.json").write_text(json.dumps(q4 or {
        "신뢰 상태": "민감만 확인", "기준별": {"C2": {"상태": "통과", "p": 0.004}}, "전체 선호": None,
        "한계": ["같은 계열 모델 — p값은 실제보다 낙관적", "판정자 일치 미검증"]}, ensure_ascii=False), encoding="utf-8")
    (q1dir / "plan.json").write_text(json.dumps({"항목": [
        {"용도": "민감", "질문": "기준", "기준": "C1", "후보": ["o", "v"], "원본": "o", "변형": "채우기"},
        {"용도": "민감", "질문": "기준", "기준": "C2", "후보": ["o2", "v2"], "원본": "o2", "변형": "제거"}]},
        ensure_ascii=False), encoding="utf-8")
    (q1dir / "result.json").write_text(json.dumps({"민감 시험 불가": ["C3"]}, ensure_ascii=False), encoding="utf-8")
    (full / "plan.json").write_text(json.dumps({"종류": "전체", "동반 자료": ["성적증명서"]}, ensure_ascii=False),
                                    encoding="utf-8")
    return p, {"q4": q4dir / "result.json", "q1": q1dir / "result.json", "full": full}


def status(p, paths, **kw):
    return judge.status_table(p, q4_result=paths["q4"], q1_result=paths["q1"], full_dir=paths["full"], **kw)


class Rows(unittest.TestCase):
    def test_states(self):
        p, paths = setup()
        r = status(p, paths)
        st = {row["ID"]: row for row in r["기준별"]}
        self.assertEqual(st["A1-1"]["상태"], "부분 충족")
        self.assertEqual(st["A1-1"]["판정 출처"], "대리 판정")
        self.assertIn("판정자 일치 미검증", st["A1-1"]["표시"])
        self.assertEqual((st["A2-1"]["상태"], st["A2-1"]["판정 출처"]), ("충족", "측정"))
        self.assertEqual(st["A3-1"]["상태"], "미검증")
        self.assertEqual(st["A4-1"]["상태"], "충족")
        self.assertEqual(st["A4-2"]["상태"], "부분 충족")
        self.assertIn("제출 PDF", st["A4-2"]["표시"])
        self.assertEqual(r["요약"], "성공 기준 5개 중 충족 2, 부분 충족 2, 미충족 0, 미검증 1")
        self.assertTrue((p / "design" / "results" / "status.json").exists())

    def test_code_result_aggregation(self):
        v = {"결과": VERIFY["결과"] + [{"ID": "A2-1", "판정": "실패", "측정값": 2, "통과값": 0, "실행 환경": "로컬",
                                       "로그": "x"}]}
        p, paths = setup(verify=v)
        st = {row["ID"]: row for row in status(p, paths)["기준별"]}
        self.assertEqual(st["A2-1"]["상태"], "미충족")
        v = {"결과": [dict(VERIFY["결과"][0], 판정="측정 불가")]}
        p, paths = setup(verify=v)
        st = {row["ID"]: row for row in status(p, paths)["기준별"]}
        self.assertEqual(st["A2-1"]["상태"], "미검증")
        self.assertEqual(st["A4-1"]["상태"], "미검증")      # 결과 없음

    def test_code_result_is_final_over_judge(self):
        v = {"결과": VERIFY["결과"] + [{"ID": "A1-1", "판정": "실패", "측정값": 0, "통과값": 1, "실행 환경": "로컬",
                                       "로그": "x"}]}
        p, paths = setup(verify=v)
        st = {row["ID"]: row for row in status(p, paths)["기준별"]}
        self.assertEqual((st["A1-1"]["상태"], st["A1-1"]["판정 출처"]), ("미충족", "측정"))

    def test_judge_states(self):
        for q4, want in [({"신뢰 상태": "보정됨", "기준별": {"C2": {"상태": "통과"}}, "전체 선호": {"상태": "미통과"}},
                          "미충족"),
                         ({"신뢰 상태": "민감만 확인", "기준별": {"C2": {"상태": "판정 불가"}}}, "미검증"),
                         ({"신뢰 상태": "사용 불가"}, "미검증")]:
            p, paths = setup(q4=q4)
            st = {row["ID"]: row for row in status(p, paths)["기준별"]}
            self.assertEqual(st["A1-1"]["상태"], want, q4)

    def test_never_satisfied_by_judge(self):
        p, paths = setup(q4={"신뢰 상태": "보정됨", "기준별": {"C2": {"상태": "통과"}}, "전체 선호": {"상태": "통과"}})
        st = {row["ID"]: row for row in status(p, paths)["기준별"]}
        self.assertEqual(st["A1-1"]["상태"], "부분 충족")

    def test_bad_verify_format(self):
        p, paths = setup(verify={"결과": [{"ID": "A2-1", "판정": "에러"}]})
        with self.assertRaises(ValueError):
            status(p, paths)

    def test_unknown_verify_id_reported(self):
        v = {"결과": VERIFY["결과"] + [{"ID": "A9-1", "판정": "통과", "측정값": 1, "통과값": 1, "실행 환경": "로컬",
                                       "로그": "x"}]}
        p, paths = setup(verify=v)
        self.assertEqual(status(p, paths)["성공 기준 표에 없는 검증 결과"], ["A9-1"])


class Unevaluated(unittest.TestCase):
    def test_list(self):
        p, paths = setup()
        items = status(p, paths)["평가하지 않은 차원"]
        got = {(i["종류"], i["항목"]) for i in items}
        self.assertIn(("재지 않은 정의서 기준", "C3 성적"), got)
        self.assertIn(("동반 자료 제외로 순위 판정에서 못 본 기준", "C3 성적"), got)
        self.assertIn(("정의서 빈칸", "5칸 판정 경향 (찾지 못함)"), got)
        self.assertIn(("정의서 빈칸", "5 — 판정 경향"), got)
        self.assertIn(("민감 시험 불가", "C3"), got)
        self.assertIn(("민감 시험 일부만 (채우기 변형만)", "C1"), got)
        self.assertNotIn(("재지 않은 정의서 기준", "C1 연구실과의 적합성"), got)

    def test_unverified_row_criterion_listed(self):
        p, paths = setup(q4={"신뢰 상태": "사용 불가"})
        got = {(i["종류"], i["항목"]) for i in status(p, paths)["평가하지 않은 차원"]}
        self.assertIn(("재지 않은 정의서 기준", "C2 실천 계획"), got)


class Fixed(unittest.TestCase):
    def test_changed_verify_refused(self):
        p, paths = setup()
        (p / "design" / "verify" / "test_a1.py").write_text("# 바꿈\n", encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            status(p, paths)
        self.assertIn("test_a1.py", str(cm.exception))

    def test_unlocked_change_allowed(self):
        p, paths = setup()
        (p / "design" / "verify" / "test_a1.py").write_text("# 바꿈\n", encoding="utf-8")
        old_ledger.append(p, {"kind": "approve", "card": "unlock", "targets": ["design/verify/test_a1.py"], "reason": "r"})
        self.assertEqual(status(p, paths)["고정 확인"], "착수 고정본과 같음 (unlock 승인 1개 제외)")

    def test_no_kickoff_refused(self):
        p, paths = setup()
        (p / "design" / ".gate" / "ledger.jsonl").unlink()
        with self.assertRaises(ValueError):
            status(p, paths)


class Cli(unittest.TestCase):
    def test_cli(self):
        p, paths = setup()
        r = subprocess.run([sys.executable, str(JUDGE), "status", str(p), "--q4", str(paths["q4"]),
                            "--q1", str(paths["q1"]), "--full", str(paths["full"])],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("성공 기준 5개 중 충족 2", r.stdout)
        self.assertIn("| A4-2 |", r.stdout)
        self.assertIn("평가하지 않은 차원:", r.stdout)

    def test_cli_refuses_changed_verify(self):
        p, paths = setup()
        (p / "design" / "verify" / "test_a1.py").write_text("# 바꿈\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(JUDGE), "status", str(p)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 1)
        self.assertIn("채점하지 않음", r.stdout)


if __name__ == "__main__":
    unittest.main()

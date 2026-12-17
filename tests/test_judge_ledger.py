"""공용 판정 도구 bin/judge.py — 약점 장부와 L9 (v0.4.0, P5 AC1~AC5).

- weaknesses <프로젝트> <전체 판정 폴더…>: P4 result.json → design/weaknesses.md 왼쪽 칸 (도구만 씀). 같은 판정은 다시 넣지 않음.
  같은 약점(연결 같고 인용 겹침: 한쪽이 다른 쪽을 포함하거나 같은 문장) → 같은 W-ID에 "다시 나옴". 고친 약점이 다시 나오면
  결과물 처리를 "고침 → 다시 나옴"으로 바꿈. 기준 안 약점은 기준 처리를 "① 기준 ID"로 채움.
- ledger-check <프로젝트> [--done] (L9): 왼쪽 칸 ↔ 반영한 판정 재생, 반영 안 된 전체 판정, 오른쪽 칸 값·이유 범주·정할 수 있는 사람,
  --done이면 빈 처리·풀리지 않은 "다시 나옴" 금지 ("사용자 결정 대기"는 사용자만 정할 행에서만 허용)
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


def group(link, kind, quotes, sev="순위를 낮춤", sure="낮음", num="P4-1"):
    return {"번호": num, "연결": link, "종류": kind, "단계": 2, "출처": "결과물", "심각도": sev, "확신": sure,
            "인용": quotes}


def project():
    root = Path(tempfile.mkdtemp(prefix="jw-"))
    (root / "design" / "results" / "judgments").mkdir(parents=True)
    (root / "design" / "BRIEF.md").write_text("# BRIEF\n", encoding="utf-8")
    return root


def add_run(root, name, groups, mode="피드백"):
    d = root / "design" / "results" / "judgments" / name
    d.mkdir(parents=True)
    (d / "plan.json").write_text(json.dumps({"종류": "전체", "모드": mode}, ensure_ascii=False), encoding="utf-8")
    (d / "result.json").write_text(json.dumps({"모드": mode, "약점": groups}, ensure_ascii=False), encoding="utf-8")
    return d


W_IN = group("C2", "기준 안", ["열심히 하겠습니다."], num="P4-1")
W_OUT = group("3칸", "기준 밖", ["저는 통계학에서 최고 성적을 받았습니다."], sev="탈락 사유 가능", sure="확정", num="P4-2")
W_DEF = group("정의서 밖", "정의서 밖", ["문장이 길다"], sev="영향 작음", num="P4-3")


def ledger_rows(root):
    return {r["W-ID"]: r for r in judge.read_ledger((root / "design" / "weaknesses.md").read_text(encoding="utf-8"))["행"]}


def set_right(root, wid, **cells):
    p = root / "design" / "weaknesses.md"
    led = judge.read_ledger(p.read_text(encoding="utf-8"))
    for r in led["행"]:
        if r["W-ID"] == wid:
            r.update(cells)
    p.write_text(judge.write_ledger(led), encoding="utf-8")


class Update(unittest.TestCase):
    def test_creates_rows(self):
        root = project()
        r1 = add_run(root, "fb1", [W_IN, W_OUT])
        rep = judge.update_ledger(root, [r1])
        self.assertEqual(rep["새 약점"], 2)
        rows = ledger_rows(root)
        self.assertEqual(list(rows), ["W1", "W2"])
        self.assertEqual(rows["W1"]["기준 처리"], "① C2")          # 기준 안 → 자동 ①
        self.assertEqual(rows["W2"]["기준 처리"], "")
        self.assertEqual(rows["W1"]["나온 판정 (실행 ID)"], "design/results/judgments/fb1 (P4-1)")
        self.assertEqual(rows["W2"]["확신 (확정/낮음)"], "확정")

    def test_same_run_not_added_twice(self):
        root = project()
        r1 = add_run(root, "fb1", [W_IN])
        judge.update_ledger(root, [r1])
        rep = judge.update_ledger(root, [r1])
        self.assertEqual(rep["건너뜀"], ["design/results/judgments/fb1"])
        self.assertEqual(len(ledger_rows(root)), 1)

    def test_reappears_and_fixed_is_reopened(self):
        root = project()
        judge.update_ledger(root, [add_run(root, "fb1", [W_IN, W_OUT])])
        set_right(root, "W1", **{"결과물 처리": "고침 (v2)", "정한 사람": "메인"})
        set_right(root, "W2", **{"결과물 처리": "안 고침", "기준 처리": "③ 나중", "이유 범주": "사용자 결정",
                                 "이유": "\"그대로 둬\"", "정한 사람": "사용자"})
        again = group("C2", "기준 안", ["저는 열심히 하겠습니다. 끝까지"], sev="탈락 사유 가능", sure="확정")
        new = group("2칸", "기준 밖", ["다른 문장입니다."])
        rep = judge.update_ledger(root, [add_run(root, "final", [again, new], mode="완료")])
        self.assertEqual((rep["새 약점"], rep["다시 나옴"]), (1, 1))
        rows = ledger_rows(root)
        self.assertIn("다시 나옴: design/results/judgments/final (P4-1)", rows["W1"]["나온 판정 (실행 ID)"])
        self.assertEqual(rows["W1"]["결과물 처리"], "고침 → 다시 나옴 (design/results/judgments/final)")
        self.assertEqual(rows["W1"]["심각도"], "탈락 사유 가능")          # 더 높은 쪽
        self.assertEqual(rows["W1"]["확신 (확정/낮음)"], "확정")
        self.assertEqual(rows["W2"]["이유"], "\"그대로 둬\"")               # 오른쪽 칸 보존
        self.assertEqual(rows["W3"]["연결 칸·기준"], "2칸")

    def test_different_link_is_new(self):
        root = project()
        judge.update_ledger(root, [add_run(root, "fb1", [W_IN])])
        judge.update_ledger(root, [add_run(root, "fb2", [group("3칸", "기준 밖", ["열심히 하겠습니다."])])])
        self.assertEqual(len(ledger_rows(root)), 2)

    def test_refuses_non_full_run(self):
        root = project()
        d = root / "design" / "results" / "judgments" / "q4"
        d.mkdir()
        (d / "plan.json").write_text(json.dumps({"항목": []}), encoding="utf-8")
        with self.assertRaises(ValueError):
            judge.update_ledger(root, [d])


class Check(unittest.TestCase):
    def base(self):
        root = project()
        judge.update_ledger(root, [add_run(root, "fb1", [W_IN, W_OUT, W_DEF])])
        return root

    def probs(self, root, done=False):
        return judge.check_ledger(root, done=done)["문제"]

    def test_fresh_ledger_ok_during_build(self):
        self.assertEqual(self.probs(self.base()), [])

    def test_tampered_left_column(self):
        root = self.base()
        set_right(root, "W2", 심각도="영향 작음")
        self.assertTrue(any("W2" in p and "심각도" in p for p in self.probs(root)))

    def test_deleted_row(self):
        root = self.base()
        p = root / "design" / "weaknesses.md"
        led = judge.read_ledger(p.read_text(encoding="utf-8"))
        led["행"] = [r for r in led["행"] if r["W-ID"] != "W2"]
        p.write_text(judge.write_ledger(led), encoding="utf-8")
        self.assertTrue(any("W2" in x for x in self.probs(root)))

    def test_unlisted_full_run(self):
        root = self.base()
        add_run(root, "fb2", [W_IN])
        self.assertTrue(any("fb2" in x for x in self.probs(root)))

    def test_detection_test_runs_ignored(self):
        root = self.base()
        t = root / "design" / "results" / "p4test"
        t.mkdir()
        (t / "test.json").write_text("{}", encoding="utf-8")
        d = t / "det-1"
        d.mkdir()
        (d / "plan.json").write_text(json.dumps({"종류": "전체", "모드": "완료"}), encoding="utf-8")
        (d / "result.json").write_text(json.dumps({"약점": [W_IN]}), encoding="utf-8")
        self.assertEqual(self.probs(root), [])

    def test_values(self):
        cases = [("W1", {"결과물 처리": "나중에"}, "결과물 처리"),
                 ("W1", {"기준 처리": "④ 채택 안 함"}, "기준 안"),
                 ("W1", {"기준 처리": "① C3"}, "기준 안"),
                 ("W2", {"기준 처리": "① C2"}, "기준 밖"),
                 ("W3", {"기준 처리": "⑤"}, "기준 처리"),
                 ("W3", {"결과물 처리": "안 고침", "정한 사람": "메인"}, "이유 범주")]
        for wid, cells, needle in cases:
            root = self.base()
            set_right(root, wid, **cells)
            self.assertTrue(any(wid in p and needle in p for p in self.probs(root)), (cells, self.probs(root)))

    def test_reason_categories(self):
        def with_reason(wid, cat, why, who="메인", **more):
            root = self.base()
            set_right(root, wid, **{"결과물 처리": "안 고침", "이유 범주": cat, "이유": why, "정한 사람": who, **more})
            return self.probs(root)
        self.assertEqual(with_reason("W3", "판정자와 무관", "길이 취향"), [])
        self.assertTrue(with_reason("W1", "판정자와 무관", "x"))                     # C2 연결이라 못 씀
        self.assertEqual(with_reason("W1", "재현 안 됨", "한 번만 나옴"), [])
        self.assertTrue(with_reason("W1", "판정자 에이전트의 오독", "문맥상 괜찮음"))   # 앞뒤 문맥 인용 없음
        self.assertEqual(with_reason("W1", "판정자 에이전트의 오독", "앞 문장 \"매주 실험을 정리했다\"와 이어 읽으면 구체적"), [])
        self.assertTrue(with_reason("W1", "사실 대조로 확인됨", "A2-1"))               # verify.json 없음
        self.assertTrue(with_reason("W1", "다른 목표와 충돌", "분량이 늘어남"))         # ID 없음
        self.assertEqual(with_reason("W1", "다른 목표와 충돌", "A4-2 분량 1쪽과 충돌"), [])
        self.assertTrue(with_reason("W1", "사용자 결정", "\"둬\"", who="메인"))
        self.assertTrue(with_reason("W1", "정한 대로", "x"))                        # 모르는 범주

    def test_fact_check_category(self):
        root = self.base()
        (root / "design" / "results" / "verify.json").write_text(json.dumps({"결과": [
            {"ID": "A2-1", "판정": "통과", "측정값": 0, "통과값": 0, "실행 환경": "로컬", "로그": "x"}]}), encoding="utf-8")
        set_right(root, "W1", **{"결과물 처리": "안 고침", "이유 범주": "사실 대조로 확인됨", "이유": "A2-1 원자료 대조 통과",
                                 "정한 사람": "메인"})
        self.assertEqual(self.probs(root), [])

    def test_not_reproduced_needs_low_and_no_reappear(self):
        root = self.base()
        set_right(root, "W2", **{"결과물 처리": "안 고침", "이유 범주": "재현 안 됨", "이유": "x", "정한 사람": "사용자"})
        self.assertTrue(any("W2" in p and "재현" in p for p in self.probs(root)))   # W2는 확정

    def test_user_only_rows(self):
        root = self.base()
        set_right(root, "W2", **{"결과물 처리": "안 고침", "기준 처리": "④ 채택 안 함", "이유 범주": "다른 목표와 충돌",
                                 "이유": "A4-2와 충돌", "정한 사람": "메인"})
        self.assertTrue(any("W2" in p and "사용자만" in p for p in self.probs(root)))

    def test_later_needs_criteria_later_file(self):
        root = self.base()
        set_right(root, "W3", **{"결과물 처리": "고침 (v2)", "기준 처리": "③ 나중", "정한 사람": "메인"})
        self.assertTrue(any("criteria-later" in p for p in self.probs(root)))
        (root / "design" / "criteria-later.md").write_text("- W3 문장 길이 — 근거 W3\n", encoding="utf-8")
        self.assertEqual(self.probs(root), [])

    def test_this_time_needs_gate_log(self):
        root = self.base()
        set_right(root, "W3", **{"결과물 처리": "고침 (v2)", "기준 처리": "② 이번", "이유": "새 기준", "정한 사람": "사용자"})
        self.assertTrue(any("GATE-LOG" in p for p in self.probs(root)))
        set_right(root, "W3", 이유="임시 게이트 GATE-LOG #21")
        self.assertEqual(self.probs(root), [])

    def test_done(self):
        root = self.base()
        probs = self.probs(root, done=True)
        self.assertTrue(any("W1" in p and "결과물 처리" in p for p in probs))
        set_right(root, "W1", **{"결과물 처리": "고침 (v2)", "정한 사람": "메인"})
        set_right(root, "W2", **{"결과물 처리": "사용자 결정 대기", "기준 처리": "사용자 결정 대기", "정한 사람": "사용자 결정 대기"})
        set_right(root, "W3", **{"결과물 처리": "안 고침", "기준 처리": "④ 채택 안 함", "이유 범주": "판정자와 무관",
                                 "이유": "취향", "정한 사람": "메인"})
        r = judge.check_ledger(root, done=True)
        self.assertEqual(r["문제"], [])
        self.assertEqual(r["사용자 결정 대기"], ["W2"])

    def test_waiting_only_for_user_rows(self):
        root = self.base()
        set_right(root, "W3", **{"결과물 처리": "사용자 결정 대기", "기준 처리": "사용자 결정 대기", "정한 사람": "사용자 결정 대기"})
        self.assertTrue(any("W3" in p for p in self.probs(root, done=True)))

    def test_done_blocks_unresolved_reappearance(self):
        root = project()
        judge.update_ledger(root, [add_run(root, "fb1", [W_IN])])
        set_right(root, "W1", **{"결과물 처리": "고침 (v2)", "정한 사람": "메인"})
        judge.update_ledger(root, [add_run(root, "fb2", [W_IN])])
        self.assertTrue(any("다시 나옴" in p for p in self.probs(root, done=True)))


class Cli(unittest.TestCase):
    def test_cli(self):
        root = project()
        r1 = add_run(root, "fb1", [W_IN])
        run = lambda *a: subprocess.run([sys.executable, str(JUDGE), *map(str, a)], capture_output=True, text=True,
                                        timeout=30)
        p = run("weaknesses", root, r1)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("새 약점 1", p.stdout)
        p = run("ledger-check", root)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("L9 통과", p.stdout)
        p = run("ledger-check", root, "--done")
        self.assertEqual(p.returncode, 1)
        self.assertIn("L9 실패", p.stdout)


if __name__ == "__main__":
    unittest.main()

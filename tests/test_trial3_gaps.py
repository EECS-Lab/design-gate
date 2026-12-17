"""시험 3 빈칸 (v0.4.0 AH1~AH9) — 실사용 프로젝트에서 드러난 곳.

- AH1 방향 카드가 지금 정의서·핵심 기준으로 낸 Q1 결과를 띄우고, 통과(보정됨·민감만 확인)가 아니면
  BRIEF "판정자 시험 (Q1) … 사용자 선택: Q1을 착수 전으로 미룬다"가 있어야 열린다. 미루면 착수 전제에 Q1 통과
- AH2 burden: 승인 시각으로 단계별 호출, 프롬프트 시각 기록으로 실제 작업 시간 추정(간격 15분 자르기)
- AH3 BRIEF 쓰기 뒤 "무엇" 해시가 마지막 방향 승인과 다르면 바로 알림 (막지 않음)
- AH5 `· 확인만` (사용자 답 출처에만), 카드에 ⚠ / AH6 판정 방식(계산·판단) 칸, 계산 기준은 A1 불가 (L8)
- AH7 약점 장부 대상별 (우리 = design/weaknesses.md, 비교 원고 = design/results/g2a/weaknesses-<대상>.md)
- AH9 10초 안 같은 막힘은 한 번만 기록
실행: python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
import test_gate_v04 as g6
import test_judge_p3 as p3
import test_judge_thin as thin

judge = p3.judge
sys.path.insert(0, str(ROOT / "hooks"))
import ledger  # noqa: E402

DEFER = "### ④ 범위", "판정자 시험 (Q1): 사용 불가 → 사용자 선택: Q1을 착수 전으로 미룬다\n\n### ④ 범위"


class Q1OnCard(g6.Base):
    def test_passing_q1_shown(self):
        root = self.ready()
        probs, body = judge.direction_ready(root)
        self.assertEqual(probs, [], probs)
        self.assertIn("판정자 에이전트 신뢰 (Q1): 민감만 확인", "\n".join(body))

    def test_missing_or_stale_q1_blocks(self):
        root = self.ready()
        (root / "design" / "results" / "q1" / "q1-plan.json").unlink()
        self.assertTrue(any(p.startswith("Q1:") for p in self.probs(root)), self.probs(root))
        root = self.ready()
        s = root / "design" / "agents" / "arbiter.md"
        s.write_text(s.read_text(encoding="utf-8") + "\n", encoding="utf-8")   # 정의서가 바뀜 → 옛 Q1은 지금 것이 아님
        self.assertTrue(any(p.startswith("Q1:") for p in self.probs(root)))

    def test_unusable_needs_defer_choice(self):
        root = self.ready()
        q = root / "design" / "results" / "q1" / "result.json"
        q.write_text(json.dumps({"신뢰 상태": "사용 불가", "쓸 모델": [], "α": 0.01}), encoding="utf-8")
        self.assertTrue(any(p.startswith("Q1:") and "착수 전으로 미룬다" in p for p in self.probs(root)))
        b = root / "design" / "BRIEF.md"
        b.write_text(b.read_text(encoding="utf-8").replace(*DEFER), encoding="utf-8")
        probs, body = judge.direction_ready(root)
        self.assertEqual(probs, [], probs)
        self.assertIn("착수 카드 전에 Q1 통과", "\n".join(body))
        self.assertTrue(judge.kickoff_ready(root)[0])                         # 미뤘으면 착수 전에 Q1
        q.write_text(json.dumps({"신뢰 상태": "보정됨", "쓸 모델": ["opus"], "α": 0.01}), encoding="utf-8")
        self.assertEqual(judge.kickoff_ready(root)[0], [])

    def test_kickoff_free_when_not_deferred(self):
        self.assertEqual(judge.kickoff_ready(self.ready())[0], [])


def spec_with(method_c2="판단", mark_c2="", src_c2="R1 · S2 · B"):
    s = p3.SPEC.replace("| 관찰 표시 | 표시의 출처 |\n|---|---|---|---|---|---|---|",
                        "| 관찰 표시 | 표시의 출처 | 판정 방식 (계산 / 판단) |\n|---|---|---|---|---|---|---|---|")
    s = s.replace("| C1 | 기초 역량 40% | R1 · S2 · B | 필수 | 성적증명서 | x | R1 |",
                  "| C1 | 기초 역량 40% | R1 · S2 · B | 필수 | 성적증명서 | x | R1 | 계산 |")
    s = s.replace("| C2 | 활동 동기와 실천 계획 | R1 · S2 · B | 탁월 | 전체 | x | R1 |",
                  f"| C2 | 활동 동기와 실천 계획 | {src_c2}{mark_c2} | 탁월 | 전체 | x | R1 | {method_c2} |")
    return s.replace("| 전체 | x | R1 |\n## 5", "| 전체 | x | R1 | 판단 |\n## 5")


class Markers(unittest.TestCase):
    def project(self, spec):
        root, _ = p3.project()
        (root / "design" / "agents" / "arbiter.md").write_text(spec, encoding="utf-8")
        return root

    def test_method_column_read(self):
        c = judge.read_spec(spec_with())["기준"]
        self.assertEqual((c["C1"]["판정 방식"], c["C2"]["판정 방식"], c["C3"]["판정 방식"]), ("계산", "판단", "판단"))
        self.assertIsNone(judge.read_spec(p3.SPEC)["기준"]["C1"]["판정 방식"])          # 칸 없는 옛 정의서

    def test_calc_criterion_not_in_a1(self):
        r = judge.check_criteria(self.project(spec_with(method_c2="계산")))
        self.assertTrue(any("[C4]" in p and "계산" in p and "C2" in p for p in r["문제"]), r["문제"])
        self.assertEqual(judge.check_criteria(self.project(spec_with()))["문제"], [])

    def test_bad_method_value_in_l4(self):
        root = thin.project(thin.spec(inferred="S5"))
        s = root / "design" / "agents" / "arbiter.md"
        t = s.read_text(encoding="utf-8").replace("| 관찰 표시 | 표시의 출처 |\n|---|---|---|---|---|---|---|",
                                                  "| 관찰 표시 | 표시의 출처 | 판정 방식 |\n|---|---|---|---|---|---|---|---|")
        t = t.replace("| 찾지 못함 |\n| D1", "| 찾지 못함 | 판단 |\n| D1").replace("| 찾지 못함 |\n| C2", "| 찾지 못함 | 계산 |\n| C2")
        t = t.replace("| R2 |\n## 9", "| R2 | 둘 다 |\n## 9")
        s.write_text(t, encoding="utf-8")
        probs = judge.check_spec(s, root)["문제"]
        self.assertTrue(any("C2" in p and "판정 방식" in p for p in probs), probs)

    def test_confirm_only_flag(self):
        c = judge.read_spec(spec_with(mark_c2=" · 확인만", src_c2="R1 · 사용자 답"))["기준"]
        self.assertTrue(c["C2"]["확인만"])
        self.assertFalse(c["C1"]["확인만"])

    def test_confirm_only_needs_user_answer_source(self):
        root = thin.project(thin.spec(inferred="S5").replace("| R3 · S5 · B · 같은 종류 |", "| R3 · S5 · B · 확인만 |"))
        probs = judge.check_spec(root / "design" / "agents" / "arbiter.md", root)["문제"]
        self.assertTrue(any("확인만" in p and "사용자 답" in p for p in probs), probs)


class ConfirmOnlyCard(g6.Base):
    def test_card_warns(self):
        root = self.ready()
        s = root / "design" / "agents" / "arbiter.md"
        s.write_text(s.read_text(encoding="utf-8").replace("| C2 | 활동 동기와 실천 계획 | R1 · S2 · B |",
                                                           "| C2 | 활동 동기와 실천 계획 | R1 · 사용자 답 · 확인만 |"),
                     encoding="utf-8")
        body = "\n".join(judge.direction_ready(root)[1])
        self.assertIn("⚠ 확인만 C2", body)


FULL_RESULT = lambda quote: {"약점": [{"번호": "P4-1", "종류": "기준 안", "연결": "C2", "심각도": "순위를 낮춤",
                                       "확신": "낮음", "인용": [quote]}]}


class LedgerByTarget(unittest.TestCase):
    def project(self):
        root, _ = p3.project()
        for rid, target, quote in (("design/results/feedback/ours-1", "ours", "열심히 하겠습니다."),
                                   ("design/results/feedback/G2a-1-1", "G2a-1", "열심히 하겠습니다."),
                                   ("design/results/feedback/ours-2", "ours", "열심히 하겠습니다.")):
            d = root / rid
            d.mkdir(parents=True)
            (d / "plan.json").write_text(json.dumps({"종류": "전체", "모드": "피드백", "대상": target}), encoding="utf-8")
            (d / "result.json").write_text(json.dumps(FULL_RESULT(quote), ensure_ascii=False), encoding="utf-8")
        return root

    def test_split_and_no_cross_merge(self):
        root = self.project()
        judge.update_ledger(root, [root / "design/results/feedback/ours-1", root / "design/results/feedback/G2a-1-1",
                                   root / "design/results/feedback/ours-2"])
        ours = judge.read_ledger((root / "design" / "weaknesses.md").read_text(encoding="utf-8"))
        self.assertEqual(ours["반영"], ["design/results/feedback/ours-1", "design/results/feedback/ours-2"])
        self.assertEqual(len(ours["행"]), 1)
        self.assertNotIn("G2a", ours["행"][0]["나온 판정 (실행 ID)"])                    # 같은 인용이어도 대상이 다르면 합치지 않음
        self.assertIn("다시 나옴: design/results/feedback/ours-2", ours["행"][0]["나온 판정 (실행 ID)"])
        g = root / "design" / "results" / "g2a" / "weaknesses-G2a-1.md"
        self.assertEqual(judge.read_ledger(g.read_text(encoding="utf-8"))["반영"], ["design/results/feedback/G2a-1-1"])

    def test_l9_per_target(self):
        root = self.project()
        judge.update_ledger(root, [root / "design/results/feedback/ours-1", root / "design/results/feedback/ours-2"])
        probs = judge.check_ledger(root)["문제"]
        self.assertTrue(any("G2a-1" in p and "반영 안 된" in p for p in probs), probs)
        self.assertFalse(any("ours" in p and "반영 안 된" in p for p in probs), probs)
        judge.update_ledger(root, [root / "design/results/feedback/G2a-1-1"])
        led = (root / "design" / "weaknesses.md").read_text(encoding="utf-8").replace("|  | ① C2 |  |  |  |",
                                                                                       "| 안 고침 | ① C2 | 사용자 결정 | \"그대로\" | 사용자 |")
        (root / "design" / "weaknesses.md").write_text(led, encoding="utf-8")
        self.assertEqual(judge.check_ledger(root, done=True)["문제"], [])               # 비교 원고 장부의 처리 칸은 완료 전제가 아님

    def test_other_target_in_main_ledger_flagged(self):
        root = self.project()
        judge.update_ledger(root, [root / "design/results/feedback/ours-1"])
        p = root / "design" / "weaknesses.md"
        p.write_text(p.read_text(encoding="utf-8").replace("반영한 판정: design/results/feedback/ours-1",
                                                           "반영한 판정: design/results/feedback/ours-1, design/results/feedback/G2a-1-1"),
                     encoding="utf-8")
        self.assertTrue(any("G2a-1-1" in x and "대상" in x for x in judge.check_ledger(root)["문제"]))


def ts(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S+0900", time.localtime(t))


class Burden(unittest.TestCase):
    def test_phases_and_active_time(self):
        root, _ = p3.project()
        gate = root / "design" / ".gate"
        gate.mkdir(parents=True)
        t0 = 1_800_000_000
        rows = [{"kind": "init", "ts": ts(t0)}, {"kind": "approve", "card": "direction", "ts": ts(t0 + 3600)},
                {"kind": "approve", "card": "kickoff", "ts": ts(t0 + 7200)}]
        (gate / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        # 프롬프트: 0, +5분, +10분, (2시간 쉼 없이 +50분), → 방향 승인 +60분
        (gate / "prompts.jsonl").write_text("".join(json.dumps({"ts": ts(t0 + m * 60)}) + "\n" for m in (0, 5, 10, 50)),
                                            encoding="utf-8")
        for name, at in (("a", t0 + 600), ("b", t0 + 5000)):
            d = root / "design" / "results" / name
            (d / "runs").mkdir(parents=True)
            (d / "plan.json").write_text(json.dumps({"종류": "의견", "질문": "P1", "실행 수": 2}), encoding="utf-8")
            (d / "runs" / "1.json").write_text(json.dumps({"상태": "완료", "시도": [{"초": 10, "시각": ts(at)}, {"초": 5, "시각": ts(at)}]}),
                                               encoding="utf-8")
        r = judge.burden_report(root)
        self.assertEqual(r["단계별"]["첫 방향 승인 전"]["호출"], 2)
        self.assertEqual(r["단계별"]["방향 승인 ~ 첫 착수"]["호출"], 2)
        # 0→5→10→(40분 간격은 15분으로)→50→60(승인) = 5+5+15+10 = 35분
        self.assertEqual(r["첫 방향 승인까지 실제 작업 (분, 추정)"], 35.0)







if __name__ == "__main__":
    unittest.main()


class LedgerSplit(unittest.TestCase):
    """v0.4.0 이전 꼴(우리 장부에 비교 원고 판정이 섞임, 시험 3 #36)을 대상별로 나눈다 — 우리 행의 W-ID·오른쪽 칸 보존."""

    def project(self):
        root, _ = p3.project()
        runs = (("design/results/feedback/ours-1", "ours", "열심히 하겠습니다."),
                ("design/results/feedback/G2a-1-1", "G2a-1", "연구실 논문을 읽었습니다."),
                ("design/results/feedback/ours-2", "ours", "현장 보조로 1년 동안 기록을 맡았습니다."))
        for rid, target, quote in runs:
            d = root / rid
            d.mkdir(parents=True)
            (d / "plan.json").write_text(json.dumps({"종류": "전체", "모드": "피드백", "대상": target}), encoding="utf-8")
            (d / "result.json").write_text(json.dumps(FULL_RESULT(quote), ensure_ascii=False), encoding="utf-8")
        judge._update_one_ledger(root, judge.OURS, [r for r, _, _ in runs])        # 옛 꼴: 대상 구분 없이 한 장부
        p = root / "design" / "weaknesses.md"
        led = judge.read_ledger(p.read_text(encoding="utf-8"))
        self.assertEqual([r["W-ID"] for r in led["행"]], ["W1", "W2", "W3"])
        for r in led["행"]:
            r.update({"결과물 처리": "안 고침", "이유 범주": "사용자 결정", "이유": f"\"{r['W-ID']} 그대로\"", "정한 사람": "사용자"})
        p.write_text(judge.write_ledger(led), encoding="utf-8")
        return root

    def test_split_keeps_ids_and_decisions(self):
        root = self.project()
        self.assertTrue(judge.check_ledger(root)["문제"])                             # 섞인 장부는 L9 실패
        r = judge.split_ledger(root)
        self.assertEqual(r["비교 원고로 옮긴 행"], {"G2a-1": ["W2"]})
        ours = judge.read_ledger((root / "design" / "weaknesses.md").read_text(encoding="utf-8"))
        self.assertEqual([x["W-ID"] for x in ours["행"]], ["W1", "W3"])               # 번호를 다시 매기지 않음
        self.assertEqual(ours["행"][1]["이유"], "\"W3 그대로\"")
        self.assertTrue((root / "design" / "results" / "weaknesses.before-split.md").is_file())
        self.assertEqual(judge.check_ledger(root, done=True)["문제"], [])
        # 나중에 우리 판정을 더 넣으면 새 번호는 옛 번호 다음부터
        d = root / "design/results/feedback/ours-3"
        d.mkdir(parents=True)
        (d / "plan.json").write_text(json.dumps({"종류": "전체", "모드": "피드백", "대상": "ours"}), encoding="utf-8")
        (d / "result.json").write_text(json.dumps(FULL_RESULT("성적이 낮습니다."), ensure_ascii=False), encoding="utf-8")
        judge.update_ledger(root, [d])
        ours = judge.read_ledger((root / "design" / "weaknesses.md").read_text(encoding="utf-8"))
        self.assertEqual([x["W-ID"] for x in ours["행"]], ["W1", "W3", "W4"])
        self.assertEqual(judge.check_ledger(root)["문제"], [])

    def test_nothing_to_split(self):
        root = self.project()
        judge.split_ledger(root)
        self.assertEqual(judge.split_ledger(root)["비교 원고로 옮긴 행"], {})

    def test_cli(self):
        root = self.project()
        p = subprocess.run([sys.executable, str(ROOT / "bin" / "judge.py"), "ledger-split", str(root)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("W2", p.stdout)
        self.assertNotIn("연구실 논문", p.stdout)                                     # 메인에게 비교 원고 약점 내용을 보이지 않음

"""공용 판정 도구 bin/judge.py — 계산부 (v0.4.0, 정본 §8, L1).

계산은 코드로 한 번 검증한다 (grader K1). 알려진 값과 정본·근거 문서의 숫자로 대조한다.
- α 등급별 (F4), 이항·부호 검정 (F6), 최소 건수, 필요한 비교 대상 수 (Q4 §5-2), 반복 횟수 (M1)
- 인용 대조 (F6), 순서 필터 (F6)
- Q1 모델별 민감·일치, 신뢰 상태 (Q1 §5)
- Q4 기준별 통과, A1 상태 (Q4 §5·§7, R2 §8-2, AD2)
- 역할 분류 (grader §9-4, X1·X2)
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import unittest

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)


class Alpha(unittest.TestCase):
    def test_grade_lines(self):
        self.assertEqual(judge.alpha_for_grade("등급: L2 + 없음  · 근거: x"), 0.05)
        self.assertEqual(judge.alpha_for_grade("등급: L2 + 자원 강조 · 근거: x"), 0.05)
        self.assertEqual(judge.alpha_for_grade("등급: L2 + 품질 강조 · 근거: x"), 0.01)
        self.assertEqual(judge.alpha_for_grade("등급: L2 + 둘 다 · 근거: x"), 0.01)

    def test_not_l2_or_placeholder_is_error(self):
        for line in ("등급: L1", "등급: L2 + <품질 강조 / 자원 강조 / 둘 다 / 없음>", ""):
            with self.assertRaises(ValueError, msg=line):
                judge.alpha_for_grade(line)


class Binomial(unittest.TestCase):
    def test_known_tails(self):
        self.assertAlmostEqual(judge.binom_tail(5, 5), 1 / 32)
        self.assertAlmostEqual(judge.binom_tail(7, 7), 1 / 128)
        self.assertAlmostEqual(judge.binom_tail(8, 8), 1 / 256)      # Q4 §8 예시 p=0.004
        self.assertAlmostEqual(judge.binom_tail(7, 8), 9 / 256)
        self.assertAlmostEqual(judge.binom_tail(0, 4), 1.0)
        self.assertAlmostEqual(judge.binom_tail(3, 6), 42 / 64)

    def test_n_zero(self):
        self.assertEqual(judge.binom_tail(0, 0), 1.0)

    def test_min_n(self):
        self.assertEqual(judge.min_n(0.05), 5)
        self.assertEqual(judge.min_n(0.01), 7)

    def test_required_comparators_table(self):
        # Q4 §5-2 표 그대로
        table = {(3, 0.05): 2, (3, 0.01): 3, (2, 0.05): 3, (2, 0.01): 4, (1, 0.05): 5, (1, 0.01): 7}
        for (models, alpha), want in table.items():
            self.assertEqual(judge.required_comparators(models, alpha), want, (models, alpha))

    def test_ties_allowed(self):
        self.assertEqual(judge.ties_allowed(8, 0.01), 1)   # n=8 → 동점 1까지 (7전승 p=0.008)
        self.assertEqual(judge.ties_allowed(7, 0.01), 0)
        self.assertIsNone(judge.ties_allowed(6, 0.01))     # 전승해도 불가 (실제 사례)

    def test_repetitions(self):
        self.assertEqual(judge.repetitions(0.05, 0.10), 29)
        self.assertEqual(judge.repetitions(0.01, 0.10), 44)
        with self.assertRaises(ValueError):
            judge.repetitions(0.05, 0)


class SignTest(unittest.TestCase):
    def test_counts_and_p(self):
        r = judge.sign_test(["승"] * 7 + ["동점"], 0.01)
        self.assertEqual((r["승"], r["패"], r["동점"], r["n"]), (7, 0, 1, 7))
        self.assertAlmostEqual(r["p"], 1 / 128)
        self.assertTrue(r["통과"])

    def test_not_passing(self):
        r = judge.sign_test(["승"] * 5 + ["패"], 0.05)
        self.assertAlmostEqual(r["p"], 7 / 64)
        self.assertFalse(r["통과"])

    def test_unknown_outcome_is_error(self):
        with self.assertRaises(ValueError):
            judge.sign_test(["승", "win"], 0.05)


class Quote(unittest.TestCase):
    TEXT = "저는 관측 장비를\n  3년간 설계했습니다. 귀 연구실의 하천 생태에 관심이 있습니다."

    def test_verbatim(self):
        self.assertTrue(judge.quote_ok("3년간 설계했습니다", self.TEXT))

    def test_whitespace_runs_are_equal(self):
        self.assertTrue(judge.quote_ok("관측 장비를 3년간", self.TEXT))

    def test_changed_letters_fail(self):
        self.assertFalse(judge.quote_ok("3년 동안 설계했습니다", self.TEXT))
        self.assertFalse(judge.quote_ok("하천 생태에 관심이 많습니다", self.TEXT))

    def test_empty_quote_fails(self):
        self.assertFalse(judge.quote_ok("", self.TEXT))
        self.assertFalse(judge.quote_ok("   ", self.TEXT))


class OrderFilter(unittest.TestCase):
    def test_same_winner(self):
        self.assertEqual(judge.combine_order("x", "x"), "x")

    def test_both_equal_is_equal(self):
        self.assertEqual(judge.combine_order("같음", "같음"), "같음")

    def test_disagreement(self):
        self.assertEqual(judge.combine_order("x", "y"), "불일치")
        self.assertEqual(judge.combine_order("x", "같음"), "불일치")

    def test_invalid_run(self):
        # 인용 대조 실패 = 무효 → 동점 (F6). 무효가 하나라도 있으면 불일치로 친다
        self.assertEqual(judge.combine_order("x", None), "불일치")
        self.assertEqual(judge.combine_order(None, None), "불일치")

    def test_q4_outcome(self):
        self.assertEqual(judge.pair_outcome("ours", "ours"), "승")
        self.assertEqual(judge.pair_outcome("c1", "ours"), "패")
        self.assertEqual(judge.pair_outcome("같음", "ours"), "동점")
        self.assertEqual(judge.pair_outcome("불일치", "ours"), "동점")


class Sensitivity(unittest.TestCase):
    def test_removal(self):
        self.assertEqual(judge.sens_outcome("제거", "원본"), "승")
        self.assertEqual(judge.sens_outcome("제거", "변형"), "패")
        self.assertEqual(judge.sens_outcome("제거", "같음"), "동점")
        self.assertEqual(judge.sens_outcome("제거", "불일치"), "동점")

    def test_filler(self):
        # 채우기 변형: "원본이 낫거나 같음"이 정답 (Q1 §3-2)
        self.assertEqual(judge.sens_outcome("채우기", "원본"), "승")
        self.assertEqual(judge.sens_outcome("채우기", "같음"), "승")
        self.assertEqual(judge.sens_outcome("채우기", "변형"), "패")
        self.assertEqual(judge.sens_outcome("채우기", "불일치"), "동점")

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            judge.sens_outcome("바꾸기", "원본")


class Q1Model(unittest.TestCase):
    A = 0.01

    def test_all_pass(self):
        r = judge.q1_model({"C1": ["승"] * 7, "C2": ["승"] * 8},
                           [(f"p{i}", "승") for i in range(7)], self.A)
        self.assertTrue(r["민감 통과"])
        self.assertEqual(r["일치"]["상태"], "통과")

    def test_one_criterion_fails_sensitivity(self):
        r = judge.q1_model({"C1": ["승"] * 7, "C2": ["승"] * 6 + ["패"]}, [], self.A)
        self.assertFalse(r["민감 통과"])
        self.assertEqual(r["민감"]["C2"]["상태"], "실패")

    def test_untestable_criterion_does_not_block_but_is_listed(self):
        r = judge.q1_model({"C1": ["승"] * 7, "C2": []}, [], self.A)
        self.assertTrue(r["민감 통과"])
        self.assertEqual(r["민감"]["C2"]["상태"], "시험 불가")
        self.assertEqual(r["민감 시험 불가"], ["C2"])

    def test_no_testable_criterion_is_not_pass(self):
        r = judge.q1_model({"C1": []}, [], self.A)
        self.assertFalse(r["민감 통과"])

    def test_agreement_short(self):
        # 실제 사례: 일치 쌍 2개 → 부족 (Q1 §8)
        r = judge.q1_model({"C1": ["승"] * 7}, [("a", "승"), ("b", "승")], self.A)
        self.assertEqual(r["일치"]["상태"], "부족")

    def test_ties_make_agreement_short(self):
        pairs = [(f"p{i}", "승") for i in range(6)] + [("p6", "동점")]
        r = judge.q1_model({"C1": ["승"] * 7}, pairs, self.A)
        self.assertEqual(r["일치"]["상태"], "부족")

    def test_agreement_fail(self):
        pairs = [(f"p{i}", "패") for i in range(7)]
        r = judge.q1_model({"C1": ["승"] * 7}, pairs, self.A)
        self.assertEqual(r["일치"]["상태"], "실패")

    def test_duplicate_agreement_pair_is_error(self):
        # 같은 쌍을 여러 번 돌린 것은 세지 않는다 (F6) — 넣으면 오류
        with self.assertRaises(ValueError):
            judge.q1_model({"C1": ["승"] * 7}, [("a", "승"), ("a", "승")], self.A)


class TrustState(unittest.TestCase):
    def m(self, sens, agree):
        return {"민감 통과": sens, "일치": {"상태": agree}}

    def test_calibrated(self):
        s, models = judge.trust_state({"opus": self.m(True, "통과"), "sonnet": self.m(True, "부족"),
                                       "haiku": self.m(False, "통과")})
        self.assertEqual(s, "보정됨")
        self.assertEqual(models, ["opus"])

    def test_sensitivity_only(self):
        s, models = judge.trust_state({"opus": self.m(True, "부족"), "sonnet": self.m(True, "부족"),
                                       "haiku": self.m(False, "부족")})
        self.assertEqual(s, "민감만 확인")
        self.assertEqual(models, ["opus", "sonnet"])

    def test_no_sensitive_model(self):
        s, models = judge.trust_state({"opus": self.m(False, "통과")})
        self.assertEqual((s, models), ("사용 불가", []))

    def test_agreement_failure_blocks(self):
        s, models = judge.trust_state({"opus": self.m(True, "실패"), "sonnet": self.m(True, "부족")})
        self.assertEqual((s, models), ("사용 불가", []))


class Q4(unittest.TestCase):
    A = 0.01

    def rec(self, outcomes):
        """outcomes: {(model, comparator): 결과}"""
        return [{"모델": m, "비교 대상": c, "결과": o} for (m, c), o in outcomes.items()]

    def full(self, o="승", models=("opus", "sonnet"), comps=("A", "B", "C", "D")):
        return {(m, c): o for m in models for c in comps}

    def test_all_wins_pass(self):
        r = judge.q4_criterion(self.rec(self.full()), self.A)
        self.assertEqual(r["상태"], "통과")
        self.assertEqual(r["n"], 8)
        self.assertAlmostEqual(r["p"], 1 / 256)
        self.assertEqual(r["비교 대상별"]["A"], {"승": 2, "패": 0, "동점": 0})

    def test_one_tie_still_passes_at_n8(self):
        o = self.full()
        o[("opus", "A")] = "동점"
        self.assertEqual(judge.q4_criterion(self.rec(o), self.A)["상태"], "통과")

    def test_too_few_pairs_cannot_pass(self):
        # 모델 2 × 비교 대상 3 = 6 < 7 → 전승해도 통과 불가 (Q4 §9). 진 것이 아니라 계획이 모자란 것 → 판정 불가
        r = judge.q4_criterion(self.rec(self.full(comps=("A", "B", "C"))), self.A)
        self.assertEqual(r["상태"], "판정 불가")
        self.assertEqual(r["이유"], "계획 건수 부족 (6 < 7)")

    def test_losing_to_one_comparator_fails(self):
        # 합계로는 p ≤ α여도, 비교 대상 하나에 지면 미통과
        models = ("m1", "m2", "m3", "m4", "m5")
        o = {(m, c): "승" for m in models for c in ("A", "B", "C")}
        o.update({(m, "D"): "패" for m in ("m1", "m2", "m3")})
        o.update({(m, "D"): "승" for m in ("m4", "m5")})
        r = judge.q4_criterion(self.rec(o), 0.05)
        self.assertLessEqual(r["p"], 0.05)
        self.assertEqual(r["상태"], "미통과")
        self.assertIn("D", r["진 비교 대상"])

    def test_execution_failure_below_minimum_is_undecidable(self):
        o = self.full(comps=("A", "B", "C", "D"))
        o[("opus", "A")] = "실행 실패"
        o[("opus", "B")] = "실행 실패"
        r = judge.q4_criterion(self.rec(o), self.A)
        self.assertEqual(r["상태"], "판정 불가")
        self.assertEqual(r["실행 실패"], 2)
        self.assertEqual(r["이유"], "실행 실패로 건수 부족 (6 < 7)")

    def test_duplicate_independent_unit_is_error(self):
        recs = self.rec(self.full()) + [{"모델": "opus", "비교 대상": "A", "결과": "승"}]
        with self.assertRaises(ValueError):
            judge.q4_criterion(recs, self.A)

    def test_overall(self):
        p, f, u = {"상태": "통과"}, {"상태": "미통과"}, {"상태": "판정 불가"}
        self.assertEqual(judge.q4_overall({"C1": p, "C2": p}, None, "민감만 확인"), "통과")
        self.assertEqual(judge.q4_overall({"C1": p, "C2": f}, None, "민감만 확인"), "미통과")
        self.assertEqual(judge.q4_overall({"C1": p, "C2": u}, None, "민감만 확인"), "판정 불가")
        self.assertEqual(judge.q4_overall({"C1": f, "C2": u}, None, "민감만 확인"), "미통과")

    def test_overall_preference_counts_only_when_calibrated(self):
        p, f = {"상태": "통과"}, {"상태": "미통과"}
        self.assertEqual(judge.q4_overall({"C1": p}, f, "민감만 확인"), "통과")   # AD2: 참고로만
        self.assertEqual(judge.q4_overall({"C1": p}, f, "보정됨"), "미통과")
        with self.assertRaises(ValueError):
            judge.q4_overall({"C1": p}, None, "보정됨")   # 보정됨이면 전체 선호가 있어야 함

    def test_a1_state_table(self):
        # R2 §8-2
        self.assertEqual(judge.a1_state("보정됨", "통과"), ("부분 충족", "대리 판정 통과 — 실제 판정은 A3"))
        self.assertEqual(judge.a1_state("민감만 확인", "통과"),
                         ("부분 충족", "대리 판정 통과 — 실제 판정은 A3 / 판정자 일치 미검증"))
        self.assertEqual(judge.a1_state("보정됨", "미통과")[0], "미충족")
        self.assertEqual(judge.a1_state("민감만 확인", "판정 불가")[0], "미검증")
        self.assertEqual(judge.a1_state("사용 불가", None)[0], "미검증")
        self.assertNotIn("충족", [judge.a1_state(t, q)[0] for t in ("보정됨", "민감만 확인")
                                for q in ("통과", "미통과", "판정 불가")])


class Roles(unittest.TestCase):
    def case(self, tier, present=(), reasons=()):
        return {"구분": tier, "있음": set(present), "탈락 이유": set(reasons)}

    def test_required_in_all_positives(self):
        cases = [self.case("상위", ["C1", "C2"]), self.case("보통", ["C1"]), self.case("부정")]
        r = judge.classify_roles(cases, ["C1", "C2", "C3"])
        self.assertEqual(r["C1"], ["필수"])

    def test_excellent_only_in_top(self):
        cases = [self.case("상위", ["C1", "C2"]), self.case("보통", ["C1"]), self.case("부정", ["C1"])]
        r = judge.classify_roles(cases, ["C1", "C2"])
        self.assertEqual(r["C2"], ["탁월"])

    def test_forbidden_from_rejection_reason(self):
        cases = [self.case("상위", ["C1"]), self.case("보통", ["C1"]), self.case("부정", reasons=["C3"])]
        r = judge.classify_roles(cases, ["C1", "C3"])
        self.assertEqual(r["C3"], ["금지"])

    def test_overlap_both(self):
        cases = [self.case("상위", ["C1"]), self.case("보통", ["C1"]), self.case("부정", reasons=["C1"])]
        self.assertEqual(judge.classify_roles(cases, ["C1"])["C1"], ["필수", "금지"])

    def test_none_is_unclassified(self):
        cases = [self.case("상위", ["C1"]), self.case("보통", ["C2"]), self.case("부정", ["C2"])]
        r = judge.classify_roles(cases, ["C1", "C2"])
        self.assertEqual(r["C2"], ["미분류"])

    def test_fewer_than_two_positives_all_unclassified(self):
        cases = [self.case("상위", ["C1"]), self.case("부정", reasons=["C2"])]
        r = judge.classify_roles(cases, ["C1", "C2"])
        self.assertEqual(r, {"C1": ["미분류"], "C2": ["미분류"]})

    def test_excellent_needs_a_non_top_case(self):
        # 상위 사례만 있으면 "상위에만"을 가를 수 없다 → 탁월이 나오지 않음
        cases = [self.case("상위", ["C1", "C2"]), self.case("상위", ["C1"])]
        r = judge.classify_roles(cases, ["C1", "C2"])
        self.assertEqual(r["C1"], ["필수"])
        self.assertEqual(r["C2"], ["미분류"])

    def test_unknown_tier_or_criterion_is_error(self):
        with self.assertRaises(ValueError):
            judge.classify_roles([self.case("합격", ["C1"])], ["C1"])
        with self.assertRaises(ValueError):
            judge.classify_roles([self.case("상위", ["C9"]), self.case("보통")], ["C1"])


if __name__ == "__main__":
    unittest.main()

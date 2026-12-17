"""공용 판정 도구 bin/judge.py — 집계 연결 (v0.4.0, Q1 §4~5, Q4 §5·§7, R2 §8-2).

실행 기록(runs/) → 순서 필터(pairs) → Q1·Q4 계산 → result.json.
- 항목 표시(용도): 일치(긍정) / 민감(원본·변형 종류) / 순위(우리). Q1·Q4 항목은 한 계획에 섞지 않는다
- α는 BRIEF 등급 줄에서 읽는다 (grader가 적지 않음, R6 §5-2)
- Q4는 Q1 결과의 "쓸 모델"만 받아들인다
실행 기록은 테스트가 직접 쓴다 (판정을 정확히 정하려고). 끝에 가짜 claude로 명령 전체를 한 번 돈다.
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import random
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
from test_judge_run import FAKE

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)

JUDGE = ROOT / "bin" / "judge.py"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ja-"))
        self.spec = self.tmp / "arbiter.md"
        self.spec.write_text("# 정의서\n| C1 | x |\n| C2 | y |\n", encoding="utf-8")
        self.n = 0

    def cand(self, cid, text=None):
        p = self.tmp / f"{cid}.md"
        p.write_text(text or f"{cid} 원문입니다.\n", encoding="utf-8")
        return p

    def plan(self, items, cands, models, name="r"):
        self.run_dir = self.tmp / name
        return judge.make_plan(self.run_dir, self.spec, {c: self.cand(c) for c in cands}, items, models,
                               rng=random.Random(5))

    def write_runs(self, decide):
        """decide(item, model, order) → 후보 ID / "같음" / "무효" / "실패" — 순서마다 같은 함수를 부른다."""
        plan = json.loads((self.run_dir / "plan.json").read_text(encoding="utf-8"))
        mapping = json.loads((self.run_dir / "mapping.json").read_text(encoding="utf-8"))
        (self.run_dir / "runs").mkdir(exist_ok=True)
        for r in plan["실행"]:
            d = decide(plan["항목"][r["항목"]], r["모델"], tuple(r["순서"]))
            inv = {cid: lab for lab, cid in mapping[str(r["번호"])].items()}
            if d == "실패":
                rec = {"상태": "실행 실패", "판정": None}
            elif d == "무효":
                rec = {"상태": "완료", "판정": {"선택": next(iter(inv.values())), "유효": False}}
            elif d == "같음":
                rec = {"상태": "완료", "판정": {"선택": "같음", "유효": True}}
            else:
                rec = {"상태": "완료", "판정": {"선택": inv[d], "유효": True}}
            rec.update(번호=r["번호"], 모델=r["모델"], 항목=r["항목"])
            (self.run_dir / "runs" / f"{r['번호']}.json").write_text(
                json.dumps(rec, ensure_ascii=False), encoding="utf-8")


# ── Q1 ──────────────────────────────────────────────────

def sens_items(crit, n, kind="제거"):
    return [{"용도": "민감", "질문": "기준", "기준": crit, "후보": [f"o{crit}{i}", f"v{crit}{i}"],
             "원본": f"o{crit}{i}", "변형": kind} for i in range(n)]


def agree_items(n):
    return [{"용도": "일치", "질문": "선호", "후보": [f"neg{i}", f"pos{i}"], "긍정": f"pos{i}"} for i in range(n)]


def cands_of(items):
    return sorted({c for it in items for c in it["후보"]})


def good(item, model, order):
    """정답을 고른다: 민감 → 원본, 일치 → 긍정 사례."""
    return item.get("원본") or item.get("긍정")


class PlanTags(Base):
    def test_tag_fields_required(self):
        bad = [
            [{"용도": "민감", "질문": "기준", "기준": "C1", "후보": ["a", "b"], "변형": "제거"}],        # 원본 없음
            [{"용도": "민감", "질문": "기준", "기준": "C1", "후보": ["a", "b"], "원본": "a", "변형": "x"}],
            [{"용도": "민감", "질문": "선호", "후보": ["a", "b"], "원본": "a", "변형": "제거"}],         # 민감은 기준 질문
            [{"용도": "일치", "질문": "선호", "후보": ["a", "b"], "긍정": "c"}],
            [{"용도": "일치", "질문": "기준", "기준": "C1", "후보": ["a", "b"], "긍정": "a"}],         # 일치는 선호 질문
            [{"용도": "순위", "질문": "기준", "기준": "C1", "후보": ["a", "b"]}],                       # 우리 없음
            [{"용도": "순위", "질문": "기준", "기준": "C1", "후보": ["a", "b"], "우리": "a"},
             {"용도": "순위", "질문": "기준", "기준": "C1", "후보": ["b", "c"], "우리": "b"}],          # 우리가 둘
            [{"용도": "순위", "질문": "선호", "후보": ["a", "b"], "우리": "a"},
             {"용도": "일치", "질문": "선호", "후보": ["a", "c"], "긍정": "a"}],                       # Q1·Q4 섞임
            [{"용도": "순위", "질문": "선호", "후보": ["a", "b"], "우리": "a"},
             {"질문": "선호", "후보": ["a", "c"]}],                                                   # 표시 없는 항목 섞임
        ]
        for i, items in enumerate(bad):
            with self.assertRaises(ValueError, msg=items):
                self.plan(items, ["a", "b", "c"], ["haiku"], name=f"b{i}")


class Q1Agg(Base):
    A = 0.01

    def run_q1(self, items, models, decide, criteria=None):
        self.plan(items, cands_of(items), models)
        self.write_runs(decide)
        return judge.aggregate_q1(self.run_dir, self.A, criteria=criteria)

    def test_calibrated(self):
        items = sens_items("C1", 7) + agree_items(7)
        r = self.run_q1(items, ["opus", "haiku"], good)
        self.assertEqual(r["신뢰 상태"], "보정됨")
        self.assertEqual(r["쓸 모델"], ["haiku", "opus"])
        self.assertTrue((self.run_dir / "result.json").exists())
        saved = json.loads((self.run_dir / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["신뢰 상태"], "보정됨")
        self.assertEqual(saved["α"], 0.01)

    def test_sensitivity_only_when_few_agreement_pairs(self):
        r = self.run_q1(sens_items("C1", 7) + agree_items(2), ["opus"], good)
        self.assertEqual(r["신뢰 상태"], "민감만 확인")
        self.assertEqual(r["모델별"]["opus"]["일치"]["상태"], "부족")

    def test_position_bias_model_is_dropped(self):
        def decide(item, model, order):
            return order[0] if model == "haiku" else good(item, model, order)
        r = self.run_q1(sens_items("C1", 7) + agree_items(7), ["opus", "haiku"], decide)
        self.assertEqual(r["쓸 모델"], ["opus"])
        self.assertFalse(r["모델별"]["haiku"]["민감 통과"])
        self.assertEqual(r["모델별"]["haiku"]["민감"]["C1"]["동점"], 7)

    def test_filler_equal_counts_as_correct(self):
        """해석 ①: 채우기 "같음" = 승으로 센다. 단 원본을 한 번도 안 고르면 판정 불가 (v0.5.1 AJ3)."""
        r = self.run_q1(sens_items("C1", 7, kind="채우기"), ["opus"], lambda *a: "같음")
        c1 = r["모델별"]["opus"]["민감"]["C1"]
        self.assertEqual((c1["승"], c1["원본 선택"], c1["상태"]), (7, 0, "판정 불가"))

    def test_filler_equal_with_one_original_pick_passes(self):
        items = sens_items("C1", 7, kind="채우기")
        first = items[0]["원본"]
        r = self.run_q1(items, ["opus"], lambda item, model, order: first if item["원본"] == first else "같음")
        self.assertEqual(r["모델별"]["opus"]["민감"]["C1"]["상태"], "통과")

    def test_removal_equal_is_tie(self):
        r = self.run_q1(sens_items("C1", 7, kind="제거"), ["opus"], lambda *a: "같음")
        self.assertEqual(r["모델별"]["opus"]["민감"]["C1"]["상태"], "실패")

    def test_invalid_one_order_is_tie(self):
        def decide(item, model, order):
            return "무효" if order[0] == item["원본"] else item["원본"]
        r = self.run_q1(sens_items("C1", 7), ["opus"], decide)
        self.assertEqual(r["모델별"]["opus"]["민감"]["C1"]["동점"], 7)

    def test_untestable_listed_from_criteria(self):
        r = self.run_q1(sens_items("C1", 7), ["opus"], good, criteria=["C1", "C2"])
        self.assertEqual(r["모델별"]["opus"]["민감 시험 불가"], ["C2"])
        self.assertEqual(r["민감 시험 불가"], ["C2"])
        with self.assertRaises(ValueError):
            judge.aggregate_q1(self.run_dir, self.A, criteria=["C2"])    # 시험한 기준이 목록에 없음

    def test_planned_short(self):
        r = self.run_q1(sens_items("C1", 6), ["opus"], good)
        self.assertEqual(r["모델별"]["opus"]["민감"]["C1"]["상태"], "계획 건수 부족")
        self.assertEqual(r["신뢰 상태"], "사용 불가")

    def test_execution_failure_below_minimum(self):
        def decide(item, model, order):
            return "실패" if item["원본"] == "oC10" else good(item, model, order)
        r = self.run_q1(sens_items("C1", 7), ["opus"], decide)
        self.assertEqual(r["모델별"]["opus"]["민감"]["C1"]["상태"], "판정 불가")
        self.assertEqual(r["실행 실패 쌍"], 1)

    def test_case_count_note(self):
        # 사례 하나가 여러 쌍에 들어감 (O1): "사례 n개로 만든 m쌍"
        items = [{"용도": "일치", "질문": "선호", "후보": ["neg", f"pos{i}"], "긍정": f"pos{i}"} for i in range(3)]
        r = self.run_q1(sens_items("C1", 7) + items, ["opus"], good)
        self.assertEqual(r["일치 표본"], {"사례 수": 4, "쌍 수": 3})

    def test_unfinished_runs_refused(self):
        self.plan(sens_items("C1", 7), cands_of(sens_items("C1", 7)), ["opus"])
        with self.assertRaises(ValueError):
            judge.aggregate_q1(self.run_dir, self.A)

    def test_q4_plan_refused(self):
        items = [{"용도": "순위", "질문": "선호", "후보": ["us", "c"], "우리": "us"}]
        self.plan(items, ["us", "c"], ["opus"])
        self.write_runs(lambda *a: "us")
        with self.assertRaises(ValueError):
            judge.aggregate_q1(self.run_dir, self.A)


# ── Q4 ──────────────────────────────────────────────────

def rank_items(crits, comps, pref=False):
    items = [{"용도": "순위", "질문": "기준", "기준": c, "후보": ["us", k], "우리": "us"} for c in crits for k in comps]
    if pref:
        items += [{"용도": "순위", "질문": "선호", "후보": ["us", k], "우리": "us"} for k in comps]
    return items


class Q4Agg(Base):
    A = 0.01

    def q1(self, state, models):
        p = self.tmp / "q1-result.json"
        p.write_text(json.dumps({"신뢰 상태": state, "쓸 모델": models, "α": self.A}, ensure_ascii=False),
                     encoding="utf-8")
        return p

    def run_q4(self, items, models, decide, state="민감만 확인", q1_models=None):
        self.n += 1
        self.plan(items, cands_of(items), models, name=f"r{self.n}")
        self.write_runs(decide)
        return judge.aggregate_q4(self.run_dir, self.A, self.q1(state, q1_models or models))

    def test_pass_partial(self):
        comps = ["c1", "c2", "c3", "c4"]
        r = self.run_q4(rank_items(["C1", "C2"], comps), ["opus", "sonnet"], lambda *a: "us")
        self.assertEqual(r["기준별"]["C1"]["상태"], "통과")
        self.assertEqual(r["A1"], {"상태": "부분 충족", "표시": "대리 판정 통과 — 실제 판정은 A3 / 판정자 일치 미검증"})
        self.assertEqual(r["필요한 비교 대상 수"], 4)
        self.assertEqual(r["허용 동점"], 1)
        self.assertIn("같은 계열 모델 — p값은 실제보다 낙관적", r["한계"])
        self.assertIn("판정자 일치 미검증", r["한계"])
        self.assertTrue((self.run_dir / "result.json").exists())

    def test_one_criterion_fails(self):
        def decide(item, model, order):
            return item["후보"][1] if item.get("기준") == "C2" and item["후보"][1] == "c1" else "us"
        comps = ["c1", "c2", "c3", "c4"]
        r = self.run_q4(rank_items(["C1", "C2"], comps), ["opus", "sonnet"], decide)
        self.assertEqual(r["기준별"]["C2"]["상태"], "미통과")
        self.assertEqual(r["기준별"]["C2"]["진 비교 대상"], ["c1"])
        self.assertEqual(r["A1"]["상태"], "미충족")

    def test_too_few_comparators(self):
        r = self.run_q4(rank_items(["C1"], ["c1", "c2", "c3"]), ["opus", "sonnet"], lambda *a: "us")
        self.assertEqual(r["A1"]["상태"], "미검증")
        self.assertIn("계획 건수 부족", r["기준별"]["C1"]["이유"])

    def test_calibrated_needs_preference(self):
        comps = ["c1", "c2", "c3", "c4"]
        with self.assertRaises(ValueError):
            self.run_q4(rank_items(["C1"], comps), ["opus", "sonnet"], lambda *a: "us", state="보정됨")
        r = self.run_q4(rank_items(["C1"], comps, pref=True), ["opus", "sonnet"], lambda *a: "us", state="보정됨")
        self.assertEqual(r["A1"]["상태"], "부분 충족")
        self.assertEqual(r["전체 선호"]["상태"], "통과")
        self.assertEqual(r["전체 선호 쓰임"], "통과 조건")

    def test_preference_is_reference_only_when_sensitivity_only(self):
        def decide(item, model, order):
            return item["후보"][1] if item["질문"] == "선호" else "us"
        comps = ["c1", "c2", "c3", "c4"]
        r = self.run_q4(rank_items(["C1"], comps, pref=True), ["opus", "sonnet"], decide)
        self.assertEqual(r["전체 선호"]["상태"], "미통과")
        self.assertEqual(r["전체 선호 쓰임"], "참고")
        self.assertEqual(r["A1"]["상태"], "부분 충족")

    def test_unusable_judge(self):
        r = self.run_q4(rank_items(["C1"], ["c1", "c2", "c3", "c4"]), ["opus", "sonnet"], lambda *a: "us",
                        state="사용 불가", q1_models=[])
        self.assertEqual(r["A1"]["상태"], "미검증")

    def test_model_not_passed_in_q1_is_refused(self):
        with self.assertRaises(ValueError):
            self.run_q4(rank_items(["C1"], ["c1", "c2", "c3", "c4"]), ["opus", "haiku"], lambda *a: "us",
                        q1_models=["opus"])

    def test_q1_plan_refused(self):
        self.plan(agree_items(1), cands_of(agree_items(1)), ["opus"])
        self.write_runs(good)
        with self.assertRaises(ValueError):
            judge.aggregate_q4(self.run_dir, self.A, self.q1("민감만 확인", ["opus"]))


# ── 명령 ────────────────────────────────────────────────

class Cli(Base):
    def test_alpha_from_brief(self):
        proj = self.tmp / "proj"
        (proj / "design").mkdir(parents=True)
        (proj / "design" / "BRIEF.md").write_text("# BRIEF\n등급: L2 + 품질 강조  · 근거: x\n", encoding="utf-8")
        self.assertEqual(judge.brief_alpha(proj), 0.01)
        (proj / "design" / "BRIEF.md").write_text("# BRIEF\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            judge.brief_alpha(proj)

    def test_end_to_end_with_fake_claude(self):
        proj = self.tmp / "proj"
        (proj / "design").mkdir(parents=True)
        (proj / "design" / "BRIEF.md").write_text("등급: L2 + 없음 · 근거: x\n", encoding="utf-8")
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "FAKE_MODE": "prefer", "FAKE_TARGET": "좋은",
               "DESIGN_GATE_CLAUDE": f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"}

        def run(*args):
            p = subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                               env=env, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            return p.stdout

        # Q1: 원본(좋은) vs 변형 5쌍, 일치 쌍 1 → α 5%에서 민감만 확인
        cands = {}
        items = []
        for i in range(5):
            cands[f"o{i}"] = self.cand(f"o{i}", f"좋은 원본 {i}번 글입니다.\n")
            cands[f"v{i}"] = self.cand(f"v{i}", f"바꾼 변형 {i}번 글입니다.\n")
            items.append({"용도": "민감", "질문": "기준", "기준": "C1", "후보": [f"v{i}", f"o{i}"],
                          "원본": f"o{i}", "변형": "제거"})
        cands["pos"] = self.cand("pos", "좋은 합격 사례입니다.\n")
        cands["neg"] = self.cand("neg", "탈락 사례입니다.\n")
        items.append({"용도": "일치", "질문": "선호", "후보": ["neg", "pos"], "긍정": "pos"})
        spec_in = self.tmp / "q1-in.json"
        spec_in.write_text(json.dumps({"정의서": str(self.spec), "후보": {k: str(v) for k, v in cands.items()},
                                       "비교": items, "모델": ["haiku"]}, ensure_ascii=False), encoding="utf-8")
        q1 = self.tmp / "q1"
        run("plan", q1, spec_in)
        run("run", q1)
        out = run("q1", q1, proj)
        self.assertIn("민감만 확인", out)

        # Q4: 우리(좋은) vs 비교 대상 5개 — 모델 1, α 5% → 5개 필요
        cands = {"us": self.cand("us", "좋은 우리 글입니다.\n")}
        for k in range(5):
            cands[f"c{k}"] = self.cand(f"c{k}", f"비교 원고 {k}번입니다.\n")
        items = [{"용도": "순위", "질문": "기준", "기준": "C1", "후보": ["us", f"c{k}"], "우리": "us"} for k in range(5)]
        spec_in = self.tmp / "q4-in.json"
        spec_in.write_text(json.dumps({"정의서": str(self.spec), "후보": {k: str(v) for k, v in cands.items()},
                                       "비교": items, "모델": ["haiku"]}, ensure_ascii=False), encoding="utf-8")
        q4 = self.tmp / "q4"
        run("plan", q4, spec_in)
        run("run", q4)
        out = run("q4", q4, proj, q1 / "result.json")
        self.assertIn("부분 충족", out)
        res = json.loads((q4 / "result.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(res["기준별"]["C1"]["p"], 1 / 32)


if __name__ == "__main__":
    unittest.main()

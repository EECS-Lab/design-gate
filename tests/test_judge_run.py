"""공용 판정 도구 bin/judge.py — 실행부 (v0.4.0, grader §7 R5, 입력 §4·§7).

- 계획 고정: 실행할 (항목·모델·순서) 목록을 시작 전에 plan.json으로, 이미 있으면 다시 만들지 않는다
- 블라인드: 실행마다 무작위 라벨, 대응표는 mapping.json에만, 프롬프트에 후보 ID·파일 이름 없음
- 호출 조건: claude -p 플래그 고정 (U1 시험), 이름 없는 임시 폴더
- 정해진 JSON만 판정 / 기술 실패만 1회 재시도 / 끝난 실행은 다시 돌리지 않음
- 인용 대조 실패·판단 불가는 판정 결과 (무효 → 순서 필터에서 동점)
가짜 claude(FAKE)로 시험한다. 실제 claude 호출은 하지 않는다.
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
import random
import shlex
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)

FAKE = r'''
import json, os, re, sys, time
prompt = sys.stdin.read()
mode = os.environ.get("FAKE_MODE", "prefer")
log = os.environ.get("FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "prompt": prompt}, ensure_ascii=False) + "\n")
cands = re.findall(r"^## 후보 (\S+)\n(.*?)(?=^## )", prompt, re.S | re.M)
labels = [l for l, _ in cands]
texts = {l: t.strip() for l, t in cands}
def emit(inner, is_error=False, rc=0):
    print(json.dumps({"type": "result", "is_error": is_error, "result": inner}, ensure_ascii=False))
    sys.exit(rc)
def ans(choice, quotes=None):
    q = quotes if quotes is not None else [{"후보": l, "인용": texts[l].split("\n")[0][:8]} for l in labels]
    return json.dumps({"선택": choice, "근거": q, "이유": "한 줄"}, ensure_ascii=False)
if mode == "counter":
    p = os.environ["FAKE_COUNTER"]
    n = int(open(p).read()) if os.path.exists(p) else 0
    open(p, "w").write(str(n + 1))
    if n % 2 == 0:
        sys.exit(1)
    mode = "prefer"
if mode == "prefer":
    target = os.environ.get("FAKE_TARGET", "우리")
    emit(ans(next((l for l in labels if target in texts[l]), labels[0])))
if mode == "first":
    emit(ans(labels[0]))
if mode == "equal":
    emit(ans("같음"))
if mode == "unsure":
    emit(ans("판단 불가", []))
if mode == "badquote":
    emit(ans(labels[0], [{"후보": l, "인용": "원문에 없는 문장"} for l in labels]))
if mode == "garbage":
    emit("도구를 실행했습니다: Read(design/BRIEF.md) → File does not exist")
if mode == "fail":
    sys.exit(1)
if mode == "sleep":
    time.sleep(5)
    emit(ans(labels[0]))
'''


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jr-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        self.cmd = f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"
        self.log = self.tmp / "log.jsonl"
        self.env = {"FAKE_LOG": str(self.log)}
        spec = self.tmp / "arbiter.md"
        spec.write_text("# 판정자 정의서\n| C1 | 연구실 적합성 |\n", encoding="utf-8")
        self.spec = spec
        self.cands = {}
        for cid, body in {"ours": "우리 원고입니다. 연구실 문단.", "c1": "비교 원고 하나. 일반 문단.",
                          "c2": "비교 원고 둘. 다른 문단."}.items():
            p = self.tmp / f"{cid}-v2-final.md"
            p.write_text(body + "\n", encoding="utf-8")
            self.cands[cid] = p
        self.run_dir = self.tmp / "design" / "results" / "judgments" / "r1"

    def plan(self, items=None, models=("haiku",), seed=1):
        items = items or [{"질문": "기준", "기준": "C1", "후보": ["ours", "c1"]},
                          {"질문": "기준", "기준": "C1", "후보": ["ours", "c2"]}]
        return judge.make_plan(self.run_dir, self.spec, self.cands, items, list(models),
                               rng=random.Random(seed))

    def execute(self, mode, **kw):
        old = dict(os.environ)
        os.environ.update(self.env, FAKE_MODE=mode)
        try:
            return judge.execute(self.run_dir, claude_cmd=self.cmd, **kw)
        finally:
            os.environ.clear()
            os.environ.update(old)

    def calls(self):
        return [json.loads(l) for l in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []


class Plan(Base):
    def test_plan_counts_and_files(self):
        plan = self.plan(models=("haiku", "sonnet"))
        self.assertEqual(len(plan["실행"]), 2 * 2 * 2)   # 항목 × 모델 × 순서 2
        for f in ("plan.json", "mapping.json", "input.json", "texts.json"):
            self.assertTrue((self.run_dir / f).exists(), f)

    def test_each_item_model_has_both_orders(self):
        plan = self.plan()
        pairs = {}
        for r in plan["실행"]:
            pairs.setdefault((r["항목"], r["모델"]), []).append(tuple(r["순서"]))
        for orders in pairs.values():
            self.assertEqual(sorted(orders), sorted([orders[0], orders[0][::-1]]))

    def test_labels_random_per_run_and_only_in_mapping(self):
        self.plan(models=("haiku", "sonnet", "opus"), seed=7)
        mapping = json.loads((self.run_dir / "mapping.json").read_text(encoding="utf-8"))
        labelsets = [tuple(sorted(m)) for m in mapping.values()]
        self.assertGreater(len(set(labelsets)), 1)
        plan_text = (self.run_dir / "plan.json").read_text(encoding="utf-8")
        for m in mapping.values():
            for label in m:
                self.assertNotIn(f'"{label}"', plan_text)

    def test_plan_is_fixed(self):
        self.plan()
        with self.assertRaises(FileExistsError):
            self.plan()

    def test_input_records_hashes_and_lengths(self):
        self.plan()
        inp = json.loads((self.run_dir / "input.json").read_text(encoding="utf-8"))
        self.assertEqual(len(inp["정의서 해시"]), 64)
        self.assertEqual(inp["지시 버전"], judge.INSTRUCTION_VERSION)
        self.assertEqual(set(inp["후보"]), {"ours", "c1", "c2"})
        self.assertEqual(inp["후보"]["ours"]["분량"], len("우리 원고입니다. 연구실 문단."))   # 동등화 뒤 (끝 줄바꿈 제거)
        self.assertEqual(inp["후보"]["ours"]["원본 분량"], len("우리 원고입니다. 연구실 문단.\n"))

    def test_bad_items(self):
        bad = [
            [{"질문": "기준", "후보": ["ours", "c1"]}],                    # 기준 ID 없음
            [{"질문": "기준", "기준": "C1", "후보": ["ours", "zz"]}],      # 모르는 후보
            [{"질문": "기준", "기준": "C1", "후보": ["ours", "ours"]}],    # 같은 후보
            [{"질문": "순위", "후보": ["ours", "c1"]}],                    # 모르는 질문
            [],
        ]
        for i, items in enumerate(bad):
            with self.assertRaises(ValueError, msg=items):
                judge.make_plan(self.tmp / f"bad{i}", self.spec, self.cands, items, ["haiku"])
        with self.assertRaises(ValueError):
            judge.make_plan(self.tmp / "bad-m", self.spec, self.cands,
                            [{"질문": "선호", "후보": ["ours", "c1"]}], [])


class Prompt(Base):
    def test_prompt_is_blind(self):
        self.plan()
        self.execute("prefer")
        for call in self.calls():
            p = call["prompt"]
            for word in ("ours", "c1", "c2", "v2-final", str(self.tmp), "우리 것", "시험"):
                self.assertNotIn(word, p)
            self.assertIn("판정자 정의서", p)
            self.assertIn("C1", p)

    def test_flags_and_neutral_cwd(self):
        self.plan()
        self.execute("prefer")
        call = self.calls()[0]
        a = call["args"]
        self.assertEqual(a[:1], ["-p"])
        self.assertEqual(a[a.index("--model") + 1], "haiku")
        self.assertEqual(a[a.index("--tools") + 1], "")
        for f in ("--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(f, a)
        self.assertEqual(a[a.index("--setting-sources") + 1], "project")
        self.assertEqual(a[a.index("--output-format") + 1], "json")
        for word in ("design-gate", "design", "jr-"):
            self.assertNotIn(word, call["cwd"])

    def test_preference_question(self):
        self.plan(items=[{"질문": "선호", "후보": ["ours", "c1"]}])
        self.execute("prefer")
        self.assertIn("긍정 판정", self.calls()[0]["prompt"])


class Parse(unittest.TestCase):
    TEXTS = {"K": "가나다라 마바사", "Q": "아자차카 타파하"}

    def out(self, inner, is_error=False):
        return json.dumps({"type": "result", "is_error": is_error, "result": inner}, ensure_ascii=False)

    def inner(self, choice, quotes=(("K", "가나다"), ("Q", "타파하"))):
        return json.dumps({"선택": choice, "근거": [{"후보": l, "인용": q} for l, q in quotes],
                           "이유": "x"}, ensure_ascii=False)

    def test_valid(self):
        r = judge.parse_output(self.out(self.inner("K")), self.TEXTS)
        self.assertEqual((r["상태"], r["선택"], r["유효"]), ("판정", "K", True))

    def test_fenced_json_is_accepted(self):
        r = judge.parse_output(self.out("```json\n" + self.inner("Q") + "\n```"), self.TEXTS)
        self.assertEqual((r["상태"], r["선택"]), ("판정", "Q"))

    def test_extra_text_is_technical_failure(self):
        r = judge.parse_output(self.out("판정합니다.\n" + self.inner("K")), self.TEXTS)
        self.assertEqual(r["상태"], "기술 실패")

    def test_not_json_outer_or_error(self):
        self.assertEqual(judge.parse_output("not json", self.TEXTS)["상태"], "기술 실패")
        self.assertEqual(judge.parse_output(self.out(self.inner("K"), True), self.TEXTS)["상태"], "기술 실패")

    def test_unknown_choice_is_technical_failure(self):
        self.assertEqual(judge.parse_output(self.out(self.inner("Z")), self.TEXTS)["상태"], "기술 실패")

    def test_bad_quote_is_invalid_judgment(self):
        r = judge.parse_output(self.out(self.inner("K", (("K", "가나다"), ("Q", "없는 말")))), self.TEXTS)
        self.assertEqual((r["상태"], r["유효"]), ("판정", False))
        self.assertIn("인용", r["무효 이유"])

    def test_choice_needs_quotes_from_both(self):
        r = judge.parse_output(self.out(self.inner("K", (("K", "가나다"),))), self.TEXTS)
        self.assertFalse(r["유효"])
        r = judge.parse_output(self.out(self.inner("같음", (("Q", "타파하"),))), self.TEXTS)
        self.assertFalse(r["유효"])

    def test_unsure_is_judgment_but_not_valid(self):
        r = judge.parse_output(self.out(self.inner("판단 불가", ())), self.TEXTS)
        self.assertEqual((r["상태"], r["선택"], r["유효"]), ("판정", "판단 불가", False))


class Execute(Base):
    def test_prefer_maps_through_labels(self):
        self.plan(models=("haiku", "sonnet"), seed=3)
        s = self.execute("prefer")
        self.assertEqual(s["완료"], 8)
        pairs = judge.collect(self.run_dir)
        self.assertEqual(len(pairs), 4)
        self.assertTrue(all(p["결론"] == "ours" for p in pairs))

    def test_first_position_bias_becomes_mismatch(self):
        self.plan()
        self.execute("first")
        self.assertTrue(all(p["결론"] == "불일치" for p in judge.collect(self.run_dir)))

    def test_equal(self):
        self.plan()
        self.execute("equal")
        self.assertTrue(all(p["결론"] == "같음" for p in judge.collect(self.run_dir)))

    def test_bad_quote_and_unsure_are_not_retried(self):
        for mode in ("badquote", "unsure"):
            with self.subTest(mode=mode):
                self.setUp()
                self.plan()
                s = self.execute(mode)
                self.assertEqual(len(self.calls()), 4)      # 재시도 없음
                self.assertEqual(s["완료"], 4)
                self.assertTrue(all(p["결론"] == "불일치" for p in judge.collect(self.run_dir)))

    def test_technical_failure_retried_once(self):
        self.plan()
        self.env["FAKE_COUNTER"] = str(self.tmp / "counter")
        s = self.execute("counter", workers=1)
        self.assertEqual(s["재시도 후 완료"], 4)
        self.assertEqual(len(self.calls()), 8)
        rec = json.loads((self.run_dir / "runs" / "1.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["상태"], "재시도 후 완료")
        self.assertEqual(len(rec["시도"]), 2)

    def test_retry_also_fails(self):
        for mode in ("garbage", "fail"):
            with self.subTest(mode=mode):
                self.setUp()
                self.plan(items=[{"질문": "선호", "후보": ["ours", "c1"]}])
                s = self.execute(mode)
                self.assertEqual(s["실행 실패"], 2)
                self.assertEqual(len(self.calls()), 4)
                self.assertEqual(judge.collect(self.run_dir)[0]["결론"], "실행 실패")

    def test_timeout_is_technical_failure(self):
        self.plan(items=[{"질문": "선호", "후보": ["ours", "c1"]}])
        s = self.execute("sleep", timeout=1)
        self.assertEqual(s["실행 실패"], 2)

    def test_finished_runs_are_not_rerun(self):
        self.plan()
        self.execute("prefer")
        before = (self.run_dir / "runs" / "1.json").read_text(encoding="utf-8")
        s = self.execute("first")
        self.assertEqual(s["건너뜀"], 4)
        self.assertEqual(len(self.calls()), 4)
        self.assertEqual((self.run_dir / "runs" / "1.json").read_text(encoding="utf-8"), before)

    def test_changed_text_after_plan_is_refused(self):
        self.plan()
        texts = self.run_dir / "texts.json"
        data = json.loads(texts.read_text(encoding="utf-8"))
        data["후보"]["ours"] = "바꾼 원고"
        texts.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.execute("prefer")

    def test_run_record_contents(self):
        self.plan()
        self.execute("prefer")
        rec = json.loads((self.run_dir / "runs" / "1.json").read_text(encoding="utf-8"))
        for k in ("번호", "모델", "항목", "프롬프트 해시", "시도", "상태", "판정"):
            self.assertIn(k, rec)
        self.assertIn("원본 출력", rec["시도"][0])
        self.assertNotIn("ours", json.dumps(rec, ensure_ascii=False))   # 실행 기록에도 후보 ID 없음


if __name__ == "__main__":
    unittest.main()

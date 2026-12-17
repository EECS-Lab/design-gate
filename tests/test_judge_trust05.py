"""공용 판정 도구 bin/judge.py — v0.5.0 판정자 에이전트 신뢰 보강.

AI1 판정 모델 고정: 실행 폴더 model-ids.json(별칭 → 첫 성공 호출의 modelUsage ID), 이후 호출은 ID로,
    Q1 결과 "모델 ID", Q1 신뢰를 쓰는 계획은 Q1 ID를 복사, 집계는 고정과 다르면 거부, 예전 Q1은 runs/에서 읽음
AI2 실제 판정자 일치 표시: BRIEF 소속 줄 → 방향 카드 Q1 줄·상태 표 평가하지 않은 차원 (보정됨이 아니면)
AI3 Q1 시운전: q1-pilot(연기 시험) → 멈춤이면 run 거부(--pilot-choice로만), 시운전은 Q1 집계에 넣지 않음
가짜 claude로 시험한다. 실제 claude 호출은 하지 않는다.
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
import random
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
import test_judge_q1plan as q1fx
import test_judge_cfgplan as cfgfx

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"

IDS = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}

FAKE = r'''
import json, os, re, sys
prompt = sys.stdin.read()
args = sys.argv[1:]
called = args[args.index("--model") + 1] if "--model" in args else None
log = os.environ.get("FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"model": called}, ensure_ascii=False) + "\n")
ids = json.loads(os.environ.get("FAKE_IDS", "{}"))
cnt = os.environ.get("FAKE_COUNTER")
if cnt:
    n = int(open(cnt).read()) if os.path.exists(cnt) else 0
    open(cnt, "w").write(str(n + 1))
    if n >= int(os.environ.get("FAKE_DRIFT_AFTER", "999999")):
        ids = json.loads(os.environ["FAKE_IDS2"])
if called == os.environ.get("FAKE_DEAD"):
    sys.exit(1)
mode = os.environ.get("FAKE_MODE", "avoid")
if mode == "fail":
    sys.exit(1)
cands = re.findall(r"^## 후보 (\S+)\n(.*?)(?=^## )", prompt, re.S | re.M)
labels = [l for l, _ in cands]
texts = {l: t.strip() for l, t in cands}
if mode == "avoid":
    want = [w for w in os.environ.get("FAKE_PICK", "").split("|") if w]
    bad = [b for b in os.environ.get("FAKE_AVOID", "바꾼|꾸준히").split("|") if b]
    choice = (next((l for l in labels if any(w in texts[l] for w in want)), None)
              or next((l for l in labels if not any(b in texts[l] for b in bad)), labels[0]))
elif mode == "equal":
    choice = "같음"
else:
    choice = labels[0]
q = [{"후보": l, "인용": texts[l].split("\n")[0][:8]} for l in labels]
out = {"type": "result", "is_error": False,
       "result": json.dumps({"선택": choice, "근거": q, "이유": "한 줄"}, ensure_ascii=False)}
if not os.environ.get("FAKE_NOUSAGE"):
    out["modelUsage"] = {ids.get(called, called): {"outputTokens": 10}}
print(json.dumps(out, ensure_ascii=False))
'''

FILL = [f" 실험을 꾸준히 기록합니다 {k}번." for k in range(1, 6)]


class FakeMixin:
    def fake_setup(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jt-"))
        (self.tmp / "fake.py").write_text(FAKE, encoding="utf-8")
        self.cmd = f"{shlex.quote(sys.executable)} {shlex.quote(str(self.tmp / 'fake.py'))}"
        self.log = self.tmp / "log.jsonl"
        self.env = {"FAKE_LOG": str(self.log), "FAKE_IDS": json.dumps(IDS)}

    def with_env(self, fn, **env):
        old = dict(os.environ)
        os.environ.update(self.env, **{k: str(v) for k, v in env.items()})
        try:
            return fn()
        finally:
            os.environ.clear()
            os.environ.update(old)

    def run_(self, run_dir, **env):
        kw = {k: env.pop(k) for k in ("pilot_choice", "retry_failed") if k in env}
        return self.with_env(lambda: judge.execute(run_dir, claude_cmd=self.cmd, **kw), **env)

    def pilot(self, run_dir, **env):
        return self.with_env(lambda: judge.run_pilot(run_dir, claude_cmd=self.cmd), **env)

    def called(self):
        return [json.loads(l)["model"] for l in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []


def q1_project(fill=False, models=("opus", "haiku")):
    """Q1 계획 (C1 제거 5개, fill이면 C2 채우기 5개, 일치 2쌍) — 실행 폴더를 돌려준다."""
    root, sp = q1fx.project(invalid=False)
    data = json.loads(sp.read_text(encoding="utf-8"))
    data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]
    if fill:
        for k, extra in enumerate(FILL, 1):
            (root / "s" / f"f{k}.md").write_text(q1fx.ORIG + extra, encoding="utf-8")
            data["민감"].append({"ID": f"F{k}", "기준": "C2", "변형": "채우기", "원본": "s/orig.md",
                                "변형 파일": f"s/f{k}.md", "원본 출처": "공개 사례 (R1)", "추가한 문장": [7]})
    sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    run = root / "design" / "results" / "q1" / "r1" / "run"
    judge.make_q1_plan(run, root, sp, list(models), rng=random.Random(3))
    return root, run


# ── AI1 ─────────────────────────────────────────────────────────

class ModelIdRead(unittest.TestCase):
    def out(self, usage):
        d = {"type": "result", "result": "{}"}
        if usage is not None:
            d["modelUsage"] = usage
        return json.dumps(d)

    def test_edge_table(self):
        f = judge.model_id_from_output
        self.assertEqual(f(self.out({"claude-opus-5-5": {}}), "opus"), "claude-opus-5-5")
        self.assertEqual(f(self.out({"claude-opus-5-5": {}, "claude-haiku-5-5": {}}), "opus"), "claude-opus-5-5")
        self.assertIsNone(f(self.out({"claude-opus-5-5": {}, "claude-opus-5-5-x": {}}), "opus"))   # 둘 다 별칭을 품음
        self.assertIsNone(f(self.out({"claude-sonnet-5-5": {}, "claude-haiku-5-5": {}}), "opus"))  # 별칭이 든 키 없음
        self.assertEqual(f(self.out({"claude-opus-5-5": {}, "claude-haiku-5-5": {}}), "claude-opus-5-5"), "claude-opus-5-5")
        self.assertIsNone(f(self.out(None), "opus"))
        self.assertIsNone(f("이건 JSON이 아님", "opus"))


class Pinning(FakeMixin, unittest.TestCase):
    def setUp(self):
        self.fake_setup()
        spec = self.tmp / "arbiter.md"
        spec.write_text("# 판정자 정의서\n| C1 | 연구실 적합성 |\n", encoding="utf-8")
        cands = {}
        for cid, body in {"ours": "우리 원고입니다.", "c1": "비교 원고 하나.", "c2": "비교 원고 둘."}.items():
            p = self.tmp / f"{cid}.md"
            p.write_text(body + "\n", encoding="utf-8")
            cands[cid] = p
        self.run_dir = self.tmp / "design" / "results" / "judgments" / "r1"
        items = [{"질문": "기준", "기준": "C1", "후보": ["ours", "c1"]}, {"질문": "기준", "기준": "C1", "후보": ["ours", "c2"]}]
        judge.make_plan(self.run_dir, spec, cands, items, ["opus", "haiku"], rng=random.Random(1))

    def runs(self):
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((self.run_dir / "runs").glob("*.json"))]

    def test_first_call_pins_then_id(self):
        self.run_(self.run_dir)
        pins = json.loads((self.run_dir / "model-ids.json").read_text(encoding="utf-8"))
        self.assertEqual(pins, {"opus": IDS["opus"], "haiku": IDS["haiku"]})
        calls = self.called()
        self.assertEqual(len(calls), 8)
        self.assertEqual(sum(1 for c in calls if c in ("opus", "haiku")), 2)       # 별칭마다 첫 호출만 별칭
        for r in self.runs():
            self.assertEqual(r["모델 ID"], IDS[r["모델"]])
            self.assertEqual(r["모델"] in ("opus", "haiku"), True)                  # 집계 키는 별칭 그대로

    def test_alias_drift_mid_run_is_absorbed(self):
        drift = dict(IDS, opus="claude-opus-6")
        self.run_(self.run_dir, FAKE_COUNTER=self.tmp / "n", FAKE_DRIFT_AFTER=2, FAKE_IDS2=json.dumps(drift))
        self.assertEqual({r["모델 ID"] for r in self.runs() if r["모델"] == "opus"}, {IDS["opus"]})
        judge.check_pins(self.run_dir)                                              # 거부 없음

    def test_dead_pinned_model_hint(self):
        self.run_dir.joinpath("model-ids.json").write_text(json.dumps({"opus": "claude-opus-4-1", "haiku": IDS["haiku"]}),
                                                           encoding="utf-8")
        s = self.run_(self.run_dir, FAKE_DEAD="claude-opus-4-1")
        self.assertEqual(s[judge.FAILED], 4)
        self.assertTrue(any("claude-opus-4-1" in x and "Q1을 다시" in x and "임시 게이트" in x for x in s.get("안내", [])), s)

    def test_check_pins_rejects_mismatch(self):
        self.run_(self.run_dir)
        self.run_dir.joinpath("model-ids.json").write_text(json.dumps({"opus": "claude-opus-6", "haiku": IDS["haiku"]}),
                                                           encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            judge.check_pins(self.run_dir)
        self.assertIn("opus", str(cm.exception))

    def test_unknown_ids_do_not_pin(self):
        self.run_(self.run_dir, FAKE_NOUSAGE=1)
        self.assertEqual(json.loads((self.run_dir / "model-ids.json").read_text(encoding="utf-8")), {})
        self.assertTrue(all(r["모델 ID"] is None for r in self.runs()))
        judge.check_pins(self.run_dir)


class Q1Ids(FakeMixin, unittest.TestCase):
    def setUp(self):
        self.fake_setup()

    def test_q1_result_records_ids(self):
        root, run = q1_project()
        self.assertEqual(self.pilot(run)["판정"], "정상")
        self.run_(run)
        r = judge.aggregate_q1(run, 0.05)
        self.assertEqual(r["모델 ID"], {"opus": IDS["opus"], "haiku": IDS["haiku"]})

    def test_two_ids_for_one_alias_rejected(self):
        root, run = q1_project()
        self.pilot(run)
        self.run_(run)
        rec = run / "runs" / "1.json"
        d = json.loads(rec.read_text(encoding="utf-8"))
        d["모델 ID"] = "claude-other"
        rec.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        alias = d["모델"]
        (run / "model-ids.json").unlink()
        with self.assertRaises(ValueError) as cm:
            judge.aggregate_q1(run, 0.05)
        self.assertIn(alias, str(cm.exception))
        self.assertIn("Q1을 다시", str(cm.exception))

    def test_old_result_backfilled_from_runs(self):
        root, run = q1_project()
        self.pilot(run)
        self.run_(run)
        judge.aggregate_q1(run, 0.05)
        res = run / "result.json"
        d = json.loads(res.read_text(encoding="utf-8"))
        d.pop("모델 ID")
        res.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        for p in (run / "runs").glob("*.json"):                                     # 0.5.0 전 기록: 모델 ID 칸 없음
            x = json.loads(p.read_text(encoding="utf-8"))
            x.pop("모델 ID", None)
            p.write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(judge.q1_model_ids(res), {"opus": IDS["opus"], "haiku": IDS["haiku"]})


class PlansCopyQ1Ids(unittest.TestCase):
    def project(self, ids=True):
        root = cfgfx.project()
        q = root / "design" / "results" / "q1" / "result.json"
        d = json.loads(q.read_text(encoding="utf-8"))
        if ids:
            d["모델 ID"] = {"opus": IDS["opus"], "sonnet": IDS["sonnet"]}
        else:
            d.pop("모델 ID", None)
        q.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        return root

    def pins(self, d):
        return json.loads((d / "model-ids.json").read_text(encoding="utf-8"))

    def test_q4_final_feedback_copy(self):
        root = self.project()
        res = root / "design" / "results"
        judge.make_q4_plan(res / "q4", root, rng=random.Random(1))
        judge.make_final_plan(res / "final", root)
        judge.make_feedback_plan(res / "fb", root, model="sonnet")
        want = {"opus": IDS["opus"], "sonnet": IDS["sonnet"]}
        self.assertEqual(self.pins(res / "q4"), want)
        self.assertEqual(self.pins(res / "final"), want)
        self.assertEqual(self.pins(res / "fb"), {"sonnet": IDS["sonnet"]})

    def test_unknown_q1_id_refuses_before_plan(self):
        root = self.project(ids=False)                                               # 결과에도 runs/에도 ID 없음
        with self.assertRaises(ValueError) as cm:
            judge.make_q4_plan(root / "design" / "results" / "q4", root, rng=random.Random(1))
        self.assertIn("Q1 모델 ID를 알 수 없음", str(cm.exception))
        self.assertFalse((root / "design" / "results" / "q4" / "plan.json").exists())


class Q4AgainstQ1(FakeMixin, unittest.TestCase):
    def setUp(self):
        self.fake_setup()

    def test_q4_rejects_other_model_than_q1(self):
        root = cfgfx.project(trust="민감만 확인")
        q = root / "design" / "results" / "q1" / "result.json"
        d = json.loads(q.read_text(encoding="utf-8"))
        d["모델 ID"] = {"opus": "claude-opus-5", "sonnet": "claude-sonnet-5"}
        q.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        run = root / "design" / "results" / "q4"
        judge.make_q4_plan(run, root, rng=random.Random(1))
        (run / "model-ids.json").write_text("{}", encoding="utf-8")                 # 0.5.0 전 계획처럼: 고정 없음
        self.run_(run)                                                               # 별칭 → 5-5로 풀림
        with self.assertRaises(ValueError) as cm:
            judge.aggregate_q4(run, 0.01, q)
        self.assertIn("Q1 때", str(cm.exception))


# ── AI2 ─────────────────────────────────────────────────────────

class RealAgreementMark(unittest.TestCase):
    def test_membership_parse(self):
        self.assertEqual(judge.arbiter_membership("판정자 집단 소속 (사용자): 예 — 재학생\n"), "예")
        self.assertEqual(judge.arbiter_membership("x\n판정자 집단 소속 (사용자): 아니오 — 교수 아님\n"), "아니오")
        self.assertIsNone(judge.arbiter_membership("판정자 유형: 판정자 에이전트\n"))

    def test_reason_by_membership(self):
        r = judge.real_agreement_reason
        self.assertIn("A3", r("판정자 집단 소속 (사용자): 아니오 — x\n"))
        self.assertIn("다음 제안", r("판정자 집단 소속 (사용자): 예 — x\n"))
        self.assertIn("소속 답 없음", r(""))

    def test_status_unevaluated_item(self):
        import test_judge_status as st
        p, paths = st.setup()
        items = st.status(p, paths)["평가하지 않은 차원"]
        hit = [i for i in items if i["종류"] == "실제 판정자 일치 미검증"]
        self.assertEqual(len(hit), 1, items)
        self.assertIn("민감만 확인", hit[0]["이유"])
        p, paths = st.setup(q4={"신뢰 상태": "보정됨", "기준별": {"C2": {"상태": "통과"}}, "전체 선호": {"상태": "통과"}})
        self.assertFalse([i for i in st.status(p, paths)["평가하지 않은 차원"] if i["종류"] == "실제 판정자 일치 미검증"])


import test_gate_v04 as g6                                                          # noqa: E402


class RealAgreementCard(g6.Base):
    def test_q1_line_marks_unless_calibrated(self):
        root = self.ready()
        b = root / "design" / "BRIEF.md"
        b.write_text(b.read_text(encoding="utf-8") + "\n판정자 집단 소속 (사용자): 아니오 — 심사 교수가 아님\n", encoding="utf-8")
        body = "\n".join(judge.direction_ready(root)[1])
        self.assertIn("실제 판정자 일치: 미검증 — 실제 판정자의 판정을 얻을 길 없음", body)
        q = root / "design" / "results" / "q1" / "result.json"
        d = json.loads(q.read_text(encoding="utf-8"))
        d.update({"신뢰 상태": "보정됨", "쓸 모델": ["opus"]})
        q.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.assertNotIn("실제 판정자 일치", "\n".join(judge.direction_ready(root)[1]))


# ── AI3 ─────────────────────────────────────────────────────────

class Pilot(FakeMixin, unittest.TestCase):
    def setUp(self):
        self.fake_setup()

    def test_plan_flag_and_gate(self):
        root, run = q1_project()
        self.assertTrue(json.loads((run / "q1-plan.json").read_text(encoding="utf-8"))["시운전 필요"])
        with self.assertRaises(ValueError) as cm:
            self.run_(run)
        self.assertIn("q1-pilot", str(cm.exception))
        self.assertEqual(self.called(), [])

    def test_selection_files_and_pins(self):
        root, run = q1_project(fill=True, models=("opus", "haiku"))
        r = self.pilot(run)
        pdir = run / "pilot"
        self.assertTrue((pdir / "pilot-plan.json").is_file() and (pdir / "pilot-result.json").is_file())
        self.assertFalse((pdir / "q1-plan.json").exists() or (pdir / "result.json").exists())
        plan = json.loads((pdir / "plan.json").read_text(encoding="utf-8"))
        q1 = json.loads((run / "plan.json").read_text(encoding="utf-8"))
        chosen = {(q1["항목"][x["항목"]]["기준"], q1["항목"][x["항목"]]["변형"], x["모델"]) for x in plan["실행"]}
        self.assertEqual(chosen, {("C1", "제거", "opus"), ("C2", "채우기", "opus"), ("C1", "제거", "haiku")})
        self.assertEqual(plan["실행 수"], 6)                                         # 3 항목·모델 × 순서 2
        self.assertEqual(r["판정"], "정상", r)
        self.assertEqual(json.loads((run / "model-ids.json").read_text(encoding="utf-8")),
                         {"opus": IDS["opus"], "haiku": IDS["haiku"]})
        self.assertIn("판단 근거 아님", r["성격"])

    def test_stops(self):
        cases = [({"FAKE_MODE": "fail"}, "기술 실패"),
                 ({"FAKE_MODE": "equal"}, "차이를 보지 않음"),
                 ({"FAKE_PICK": "바꾼"}, "가려내지 못함")]
        for env, why in cases:
            root, run = q1_project()
            r = self.pilot(run, **env)
            self.assertEqual(r["판정"], "멈춤", (env, r))
            self.assertTrue(any(why in x for x in r["멈춤 이유"]), (env, r))

    def test_fill_all_wrong_is_caution_only(self):
        root, run = q1_project(fill=True)
        r = self.pilot(run, FAKE_PICK="꾸준히", FAKE_AVOID="바꾼")                    # 제거는 원본, 채우기는 채운 글을 고름
        self.assertEqual(r["판정"], "주의", r)
        self.assertTrue(any("채우기" in x for x in r["주의"]))
        self.run_(run)                                                              # 주의는 막지 않는다

    def test_stop_blocks_run_unless_user_choice(self):
        root, run = q1_project()
        self.pilot(run, FAKE_MODE="equal")
        with self.assertRaises(ValueError) as cm:
            self.run_(run)
        self.assertIn("--pilot-choice", str(cm.exception))
        s = self.run_(run, pilot_choice="그대로 전체 실행해")
        self.assertEqual(s["완료"], json.loads((run / "plan.json").read_text(encoding="utf-8"))["실행 수"])
        ch = json.loads((run / "pilot-choice.json").read_text(encoding="utf-8"))
        self.assertEqual(ch["원문"], "그대로 전체 실행해")

    def test_pilot_not_counted_and_not_latest_q1(self):
        root, run = q1_project()
        self.pilot(run)
        self.run_(run)
        r = judge.aggregate_q1(run, 0.05)
        c1 = r["모델별"]["opus"]["민감"]["C1"]
        self.assertEqual(c1["승"] + c1["패"] + c1["동점"] + c1["실행 실패"], 5)        # 시운전 표본은 안 셈
        d, _ = judge.latest_q1(root, ["C1", "C2"])
        self.assertEqual(d, run)

    def test_old_q1_plan_without_flag_runs(self):
        root, run = q1_project()
        rec = json.loads((run / "q1-plan.json").read_text(encoding="utf-8"))
        rec.pop("시운전 필요")
        (run / "q1-plan.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        self.run_(run)
        self.assertTrue(self.called())

    def test_q1_line_shows_pilot_choice(self):
        root, run = q1_project()
        self.pilot(run, FAKE_MODE="equal")
        self.run_(run, pilot_choice="그대로 가")
        judge.aggregate_q1(run, 0.05)
        _, line = judge._q1_line(root, ["C1", "C2"])
        self.assertIn("시운전 멈춤을 사용자 선택으로 넘김: 그대로 가", line)


class Cli(FakeMixin, unittest.TestCase):
    def setUp(self):
        self.fake_setup()

    def cli(self, *args, **env):
        e = dict(os.environ, **self.env, DESIGN_GATE_CLAUDE=self.cmd, **{k: str(v) for k, v in env.items()})
        return subprocess.run([sys.executable, str(JUDGE), *map(str, args)], capture_output=True, text=True,
                              timeout=120, env=e)

    def test_pilot_then_run(self):
        root, run = q1_project()
        p = self.cli("run", run)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("q1-pilot", p.stdout + p.stderr)
        p = self.cli("q1-pilot", run, FAKE_MODE="equal")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("멈춤", p.stdout)
        p = self.cli("run", run, "--pilot-choice", "그대로 진행")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()

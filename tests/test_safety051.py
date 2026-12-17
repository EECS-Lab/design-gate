"""v0.5.1 안전 결함.

AJ1 승인을 카드를 연 세션에 묶기: gate-card 출력 줄 GATE-PENDING → PostToolUse가 대기 카드에 세션을 넣는다,
    on_prompt는 이 세션이 답할 수 있는 카드만 센 뒤 판별, 다른 세션·연 세션 모르는 카드는 알림만
AJ2 한 프로젝트 안 버전 맞추기: guard_gate가 design/.gate/hook.json, 도구는 그것과 비교해 경고(막지 않음), 기록
AJ3 원본을 한 번도 고르지 않은 민감 통과 → 판정 불가
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

from test_guards import HOOKS, ROOT, make_project, run_hook
from test_guards import tearDownModule  # noqa: F401
from test_ledger import CARD, approve_direction, card, gate, hook_json, kinds, new_project, user_says

sys.path.insert(0, str(HOOKS))
import ledger  # noqa: E402

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)
JUDGE = ROOT / "bin" / "judge.py"


def post_bash(p, stdout, sid, cwd=None):
    payload = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "session_id": sid, "cwd": str(cwd or p),
               "tool_input": {"command": "python3 gate-card.py …"},
               "tool_response": {"stdout": stdout, "stderr": "", "interrupted": False}}
    return run_hook("on_brief_write.py", payload, cwd or p)


def open_card(p, sid, kind="direction", cwd=None):
    """세션 sid가 Bash로 gate-card를 실행한 것처럼: 카드 대기 + PostToolUse 묶기."""
    code, out = card(p, kind)
    assert code == 0, out
    post_bash(p, out, sid, cwd)
    return out


def say_from(cwd, text, sid, project_env=None):
    payload = {"hook_event_name": "UserPromptSubmit", "prompt": text, "session_id": sid, "cwd": str(cwd)}
    return hook_json("on_prompt.py", payload, project_env or cwd)[0]


# ── AJ1 ─────────────────────────────────────────────────────────

class Binding(unittest.TestCase):










    def test_prompt_time_only_for_answerable(self):
        p = new_project()
        elsewhere = make_project(None)
        gate({"tool_name": "Read", "tool_input": {"file_path": str(p / "design" / "BRIEF.md")}, "cwd": str(elsewhere)},
             elsewhere, sid="R3")
        f = p / "design" / ".gate" / "prompts.jsonl"
        before = len(f.read_text().splitlines()) if f.is_file() else 0
        say_from(elsewhere, "아무 말", "R3")
        after = len(f.read_text().splitlines()) if f.is_file() else 0
        self.assertEqual(before, after)


# ── AJ2 ─────────────────────────────────────────────────────────

class Versions(unittest.TestCase):

    def test_mismatch_warning(self):
        p = new_project()
        g = p / "design" / ".gate"
        g.mkdir(parents=True, exist_ok=True)
        self.assertIsNone(judge.version_mismatch(p))                              # hook.json 없음 → 없음
        (g / "hook.json").write_text(json.dumps({"버전": judge.tool_info()[0], "경로": judge.tool_info()[1]}))
        self.assertIsNone(judge.version_mismatch(p))
        (g / "hook.json").write_text(json.dumps({"버전": "0.4.2", "경로": "/x/cache/0.4.2"}))
        w = judge.version_mismatch(p)
        self.assertIn("섞임", w)
        self.assertIn("0.4.2", w)




    def test_plan_and_run_records_carry_version(self):
        tmp = make_project(None)
        spec = tmp / "s.md"
        spec.write_text("# 판정자 정의서\n| C1 | x |\n", encoding="utf-8")
        a, b = tmp / "a.md", tmp / "b.md"
        a.write_text("가 글\n", encoding="utf-8")
        b.write_text("나 글\n", encoding="utf-8")
        plan = judge.make_plan(tmp / "run", spec, {"a": a, "b": b}, [{"질문": "기준", "기준": "C1", "후보": ["a", "b"]}], ["haiku"])
        self.assertEqual(plan["도구 버전"], judge.tool_info()[0])
        fake = tmp / "fake.py"
        fake.write_text("import sys\nsys.stdin.read()\nsys.exit(1)\n", encoding="utf-8")
        judge.execute(tmp / "run", claude_cmd=f"{sys.executable} {fake}")
        rec = json.loads((tmp / "run" / "runs" / "1.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["도구 버전"], judge.tool_info()[0])


# ── AJ3 ─────────────────────────────────────────────────────────

class NoOriginalPick(unittest.TestCase):
    def test_pass_without_original_pick_becomes_undecided(self):
        sens = {"C1": ["동점"] * 3 + ["승"] * 7}                                  # 제거 3 같음(동점) + 채우기 7 같음(승)
        r = judge.q1_model(sens, [], 0.01, picks={"C1": 0})
        self.assertEqual(r["민감"]["C1"]["상태"], "판정 불가")
        self.assertIn("원본을 한 번도", r["민감"]["C1"]["이유"])
        self.assertFalse(r["민감 통과"])
        r = judge.q1_model(sens, [], 0.01, picks={"C1": 1})
        self.assertEqual(r["민감"]["C1"]["상태"], "통과")
        r = judge.q1_model(sens, [], 0.01)                                        # picks 없음 = 예전 호출
        self.assertEqual(r["민감"]["C1"]["상태"], "통과")

    def test_aggregate_counts_picks_and_rule_version(self):
        import test_judge_q1plan as q1fx
        root, sp = q1fx.project(invalid=False)
        data = json.loads(sp.read_text(encoding="utf-8"))
        data["민감"] = [x for x in data["민감"] if x["기준"] == "C1"]
        sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        run = root / "design" / "results" / "q1" / "r1" / "run"
        plan = judge.make_q1_plan(run, root, sp, ["haiku"])
        mapping = json.loads((run / "mapping.json").read_text(encoding="utf-8"))
        (run / "runs").mkdir()
        for r in plan["실행"]:
            it = plan["항목"][r["항목"]]
            want = it.get("원본") or it.get("긍정")
            label = next(l for l, c in mapping[str(r["번호"])].items() if c == want)
            (run / "runs" / f"{r['번호']}.json").write_text(json.dumps(
                {"번호": r["번호"], "모델": r["모델"], "항목": r["항목"], "상태": "완료",
                 "판정": {"선택": label, "유효": True}}, ensure_ascii=False), encoding="utf-8")
        res = judge.aggregate_q1(run, 0.05)
        self.assertEqual(res["모델별"]["haiku"]["민감"]["C1"]["원본 선택"], 5)
        self.assertEqual(res["규칙 버전"], "q1-2")
        self.assertEqual(res["도구 버전"], judge.tool_info()[0])


if __name__ == "__main__":
    unittest.main()

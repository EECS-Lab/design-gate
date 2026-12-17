"""v0.5.4 관찰 기록 반영.

AM1 hook이 설치 사본이 아닌 곳에서 돌면 프로젝트와 상관없이 세션마다 한 번 알린다 (Claude + 사용자 화면)
AM2 자동 메시지(에이전트 보고·작업 알림)는 승인으로 판별하지 않고, 시각도 기록하지 않는다
AM3·AM4 문서 규칙 — 문구가 있는지만
AM5 승인 기록·대기 카드를 사용자 화면에, gate-card withdraw, 몇 번째 메시지에서 승인됐는지(nth)
실행: python3 -m unittest discover -s tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_guards import HOOKS, ROOT, _TMP, make_project, run_hook
from test_guards import tearDownModule  # noqa: F401
from test_ledger import card, kinds, new_project
from test_safety051 import open_card, post_bash

sys.path.insert(0, str(HOOKS))
import ledger  # noqa: E402


def say(cwd, text, sid):
    """UserPromptSubmit → (Claude에게 가는 말, 사용자 화면에 뜨는 말)."""
    payload = {"hook_event_name": "UserPromptSubmit", "prompt": text, "session_id": sid, "cwd": str(cwd)}
    _, proc = run_hook("on_prompt.py", payload, cwd)
    if not proc.stdout.strip():
        return "", ""
    out = json.loads(proc.stdout)
    return out.get("hookSpecificOutput", {}).get("additionalContext", ""), out.get("systemMessage", "")


def prompt_times(p):
    f = ledger.gate_dir(p) / "prompts.jsonl"
    return len(f.read_text().splitlines()) if f.is_file() else 0


def refusals(p):
    f = ledger.gate_dir(p) / "refusals.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.is_file() else []


# ── AM1 ─────────────────────────────────────────────────────────





# ── AM2 ─────────────────────────────────────────────────────────





# ── AM3·AM4 (문서 규칙) ─────────────────────────────────────────



# ── AM5 ─────────────────────────────────────────────────────────





if __name__ == "__main__":
    unittest.main()

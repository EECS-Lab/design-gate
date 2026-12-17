"""7단계 부담 시험 측정 (정본 §11 7단계: 방향 합의 소요 시간, 호출 수, 잘못 막힌 횟수).

- gate-card가 카드를 열지 않으면 design/.gate/refusals.jsonl에 남긴다 (시각·카드·문제). 승인 hook의 재확인 실패도.
- judge.py burden <프로젝트>: 원장 시작 → 방향 승인 경과, 판정 실행별 호출 수·초·실패, 에이전트 기록 수, 막힘 목록
  (잘못 막혔는지는 사용자가 표시 — 도구는 목록만) → design/results/burden.json
실행: python3 -m unittest discover -s tests
"""
import json
import subprocess
import sys
import unittest

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401
from test_ledger import approve_direction, new_project, ledger

JUDGE = ROOT / "bin" / "judge.py"
CARD = ROOT / "bin" / "gate-card.py"




if __name__ == "__main__":
    unittest.main()

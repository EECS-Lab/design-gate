"""시험용: v0.5 승인 원장(design/.gate/ledger.jsonl)의 꼴을 만든다.

v1.0의 hooks/ledger.py는 원장을 읽기만 한다. 옛 원장이 남은 프로젝트에서의 동작을 시험하려면
원장 줄이 필요해서, 쓰는 쪽은 시험에만 둔다 (사슬 해시는 읽는 쪽이 보지 않으므로 넣지 않는다).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
import ledger  # noqa: E402


def append(root, rec):
    n = len(ledger.entries(root))
    rec = dict(rec, i=n, ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    ledger.gate_dir(root).mkdir(parents=True, exist_ok=True)
    with ledger.ledger_path(root).open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def ensure_init(root, session=""):
    if ledger.ledger_path(root).exists():
        return
    state = Path(root) / "design" / "STATE"
    phase = "design"
    if state.is_file():
        for line in state.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("phase="):
                phase = line.split("=", 1)[1].strip() or "design"
    rec = {"kind": "init", "phase": phase, "session": session}
    if phase in ("build", "done"):
        rec["verify"] = ledger.verify_hashes(root)
    append(root, rec)

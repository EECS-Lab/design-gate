"""옛 승인 원장을 읽는 도우미 (v1.0에서 남긴 부분).

v1.0은 카드·승인 원장을 쓰지 않는다. 이 파일은 원장에 **쓰지 않고**, 두 곳이 읽는 것만 남겼다:
  - hooks/guard_external.py — v0.5 때 착수 승인으로 고정된 외부 행동 목록(design/verify/EXTERNAL)이
    아직 효력이 있는지 (원장이 없는 v1.0 프로젝트는 매번 묻는다), 판정 기록 남기기
  - bin/judge.py — 검증 코드가 옛 착수 고정본과 같은지 (판정자 모듈)
"""
import hashlib
import json
import re
import time
from pathlib import Path



SKIP_FILES = re.compile(r"(__pycache__|\.pyc$|\.DS_Store$)")


def gate_dir(root):
    return Path(root) / "design" / ".gate"


def ledger_path(root):
    return gate_dir(root) / "ledger.jsonl"


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_hashes(root):
    root = Path(root)
    vdir = root / "design" / "verify"
    out = {}
    if vdir.is_dir():
        for f in sorted(vdir.rglob("*")):
            if f.is_file() and not SKIP_FILES.search(str(f)):
                out[f.relative_to(root).as_posix()] = file_sha(f)
    return out


def entries(root):
    f = ledger_path(root)
    if not f.is_file():
        return []
    out = []
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                out.append({"kind": "corrupt"})
    return out


def ledger_phase(root):
    phase = None
    for e in entries(root):
        if e.get("kind") in ("init", "phase"):
            phase = e.get("phase")
    return phase


def baseline(root):
    """(마지막으로 고정된 검증 코드 해시, 그 뒤 unlock 승인된 파일 집합)."""
    es = entries(root)
    idx, base = -1, None
    for i, e in enumerate(es):
        if "verify" in e and (e.get("kind") == "init" or e.get("card") in ("kickoff", "completion")):
            idx, base = i, e["verify"]
    unlocked = set()
    for e in es[idx + 1:]:
        if e.get("kind") == "approve" and e.get("card") == "unlock":
            unlocked.update(e.get("targets", []))
    return base, unlocked


EXTERNAL_REL = "design/verify/EXTERNAL"


EXTERNAL_KINDS = ("push", "pr", "publish", "deploy", "send")


def parse_external(text):
    """`<종류>: <대상> — <설명>` 줄들 → [{n, kind, target, glob, note, raw}]. push의 대상은 `<원격 주소> <브랜치 글롭>`."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line == "없음":
            continue
        m = re.match(r"^(\w+)\s*:\s*(.+)$", line)
        if not m or m.group(1) not in EXTERNAL_KINDS:
            continue
        rest = re.split(r"\s+[—–-]{1,2}\s+", m.group(2), maxsplit=1)
        target, note = rest[0].strip(), (rest[1].strip() if len(rest) > 1 else "")
        e = {"n": len(out) + 1, "kind": m.group(1), "target": target, "glob": "", "note": note, "raw": line}
        if e["kind"] == "push":
            parts = target.split()
            if len(parts) != 2:
                continue
            e["target"], e["glob"] = parts
        out.append(e)
    return out


def external_effective(root):
    """(목록 | None, 이유). 착수·완료 카드로 고정된 해시와 지금 파일이 같을 때만 효력 (unlock 뒤 고친 목록은 효력 없음)."""
    root = Path(root)
    if not ledger_path(root).is_file():          # v1.0: 카드·원장이 없다 → 목록 없이 매번 묻는다
        return None, "v1.0은 합의 목록을 쓰지 않고 밖으로 나가는 행동을 매번 확인합니다"
    if ledger_phase(root) not in ("build", "done"):
        return None, "착수 승인 전이라 합의한 목록이 아직 없습니다"
    frozen = None
    for e in entries(root):
        if e.get("kind") == "approve" and e.get("card") in ("kickoff", "completion") and "verify" in e:
            frozen = e["verify"].get(EXTERNAL_REL)
    if not frozen:
        return None, "착수 때 합의한 외부 행동 목록이 없습니다"
    f = root / EXTERNAL_REL
    if not f.is_file() or file_sha(f) != frozen:
        return None, "외부 행동 목록이 착수 때 승인된 내용과 달라 효력이 없습니다"
    return parse_external(f.read_text(encoding="utf-8", errors="replace")), ""


def log_external(root, rec):
    """판정 기록 (부담 측정·사후 확인용, 승인 근거 아님). 사용자가 창에서 무엇을 눌렀는지는 hook이 알 수 없다."""
    try:
        gate_dir(root).mkdir(parents=True, exist_ok=True)
        with (gate_dir(root) / "external.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, **rec), ensure_ascii=False) + "\n")
    except OSError:
        pass

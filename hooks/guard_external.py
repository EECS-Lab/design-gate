"""강제 2 (§4.4 1차, v0.5.3 AL1~AL4): 되돌리기 어려운 실행 전 사용자 확인.

v1.1.1: 명령을 따옴표·heredoc·주석을 가려 조각으로 나누고(segments), 조각마다 PATTERNS를 댄다. 둘째 줄부터의 명령,
npx·/bin/rm·`bash -c` 같은 다른 표기를 잡고, 데이터일 뿐인 글자는 묻지 않는다. 실수를 막는 장치이지 일부러 숨긴 명령은
못 막는다: 프로그램 안의 삭제(python의 shutil.rmtree), 스크립트 파일 안의 명령, 별칭은 보지 못한다.

v0.5.3이 더한 것:
- AL2 권한 창 문구: **무엇을 허락하는지**(행동·대상·수량)와 **왜 허락이 필요한지**(되돌릴 수 없음 / 합의 밖 /
  합의했지만 회수 불가)를 hook이 확인한 사실로 쓴다. 확인하지 못한 것은 "확인하지 못함"으로 쓴다.
  **되돌릴 수 없는 일을 왜 해도 되는지**는 hook이 알 수 없어 Claude가 적은 말을 "확인한 것은 아님" 표시와 함께 옮긴다 —
  Bash 설명 칸(없으면 대화의 직전 말)의 `목적: … | 괜찮은 이유: … | 다른 방법: …`. 빠진 답은 "적지 않았습니다"로 뜬다.
- AL1 등급: 되살릴 길 있음 / 로컬 복구 불가 / 밖으로 나감. 묻지 않는 것은 `_scratch/` 안 삭제(정해진 모양)뿐.
- AL3 합의 대조: 착수 때 승인된 design/verify/EXTERNAL 과 대조. 목록과 맞는 단순한 push만 묻지 않는다.
- AL4 기록: design/.gate/external.jsonl. 통과한 push는 on_prompt가 다음 사용자 메시지 때 알린다.
- 실패하면 묻는다: 예외·마감(5초) 초과는 통과가 아니라 ask. (Claude Code는 hook이 죽거나 시간 초과되면 도구를 그대로 실행한다.)

"통과"는 말없이 끝내는 것이다 (permissionDecision allow를 주지 않는다 — 설계 게이트가 묻지 않을 뿐, 허락을 대신 주지 않는다).
"""
import fnmatch
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import _SEP, _resolve, base_dirs, decide, gate_roots, paths_in_command, read_input  # noqa: E402

# 명령 앞에 붙어도 실행되는 명령은 그대로인 것: 변수 지정, sudo·time 류, 셸 예약어, 패키지 실행기(npx 등), xargs
WRAP = (r"(?:(?:\w+=(?:\"[^\"]*\"|'[^']*'|[^\s'\"]*)|sudo(?:\s+-u\s+\S+)?|command|builtin|exec|env|time|nohup|timeout\s+\S+"
        r"|then|do|else|elif|if|while|until|!|\{|npx|bunx|(?:pnpm|yarn)\s+dlx|npm\s+exec|bun\s+x"
        r"|xargs(?:\s+-\S+(?:\s+\d+)?)*)(?:\s+--?[\w-]*(?:=\S+)?)*\s+)*")
# 명령 구분자 뒤 또는 맨 앞에서 시작하는 명령만 본다 (grep -r rm src 같은 인자 오탐 방지). `\rm`·`/bin/rm` 도 rm 이다
START = r"(?:^\s*|[;&|(]\s*|\bsudo\s+|\bxargs\s+)" + WRAP + r"\\?(?:[\w.~/$-]*/)?"
# git 전역 옵션(-C 경로, -c 키=값, --git-dir=… 등)을 건너뛴 뒤의 하위 명령을 본다 (v0.1.1)
GIT = r"\bgit(?:\s+-[Cc]\s+\S+|\s+--[\w-]+(?:=\S+)?)*\s+"
GH = START + r"gh\s+(?:-R\s+\S+\s+)?"
METHOD = r"['\"]?(?:POST|PUT|PATCH|DELETE)\b"
# (종류, 패턴, 행동) — 행동은 문구를 고르는 이름 (v0.5.3). 조각(segments) 하나씩에 대어 본다 (v1.1.1)
PATTERNS = [
    ("삭제", START + r"(rm|rmdir|unlink|trash|shred)(?![\w./-])", "rm"),
    ("삭제", START + r"find\b.*\s(?:-delete\b|-(?:exec|execdir|ok|okdir)\s+(?:\S*/)?(?:rm|rmdir|unlink|trash|shred)\s)", "find"),
    ("삭제", GIT + r"(clean\b|reset\s+--hard|branch\s+-D|push\s+\S*\s*--delete)", "gitdel"),
    ("삭제", START + GIT + r"(?:stash\s+(?:drop|clear)\b|checkout\s+(?:\S+\s+)*?(?:--\s+\S|\.(?:\s|$))"
     r"|restore\b(?!(?=.*\s(?:--staged|-S)\b)(?!.*\s(?:--worktree|-W)\b)))", "gitdel"),
    ("배포·공개", GIT + r"push\b", "push"),
    ("배포·공개", START + r"(npm|yarn|pnpm)\s+publish\b", "publish"),
    ("배포·공개", START + r"(?:npm|yarn|pnpm|bun)\s+(?:run\s+)?(?:deploy|release|publish)(?::\S+)?(?=\s|$)", "deploy"),
    ("배포·공개", START + r"(?:(?:vercel|netlify|fastlane|flyctl)|eas\s+(?:submit|build)|firebase\s+deploy)\b", "deploy"),
    ("배포·공개", START + r"wrangler(?:@\S+)?\s+(?:(?:pages|versions)\s+)?(?:deploy|publish|delete|rollback|secret\s+(?:put|delete|bulk))\b"
     r"(?!.*\s--dry-run)", "deploy"),
    ("배포·공개", r"\bxcrun\s+altool\b|\bdocker\s+push\b|\bgh\s+(release\s+create|pr\s+(create|merge)|repo\s+create)\b", "gh"),
    ("전송", GH + r"(?:release\s+(?:delete|upload|edit)|pr\s+(?:close|comment|review|edit|reopen|ready)"
     r"|repo\s+(?:delete|edit|archive|rename)|issue\s+(?:create|comment|close|delete|edit|reopen|transfer)"
     r"|gist\s+(?:create|delete|edit)|workflow\s+run|secret\s+(?:set|delete))\b", "ghwrite"),
    # gh api: 쓰기 메서드이거나, 필드를 주면 기본이 POST (GET을 적었거나 graphql 조회면 읽기)
    ("전송", GH + r"api\b(?:(?=.*\s(?:-X\s*|--method[=\s]\s*)" + METHOD + r")"
     r"|(?!.*\s(?:-X\s*|--method[=\s]\s*)GET\b)(?!.*\bgraphql\b(?!.*\bmutation\b))(?=.*\s(?:-f|-F|--field|--raw-field|--input)\b))", "ghwrite"),
    ("전송", r"\bcurl\b.*\s(?:(?:-[a-zA-Z]*X\s*|--request[=\s]\s*)" + METHOD +
     r"|-[a-zA-Z]*[dFT](?=[\s'\"@{]|$)|-[dFT]\b|--(?:data\S*|json|form\S*|upload-file)\b)", "curl"),
    ("전송", r"\bwget\b.*--post-", "curl"),
    ("전송", START + r"(scp|sftp|mail|sendmail|mutt)(?![\w./-])", "send"),
    ("전송", r"\brsync\b.*\S+:\S*", "send"),
]
# hooks.json 의 matcher 와 같은 목록이어야 한다 (tests/test_guard_gaps.py 가 확인)
MCP_EXTERNAL = re.compile(r"^mcp__.*__(send.*|post_.*|reply.*|forward|delete.*|trash.*|share_file|publish.*|edit_version"
                          r"|respond_to_event|create_event|update_event|create_pull_request)$")

DEADLINE = 5.0            # hook 전체 마감 (hooks.json 제한 10초 안). 넘으면 그때까지 아는 것으로 묻는다
ALARM = 8                 # 마지막 안전망: 이 시간에도 안 끝났으면 묻고 끝낸다
COUNT_CAP = 5000          # 파일 세기 상한
T0 = time.time()
RECOVER, LOCAL, OUT = 1, 2, 3
LABEL = {RECOVER: "되살릴 길 있음", LOCAL: "로컬 복구 불가", OUT: "밖으로 나감"}
DEL_VERBS = ("rm", "rmdir", "unlink", "trash", "shred")
UNREAD = re.compile(r"[$`*?\[\]{}()<>]")          # 실행 때 정해지는 대상 (변수·글롭·치환) — hook이 미리 읽을 수 없다
NO_AGREE = "해당 없음 (합의 목록은 밖으로 나가는 행동만 다룹니다)"


class Timeout(Exception):
    pass


def left():
    return DEADLINE - (time.time() - T0)


def git(cwd, *args):
    """로컬 git 조회 (네트워크 없음). (종료 코드, 출력). 마감이 지났으면 Timeout."""
    if left() <= 0:
        raise Timeout()
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env,
                           timeout=max(0.2, min(2.0, left())))
    except subprocess.TimeoutExpired:
        raise Timeout()
    except OSError:
        return 127, ""
    return p.returncode, p.stdout.strip()


def toks(seg):
    try:
        return shlex.split(seg, posix=True)
    except ValueError:
        return seg.split()


def short(p, base=None):
    s = str(p)
    for b in ([base] if base else []) + [Path.home()]:
        try:
            r = Path(p).relative_to(b)
            return (str(r) if b is base else "~/" + str(r)) or "."
        except (ValueError, TypeError):
            continue
    return s


class Finding:
    def __init__(self, level, what, reasons, seg, kind="", sub="", agree=NO_AGREE, target=""):
        self.level, self.what, self.reasons, self.seg = level, what, list(reasons), seg
        self.kind, self.sub, self.agree, self.target = kind, sub, agree, target

    def label(self):
        return LABEL[self.level] + (f" · {self.sub}" if self.sub else "")


# ---------- 문구 ----------
PURPOSE = ""          # Claude가 적은 설명 (hook이 확인한 사실이 아님). main()이 채운다
# 설명 칸의 세 답: `목적: … | 괜찮은 이유: … | 다른 방법: …` (v0.5.3 — 사용자 요구: 되돌릴 수 없는 일을 왜 해도 되는지)
ANSWERS = [("why", "왜 필요한가", r"목적|왜 필요한가|why"),
           ("ok", "되돌릴 수 없어도 괜찮은 이유", r"괜찮은 이유|잃어도 되는 이유|why ok|loss ok"),
           ("alt", "되돌릴 수 있는 다른 방법", r"다른 방법|되돌릴 수 있는 방법|alternative")]
_MARK = re.compile(r"(?:^|[|/·\n]\s*|\s)(" + "|".join(p for _, _, p in ANSWERS) + r")\s*[:：]\s*", re.I)
NOT_WRITTEN = "Claude가 적지 않았습니다 — 대화에서 답을 듣고 결정하세요."


def split_answers(text):
    """설명 글 → {why, ok, alt}. 표시가 하나도 없으면 글 전체를 why로 본다."""
    text = (text or "").strip()
    marks = list(_MARK.finditer(text))
    if not marks:
        return {"why": text} if text else {}
    out = {}
    for i, m in enumerate(marks):
        key = next(k for k, _, p in ANSWERS if re.fullmatch(p, m.group(1), re.I))
        body = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        out.setdefault(key, one_line(body.strip(" |/·"), 200))
    head = text[:marks[0].start()].strip(" |/·")
    if head and "why" not in out:
        out["why"] = one_line(head, 200)
    return {k: v for k, v in out.items() if v}


def purpose_lines(level=None):
    """Claude의 설명 줄들. 되살릴 길이 있는 행동은 '왜 필요한가'만 묻는다."""
    ans = split_answers(PURPOSE)
    keys = ANSWERS[:1] if level == RECOVER else ANSWERS
    head = "Claude의 설명 (hook이 확인한 것은 아님)"
    if len(keys) == 1:
        return [f"{head} — {keys[0][1]}: {ans.get(keys[0][0]) or NOT_WRITTEN}"]
    return [head] + [f"· {ko}: {ans.get(k) or NOT_WRITTEN}" for k, ko, _ in keys]      # 머리말은 한 번만


def one_line(text, limit=240):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[:limit - 1] + "…"


def purpose_from(data, ti, tool):
    """왜 하려는지: Bash는 명령의 설명 칸, 그 밖(MCP)은 대화 기록에서 Claude가 직전에 쓴 말의 끝부분."""
    if tool == "Bash" and (ti.get("description") or "").strip():
        return ti["description"].strip()[:900]
    try:
        path = data.get("transcript_path")
        if not path:
            return ""
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 400_000))
            lines = fh.read().decode("utf-8", errors="replace").splitlines()
        import json as _json
        for line in reversed(lines):
            try:
                d = _json.loads(line)
            except ValueError:
                continue
            msg = d.get("message") or {}
            if d.get("type") == "user" and isinstance(msg.get("content"), str):
                return ""                      # 이번 차례에 Claude가 쓴 말이 없음
            if d.get("type") == "assistant" and isinstance(msg.get("content"), list):
                texts = [b.get("text", "") for b in msg["content"] if isinstance(b, dict) and b.get("type") == "text"]
                if any(t.strip() for t in texts):
                    t = " ".join(texts).strip()
                    if _MARK.search(t):
                        return t[-900:]
                    t = re.sub(r"\s+", " ", t)
                    return ("…" + t[-199:]) if len(t) > 200 else t
    except Exception:
        return ""
    return ""


def message(findings, note=""):
    fs = sorted(findings, key=lambda f: -f.level)
    top = fs[0]
    lines = [f"[설계 게이트] {top.label()} — {top.what}"] + purpose_lines(top.level) + [
        "hook이 확인한 사실 — 허락이 필요한 이유: " + " ".join(top.reasons),
        "합의 여부: " + top.agree]
    for f in fs[1:4]:
        lines.append(f"함께 실행되는 것: [{f.label()}] {f.what} — {' '.join(f.reasons)}")
    if len(fs) > 4:
        lines.append(f"함께 실행되는 것: 그 밖에 {len(fs) - 4}건")
    if note:
        lines.append(note)
    lines.append("원문: " + top.seg[:200])
    return "\n".join(lines)


def generic(kind, seg, why="세부는 확인하지 못했습니다"):
    """세부를 읽지 못했을 때의 문구 — 그래도 무엇을, 왜를 말한다."""
    if kind == "삭제":
        return Finding(LOCAL, "삭제 명령 실행 (대상을 확인하지 못함)",
                       [f"삭제는 되돌릴 수 없을 수 있습니다. {why}."], seg, "delete")
    if kind == "전송":
        return Finding(OUT, "이 컴퓨터 밖으로 데이터 보내기 (대상을 확인하지 못함)",
                       [f"밖으로 보낸 것은 회수할 수 없습니다. {why}."], seg, "send", "전송", "확인하지 못함")
    return Finding(OUT, "이 컴퓨터 밖으로 올리거나 공개하기 (대상을 확인하지 못함)",
                   [f"밖으로 나간 것은 다른 사람이 볼 수 있고 회수하기 어렵습니다. {why}."], seg, "publish", "배포·공개",
                   "확인하지 못함")


# ---------- 삭제 ----------
def count_files(path):
    """(파일 수, 상한 넘음, 안에 .git 있음)."""
    if path.is_symlink() or path.is_file():
        return 1, False, path.name == ".git"
    if not path.is_dir():
        return 0, False, False
    n, has_git = 0, (path / ".git").exists()
    for d, dirs, files in os.walk(path):
        if ".git" in dirs or ".git" in files:
            has_git = True
        n += len(files)
        if n > COUNT_CAP or left() <= 0:
            return n, True, has_git
    return n, False, has_git


def gate_hit(real, roots):
    """이 삭제가 설계 게이트를 끄는가 (design/ 자체, 그 위 폴더, STATE·.gate)."""
    for r in roots:
        d = Path(os.path.realpath(r)) / "design"
        for key in (d, d / "STATE", d / ".gate"):
            if real == key or real in key.parents:
                return True
        if (d / ".gate") in real.parents:
            return True
    return False


def delete_finding(seg, cwd, cwd_known, roots):
    t = toks(seg)
    while t and (re.match(r"^\w+=", t[0]) or t[0] in ("command", "env", "time", "then", "do", "else", "{")):
        t = t[1:]
    verb = os.path.basename(t[0]) if t else ""
    if verb not in DEL_VERBS:
        return Finding(LOCAL, "삭제 명령 실행 (대상을 확인하지 못함)",
                       ["다른 명령(sudo·xargs·괄호 등)을 거쳐 실행되는 삭제라 무엇이 지워질지 hook이 미리 읽지 못했습니다.",
                        "삭제는 되돌릴 수 없을 수 있어 확인합니다."], seg, "delete")
    args = [a for a in t[1:] if not a.startswith("-")]
    if not args or UNREAD.search(seg):
        return Finding(LOCAL, "삭제 명령 실행 (대상을 확인하지 못함)",
                       ["지울 대상이 실행 때 정해지는 명령(변수·글롭·명령 치환)이라 무엇이 지워질지 hook이 미리 읽지 못했습니다.",
                        "삭제는 되돌릴 수 없을 수 있어 확인합니다."], seg, "delete")
    base = Path(os.path.realpath(roots[0])) if roots else None
    total = capped = untracked = modified = outside = missing = 0
    has_git = kills_gate = False
    names = []
    for a in args:
        lex = _resolve(cwd, a)          # 링크를 푼 실제 경로
        names.append(short(lex, base))
        if not (lex.exists() or lex.is_symlink()):
            missing += 1
            continue
        n, cap, g = count_files(lex)
        total, capped, has_git = total + n, capped or cap, has_git or g
        kills_gate = kills_gate or gate_hit(lex, roots)
        where = lex if lex.is_dir() else lex.parent
        rc, top = git(where, "rev-parse", "--show-toplevel")
        if rc != 0 or not top:
            outside += n or 1
            continue
        rc, out = git(where, "status", "--porcelain", "-uall", "--ignored", "--ignore-submodules=none", "--", str(lex))
        if rc != 0:
            outside += n or 1
            continue
        for line in out.splitlines():
            if line.startswith(("??", "!!")):
                untracked += 1
            else:
                modified += 1
        rc, tracked = git(where, "ls-files", "--", str(lex))
        if rc == 0 and not tracked and not out:
            outside += n or 1              # 추적도 안 되고 상태도 안 나옴 (빈 폴더 등) — git 사본 없음
    shown = ", ".join(names[:3]) + (f" 외 {len(names) - 3}곳" if len(names) > 3 else "")
    cnt = f"{COUNT_CAP}개 넘게" if capped else f"{total}개"
    what = f"파일 {cnt} 삭제 ({shown})"
    if verb == "rmdir":
        what = f"빈 폴더 삭제 ({shown})"
    reasons = []
    if not cwd_known:
        reasons.append("앞에서 폴더를 옮기는 명령을 hook이 따라가지 못해, 위 경로와 수는 실제와 다를 수 있습니다 (확인하지 못함).")
    if missing == len(args):
        return Finding(RECOVER, f"삭제 명령 실행 — 대상이 지금은 없습니다 ({shown})",
                       reasons + ["지금 이 경로에는 지워질 것이 없습니다. 삭제 명령이라 확인합니다."], seg, "delete")
    if kills_gate:
        reasons.append("design/ 이 지워지면 승인 원장과 합의 기록이 사라지고, 이 프로젝트에서 설계 게이트가 꺼집니다.")
    if has_git:
        reasons.append("저장소 기록(.git)이 함께 지워져, 커밋 이력과 아직 올리지 않은 커밋까지 사라집니다.")
    if outside:
        reasons.append(f"{outside}개는 git 저장소 밖에 있거나 git에 저장된 적이 없는 파일이라, 지우면 git에서 다시 꺼낼 수 없습니다.")
    if untracked:
        reasons.append(f"{untracked}개는 git이 추적하지 않는 파일(한 번도 커밋되지 않았거나 무시 목록에 있는 파일)이라, "
                       "지우면 git에서 다시 꺼낼 수 없습니다.")
    if modified:
        reasons.append(f"{modified}개는 커밋하지 않은 수정이 있어, 지우면 마지막 커밋 뒤에 고친 내용은 git에서 다시 꺼낼 수 없습니다.")
    if verb == "trash" and not (kills_gate or has_git):
        return Finding(RECOVER, f"파일 {cnt}를 휴지통으로 옮기기 ({shown})",
                       ["휴지통으로 옮기는 명령이라 휴지통을 비우기 전에는 되살릴 수 있습니다. 삭제류 명령이라 확인합니다."],
                       seg, "delete")
    if verb == "shred":
        reasons.append("shred는 내용을 덮어써 지우므로 복구 도구로도 되살릴 수 없습니다.")
    if not reasons or (len(reasons) == 1 and not cwd_known):
        return Finding(RECOVER, what, reasons + ["전부 git이 추적하고 마지막 커밋과 같아 `git checkout`으로 되살릴 수 있습니다. "
                                                 "삭제 명령이라 확인합니다."], seg, "delete")
    return Finding(LOCAL, what, reasons, seg, "delete")


def find_paths(t):
    """find 토큰 → 찾기 시작하는 경로들 (첫 옵션·조건 앞까지)."""
    out = []
    for a in t[1:]:
        if a.startswith("-") or a in ("(", "!"):
            break
        out.append(a)
    return out


def find_finding(seg):
    t = toks(seg)
    paths = find_paths(t[next((i for i, a in enumerate(t) if os.path.basename(a) == "find"), 0):])
    return Finding(LOCAL, f"find로 찾은 파일 지우기 ({', '.join(paths[:3]) or '지금 폴더'} 아래)",
                   ["조건에 맞는 파일이 실행 때 정해져, 무엇이 몇 개 지워질지 hook이 미리 읽지 못했습니다.",
                    "삭제는 되돌릴 수 없을 수 있어 확인합니다."], seg, "delete")


def gitdel_finding(seg, cwd):
    t = toks(seg)
    gdir = cwd
    if "-C" in t and t.index("-C") + 1 < len(t):
        gdir = _resolve(cwd, t[t.index("-C") + 1])
    if "stash" in t:
        return Finding(LOCAL, f"git stash에 넣어 둔 수정 지우기 (git stash {'clear' if 'clear' in t else 'drop'})",
                       ["stash에 넣어 둔 수정은 커밋된 적이 없어, 지우면 되찾기 어렵습니다."], seg, "delete")
    if "checkout" in t or "restore" in t:
        rc, out = git(gdir, "status", "--porcelain", "--untracked-files=no")
        n = f"{len(out.splitlines())}개" if rc == 0 else "수를 확인하지 못함"
        return Finding(LOCAL, f"파일의 커밋하지 않은 수정 버리기 (git {'checkout' if 'checkout' in t else 'restore'})",
                       [f"대상 파일에 커밋하지 않은 수정이 있으면 사라지고 git으로 되살릴 수 없습니다 (저장소 전체에서 수정된 파일 {n})."],
                       seg, "delete")
    rc, out = git(gdir, "status", "--porcelain", "-uall", "--ignore-submodules=none")
    lines = out.splitlines() if rc == 0 else []
    untracked = sum(1 for l in lines if l.startswith("??"))
    modified = len(lines) - untracked
    known = rc == 0
    if "clean" in t:
        n = f"{untracked}개" if known else "수를 확인하지 못함"
        return Finding(LOCAL, f"git이 추적하지 않는 파일 지우기 (git clean) — 지금 추적 안 된 파일 {n}",
                       ["추적하지 않는 파일은 git에 사본이 없어, 지우면 git으로는 되살릴 수 없습니다.",
                        "-x 옵션이 있으면 무시된 파일(빌드 결과·환경 파일)도 함께 지워집니다."], seg, "delete")
    if "reset" in t:
        ref = next((a for a in t[t.index("--hard") + 1:] if not a.startswith("-")), "") if "--hard" in t else ""
        lost = 0
        if ref:
            rc2, c = git(gdir, "rev-list", "--count", f"{ref}..HEAD")
            lost = int(c) if rc2 == 0 and c.isdigit() else -1
        what = f"작업 폴더를 {ref or '마지막 커밋'} 상태로 되돌리기 (git reset --hard)"
        reasons = []
        if not known:
            reasons.append("커밋하지 않은 수정이 있으면 사라집니다 (수정 중인 파일 수는 확인하지 못함).")
        elif modified:
            reasons.append(f"커밋하지 않은 수정이 있는 파일 {modified}개의 변경이 사라지고, git으로는 되살릴 수 없습니다.")
        if lost > 0:
            reasons.append(f"지금 브랜치의 커밋 {lost}개가 브랜치에서 떨어져 나갑니다 (한동안 reflog에만 남습니다).")
        elif lost < 0:
            reasons.append(f"{ref} 뒤의 커밋이 브랜치에서 떨어져 나갈 수 있습니다 (수는 확인하지 못함).")
        if untracked and ref:
            reasons.append("되돌아갈 커밋에 같은 이름의 파일이 있으면 추적 안 된 파일이 덮어써집니다.")
        if not reasons:
            return Finding(RECOVER, what, ["지금은 잃을 수정이나 커밋이 없다고 git이 답했습니다. 되돌리기 명령이라 확인합니다."],
                           seg, "delete")
        return Finding(LOCAL, what, reasons, seg, "delete")
    if "branch" in t:
        names = [a for a in t[t.index("branch") + 1:] if not a.startswith("-")]
        only = ""
        if len(names) == 1:
            rc2, c = git(gdir, "rev-list", "--count", f"HEAD..{names[0]}")
            only = f" 이 브랜치에만 있는 커밋 {c}개가" if rc2 == 0 and c.isdigit() else " 이 브랜치에만 있는 커밋이"
        return Finding(LOCAL, f"로컬 브랜치 강제 삭제 ({', '.join(names) or '이름을 확인하지 못함'})",
                       [f"병합 여부를 확인하지 않고 지우는 옵션(-D)입니다.{only or ' 이 브랜치에만 있는 커밋이'} "
                        "브랜치에서 떨어져 나갑니다 (한동안 reflog에만 남습니다)."], seg, "delete")
    return None     # push --delete 는 push_finding 이 다룬다


# ---------- push ----------
def norm_url(u):
    u = (u or "").strip().rstrip("/")
    return u[:-4] if u.endswith(".git") else u


def parse_push(t):
    """git push 토큰 → dict(gitdir 인자, 옵션, 원격, refspec들). git 전역 옵션에 -c 가 있으면 cfg=True."""
    i, cdir, cfg = t.index("git") + 1, None, False
    while i < len(t) and t[i] != "push":
        if t[i] == "-C" and i + 1 < len(t):
            cdir, i = t[i + 1], i + 2
        elif t[i] == "-c":
            cfg, i = True, i + 2
        else:
            cfg, i = cfg or t[i].startswith("-"), i + 1
    rest = t[i + 1:]
    opts = [a for a in rest if a.startswith("-")]
    pos = [a for a in rest if not a.startswith("-")]
    return {"cdir": cdir, "cfg": cfg, "opts": opts, "remote": pos[0] if pos else "", "refs": pos[1:]}


def match_list(entries, kind, pred):
    for e in entries or []:
        if e["kind"] == kind and pred(e):
            return e
    return None


def push_finding(seg, cwd, roots, simple):
    """(Finding, 통과해도 되는가). simple = 명령 전체가 허용 모양(cd·rm·단순 push)뿐인가."""
    t = toks(seg)
    p = parse_push(t)
    gdir = _resolve(cwd, p["cdir"]) if p["cdir"] else cwd
    rc, top = git(gdir, "rev-parse", "--show-toplevel")
    in_repo = rc == 0 and bool(top)
    opts = p["opts"]
    flat = "".join(o[1:] for o in opts if re.match(r"^-[a-zA-Z]+$", o))
    force = any(o.startswith(("--force", "--mirror")) for o in opts) or "f" in flat or any(r.startswith("+") for r in p["refs"])
    delete = any(o in ("--delete", "--mirror", "--prune") for o in opts) or "d" in flat or any(r.startswith(":") for r in p["refs"])
    wide = [o for o in opts if o in ("--all", "--tags", "--mirror", "--follow-tags", "--branches")]
    rc, cur = git(gdir, "symbolic-ref", "--short", "-q", "HEAD") if in_repo else (1, "")
    cur = cur if rc == 0 else ""
    remote = p["remote"]
    if not remote and in_repo:
        for key in (f"branch.{cur}.pushRemote", "remote.pushDefault", f"branch.{cur}.remote"):
            rc, v = git(gdir, "config", "--get", key)
            if rc == 0 and v:
                remote = v
                break
    remote_shown = remote or "origin"
    rc, url = git(gdir, "remote", "get-url", "--push", remote_shown) if in_repo else (1, "")
    url = url if rc == 0 else ""
    direct_url = bool(remote) and not url and ("/" in remote or ":" in remote)
    where = url or (remote if direct_url else f"{remote_shown} (주소를 확인하지 못함)")
    dsts, srcs = [], []
    for r in p["refs"]:
        r = r.lstrip("+")
        s, _, d = r.partition(":")
        srcs.append(s)
        dsts.append(d or s)
    if not p["refs"] and not wide:
        dsts, srcs = [cur or "(지금 브랜치 — 확인하지 못함)"], [cur]
    dst_shown = ", ".join(dsts) if dsts else "여러 브랜치·태그"
    rc, dflt = git(gdir, "symbolic-ref", "--short", "-q", f"refs/remotes/{remote_shown}/HEAD") if in_repo else (1, "")
    default = dflt.split("/", 1)[1] if rc == 0 and "/" in dflt else ""
    protected = [d for d in dsts if d in ("main", "master") or (default and d == default)]

    # 합의 대조: 저장소가 그 프로젝트 안일 때만 그 프로젝트의 목록
    entries, why_no, root = None, "착수 때 합의한 외부 행동 목록이 없습니다", None
    import ledger
    for r in roots:
        rr = Path(os.path.realpath(r))
        if in_repo and (Path(os.path.realpath(top)) == rr or rr in Path(os.path.realpath(top)).parents):
            entries, why_no, root = *ledger.external_effective(r), r
            break
    else:
        if roots:
            why_no = "이 저장소는 설계 게이트 프로젝트 밖이라 그 프로젝트의 합의 목록을 적용하지 않습니다"
    hit = None
    if entries is not None and url and dsts and not wide:
        hits = [match_list(entries, "push", lambda e, d=d: norm_url(e["target"]) == norm_url(url) and fnmatch.fnmatchcase(d, e["glob"]))
                for d in dsts]
        hit = hits[0] if all(hits) else None
    if entries is None:
        agree = f"합의 목록 없음 — {why_no}."
    elif hit:
        agree = f"착수 때 합의한 행동 #{hit['n']}에 해당합니다 ({hit['raw']})."
    else:
        pushes = [e["raw"] for e in entries if e["kind"] == "push"]
        agree = "합의에 없는 행동입니다. " + (f"착수 때 합의한 push는 \"{' / '.join(pushes)}\"뿐이고, {where} 의 {dst_shown} 브랜치는 거기에 들어 있지 않습니다."
                                         if pushes else "착수 때 합의한 목록에 push가 없습니다.")

    # 사실: 올라갈 커밋 수 / 덮일 커밋 수 (마지막으로 받아온 기준)
    ahead = behind = None
    if in_repo and len(dsts) == 1 and srcs and srcs[0] and not delete:
        rc, c = git(gdir, "rev-list", "--count", f"{remote_shown}/{dsts[0]}..{srcs[0]}")
        ahead = int(c) if rc == 0 and c.isdigit() else None
        rc, c = git(gdir, "rev-list", "--count", f"{srcs[0]}..{remote_shown}/{dsts[0]}")
        behind = int(c) if rc == 0 and c.isdigit() else None
    new_branch = False
    if in_repo and len(dsts) == 1 and ahead is None and not delete:
        new_branch = git(gdir, "show-ref", "--verify", "-q", f"refs/remotes/{remote_shown}/{dsts[0]}")[0] != 0

    reasons, sub = [], "올리기"
    if delete:
        sub, what = "원격 삭제", f"{where} 에서 브랜치 지우기 ({dst_shown})"
        reasons.append("원격에서 브랜치를 지우면 다른 사람에게도 사라지고, 어디에도 사본이 없으면 되살릴 수 없습니다.")
    elif force:
        sub, what = "강제 push", f"{where} 의 {dst_shown} 브랜치를 로컬 기록으로 덮어쓰기"
        lost = f"마지막으로 받아온 기준 원격에만 있는 커밋 {behind}개가 사라집니다." if behind else \
            "원격에만 있던 커밋이 있으면 사라집니다 (마지막으로 받아온 기준으로는 없거나 확인하지 못함)."
        reasons.append(f"강제 push는 원격 기록을 덮어씁니다. {lost} 다른 사람이 받아 둔 기록과도 어긋납니다.")
    elif wide:
        what = f"{where} 에 {' '.join(wide)} 로 여러 브랜치·태그 한꺼번에 올리기"
        reasons.append("무엇이 몇 개 올라가는지 hook이 하나씩 확인하지 못했습니다. 태그는 릴리스로 쓰이면 회수할 수 없습니다.")
    else:
        if new_branch:
            what = f"{where} 에 새 브랜치 {dst_shown} 만들어 올리기 (마지막으로 받아온 기준 원격에 없는 브랜치)"
        elif ahead is None:
            what = f"{where} 의 {dst_shown} 브랜치에 커밋 올리기 (커밋 수는 확인하지 못함)"
        elif ahead == 0:
            what = f"{where} 의 {dst_shown} 브랜치에 올리기 (마지막으로 받아온 기준 새로 올라갈 커밋 없음)"
        else:
            what = f"{where} 의 {dst_shown} 브랜치에 커밋 {ahead}개 올리기"
    if not in_repo:
        reasons.append("어느 저장소에서 실행되는지 hook이 확인하지 못했습니다.")
    if direct_url:
        reasons.append("원격 이름이 아니라 주소로 직접 올리는 명령입니다.")
    if protected and not (delete or force):
        reasons.append(f"{', '.join(protected)} 은 기본 브랜치라 자동 배포·릴리스가 걸려 있을 수 있어, 합의했어도 올리기 직전에 확인합니다.")
    if entries is None:
        reasons.append("밖으로 올리면 그 저장소를 보는 사람이 볼 수 있고, 합의한 목록이 없어 그때마다 확인합니다.")
    elif not hit:
        reasons.append("착수 때 합의한 목록에도 없는 곳입니다." if reasons else
                       "올린 것은 나중에 되돌릴 수 있지만, 착수 때 합의한 목록에 없는 곳이라 확인합니다.")
    elif delete or force or wide:
        reasons.append("합의한 대상이지만 지우기·덮어쓰기·한꺼번에 올리기는 되돌릴 수 없어 그 순간 다시 확인합니다.")

    # 통과 조건 (전부 만족): 명령 전체가 허용 모양 + 단순 refspec 하나 + 주소·도착 일치 + 보호 브랜치 아님 + 태그 아님 + 미러 아님
    ok = False
    shape = (simple and not p["cfg"] and all(o in ("-u", "--set-upstream") for o in opts) and bool(p["remote"]) and not direct_url
             and len(p["refs"]) == 1 and re.match(r"^[\w./-]+(:[\w./-]+)?$", p["refs"][0])
             and not any(x.startswith("refs/") or x == "HEAD" for x in p["refs"][0].split(":")))
    if hit and shape and not protected and in_repo and url:
        src, dst = srcs[0], dsts[0]
        rc1, _ = git(gdir, "show-ref", "--verify", "-q", f"refs/heads/{src}")
        tag = any(git(gdir, "show-ref", "--verify", "-q", f"refs/tags/{x}")[0] == 0 for x in {src, dst})
        rc3, mirror = git(gdir, "config", "--get", f"remote.{p['remote']}.mirror")
        if rc1 != 0:
            reasons.append(f"{src} 라는 로컬 브랜치를 찾지 못해 무엇이 올라가는지 확인하지 못했습니다.")
        elif tag:
            reasons.append("같은 이름의 태그가 있어 브랜치가 아니라 태그가 올라갈 수 있습니다.")
        elif mirror == "true":
            reasons.append("이 원격은 미러로 설정돼 있어, 올리면 원격의 다른 브랜치가 지워지거나 덮일 수 있습니다.")
        else:
            ok = True
    elif hit and not shape and not (delete or force or wide or protected):
        reasons.append("합의한 대상이지만 명령이 단순한 `git push <원격> <브랜치>` 모양이 아니라, 무엇이 어디로 올라가는지 "
                       "hook이 끝까지 확인하지 못했습니다.")
    if not reasons:
        reasons.append("밖으로 올리는 명령이라 확인합니다.")
    f = Finding(OUT, what, reasons, seg, "push", sub, agree, dst_shown)
    f.root, f.n = root, (hit["n"] if hit else None)
    return f, ok


# ---------- 그 밖의 외부 행동 ----------
def list_for(roots):
    import ledger
    for r in roots:
        es, why = ledger.external_effective(r)
        if es is not None:
            return es, ""
    return None, "착수 때 합의한 외부 행동 목록이 없습니다"


def agree_text(entries, why_no, kind, haystack, kind_ko, people=None):
    """목록 대조 (push 밖): 대상 글자가 명령·입력에 보이면 해당, 종류만 같으면 '대상은 확인하지 못함'.

    people(받는 사람 목록)을 읽었으면 **전원**이 목록에 있어야 해당이다.
    """
    if entries is None:
        return f"합의 목록 없음 — {why_no}.", None
    same = [e for e in entries if e["kind"] == kind]
    hay = haystack.lower()
    if people:
        def listed(x):
            return next((e for e in same if e["target"] == "*" or fnmatch.fnmatchcase(x.lower(), e["target"].lower())), None)
        found = [listed(x) for x in people]
        if all(found):
            nums = ", ".join(dict.fromkeys(f"#{e['n']}" for e in found))
            return f"착수 때 합의한 행동 {nums}에 해당합니다 ({found[0]['raw']}).", found[0]
        missing = [x for x, e in zip(people, found) if not e]
        return (f"합의에 없는 대상이 있습니다: {', '.join(missing[:3])}" + (" 외" if len(missing) > 3 else "") +
                (f". 착수 때 합의한 {kind_ko} 대상은 \"{' / '.join(e['target'] for e in same)}\"뿐입니다." if same
                 else f". 착수 때 합의한 목록에 {kind_ko} 항목이 없습니다.")), None
    for e in same:
        tg = e["target"].lower()
        if tg == "*" or tg in hay or any(fnmatch.fnmatchcase(w, tg) for w in re.split(r"[\s\"',;<>]+", hay)):
            return f"착수 때 합의한 행동 #{e['n']}에 해당합니다 ({e['raw']}).", e
    if same:
        return (f"착수 때 합의한 목록에 같은 종류가 있습니다 (#{same[0]['n']} {same[0]['raw']}). "
                "다만 이번 대상이 그것과 같은지는 확인하지 못했습니다."), None
    return f"합의에 없는 행동입니다. 착수 때 합의한 목록에 {kind_ko} 항목이 없습니다.", None


def with_agree(f, roots, kind, hay, kind_ko, irreversible, people=None):
    entries, why = list_for(roots)
    f.agree, e = agree_text(entries, why, kind, hay, kind_ko, people)
    if e:
        f.reasons.append(f"착수 때 합의한 행동입니다. 다만 {irreversible} 실행 직전에 한 번 더 확인합니다.")
    elif entries is not None:
        f.reasons.append("착수 때 합의한 목록에 없거나, 목록의 것과 같은지 확인하지 못한 행동입니다.")
    return f


def other_finding(action, seg, cwd, roots):
    t = toks(seg)
    low = seg.lower()
    if action == "publish":
        f = Finding(OUT, "패키지를 공개 레지스트리에 올리기 (publish)",
                    ["공개된 버전은 누구나 바로 내려받을 수 있고, 같은 버전 번호는 다시 쓸 수 없습니다."], seg, "publish", "공개")
        return with_agree(f, roots, "publish", seg, "공개(publish)", "한 번 공개하면 회수할 수 없어")
    if action == "deploy":
        tool = next((w for w in ("vercel", "netlify", "fastlane", "eas", "firebase", "flyctl", "wrangler")
                     if re.search(rf"\b{w}\b", low)), "배포 도구")
        f = Finding(OUT, f"{tool} 로 배포·제출 실행",
                    ["배포하면 실제 서비스나 스토어 심사에 바로 반영되어 다른 사람이 보게 됩니다. 이전 상태로 돌리려면 다시 배포해야 합니다."],
                    seg, "deploy", "배포")
        return with_agree(f, roots, "deploy", seg, "배포", "배포는 바로 밖에 반영되어")
    if action == "ghwrite":
        m = re.search(r"\bgh\s+(?:-R\s+\S+\s+)?([\w-]+(?:\s+[\w-]+)?)", seg)
        f = Finding(OUT, f"GitHub에 쓰기 요청 보내기 (gh {m.group(1) if m else ''})",
                    ["GitHub에 있는 것이 바로 바뀌거나 지워지고, 저장소를 보는 사람에게 알림이 갈 수 있습니다. "
                     "되돌릴 수 있는지는 hook이 확인하지 못했습니다."], seg, "send", "전송")
        return with_agree(f, roots, "send", seg, "전송", "보낸 요청은 회수할 수 없어")
    if action == "gh":
        rc, origin = git(cwd, "remote", "get-url", "origin")
        hay = seg + " " + (origin if rc == 0 else "")
        if "pr" in t and "merge" in t:
            f = Finding(OUT, "GitHub PR 병합하기", ["병합하면 기본 브랜치 기록에 들어가고, 되돌리려면 되돌림 커밋을 새로 올려야 합니다. "
                                                "자동 배포가 걸려 있으면 바로 배포됩니다."], seg, "pr", "병합")
        elif "pr" in t:
            f = Finding(OUT, "GitHub에 PR 만들기", ["PR을 만들면 저장소를 보는 사람들에게 알림이 가고, 닫아도 기록이 남습니다."],
                        seg, "pr", "PR")
        elif "release" in t:
            f = Finding(OUT, "GitHub 릴리스 만들기", ["릴리스는 공개되고 알림이 가며, 누군가 내려받은 뒤에는 회수할 수 없습니다."],
                        seg, "publish", "공개")
            return with_agree(f, roots, "publish", hay, "공개(publish)", "한 번 공개하면 회수할 수 없어")
        elif "repo" in t:
            f = Finding(OUT, "GitHub에 새 저장소 만들기", ["계정에 새 저장소가 생깁니다. --public 이면 누구나 볼 수 있습니다."],
                        seg, "publish", "공개")
            return with_agree(f, roots, "publish", hay, "공개(publish)", "밖에 새로 만들어지는 것이라")
        elif "docker" in t:
            f = Finding(OUT, "도커 이미지를 레지스트리에 올리기", ["올린 이미지는 그 레지스트리를 보는 사람이 바로 내려받을 수 있습니다."],
                        seg, "publish", "공개")
            return with_agree(f, roots, "publish", hay, "공개(publish)", "한 번 올리면 내려받은 것은 회수할 수 없어")
        else:
            f = Finding(OUT, "앱 스토어에 빌드 올리기 (altool)", ["스토어로 올린 빌드는 회수할 수 없습니다."], seg, "deploy", "배포")
            return with_agree(f, roots, "deploy", hay, "배포", "올린 빌드는 회수할 수 없어")
        return with_agree(f, roots, "pr", hay, "PR", "알림이 나가면 회수할 수 없어")
    if action == "curl":
        url = next((a for a in t if re.match(r"^https?://", a)), "")
        m = re.search(r"(?:X\s*|--request[=\s]\s*)['\"]?(POST|PUT|PATCH|DELETE)\b", seg)
        method = m.group(1) if m else ("파일 올리기" if re.search(r"\s(-T|--upload-file|-F|--form)\b", seg) else "POST")
        f = Finding(OUT, f"{url or '(주소를 확인하지 못함)'} 로 요청 보내기 ({method})",
                    ["서버로 보낸 요청은 회수할 수 없고, 받는 쪽에서 무엇이 만들어지거나 바뀌거나 지워지는지 hook은 알 수 없습니다."],
                    seg, "send", "전송")
        return with_agree(f, roots, "send", seg, "전송", "보낸 요청은 회수할 수 없어")
    verb = next((w for w in ("scp", "sftp", "rsync", "sendmail", "mail", "mutt") if w in t), "")
    dest = next((a for a in reversed(t) if ":" in a or "@" in a), "")
    if verb in ("mail", "sendmail", "mutt"):
        f = Finding(OUT, f"메일 보내기 ({dest or '받는 사람을 확인하지 못함'})",
                    ["보낸 메일은 회수할 수 없고 받는 사람이 바로 읽을 수 있습니다."], seg, "send", "전송")
    else:
        f = Finding(OUT, f"파일을 다른 컴퓨터로 보내기 ({dest or '받는 곳을 확인하지 못함'})",
                    ["다른 컴퓨터로 복사된 파일은 여기서 회수할 수 없고, 같은 이름의 파일이 있으면 덮어씁니다."], seg, "send", "전송")
    return with_agree(f, roots, "send", seg, "전송", "보낸 것은 회수할 수 없어")


def strings_in(obj, depth=0):
    if isinstance(obj, str):
        return [obj]
    if depth > 3:
        return []
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in strings_in(v, depth + 1)]
    if isinstance(obj, (list, tuple)):
        return [s for v in obj for s in strings_in(v, depth + 1)]
    return []


def mcp_finding(tool, ti, roots):
    action = tool.rsplit("__", 1)[-1]
    service = tool.split("__")[1].replace("claude_ai_", "").replace("_", " ") if tool.count("__") >= 2 else "외부 서비스"

    def pick(*keys):
        for k in keys:
            v = ti.get(k)
            if v:
                return v
        return None

    def people(v):
        if isinstance(v, str):
            v = [x for x in re.split(r"[,;\s]+", v) if x]
        return [str(x.get("email") or x.get("address") or x) if isinstance(x, dict) else str(x) for x in (v or [])]

    to = people(pick("to", "recipients", "recipient", "emails", "email_address", "emailAddress", "channel", "channel_id"))
    cc = people(pick("cc")) + people(pick("bcc"))
    subject = pick("subject", "title", "name", "summary")
    target = pick("file_id", "fileId", "id", "message_id", "messageId", "thread_id", "threadId", "event_id", "eventId", "path", "name")
    hay = " ".join(strings_in(ti))
    subj = f", 제목 \"{str(subject)[:60]}\"" if subject else ""
    tgt = f"대상 {str(target)[:60]}" if target else "대상을 읽지 못함"
    if action.startswith(("send", "reply", "forward", "post_")):
        who = (f"받는 사람 {len(to) + len(cc)}명: {', '.join((to + cc)[:3])}" + (" 외" if len(to + cc) > 3 else "")) if (to or cc) \
            else "받는 사람을 읽지 못함"
        verb = {"reply": "답장 보내기", "forward": "전달하기"}.get(action, "메시지 보내기")
        f = Finding(OUT, f"{service} 로 {verb} ({who}{subj})",
                    ["보낸 메시지는 회수할 수 없고 받는 사람이 바로 읽을 수 있습니다."], tool, "send", "전송")
        return with_agree(f, roots, "send", hay, "전송", "보내면 회수할 수 없어", people=(to + cc) or None)
    if action.startswith("trash"):
        return Finding(RECOVER, f"{service} 에서 휴지통으로 옮기기 ({tgt}{subj})",
                       ["휴지통으로 옮깁니다. 그 서비스의 휴지통 보관 기간 안에는 되살릴 수 있지만 그 뒤에는 사라집니다 "
                        "(보관 기간은 hook이 확인하지 못함). 다른 사람과 공유된 것이면 그 사람에게도 안 보이게 됩니다."],
                       tool, "delete", "", "해당 없음 (합의 목록은 올리기·공개·전송만 다룹니다)")
    if action.startswith("delete"):
        return Finding(OUT, f"{service} 에서 지우기 ({tgt}{subj})",
                       ["이 컴퓨터가 아니라 서비스에 있는 것을 지웁니다. 되살릴 수 있는지는 hook이 확인하지 못했고, "
                        "다른 사람과 공유된 것이면 그 사람에게도 사라집니다."],
                       tool, "delete", "삭제", "해당 없음 (합의 목록은 올리기·공개·전송만 다룹니다)")
    if action.endswith("_event"):
        guests = people([x for k, v in ti.items() if "attendee" in k.lower() and v for x in (v if isinstance(v, list) else [v])])
        who = f"손님 {len(guests)}명: {', '.join(guests[:3])}" if guests else "손님이 있는지 확인하지 못함"
        what = "초대에 답하기" if action.startswith("respond") else "일정 초대·변경 알리기"
        f = Finding(OUT, f"{service} 로 {what} ({who}{subj})",
                    ["일정에 있는 다른 사람에게 알림이 가고, 보낸 알림은 회수할 수 없습니다."], tool, "send", "전송")
        return with_agree(f, roots, "send", hay, "전송", "보내면 회수할 수 없어", people=guests or None)
    if action == "create_pull_request":
        f = Finding(OUT, f"{service} 에 PR 만들기 ({tgt}{subj})",
                    ["PR을 만들면 저장소를 보는 사람들에게 알림이 가고, 닫아도 기록이 남습니다."], tool, "pr", "PR")
        return with_agree(f, roots, "pr", hay, "PR", "알림이 나가면 회수할 수 없어")
    if action.startswith("share"):
        who = f"{', '.join(to[:3])}" if to else "공유 대상을 읽지 못함"
        f = Finding(OUT, f"{service} 파일 공유하기 ({tgt}, {who})",
                    ["공유하면 그 사람이 바로 내용을 볼 수 있습니다. 나중에 공유를 끊어도 이미 본 것·내려받은 것은 되돌릴 수 없습니다."],
                    tool, "send", "공유")
        return with_agree(f, roots, "send", hay, "전송", "한 번 본 것은 되돌릴 수 없어", people=to or None)
    f = Finding(OUT, f"{service} 에 공개하기 ({tgt}{subj})",
                ["공개하면 다른 사람이 바로 볼 수 있고, 내려도 이미 본 것은 되돌릴 수 없습니다."], tool, "publish", "공개")
    return with_agree(f, roots, "publish", hay, "공개(publish)", "한 번 공개하면 회수할 수 없어")


def mcp_needs_ask(tool, ti):
    """이름이 MCP_EXTERNAL 이고, 손님 없는 새 일정처럼 밖으로 나가지 않는 것이 확실하지 않으면 True."""
    if not MCP_EXTERNAL.match(tool):
        return False
    if tool.endswith("__create_event"):
        return any("attendee" in k.lower() and v for k, v in ti.items())
    return True


# ---------- 명령 읽기 ----------
SHELLS = ("bash", "sh", "zsh", "dash")
_RUNS_BODY = re.compile(START + r"(?:bash|sh|zsh|dash|ssh)\b")
_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)(\w+)\1")


def drop_heredocs(cmd):
    """heredoc 본문(데이터)을 뺀다. 셸이 실행하는 본문과, 끝 표시가 없어 heredoc인지 모르는 것은 남긴다."""
    lines, out, i = cmd.split("\n"), [], 0
    while i < len(lines):
        out.append(lines[i])
        m = _HEREDOC.search(lines[i])
        if m and not _RUNS_BODY.search(lines[i]):
            end = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == m.group(2)), None)
            if end is not None:
                i = end
        i += 1
    return "\n".join(out)


def split_commands(text):
    """따옴표 밖의 `;` `&` `|` 줄바꿈에서 나눈다. 주석은 버린다. 따옴표가 안 닫히면 None."""
    out, cur, quote, i = [], "", None, 0
    while i < len(text):
        c, nxt = text[i], text[i + 1:i + 2]
        if c == "\\" and quote != "'":
            cur += " " if nxt == "\n" else c + nxt
            i += 2
            continue
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "#" and (not cur or cur[-1] in " \t("):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        elif c in ";|\n" or (c == "&" and nxt != ">" and cur[-1:] not in ("<", ">")):
            out.append(cur)
            cur, i = "", i + 1
            continue
        cur += c
        i += 1
    return None if quote else [s.strip() for s in out + [cur] if s.strip()]


def segments(cmd, depth=0):
    """실행되는 명령 조각들. `bash -c '…'`·`eval '…'` 는 안의 명령으로 푼다."""
    text = drop_heredocs(cmd or "")
    segs = split_commands(text)
    if segs is None:                              # 따옴표를 못 읽음 → 예전처럼 글자로만 나눈다 (더 많이 묻는 쪽)
        segs = [s.strip() for s in _SEP.split(text) if s.strip()]
    out = []
    for seg in segs:
        t = toks(seg)
        inner = None
        for i, a in enumerate(t):
            if os.path.basename(a) in SHELLS and re.match(START + r"(?:bash|sh|zsh|dash)\b", seg):
                k = next((j for j in range(i + 1, len(t)) if re.match(r"^-\w*c$", t[j])), None)
                inner = t[k + 1] if k is not None and k + 1 < len(t) else None
                break
            if a == "eval" and i == 0:
                inner = " ".join(t[1:])
                break
        out += segments(inner, depth + 1) if inner and depth < 3 else [seg]
    return out


def hits_in(seg):
    return [(k, a) for k, pat, a in PATTERNS if re.search(pat, seg, re.S)]


STRICT_BAD = re.compile(r"[()$`{}<>|\"'\\*?\[\]!#~\n]")


def strict_ops(cmd):
    """명령 전체가 허용 모양뿐인가: `&&`·`;`로 이어진 `cd <경로>` / `rm [-r -f -rf -fr] <경로…>` / 단순 git push.

    맞으면 조각 목록, 아니면 None. 따옴표·변수·글롭·괄호·파이프·리다이렉트·sudo·xargs·pushd 가 있으면 None.
    """
    c = (cmd or "").strip().replace("&&", ";")
    if not c or STRICT_BAD.search(c) or "&" in c:
        return None
    ops = []
    for seg in c.split(";"):
        t = seg.split()
        if not t:
            return None
        if t[0] == "cd" and len(t) == 2 and not t[1].startswith("-"):
            ops.append(("cd", t[1]))
        elif t[0] == "rm":
            i = 1
            while i < len(t) and t[i] in ("-r", "-f", "-rf", "-fr"):
                i += 1
            if i >= len(t) or any(a.startswith("-") for a in t[i:]):
                return None
            ops.append(("rm", t[i:]))
        elif t[0] == "find" and "-delete" in t and not any(a.startswith(("-exec", "-ok")) for a in t) and find_paths(t):
            ops.append(("find", find_paths(t)))
        elif t[0] == "git" and "push" in t:
            ops.append(("push", seg.strip()))
        else:
            return None
    return ops


def scratch_ok(path, cwd, roots):
    """대상의 실제 경로(링크를 푼)가 어떤 프로젝트의 _scratch/ 아래이고, 안에 .git 이 없다."""
    real = Path(os.path.realpath(str(Path(cwd) / path)))
    for r in roots:
        sc = Path(os.path.realpath(str(Path(r) / "_scratch")))
        if sc in real.parents:
            n, capped, has_git = count_files(real)
            return not capped and not has_git and real.name != ".git"
    return False


def analyse(cmd, cwd0, roots):
    """→ (findings, 전부 통과해도 되는가, 통과 기록)."""
    import ledger
    ops = strict_ops(cmd)
    simple = ops is not None
    findings, passes, all_ok = [], [], True
    cwd, cwd_known = Path(cwd0), True
    seen_hit = False
    for seg in segments(cmd):
        t = toks(seg)
        head = os.path.basename(t[0]) if t else ""
        if head == "cd":
            arg = t[1] if len(t) > 1 else "~"
            if UNREAD.search(arg) or arg == "-":
                cwd_known = False
            else:
                cwd = _resolve(cwd, arg)
            continue
        if head in ("pushd", "popd") or seg.startswith("("):
            cwd_known = False
        hits = hits_in(seg)
        if not hits:
            continue
        seen_hit = True
        acts = [a for _, a in hits]
        try:
            if "rm" in acts or "find" in acts:
                targets = find_paths(t) if head == "find" else t[1:] if head == "rm" else []
                if simple and cwd_known and targets and \
                        all(scratch_ok(a, cwd, roots) for a in targets if not a.startswith("-")):
                    passes.append({"등급": "묻지 않음", "종류": "delete", "대상": "_scratch", "원문": seg[:200]})
                    continue
                findings.append(find_finding(seg) if "find" in acts else delete_finding(seg, cwd, cwd_known, roots))
            elif "gitdel" in acts and not re.search(GIT + r"push\b", seg):
                findings.append(gitdel_finding(seg, cwd) or generic("삭제", seg))
            elif "push" in acts or "gitdel" in acts:
                f, ok = push_finding(seg, cwd, roots, simple and cwd_known)
                if ok:
                    passes.append({"등급": "밖으로 나감", "종류": "push", "대상": f.target, "합의": f.n, "원문": seg[:200],
                                   "_root": getattr(f, "root", None)})
                    continue
                findings.append(f)
            else:
                findings.append(other_finding(acts[0], seg, cwd, roots))
        except Timeout:
            findings.append(generic(hits[0][0], seg, "시간 안에 세부를 확인하지 못했습니다"))
        except Exception as e:                      # 세부 확인이 실패해도 묻는다
            findings.append(generic(hits[0][0], seg, f"세부 확인 중 오류가 나서 확인하지 못했습니다 ({type(e).__name__})"))
    if findings:
        all_ok = False
    return findings, all_ok and seen_hit, passes


def ask(text):
    decide("ask", text)


def on_alarm(*_):
    ask("[설계 게이트] 확인하지 못함 — 되돌리기 어려울 수 있는 명령\n" + "\n".join(purpose_lines()) + "\n"
        "hook이 확인한 사실 — 허락이 필요한 이유: 삭제·배포·전송으로 보이는 명령인데, hook이 시간 안에 세부(대상·수량·git 상태)를 확인하지 못했습니다.\n"
        "합의 여부: 확인하지 못함\n원문: " + _RAW[:200])


_RAW = ""


def main():
    global _RAW, PURPOSE
    data = read_input()
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cmd = ti.get("command", "") if tool == "Bash" else ""
    _RAW = cmd or tool
    # 명령에 나온 경로(cd 대상, 인자) → cwd → 세션 폴더 중 하나라도 설계 게이트 프로젝트면 작동
    roots = gate_roots(data, paths_in_command(cmd))
    if not roots:
        sys.exit(0)
    is_mcp = mcp_needs_ask(tool, ti)
    PURPOSE = purpose_from(data, ti, tool)
    whole = [h for seg in segments(cmd) for h in hits_in(seg)] if tool == "Bash" else []
    if not is_mcp and not whole:
        sys.exit(0)
    try:
        signal.signal(signal.SIGALRM, on_alarm)
        signal.alarm(ALARM)
    except (ValueError, AttributeError):
        pass
    import ledger
    try:
        if is_mcp:
            findings, ok, passes = [mcp_finding(tool, ti, roots)], False, []
        else:
            findings, ok, passes = analyse(cmd, base_dirs(data)[0], roots)
            if not findings and not ok:          # 전체 명령은 걸렸는데 조각에서는 못 읽음 → 묻는다
                findings = [generic(whole[0][0], cmd, "명령을 조각으로 나눠 읽지 못했습니다")]
    except SystemExit:
        raise
    except Exception as e:
        kind = whole[0][0] if whole else "전송"
        findings, ok, passes = [generic(kind, _RAW, f"판정 중 오류가 나서 확인하지 못했습니다 ({type(e).__name__})")], False, []
    for p in passes:
        root = p.pop("_root", None) or roots[0]
        ledger.log_external(root, dict(p, 처리="통과" if ok else "함께 물음"))
    if ok:
        sys.exit(0)                               # 말없이 끝낸다 (allow를 주지 않는다)
    note = ""
    if passes:
        note = "함께 실행되는 것: " + ", ".join(
            ("_scratch/ 안 삭제" if p["종류"] == "delete" else f"합의한 push({p['대상']})") for p in passes) + " — 이것만이면 묻지 않습니다."
    top = max(findings, key=lambda f: f.level)
    ledger.log_external(roots[0], {"등급": top.label(), "종류": top.kind, "처리": "물음", "합의": getattr(top, "n", None),
                                   "원문": top.seg[:200]})
    ask(message(findings, note))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:                        # hook이 죽으면 Claude Code는 묻지 않고 실행한다 → 죽지 않고 묻는다
        ask("[설계 게이트] 확인하지 못함 — 되돌리기 어려울 수 있는 명령\n" + "\n".join(purpose_lines()) + "\n"
            f"hook이 확인한 사실 — 허락이 필요한 이유: 설계 게이트 hook이 판정 중 오류({type(e).__name__})로 세부를 확인하지 못했습니다. "
            "확인 없이 지나가지 않도록 묻습니다.\n합의 여부: 확인하지 못함\n원문: " + _RAW[:200])

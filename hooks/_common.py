"""설계 게이트 hooks 공통 함수.

Hook 계약 (https://code.claude.com/docs/en/hooks, 2026-11-12 확인):
- stdin: JSON (tool_name, tool_input, cwd, ...)
- exit 2 = 도구 호출 차단 (stderr가 이유)
- exit 0 + stdout JSON {"hookSpecificOutput": {"hookEventName": "PreToolUse",
  "permissionDecision": "allow|deny|ask|defer", "permissionDecisionReason": "..."}}
- 아무 출력 없이 exit 0 = 결정 없음 (일반 권한 흐름)
"""
import json
import re
import os
import shlex
import sys
from pathlib import Path


def read_input():
    try:
        return json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return {}


def _gate_root_above(path):
    """path 자신과 그 위 폴더들 중 design/STATE 가 있는 가장 가까운 폴더 (설계 게이트 프로젝트 루트)."""
    try:
        p = Path(path).expanduser().resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    for d in (p, *p.parents):
        if (d / "design" / "STATE").is_file():
            return d
    return None


def base_dirs(data):
    """상대 경로와 cd 없는 명령의 기준 폴더: hook 입력의 cwd, 그다음 세션 폴더(CLAUDE_PROJECT_DIR)."""
    out = []
    for b in (data.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")):
        if b and b not in out:
            out.append(b)
    return out or [os.getcwd()]


def abs_path(path_str, data):
    p = Path(path_str).expanduser()
    return p if p.is_absolute() else Path(base_dirs(data)[0]) / p


def paths_in_command(cmd, limit=60):
    """셸 명령에 나오는 절대 경로·~ 경로 (cd 대상, 인자, 리다이렉트 대상, --opt=경로)."""
    try:
        tokens = shlex.split(cmd, posix=True)
    except ValueError:
        tokens = cmd.split()
    out = []
    for t in tokens[:limit * 4]:
        for part in t.split("="):
            part = part.strip(";&|()<>'\"")
            if part.startswith(("/", "~")) and len(part) > 1:
                out.append(part)
    return out[:limit]


def gate_roots(data, paths=()):
    """작업 대상 경로 → cwd → 세션 폴더 순으로 설계 게이트 프로젝트 루트를 찾는다 (중복 없이).

    v0.1.1: 예전에는 CLAUDE_PROJECT_DIR 하나만 봐서, 세션 폴더와 작업 폴더가 다르면 hook이 꺼져 있었다.
    """
    roots = []
    for p in list(paths) + base_dirs(data):
        r = _gate_root_above(p)
        if r and r not in roots:
            roots.append(r)
    return roots


def file_root(path_str, data):
    """파일 도구(Write·Edit)의 대상 파일이 속한 설계 게이트 프로젝트 루트. 없으면 None."""
    if not path_str:
        return None
    return _gate_root_above(abs_path(path_str, data))


def design_dir(root):
    """design/STATE 가 있는 프로젝트에서만 설계 게이트 hooks가 작동한다."""
    d = root / "design"
    return d if (d / "STATE").is_file() else None


def read_state(ddir):
    state = {}
    f = ddir / "STATE"
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                state[k.strip()] = v.strip()
    return state


def rel_to_root(path_str, root, data):
    """도구 입력의 파일 경로를 프로젝트 루트 기준 상대 경로(문자열)로. 루트 밖이면 None."""
    if not path_str:
        return None
    p = abs_path(path_str, data)
    try:
        return p.resolve().relative_to(root).as_posix()
    except ValueError:
        return None


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def block(reason):
    print(reason, file=sys.stderr)
    sys.exit(2)


# ---------- v0.3.0: 셸 명령의 쓰기 대상 (cd 추적) ----------
_SEP = re.compile(r"\s*(?:&&|\|\||;|\n|\|)\s*")
_ALL_ARGS = {"rm", "rmdir", "touch", "mkdir", "truncate", "unlink", "chmod", "chown", "tee", "shred", "trash"}
_LAST_ARG = {"cp", "mv", "install", "rsync", "ln", "ditto"}
_INPLACE = {"sed", "gsed", "perl"}


def _strip_heredocs(cmd):
    out, tag = [], None
    for line in cmd.split("\n"):
        if tag is not None:
            if line.strip() == tag:
                tag = None
            continue
        out.append(line)
        m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if m:
            tag = m.group(1)
    return "\n".join(out)


_HOME_VAR = re.compile(r"\$(?:\{HOME\}|HOME(?![A-Za-z0-9_]))")


def _resolve(cwd, t):
    # v0.5.2: $HOME·${HOME} 만 펼친다 (값이 확실한 변수). 다른 변수는 글자 그대로 두어 막는 쪽으로 판단한다.
    t = _HOME_VAR.sub(lambda _m: str(Path.home()), t)
    p = Path(os.path.expanduser(t))
    p = p if p.is_absolute() else Path(cwd) / p
    try:
        return Path(os.path.normpath(str(p))).resolve()
    except (OSError, RuntimeError, ValueError):
        return Path(os.path.normpath(str(p)))


def bash_write_targets(cmd, base):
    """셸 명령이 쓰거나 지우는 경로 목록 (리다이렉트, rm·cp·mv·tee·sed -i 등). `cd X && …` 를 따라간다.

    패턴 판정이라 python -c 처럼 프로그램 안에서 쓰는 것은 못 본다 → STATE·검증 코드는 guard_gate의 결과 대조가 보완.
    """
    cwd, out = Path(base), []
    for seg in _SEP.split(_strip_heredocs(cmd or "")):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = seg.split()
        clean, i = [], 0
        while i < len(toks):
            m = re.match(r"^(\d?>>?|&>>?)(.*)$", toks[i])
            if m:
                tgt = m.group(2)
                if not tgt and i + 1 < len(toks):
                    i += 1
                    tgt = toks[i]
                if tgt and not tgt.startswith("&") and tgt != "/dev/null":
                    out.append(_resolve(cwd, tgt))
            else:
                clean.append(toks[i])
            i += 1
        while clean and (re.match(r"^\w+=", clean[0]) or clean[0] in ("sudo", "command", "env", "xargs")):
            clean = clean[1:]
        if not clean:
            continue
        verb = os.path.basename(clean[0])
        args = [a for a in clean[1:] if not a.startswith("-")]
        if verb == "cd":
            cwd = _resolve(cwd, args[0] if args else "~")
        elif verb in _ALL_ARGS:
            out += [_resolve(cwd, a) for a in args]
        elif verb in _LAST_ARG and args:
            out.append(_resolve(cwd, args[-1]))
        elif verb in _INPLACE and any(re.match(r"^-\w*i", a) for a in clean[1:]) and args:
            out.append(_resolve(cwd, args[-1]))
    return out


def rel_in(root, path):
    """path 가 root 안이면 상대 경로 문자열, 아니면 None."""
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except (ValueError, OSError, RuntimeError):
        return None

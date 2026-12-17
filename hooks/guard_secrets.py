"""강제 3 (§4.4 1차): 비밀 정보 파일 쓰기 차단 — 파일 도구(Write·Edit·NotebookEdit)와 터미널 명령(Bash).

SECRET_RE 는 app-maker-harness hooks/guard-secrets.sh 의 것을 그대로 복사한다 (같은지는 tests/test_guards.py 가 확인).
app-maker 쪽은 harness.config 가 있는 프로젝트에서만 작동하므로 설계 게이트 프로젝트용으로 따로 둔다.
거기 없는 이름은 MORE_RE 에 더한다 (v1.1.4).

터미널 명령은 글자로 읽어 판정한다. 변수로 만든 파일 이름, 실행한 스크립트 안의 쓰기는 보지 못한다.
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import _gate_root_above, _resolve, base_dirs, block, file_root, gate_roots, read_input  # noqa: E402

SECRET_RE = r"\.(env|pem|p12|jks|keystore|mobileprovision|cer|p8)$|\.env(\.[A-Za-z]+)?\.local$|google-services\.json|GoogleService-Info\.plist|service-account.*\.json|secrets?\.(json|ya?ml|properties)"
MORE_RE = (r"(^|/)(\.env\.[\w.-]+|\.dev\.vars(\.[\w.-]+)?|id_(rsa|dsa|ecdsa|ed25519)|credentials\.json|client_secret[^/]*\.json"
           r"|\.netrc|\.pgpass|\.git-credentials|\.aws/credentials|[^/]+\.pfx)$")
# 값이 없는 견본과 시험용 설정 (.env.example, .env.test)
TEMPLATE_RE = r"(^|/)\.(env|dev\.vars)(\.[\w-]+)*\.(example|sample|template|dist|defaults?|test)$"


def is_secret(path):
    path = str(path)
    if re.search(SECRET_RE, path):
        return True
    return bool(re.search(MORE_RE, path)) and not re.search(TEMPLATE_RE, path)


# ---------- 터미널 명령이 쓰는 파일 ----------
_PREFIX = ("sudo", "command", "env", "time", "nohup", "npx", "bunx", "xargs", "then", "do", "else", "{", "!")
_OUT_OPTS = {"curl": ("-o", "--output"), "wget": ("-O", "--output-document"), "openssl": ("-out", "-keyout"),
             "op": ("-o", "--out-file"), "gpg": ("-o", "--output"), "age": ("-o", "--output"), "sops": ("--output",)}
_RSYNC_VALUE = ("--exclude", "--include", "--filter", "-f", "-e", "--rsh", "--exclude-from", "--include-from", "--files-from")
_INTERP = r"\b(?:python[\d.]*|node|ruby|bun|deno)\b"
_CODE_WRITE = re.compile(
    r"open\(\s*['\"]([^'\"\n]+)['\"]\s*,\s*(?:mode\s*=\s*)?['\"][wax]"
    r"|Path\(\s*['\"]([^'\"\n]+)['\"]\s*\)\.write_(?:text|bytes)"
    r"|(?:write|append)File(?:Sync)?\(\s*['\"]([^'\"\n]+)['\"]")
_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)(\w+)\1")


def redirects(seg):
    """따옴표 밖의 `>` `>>` `>|` `&>` 대상과, 그것을 뺀 나머지 명령."""
    out, rest, quote, i = [], "", None, 0
    while i < len(seg):
        c = seg[i]
        if c == "\\" and quote != "'":
            rest += seg[i:i + 2]
            i += 2
        elif quote or c in "'\"":
            quote = (None if c == quote else quote) if quote else c
            rest += c
            i += 1
        elif c == ">":
            m = re.match(r">[>|]?(&?)\s*((?:\"[^\"]*\"|'[^']*'|\\.|[^\s;&|<>()'\"\\])*)", seg[i:])
            word = re.sub(r"\\(.)", r"\1", re.sub(r"['\"]", "", m.group(2)))
            if word and not (m.group(1) and re.fullmatch(r"\d+|-", word)):
                out.append(word)
            rest = re.sub(r"(^|\s)(\d|&)$", r"\1", rest) + " "
            i += max(m.end(), 1)
        else:
            rest += c
            i += 1
    return out, rest


def code_writes(cmd, segs):
    """python -c·node -e 와 인터프리터로 넘기는 heredoc 안에서 글자로 적힌 쓰기 대상."""
    texts = [s for s in segs if re.search(_INTERP + r".*\s-\w*[ce]\b", s, re.S)]
    lines, i = cmd.split("\n"), 0
    while i < len(lines):
        m = _HEREDOC.search(lines[i])
        if m:
            end = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == m.group(2)), len(lines))
            if re.search(_INTERP, lines[i][:m.start()]):
                texts.append("\n".join(lines[i + 1:end]))
            i = end
        i += 1
    return [next(g for g in m.groups() if g) for t in texts for m in _CODE_WRITE.finditer(t)]


def verb_writes(t, cwd):
    """명령 하나(토큰)가 내용을 써 넣는 파일. 지우기·권한 바꾸기·링크는 값을 쓰지 않으므로 뺀다."""
    verb, rest = os.path.basename(t[0]).split("@")[0], t[1:]
    if verb == "rsync":                                       # --exclude .env 의 이름은 복사 대상이 아니다
        rest = [a for i, a in enumerate(rest) if i == 0 or rest[i - 1] not in _RSYNC_VALUE]
    args = [a for a in rest if not a.startswith("-")]
    if verb == "tee":
        return args
    if verb in ("cp", "mv", "install", "rsync", "scp", "ditto") and len(args) >= 2:
        srcs, dest = args[:-1], args[-1]
        if re.match(r"^[\w.@-]+:", dest):                     # 다른 컴퓨터
            return []
        srcs = [s for s in srcs if not re.search(TEMPLATE_RE, s)]   # 견본에서 만든 것에는 값이 없다
        if dest.endswith("/") or _resolve(cwd, dest).is_dir():
            return [os.path.join(dest, os.path.basename(s.rstrip("/"))) for s in srcs]
        return [dest] if srcs else []
    if verb in ("sed", "gsed", "perl") and any(re.match(r"^(-\w*i|--in-place)", a) for a in rest):
        return args
    if verb == "dd":
        return [a[3:] for a in rest if a.startswith("of=")]
    if verb == "ssh-keygen" and "-f" in rest[:-1] and not any(re.match(r"^-[ylFRHB]", a) for a in rest):
        return [rest[rest.index("-f") + 1]]
    if verb == "vercel" and args[:2] == ["env", "pull"]:
        return args[2:3] or [".env.local"]
    opts = _OUT_OPTS.get(verb, ())
    return [b for a, b in zip(rest, rest[1:]) if a in opts] + \
        [a.split("=", 1)[1] for a in rest if "=" in a and a.split("=", 1)[0] in opts]


def command_writes(cmd, base):
    """명령이 쓰는 파일의 절대 경로들. `cd X && …` 와 같은 명령 안의 `S=/경로` 를 따라간다."""
    from guard_external import segments, toks
    cwd, out, segs = Path(base), [], segments(cmd.replace(">|", ">"))
    known = {}
    for seg in segs:
        seg = re.sub(r"\$(?:\{(\w+)\}|(\w+))", lambda m: known.get(m.group(1) or m.group(2), m.group(0)), seg)
        names, rest = redirects(seg.lstrip("( "))
        t = toks(rest.rstrip(") "))
        for a in t if all(re.match(r"^\w+=", a) for a in t) else ():
            k, v = a.split("=", 1)
            known[k] = v
        while t and (t[0] in _PREFIX or re.match(r"^(-|\w+=)", t[0])):
            t = t[1:]
        if t and t[0] == "cd":
            cwd = _resolve(cwd, next((a for a in t[1:] if not a.startswith("-")), "~"))
        elif t:
            names += verb_writes(t, cwd)
        out += [_resolve(cwd, n) for n in names]
    return out + [_resolve(cwd, n) for n in code_writes(cmd, segs)]


def stop(path):
    block(f"BLOCKED (설계 게이트 강제 3): {path} 는 비밀 정보 파일로 보입니다. 저장소에 두지 말고 "
          "환경 변수나 비밀 저장소로 참조하세요. 다른 방법으로 돌아서 쓰지 말고, "
          "이 파일이 꼭 필요하면 사용자에게 직접 만들어 달라고 하세요. 값이 없는 견본은 .env.example 로 쓸 수 있습니다.")


def main():
    data = read_input()
    ti = data.get("tool_input", {}) or {}
    if data.get("tool_name") == "Bash":
        # 쓰는 파일이 설계 게이트 프로젝트 안일 때만 (저장소 밖으로 옮기는 것은 막지 않는다)
        for p in command_writes(ti.get("command") or "", base_dirs(data)[0]):
            if is_secret(p) and _gate_root_above(p):
                stop(p)
        sys.exit(0)
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    # 대상 파일이 설계 게이트 프로젝트 안이거나, 세션 자체가 설계 게이트 프로젝트일 때 작동
    if path and (file_root(path, data) or gate_roots(data)) and is_secret(path):
        stop(path)
    sys.exit(0)


if __name__ == "__main__":
    main()

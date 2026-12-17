# design-gate — 설계 게이트 (v1.3.0)

게이트가 하는 일은 셋이다: 시작 전에 뜻을 맞추고, 끝에 독립된 눈으로 검증해 정직하게 보고하고, 되돌릴 수 없는 행동은 실행 전에 확인한다. 그 사이는 Claude가 판단한다.
이 저장소에는 쓰는 데 필요한 파일만 있다. 설계 문서와 시험은 넣지 않았다 (시험은 올리기 전에 돌린다).

## 구성
| 경로 | 역할 |
|---|---|
| `skills/gate/SKILL.md` | 진입 스킬 `/design-gate:gate` — 크기 가늠, 큰 일의 흐름, 멈추는 경우, 되돌릴 수 없는 행동, 완료 보고 |
| `skills/gate/references/` | `grading.md`(크기), `align.md`(뜻 맞추기), `purpose.md`(목적 문답·도전 목표·기한), `field.md`(분야 조사·방법 고르기), `completion.md`(독립 검증·완료 보고), `tools.md`(설치된 스킬을 역할대로 고르기·위임 블록), `arbiter-module.md` + `arbiter/`(선택 모듈: 판정자) |
| `agents/` | `design-gate:grader`(끝의 독립 검증), `design-gate:design-critic`(설계 비평, 선택), `design-gate:researcher`(조사), `design-gate:arbiter-designer`(판정자 모듈 전용) |
| `hooks/` | 강제 둘: `guard_external.py`, `guard_secrets.py`. `design/STATE`가 있는 프로젝트에서만 작동 |
| `bin/new-design.sh` | 큰 일의 작업 폴더 만들기: `design/BRIEF.md`·`FIELD.md`·`GATE-LOG.md`·`STATE`, `_scratch/` |
| `bin/judge.py` | 판정자 모듈의 공용 판정 도구 (판정자 에이전트 실행·집계, 대조 L1~L9). 핵심 흐름은 쓰지 않는다 |
| `templates/` | `BRIEF-core.md`(기본), `GATE-LOG.md`(결정 기록), 판정자 모듈용 `BRIEF.md`·`ARBITER.md`·`CASE-TABLE.md` |

## 강제 (hooks)
작동 범위: 작업 대상(파일 도구의 대상 파일, 셸 명령에 나온 절대 경로·`cd` 대상), hook 입력의 cwd, 세션 폴더(`CLAUDE_PROJECT_DIR`) 중 하나라도 위로 올라가며 `design/STATE`가 있는 폴더 안이면 작동한다. 셸 명령의 경로는 패턴으로 찾으므로 변수(`$DIR`)로만 가리킨 경로는 놓친다.

1. `guard_external.py` — 삭제·배포·전송·공개 명령, 메일 전송·삭제류 MCP 도구는 실행 전에 사용자 확인(`ask`). 권한 창이 무엇을 허락하는지·왜 허락이 필요한지를 hook이 확인한 사실로 말하고, Claude가 적은 세 답(목적·괜찮은 이유·다른 방법)을 "확인한 것은 아님" 표시와 함께 옮긴다. 묻지 않는 것은 `_scratch/` 안 삭제뿐. hook이 세부를 못 읽거나 오류가 나면 통과가 아니라 묻는다. 판정 기록 `design/.gate/external.jsonl`
2. `guard_secrets.py` — 비밀 정보 파일 쓰기 차단 (파일 도구와 터미널 명령)

## 플러그인을 고칠 때
세션의 hook이 설치 사본이 아니라 **받은 폴더에서 바로** 실행될 수 있다. 그 경우 저장하는 순간 실행 중인 hook이 바뀌므로, 고칠 때는 별도 사본이나 worktree에서 한다.

## 실행
```bash
# 큰 일의 작업 폴더 만들기
bash bin/new-design.sh /path/to/project "작업 이름"
```

## 설치 / 해제
```bash
claude plugin marketplace add <이 저장소를 받은 폴더>
claude plugin install design-gate@design-gate-local
```
원본을 고친 뒤 반영: `plugin.json`의 version을 올리고 `claude plugin marketplace update design-gate-local` → `claude plugin update design-gate@design-gate-local` (새 세션부터 적용).
끄기: `claude plugin disable design-gate@design-gate-local`. 완전 해제: `claude plugin uninstall design-gate@design-gate-local`.

## 아직 확인하지 못한 것
- 큰 일은 v1.2.0 초안으로 한 건만 처음부터 끝까지 해 봤다. 그 뒤에 넣은 규칙과 v1.3.0의 분야 조사·방법 고르기는 사례 판정만 했고 실제 작업에서는 써 보지 않았다.
- 판정자 모듈은 v1.0 구조에서 돌려 보지 않았다.

## 변경 기록
- 1.3.0 (2026-12-17): 분야 조사와 방법 고르기 — 최고 수준을 먼저 보고 목표를 정하고, 방법은 작은 실물로 겨뤄 고른다.
- 1.2.0 (2026-12-17): 목적 문답, 도전 목표와 최저선, 기한. 제작은 어려운 것부터.
- 1.1.x (2026-12-16): 확인 hook과 비밀 파일 hook이 놓치던 명령을 잡음. 지적을 고친 뒤의 재채점.
- 1.0.0 (2026-12-01): 얇은 핵심으로 재구성 — 뜻 맞추기 한 번, 끝의 독립 검증 한 번, hook 둘.

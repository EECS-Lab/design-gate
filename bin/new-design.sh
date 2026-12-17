#!/usr/bin/env bash
# 큰 일(L2) 작업 폴더를 만든다. 사용: new-design.sh [프로젝트 경로] ["작업 이름"]
# 이미 design/ 가 있으면 아무것도 덮어쓰지 않고 멈춘다 (원본 보존).
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
proj="${1:-$PWD}"
name="${2:-$(basename "$proj")}"
if [ -e "$proj/design" ]; then
  echo "design/ 가 이미 있습니다: $proj/design (덮어쓰지 않음)" >&2
  exit 1
fi
mkdir -p "$proj/design" "$proj/_scratch"
sed "s|<작업 이름>|${name//|/-}|" "$here/templates/BRIEF-core.md" > "$proj/design/BRIEF.md"
sed "s|<작업 이름>|${name//|/-}|" "$here/templates/GATE-LOG.md" > "$proj/design/GATE-LOG.md"
sed "s|<작업 이름>|${name//|/-}|" "$here/templates/FIELD.md" > "$proj/design/FIELD.md"
# STATE 는 "설계 게이트 프로젝트"라는 표시다 — 이 파일이 있는 프로젝트에서만 hook 둘(외부 행동 확인·비밀 파일 차단)이 작동한다.
printf 'level=L2\n# v1.0: 표시 파일. 단계(phase)는 쓰지 않는다.\n' > "$proj/design/STATE"
echo "만듦: $proj/design/{BRIEF.md,FIELD.md,GATE-LOG.md,STATE}, $proj/_scratch/"

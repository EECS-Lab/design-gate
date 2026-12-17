#!/usr/bin/env python3
"""공용 판정 도구 (v0.4.0, 정본 §8, 확인 장치 L1).

grader는 이 계산을 프로젝트마다 새로 짜지 않는다 (grader K1).
검증: 계산부 tests/test_judge.py, 실행부 tests/test_judge_run.py.
구현된 것:
- 계산부 — α, 이항·부호 검정, 최소 건수, 필요한 비교 대상 수, 반복 횟수, 인용 대조, 순서 필터,
  Q1 모델별 민감·일치와 신뢰 상태, Q4 기준별 통과와 A1 상태, 역할 분류
- 실행부 (쌍 판정) — 계획 고정(plan.json), 블라인드 라벨(mapping.json), 입력 고정(input.json·texts.json),
  claude -p 실행(R5 U1 조건), 정해진 JSON 검사, 기술 실패만 1회 재시도, 실행 기록(runs/), 순서 필터 결과(pairs.json)
- 집계 연결 — 항목 표시(용도: 일치·민감·순위), Q1 result.json(신뢰 상태·쓸 모델), Q4 result.json(기준별·A1 상태)
- 동등화 eq-1 — NFC·줄바꿈·마크다운 기호·메타데이터·주석·제목 줄 버전 표시, 개인 정보 자리표시, 본문 흔적 의심은 보고만
- 전체 판정 (P4) — 정의서 읽기(기준·역할·빈 칸), 6단계 훑기 지시 full-1, 항목별 인용·연결·빈 칸 검사, 심각도 상한,
  같은 약점 묶기(연결 같고 같은 문장), 확정 = 계획한 모델의 과반
- 약점 검출·오탐 시험 (P4 §6) — Q1 제거 변형·긍정 사례를 도구가 골라 전체 판정, 바뀐 문장은 원본↔변형 비교로 계산
- 사례 표 (templates/CASE-TABLE.md) — 읽기, L7 사례 인용 대조(파일·절), 통과 뒤 역할 분류
- L4 정의서 원문 대조 — 기준 원문 ↔ 9칸 출처의 원문 파일, 출처 ID, S6 금지, 역할 칸 ↔ case-roles.json
- L5 변형 범위 대조 — 제거(문장 수 같음·바뀐 문장 ⊆ 기록) / 채우기(끼워 넣기만·기록과 같음), 기준별 유효 쌍 vs 최소
- Q1 계획 (q1-plan) — L4·L7·L5 통과 뒤에만, 유효 표본·모든 일치 조합, 기준 목록 기록
- L8 성공 기준 표 대조 — C1 출처·C2 이름·C3 자리(A1 = 최고선, 1~2개)·C4 지표(판정자 에이전트)·C5 판정자 밖 기준
- 약점 장부·L9 (P5) — 판정 재생으로 왼쪽 칸 계산, 같은 약점 묶기, 고친 약점 다시 나옴, 처리·이유 범주·정할 사람 대조
- L2·L3 검증 코드 — ID 표시·통과값 상수 대조, 망가진 입력(빈·무작위·형식 깨짐·비교 대상 복사)에서 실행
- L6 판정 설정 대조 — 정의서 해시·Q1 모델·α·인터페이스 약속·사례 표·메타 점검·비교 대상 수·정의서 3칸·숫자 없음
- 상태 표 (R2) — 착수 고정 확인, 검증 결과(verify.json)·대리 판정(Q4)에서 기준별 상태·요약, 평가하지 않은 차원
- 설정 기반 계획 — q4-plan·final-plan·feedback-plan (L6 통과가 전제, 통과 기준·진단 비교 대상, 피드백 N)
- 의견 판정 공통 + P1 목표 판정 — 요소 연결(자리는 정의서 역할에서), 빠진 최고선은 도구 계산, 과반·판정 갈림
- P2 §3-1 미분류 기준의 역할 — 최악·최고 테스트(정의서 칸 인용), 분류표, 과반, 사용자 확정은 도구가 미분류 칸에만 기록
- P2 §3-2 핵심 기준 선택 — 후보 = 최고선, 배점(원문 끝 n%·n점) 순서, 안 정해지면 의견(2칸 인용, 과반) → 사용자
- P3 도달 가능성 — 재료·걸림·격차(사실 ID·정의서·사례 인용), 메울 수 있나 = 사실 묶음 칸, 결과 표, 비용 d 계산

사용:
  judge.py plan <실행 폴더> <계획 입력.json>   — {"정의서", "후보": {ID: 경로}, "비교", "모델", "개인 정보": {값: 자리표시}}
  judge.py run <실행 폴더> [--retry-failed] [--pilot-choice "<사용자 응답>"] — 계획대로 실행 (끝난 실행은 건너뜀,
                                                --retry-failed: 기술 실패만 다시, 모델은 model-ids.json 고정 ID로 — AI1,
                                                0.5.0 Q1 계획은 시운전이 멈춤이 아니어야 — 멈춤을 넘기려면 --pilot-choice)
  judge.py q1-pilot <Q1 실행 폴더>             — Q1 시운전 (연기 시험, 모델마다 1 + 첫 모델 기준·변형 종류마다 1) → pilot/
                                                (멈춤이면 종료 코드 1, 고정 ID를 Q1 실행 폴더로 — AI3)
  judge.py collect <실행 폴더>                 — 순서 필터를 거친 쌍 결과 → pairs.json
  judge.py q1-plan <실행 폴더> <프로젝트> <samples.json> [--models a,b,c] — Q1 계획을 도구가 만듦
                                                (L4·L7·L5 먼저, 민감 = L5 유효 표본, 일치 = 사례 표 긍정 × 부정 모든 조합)
  judge.py q1 <실행 폴더> <프로젝트> [기준,…]  — Q1 집계 (α는 BRIEF 등급 줄, 기준 목록은 계획에서) → result.json
  judge.py q4 <실행 폴더> <프로젝트> <Q1 result.json> — Q4 집계 → result.json (A1 상태)
  judge.py full-plan <실행 폴더> <입력.json>    — 전체 판정 {"정의서", "결과물", "동반 자료": {이름: 경로}, "모델", "모드": 완료·피드백, "개인 정보"}
  judge.py p4 <실행 폴더>                      — 전체 판정 집계 (약점 묶음·확정) → result.json
  judge.py p4-test-plan <시험 폴더> <Q1 실행 폴더> <Q1 result.json> — 약점 검출·오탐 시험 계획 (Q1 표본 재사용)
  judge.py p4-test-run <시험 폴더> / p4-test <시험 폴더>             — 실행 / 집계 → result.json
  judge.py cases <프로젝트>                    — 사례 표 읽기 + L7 인용 대조 → 통과하면 역할 분류 case-roles.json,
                                                정의서 4칸 역할 칸 중 "도구 계산 대기"만 채움
  judge.py spec-check <프로젝트> [정의서 경로] — L4 정의서 원문·출처·S6·역할 대조 (기본 design/agents/arbiter.md)
  judge.py sentences <파일>                    — 도구의 문장 번호 (변형 기록용, 동등화 기준)
  judge.py samples-check <프로젝트> <samples.json> — L5 변형 범위 대조 + 기준별 유효 쌍 vs 최소 건수
  judge.py criteria-check <프로젝트> [정의서]  — L8 BRIEF ② 성공 기준 표 ↔ P2 C1~C5 (실패면 방향 카드 안 열림)
  judge.py weaknesses <프로젝트> <전체 판정 폴더…> — P4 결과를 약점 장부 design/weaknesses.md에 (왼쪽 칸만)
  judge.py ledger-check <프로젝트> [--done]     — L9 장부 ↔ 판정 결과, 처리 칸·이유 범주 (--done: 완료 카드 전)
  judge.py ledger-split <프로젝트>              — 옛 꼴(우리 장부에 비교 원고 판정이 섞임) 장부를 대상별로 (W-ID·오른쪽 칸 보존, AH7 이전용)
  judge.py verify-check <프로젝트>              — L2 검증 코드 ↔ 측정 명세 (ID 표시·통과값 상수·RUN)
  judge.py broken-check <프로젝트> [--ext .md] [--comparator 파일] — L3 공용 망가진 입력에서 검증 코드 실행
  judge.py config-check <프로젝트> [--run]      — L6 판정 설정 ↔ 출처 (숫자 없음, 비교 대상 수 계산, --run: 파일 있음)
  judge.py q4-plan <실행 폴더> <프로젝트>        — Q4 계획을 판정 설정에서 (L6·L8 통과, 피드백 N 같음, 진단 비교 대상 표시)
  judge.py final-plan <실행 폴더> <프로젝트>     — 완료 직전 전체 판정 계획 (판정 설정에서)
  judge.py feedback-plan <실행 폴더> <프로젝트> [--target ours|ID] [--model m] — 피드백 판정 1회 (대상 기록)
  judge.py p1-plan <실행 폴더> <프로젝트> [Q1 result.json] [--models] / p1 <실행 폴더> — P1 목표 판정 (의견, 모델마다 1회, 과반)
  judge.py p2-roles-plan <실행 폴더> <프로젝트> [Q1 result.json] / p2-roles <실행 폴더> — P2 §3-1 미분류 기준 역할 의견
  judge.py p2-confirm <프로젝트> C…=<최고선|최저선|최고선 겸 최저선|제외> … --response "<사용자 응답>" — 사용자 확정 기록
  judge.py p2-core-order <프로젝트>            — P2 §3-2 핵심 기준 후보(최고선)·배점 순서 → design/agents/p2-core-order.json
  judge.py p2-core-plan <실행 폴더> <프로젝트> [Q1 result.json] / p2-core <실행 폴더> — 배점으로 안 정해질 때 의견
  judge.py p3-plan <실행 폴더> <프로젝트> [Q1 result.json] / p3 <실행 폴더> [--feedback N] — P3 도달 가능성 + 비용
  judge.py burden <프로젝트>                   — 부담 측정: 방향 승인까지 시간, 판정 호출·초, 카드 막힘 목록
  judge.py status <프로젝트> [--q4 R] [--q1 R] [--full 폴더] [--verify 파일] — 기준별 상태 표·요약·평가하지 않은 차원
                                                (design/verify/ 가 착수 고정본과 다르면 채점하지 않음) → design/results/status.json

통과선은 고르지 않고 계산한다 (F6). 사람이 정하는 값은 α 하나 (F4).
"""
import difflib
import hashlib
import json
import math
import os
import random
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

OUTCOMES = ("승", "패", "동점")
EQUAL = "같음"          # 판정자 에이전트가 두 후보를 같다고 판정
MISMATCH = "불일치"     # 순서를 바꾼 두 번의 결론이 다르거나, 둘 중 하나가 무효 (인용 대조 실패)
FAILED = "실행 실패"    # 기술 실패 후 재시도도 실패 (R5 U2) — 건수에서 뺀다


# ── α와 건수 ─────────────────────────────────────────────

def alpha_for_grade(line):
    """BRIEF 등급 줄 → α (F4): L2 5%, L2 + 품질 강조(또는 둘 다) 1%. L2가 아니거나 자리표시면 오류."""
    m = re.search(r"등급\s*:\s*L2\s*\+\s*([^·\n]*)", line or "")
    if not m or "<" in m.group(1):
        raise ValueError(f"L2 등급 줄이 아님: {line!r}")
    mod = m.group(1)
    if "품질 강조" in mod or "둘 다" in mod:
        return 0.01
    if any(w in mod for w in ("자원 강조", "없음")):
        return 0.05
    raise ValueError(f"등급 수식어를 읽을 수 없음: {mod.strip()!r}")


def binom_tail(k, n):
    """P(X ≥ k), X ~ 이항(n, 1/2). 정확한 분수로 계산한다."""
    if n == 0:
        return 1.0
    return float(Fraction(sum(math.comb(n, i) for i in range(max(k, 0), n + 1)), 2 ** n))


def min_n(alpha):
    """전승일 때 p ≤ α가 되는 최소 건수 (동점 제외). α 5% → 5, α 1% → 7."""
    n = 1
    while binom_tail(n, n) > alpha:
        n += 1
    return n


def required_comparators(models, alpha):
    """Q4 §5-2: 독립 비교 1건 = 모델 × 비교 대상. 동점이 없을 때 통과가 가능해지는 최소 비교 대상 수."""
    if models < 1:
        raise ValueError("모델 수는 1 이상")
    return math.ceil(min_n(alpha) / models)


def ties_allowed(n_total, alpha):
    """독립 비교 n_total건에서 나머지를 전승할 때 허용되는 동점 수 (AD4). 전승해도 통과 불가면 None."""
    slack = n_total - min_n(alpha)
    return slack if slack >= 0 else None


def repetitions(alpha, fail_rate):
    """확률적 검증 코드의 반복 횟수 (M1): n = ⌈ln α / ln(1 − 허용 실패율)⌉."""
    if not 0 < fail_rate < 1:
        raise ValueError("허용 실패율은 0과 1 사이")
    return math.ceil(math.log(alpha) / math.log(1 - fail_rate))


def sign_test(outcomes, alpha):
    """동점을 뺀 단측 부호 검정 (vs 1/2). outcomes: "승"·"패"·"동점" 목록."""
    bad = [o for o in outcomes if o not in OUTCOMES]
    if bad:
        raise ValueError(f"알 수 없는 결과: {bad}")
    w, l, t = (outcomes.count(o) for o in OUTCOMES)
    n = w + l
    p = binom_tail(w, n)
    return {"승": w, "패": l, "동점": t, "n": n, "p": p, "통과": n > 0 and p <= alpha}


# ── 인용 대조와 순서 필터 ─────────────────────────────────

def _squash(s):
    return re.sub(r"\s+", " ", s).strip()


def quote_ok(quote, text):
    """인용이 원문에 글자 그대로 있나. 공백 묶음(줄바꿈·들여쓰기)만 같게 본다. 빈 인용은 실패."""
    q = _squash(quote or "")
    return bool(q) and q in _squash(text or "")


def combine_order(first, second):
    """순서를 바꾼 두 판정 → 하나 (F6). 각 값은 고른 후보 ID, "같음", 또는 무효(None).
    같은 결론이면 그 결론, 다르거나 무효가 있으면 "불일치"(동점으로 친다)."""
    if first is None or second is None or first != second:
        return MISMATCH
    return first


def pair_outcome(combined, ours):
    """Q4 쌍 결과: 우리 것 ID 기준 승·패·동점."""
    if combined in (EQUAL, MISMATCH):
        return "동점"
    return "승" if combined == ours else "패"


def sens_outcome(kind, combined):
    """Q1 민감 쌍 결과. combined는 "원본"·"변형"·"같음"·"불일치".
    제거 변형: 원본이 나아야 정답. 채우기 변형: 원본이 낫거나 같으면 정답 (Q1 §3-2)."""
    if kind not in ("제거", "채우기"):
        raise ValueError(f"변형 종류: {kind!r}")
    if combined == MISMATCH:
        return "동점"
    if combined == "원본":
        return "승"
    if combined == "변형":
        return "패"
    if combined == EQUAL:
        return "승" if kind == "채우기" else "동점"
    raise ValueError(f"판정 값: {combined!r}")


# ── Q1 판정자 시험 ───────────────────────────────────────

def q1_model(sensitivity, agreement, alpha, picks=None):
    """모델 하나의 Q1 결과 (Q1 §5-1).
    sensitivity: {기준 ID: [승·패·동점·실행 실패, ...]} — 표본이 없는 기준은 "시험 불가"로 표시만 하고 막지 않는다
      (O2, R2 §8-3). 계획 건수가 최소 미만이면 "계획 건수 부족", 실행 실패를 빼고 미만이면 "판정 불가" (둘 다 불통과).
    agreement: [(일치 쌍 ID, 승·패·동점·실행 실패), ...] — 같은 쌍 ID가 두 번이면 오류 (F6). 실행 실패는 건수에서 뺀다."""
    sens = {}
    untestable = []
    for crit, outs in sensitivity.items():
        if not outs:
            sens[crit] = {"상태": "시험 불가"}
            untestable.append(crit)
            continue
        done = [o for o in outs if o != FAILED]
        r = sign_test(done, alpha)
        r["실행 실패"] = len(outs) - len(done)
        need = min_n(alpha)
        if len(outs) < need:
            r["상태"] = "계획 건수 부족"
        elif len(done) < need:
            r["상태"] = "판정 불가"
        else:
            r["상태"] = "통과" if r["통과"] else "실패"
        if picks is not None:
            r["원본 선택"] = picks.get(crit, 0)
            if r["상태"] == "통과" and not r["원본 선택"]:
                r["상태"] = "판정 불가"
                r["이유"] = "원본을 한 번도 고르지 않음 — 차이를 보는지 확인 안 됨 (AJ3, 연기 시험)"
        sens[crit] = r
    tested = [c for c in sens if c not in untestable]
    sens_pass = bool(tested) and all(sens[c]["상태"] == "통과" for c in tested)

    ids = [pid for pid, _ in agreement]
    if len(ids) != len(set(ids)):
        raise ValueError("같은 일치 쌍이 두 번 들어 있음 — 서로 다른 쌍만 센다")
    ag = sign_test([o for _, o in agreement if o != FAILED], alpha)
    ag["실행 실패"] = sum(1 for _, o in agreement if o == FAILED)
    if ag["n"] < min_n(alpha):
        ag["상태"] = "부족"
    else:
        ag["상태"] = "통과" if ag["통과"] else "실패"
    ag["쌍 수"] = len(ids)
    return {"민감": sens, "민감 통과": sens_pass, "민감 시험 불가": untestable, "일치": ag}


def trust_state(models):
    """판정자 에이전트 전체의 신뢰 상태 (Q1 §5-2) → (상태, 이후 판정에 쓸 모델 목록).
    models: {모델: q1_model 결과}. 민감 실패 모델은 쓰지 않는다 (J3)."""
    sens = sorted(m for m, r in models.items() if r["민감 통과"])
    calibrated = [m for m in sens if models[m]["일치"]["상태"] == "통과"]
    if calibrated:
        return "보정됨", calibrated
    if sens and all(models[m]["일치"]["상태"] == "부족" for m in sens):
        return "민감만 확인", sens
    return "사용 불가", []


# ── Q4 순위 판정 ─────────────────────────────────────────

def q4_criterion(records, alpha):
    """핵심 기준 하나의 Q4 통과 계산 (Q4 §5-1).
    records: [{"모델", "비교 대상", "결과": 승·패·동점·실행 실패}] — 독립 1건 = 모델 × 비교 대상 (중복은 오류).
    계획 건수나 실행 실패를 뺀 건수가 최소에 못 미치면 "판정 불가" (R5 U2, 추가 실행으로 메우지 않는다)."""
    keys = [(r["모델"], r["비교 대상"]) for r in records]
    if len(keys) != len(set(keys)):
        raise ValueError("같은 (모델, 비교 대상)이 두 번 — 반복은 독립 건수가 아니다")
    done = [r for r in records if r["결과"] != FAILED]
    result = sign_test([r["결과"] for r in done], alpha)
    result["실행 실패"] = len(records) - len(done)
    per = {}
    for r in done:
        c = per.setdefault(r["비교 대상"], {"승": 0, "패": 0, "동점": 0})
        c[r["결과"]] += 1
    result["비교 대상별"] = per
    result["진 비교 대상"] = sorted(c for c, v in per.items() if v["패"] > v["승"])
    need = min_n(alpha)
    if len(records) < need:
        result["상태"], result["이유"] = "판정 불가", f"계획 건수 부족 ({len(records)} < {need})"
    elif len(done) < need:
        result["상태"], result["이유"] = "판정 불가", f"실행 실패로 건수 부족 ({len(done)} < {need})"
    elif result["통과"] and not result["진 비교 대상"]:
        result["상태"] = "통과"
    else:
        result["상태"] = "미통과"
    return result


def q4_overall(per_criterion, preference, trust):
    """A1 전체: 핵심 기준 모두 통과해야 통과. 전체 선호는 보정됨일 때만 조건에 더한다 (AD2).
    미통과가 하나라도 있으면 미통과, 아니면 판정 불가가 있으면 판정 불가."""
    states = [r["상태"] for r in per_criterion.values()]
    if trust == "보정됨":
        if preference is None:
            raise ValueError("보정됨이면 전체 선호 결과가 필요함 (AD2)")
        states.append(preference["상태"])
    if not states:
        raise ValueError("핵심 기준 결과가 없음")
    if "미통과" in states:
        return "미통과"
    if "판정 불가" in states:
        return "판정 불가"
    return "통과"


def a1_state(trust, q4):
    """판정자 에이전트로 잰 기준의 상태 (R2 §8-2) → (상태, 표시). "충족"은 나오지 않는다 (A3 뒤에만)."""
    if trust == "사용 불가":
        return "미검증", "판정자 에이전트 사용 불가 — Q1 실패 내용"
    if q4 == "판정 불가":
        return "미검증", "판정 불가 — 건수 부족·실행 실패"
    if q4 == "미통과":
        return "미충족", "진 비교 대상·기준별 결과"
    if q4 == "통과":
        note = "대리 판정 통과 — 실제 판정은 A3"
        if trust == "민감만 확인":
            note += " / 판정자 일치 미검증"
        return "부분 충족", note
    raise ValueError(f"알 수 없는 조합: {trust!r}, {q4!r}")


# ── 역할 분류 (판정자 설계자의 사례 표에서) ────────────────

TIERS = ("상위", "보통", "긍정", "부정")   # 긍정 = 출처에 상위·보통 구분 근거가 없는 긍정 사례


def classify_roles(cases, criteria):
    """grader §9-4 (X1·X2): 사례 × 기준 표 → 기준마다 역할 목록.
    cases: [{"구분": 상위·보통·긍정·부정, "있음": {기준 ID}, "탈락 이유": {기준 ID}}]
    - 필수: 모든 긍정 사례(상위·보통·긍정)에 있음 / 탁월: 상위에 있고 상위 밖 사례(보통·긍정·부정)에는 없음
      (구분 근거 없는 긍정 사례에 있으면 "상위에만"이라 할 수 없다. 상위 밖 사례가 있어야 가를 수 있음)
    - 금지: 부정 사례의 탈락 이유로 출처에 나옴 / 겹치면 둘 다 / 그 외, 또는 긍정 사례 2개 미만: 미분류"""
    known = set(criteria)
    for c in cases:
        if c["구분"] not in TIERS:
            raise ValueError(f"사례 구분: {c['구분']!r} (상위·보통·긍정·부정만)")
        extra = (set(c.get("있음", ())) | set(c.get("탈락 이유", ()))) - known
        if extra:
            raise ValueError(f"기준 목록에 없는 ID: {sorted(extra)}")
    pos = [c for c in cases if c["구분"] != "부정"]
    if len(pos) < 2:
        return {k: ["미분류"] for k in criteria}
    top = [c for c in pos if c["구분"] == "상위"]
    rest = [c for c in cases if c["구분"] != "상위"]
    roles = {}
    for k in criteria:
        r = []
        if all(k in c["있음"] for c in pos):
            r.append("필수")
        elif rest and any(k in c["있음"] for c in top) and not any(k in c["있음"] for c in rest):
            r.append("탁월")
        if any(k in c.get("탈락 이유", ()) for c in cases if c["구분"] == "부정"):
            r.append("금지")
        roles[k] = r or ["미분류"]
    return roles


# ── 사례 표 읽기·사례 인용 대조(L7) (grader §9-3~9-5, templates/CASE-TABLE.md) ──────

CASE_SECTIONS = ("사례", "사례 × 기준", "탈락 이유", "추가 요소")


def _md_rows(lines):
    """마크다운 표 줄 → (머리 칸, [행 칸]). 구분 줄(---)은 뺀다."""
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines if l.strip().startswith("|")]
    rows = [r for r in rows if not all(set(c) <= set("-: ") for c in r)]
    return (rows[0], rows[1:]) if rows else (None, [])


def _quotes(cell):
    """칸 → 인용 목록. "없음"이면 []. 인용("…" 또는 “…”)이 하나도 없으면 None (형식 오류)."""
    if cell.strip() == "없음":
        return []
    qs = re.findall(r'"([^"]+)"|“([^”]+)”', cell)
    qs = [a or b for a, b in qs]
    return qs or None


def read_case_table(text):
    """사례 표 → {"사례": [{ID, 구분, 출처, 위치, 근거}], "기준": [ID], "칸": {기준: {사례: [인용]}},
    "탈락 이유": [{사례, 기준, 인용, 위치}], "추가 요소": [줄]}. 형식이 틀리면 ValueError (무엇이 틀렸나)."""
    secs, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            title = m.group(1)
            cur = next((t for t in CASE_SECTIONS if title == t or (t == "추가 요소" and title.startswith(t))), None)
            if cur:
                secs[cur] = []
        elif cur:
            secs[cur].append(line)
    missing = [t for t in CASE_SECTIONS if t not in secs]
    if missing:
        raise ValueError(f"사례 표 절이 없음: {', '.join(missing)}")
    head, rows = _md_rows(secs["사례"])
    if not head or head[:5] != ["사례 ID", "구분", "판정 출처", "원문 위치", "구분 근거"]:
        raise ValueError("'사례' 표의 칸은 | 사례 ID | 구분 | 판정 출처 | 원문 위치 | 구분 근거 |")
    cases = []
    for r in rows:
        r = (r + [""] * 5)[:5]
        cid, tier, src, loc, basis = r
        if tier not in TIERS:
            raise ValueError(f"사례 {cid}: 구분 {tier!r} (상위·보통·긍정·부정만)")
        if tier in ("상위", "보통") and not basis:
            raise ValueError(f"사례 {cid}: 상위·보통은 출처의 구분 근거가 있어야 함 (없으면 '긍정')")
        if not loc:
            raise ValueError(f"사례 {cid}: 원문 위치가 비었음")
        cases.append({"ID": cid, "구분": tier, "출처": src, "위치": loc, "근거": basis})
    ids = [c["ID"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("사례 ID가 겹침")

    head, rows = _md_rows(secs["사례 × 기준"])
    if not head or head[0] != "기준 ID" or sorted(head[1:]) != sorted(ids):
        raise ValueError(f"'사례 × 기준' 표의 열은 기준 ID + 사례 ID 전부: {ids}")
    cols = head[1:]
    crit, cells = [], {}
    for r in rows:
        if len(r) != len(head):
            raise ValueError(f"'사례 × 기준' 행 {r[0] if r else '?'}의 칸 수가 머리와 다름")
        if r[0] in cells:
            raise ValueError(f"기준 ID가 겹침: {r[0]}")
        crit.append(r[0])
        cells[r[0]] = {}
        for cid, cell in zip(cols, r[1:]):
            qs = _quotes(cell)
            if qs is None:
                raise ValueError(f"'사례 × 기준' {r[0]} × {cid}: 칸은 \"없음\" 또는 \"원문 인용\"")
            cells[r[0]][cid] = qs
    if not crit:
        raise ValueError("'사례 × 기준' 표에 기준 행이 없음")

    reasons = []
    head, rows = _md_rows(secs["탈락 이유"])
    tiers = {c["ID"]: c["구분"] for c in cases}
    for r in rows:
        r = (r + [""] * 4)[:4]
        if not any(r):
            continue
        cid, k, cell, loc = r
        if tiers.get(cid) != "부정":
            raise ValueError(f"탈락 이유 {cid}: 부정 사례가 아님")
        if k not in cells:
            raise ValueError(f"탈락 이유 {cid}: 기준 {k}가 '사례 × 기준' 표에 없음")
        qs = _quotes(cell)
        if not qs:
            raise ValueError(f"탈락 이유 {cid} × {k}: 출처 인용(\"…\")이 필요함")
        for q in qs:
            reasons.append({"사례": cid, "기준": k, "인용": q, "위치": loc})
    extras = [re.sub(r"^[-*\s]+", "", l).strip() for l in secs["추가 요소"] if l.strip()]
    return {"사례": cases, "기준": crit, "칸": cells, "탈락 이유": reasons,
            "추가 요소": [e for e in extras if e and e != "없음"]}


def _location_text(loc, root):
    """원문 위치("경로" 또는 "경로#제목") → 글. 없으면 None과 이유."""
    path, _, heading = loc.partition("#")
    f = Path(root) / path.strip()
    if not f.is_file():
        return None, f"파일 없음: {path.strip()}"
    text = unicodedata.normalize("NFC", f.read_text(encoding="utf-8"))
    if not heading:
        return text, None
    heading = unicodedata.normalize("NFC", heading.strip())
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^(#+)\s+(.+?)\s*$", line)
        if m and m.group(2) == heading:
            level, out = len(m.group(1)), []
            for nxt in lines[i + 1:]:
                n = re.match(r"^(#+)\s+", nxt)
                if n and len(n.group(1)) <= level:
                    break
                out.append(nxt)
            return "\n".join(out), None
    return None, f"제목 없음: {path.strip()}#{heading}"


def _case_quote_ok(quote, text):
    q = unicodedata.normalize("NFC", quote)
    return quote_ok(q, text) or quote_ok(q, equalize(text, {})[0])


def check_case_quotes(table, root):
    """L7: 사례 표의 모든 인용이 그 사례 원문(위치가 가리키는 파일·절) 안에 글자 그대로 있나 → 문제 목록."""
    problems, loc = [], {c["ID"]: c["위치"] for c in table["사례"]}
    texts = {}

    def text_of(location):
        if location not in texts:
            texts[location] = _location_text(location, root)
        return texts[location]
    for k in table["기준"]:
        for cid, qs in table["칸"][k].items():
            t, err = text_of(loc[cid])
            if err:
                problems.append(f"{k} × {cid}: {err}")
                continue
            for q in qs:
                if not _case_quote_ok(q, t):
                    problems.append(f"{k} × {cid}: 인용이 사례 원문에 없음 — \"{q[:40]}\"")
    for r in table["탈락 이유"]:
        t, err = text_of(r["위치"] or loc[r["사례"]])
        if err:
            problems.append(f"탈락 이유 {r['사례']} × {r['기준']}: {err}")
        elif not _case_quote_ok(r["인용"], t):
            problems.append(f"탈락 이유 {r['사례']} × {r['기준']}: 인용이 출처에 없음 — \"{r['인용'][:40]}\"")
    return sorted(set(problems), key=problems.index)


WAITING = ("도구 계산 대기", "<도구 계산 대기>")


def fill_spec_roles(spec_text, roles):
    """정의서 4칸 역할 칸 중 "도구 계산 대기"인 칸만 도구 값으로 채운다 (X1). 이미 채운 칸은 건드리지 않고 다르면 보고.
    → (새 글, {"채움", "다름", "사례 표에 없음", "정의서에 없음"})."""
    lines, sec, header, role_i = spec_text.split("\n"), None, None, None
    rep = {"채움": [], "다름": [], "사례 표에 없음": [], "정의서에 없음": []}
    seen = set()
    for i, line in enumerate(lines):
        m = re.match(r"^##\s+(\d+)\b", line)
        if m:
            sec, header = int(m.group(1)), None
            continue
        if sec != 4 or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if "ID" in cells:
                header = cells
                role_i = next((j for j, h in enumerate(header) if h.startswith("역할")), None)
            continue
        if all(set(c) <= set("-: ") for c in cells) or role_i is None or not re.fullmatch(r"[A-Z]+\d+", cells[0]):
            continue
        cid = cells[0]
        seen.add(cid)
        if cid not in roles:
            rep["사례 표에 없음"].append(cid)
            continue
        value = " · ".join(roles[cid])
        if cells[role_i] in WAITING:
            cells[role_i] = value
            lines[i] = "| " + " | ".join(cells) + " |"
            rep["채움"].append(cid)
        elif cells[role_i] != value:
            rep["다름"].append({"기준": cid, "정의서": cells[role_i], "도구": value})
    rep["정의서에 없음"] = [k for k in roles if k not in seen]
    return "\n".join(lines), rep


# ── L4 정의서 원문 대조 (grader §2-4 L4, §6-2 1단계, F8, X1) ─────────────────

def _spec_sections(text):
    secs, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(\d+)\b", line)
        if m:
            cur = int(m.group(1))
            secs[cur] = []
        elif cur is not None:
            secs[cur].append(line)
    return secs


def check_spec(spec_path, root):
    """L4: 4칸 기준 원문이 출처의 원문 파일에 글자 그대로 있나, 출처 ID·파일이 있나, S6이 없나,
    역할 칸이 도구 계산값(case-roles.json)인가 → {"문제": [...], "결과": 통과·실패, ...}."""
    spec_path, root = Path(spec_path), Path(root)
    text = spec_path.read_text(encoding="utf-8")
    secs = _spec_sections(text)
    problems = []
    head9, rows9 = _md_rows(secs.get(9, []))
    sources = {}
    if not head9 or "출처 ID" not in head9 or "원문 파일" not in head9:
        problems.append("9칸 출처 목록에 '출처 ID'·'원문 파일' 칸이 없음 (templates/ARBITER.md)")
    else:
        i_id, i_file = head9.index("출처 ID"), head9.index("원문 파일")
        for r in rows9:
            r = (r + [""] * len(head9))[:len(head9)]
            if not re.fullmatch(r"R\d+", r[i_id]):
                continue
            if any(re.search(r"\bS6\b", c) for c in r):
                problems.append(f"출처 {r[i_id]}: 출처 종류 S6(추정)는 정의서에 넣지 않는다 (F8)")
            sources[r[i_id]] = r[i_file]
    head4, rows4 = _md_rows(secs.get(4, []))
    if not head4 or "ID" not in head4:
        return {"정의서": str(spec_path), "정의서 해시": _sha(text), "기준 수": 0, "결과": "실패",
                "문제": problems + ["4칸 판정 기준 표를 읽을 수 없음"]}
    i_src = next((i for i, h in enumerate(head4) if h.startswith("출처")), None)
    i_role = next((i for i, h in enumerate(head4) if h.startswith("역할")), None)
    roles_path = root / "design" / "agents" / "case-roles.json"
    tool_roles = _read_json(roles_path).get("역할", {}) if roles_path.is_file() else None
    if tool_roles is None:
        problems.append("design/agents/case-roles.json 없음 — 역할 칸을 대조할 수 없음 (judge.py cases 먼저)")
    n = 0
    texts = {}
    for r in rows4:
        r = (r + [""] * len(head4))[:len(head4)]
        cid = r[0]
        if not re.fullmatch(r"[A-Z]+\d+", cid):
            continue
        n += 1
        cell = r[1]
        src_cell = r[i_src] if i_src is not None else ""
        if "<" in cell or not cell.strip():
            problems.append(f"{cid}: 기준 원문이 비었거나 자리표시")
        else:
            m = re.search(r'원문\s*[:：]?\s*["“](.+?)["”]', cell)
            target = m.group(1) if m else cell.strip().strip('"“”')
            ids = re.findall(r"\bR\d+\b", src_cell)
            if re.search(r"\bS6\b", src_cell):
                problems.append(f"{cid}: 출처 종류 S6(추정)는 정의서에 넣지 않는다 (F8)")
            if not ids:
                problems.append(f"{cid}: 출처 칸에 출처 ID(R1…)가 없음")
            unknown = [i for i in ids if i not in sources]
            for i in unknown:
                problems.append(f"{cid}: 출처 {i}가 9칸 출처 목록에 없음")
            found, errs = False, []
            for i in ids:
                if i in unknown:
                    continue
                if sources[i] not in texts:
                    texts[sources[i]] = _location_text(sources[i], root)
                t, err = texts[sources[i]]
                if err:
                    errs.append(f"{cid}: 출처 {i} — {err}")
                elif _case_quote_ok(target, t):
                    found = True
            problems.extend(errs)
            if ids and not unknown and not errs and not found:
                problems.append(f"{cid}: 기준 원문이 출처 {', '.join(ids)}의 원문 파일에 글자 그대로 없음 — \"{target[:40]}\"")
        if tool_roles is not None and i_role is not None:
            cellr, tool = r[i_role], " · ".join(tool_roles.get(cid, []))
            if cid not in tool_roles:
                problems.append(f"{cid}: 사례 표(case-roles.json)에 없는 기준 — 역할을 대조할 수 없음")
            elif cellr in WAITING:
                problems.append(f"{cid}: 역할 칸이 아직 '도구 계산 대기' (judge.py cases)")
            elif cellr.startswith("판단 분류"):
                if tool != "미분류":
                    problems.append(f"{cid}: 도구가 '{tool}'로 계산한 기준을 '판단 분류'로 덮음")
            elif cellr != tool:
                problems.append(f"{cid}: 역할 칸 '{cellr}'이 도구 계산값 '{tool}'과 다름")
    if n == 0:
        problems.append("4칸에 기준 행이 없음")
    evidence = None
    try:
        crit = read_spec(text)["기준"]
    except ValueError:
        crit = None
    if crit is not None:
        src_of = lambda k: next((r[i_src] for r in rows4 if r and r[0] == k and i_src is not None and i_src < len(r)), "")
        for k, c in crit.items():
            if c["추론"]:
                problems.append(f"{k}: 추론 기준은 폐지 (AG1) — 판정자 자료의 문장은 기준이 아니라 관찰 표시에 쓴다 (AG2). "
                                f"기준은 본인·기관·같은 종류 판정자의 평가 기준·사용자 답에서")
            if c["같은 종류"] and not re.search(r"\bS[2-5]\b", src_of(k)):
                problems.append(f"{k}: 같은 종류 판정자의 평가 기준은 출처 종류 S2~S5 (AG1)")
            if c["확인만"] and "사용자 답" not in src_of(k):
                problems.append(f"{k}: '확인만'은 사용자 답 출처에만 — 메인·에이전트가 보여 준 문구를 사용자가 확인한 기준 (AH5)")
            if c["판정 방식"] is not None and c["판정 방식"] not in METHODS:
                problems.append(f"{k}: 판정 방식 '{c['판정 방식']}' — 계산 / 판단 중 하나 (AH6, 둘 다면 판단으로 두고 계산 부분은 A2로)")
        evidence = arbiter_evidence(crit, root)
    return {"정의서": str(spec_path), "정의서 해시": _sha(text), "기준 수": n,
            "결과": "실패" if problems else "통과", "문제": problems, "판정 근거": evidence,
            "판정 방식 칸": bool(crit) and all(c["판정 방식"] is not None for c in crit.values()),
            "확인만": [k for k, c in (crit or {}).items() if c["확인만"]]}


def _candidate(c):
    """최고선 후보: 역할이 최고선이거나 미분류 (P2 §3-1에서 최고선이 될 수 있음)."""
    return any(t in c["역할"] for t in _TOP) or c["역할"].strip() == "미분류"


def _has_basis(crit):
    """Q1 민감 시험을 할 수 있는 근거: 관찰 표시가 있는 최고선·미분류 기준이 하나라도 (AF1)."""
    return any(_candidate(c) and c["관찰 표시"] for c in crit.values())


def arbiter_evidence(crit, root):
    """AF1 판정 근거 점검 (정의서 직후, Q1 전): 최고선·미분류 기준 수, 그중 관찰 표시 있는 수, 사례 수, 같은 종류 판정자 기준."""
    cases = {"긍정": 0, "부정": 0}
    table = Path(root) / "design" / "agents" / "case-table.md"
    if table.is_file():
        try:
            for c in read_case_table(table.read_text(encoding="utf-8"))["사례"]:
                cases["부정" if c["구분"] == "부정" else "긍정"] += 1
        except ValueError:
            pass
    cand = [k for k, c in crit.items() if _candidate(c)]
    marked = [k for k in cand if crit[k]["관찰 표시"]]
    return {"최고선·미분류": len(cand), "관찰 표시 있음": len(marked), "사례": cases,
            "같은 종류 기준": [k for k, c in crit.items() if c["같은 종류"]], "Q1 가능": bool(marked)}


# ── L5 변형 범위 대조 (grader §6-2 4~5·7단계, O2) ──────────────────────────

SAMPLE_KEYS = ("ID", "기준", "변형", "원본", "변형 파일", "원본 출처")


def numbered_sentences(text):
    """도구의 문장 번호 (1부터) — grader가 변형 기록에 쓰는 번호. 동등화한 글 기준."""
    return list(enumerate(_sentence_units(equalize(text, {})[0]), 1))


def _check_one_sample(s, root):
    out = {"ID": s["ID"], "기준": s["기준"], "변형": s["변형"]}
    try:
        a = [t for _, t in numbered_sentences((Path(root) / s["원본"]).read_text(encoding="utf-8"))]
        b = [t for _, t in numbered_sentences((Path(root) / s["변형 파일"]).read_text(encoding="utf-8"))]
    except OSError as e:
        out.update(유효=False, **{"무효 이유": f"파일을 읽을 수 없음: {e.filename}"})
        return out
    if s["변형"] == "제거":
        rec = set(s["바꾼 문장"])
        if len(a) != len(b):
            out.update(유효=False, **{"무효 이유": f"문장 수 다름 (원본 {len(a)}, 변형 {len(b)}) — 제거 변형은 1:1 교체"})
            return out
        changed = [i for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
        out["바뀐 문장"] = changed
        outside = [i for i in changed if i not in rec]
        if not changed:
            out.update(유효=False, **{"무효 이유": "바뀐 문장이 없음"})
        elif outside:
            out.update(유효=False, **{"무효 이유": f"기록 밖 문장이 바뀜: {outside}"})
        else:
            out["유효"] = True
            out["기록했지만 안 바뀐 문장"] = sorted(rec - set(changed))
        return out
    rec = set(s["추가한 문장"])
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    edits = [(op, i1 + 1, i2) for op, i1, i2, _, _ in ops if op in ("replace", "delete")]
    added = sorted(j + 1 for op, _, _, j1, j2 in ops if op == "insert" for j in range(j1, j2))
    out["추가한 문장"] = added
    if edits:
        out.update(유효=False, **{"무효 이유": f"기존 문장이 바뀌거나 지워짐 (원본 문장 {[e[1] for e in edits]}) — 채우기는 추가만"})
    elif not added:
        out.update(유효=False, **{"무효 이유": "추가한 문장이 없음"})
    elif set(added) != rec:
        out.update(유효=False, **{"무효 이유": f"추가한 문장 {added}이 기록 {sorted(rec)}과 다름"})
    else:
        out["유효"] = True
    return out


def check_samples(samples, root, alpha):
    """L5: samples.json의 민감 표본마다 변형이 기록한 범위 안인가 + 기준마다 유효 쌍 수 vs 최소 건수(F6)."""
    items = samples.get("민감") if isinstance(samples, dict) else None
    if not isinstance(items, list):
        raise ValueError("samples.json에 '민감' 표본 목록이 없음")
    if not items:
        raise ValueError("민감 표본 0개 — 관찰 표시가 있는 최고선·미분류 기준이 없으면 변형을 만들 수 없다 "
                         "(spec-check 판정 근거 점검, AF1)")
    ids = []
    for s in items:
        missing = [k for k in SAMPLE_KEYS if k not in s]
        if missing:
            raise ValueError(f"표본 {s.get('ID', '?')}: 칸 없음 {missing}")
        if s["변형"] not in ("제거", "채우기"):
            raise ValueError(f"표본 {s['ID']}: 변형 {s['변형']!r} (제거·채우기)")
        key = "바꾼 문장" if s["변형"] == "제거" else "추가한 문장"
        if not isinstance(s.get(key), list) or not all(type(i) is int for i in s[key]):
            raise ValueError(f"표본 {s['ID']}: '{key}' 번호 목록이 필요함 (judge.py sentences 로 번호 확인)")
        for f in ("원본", "변형 파일"):
            if Path(s[f]).suffix.lower() not in TEXT_FORMATS:
                raise ValueError(f"표본 {s['ID']}: {f} 형식 {Path(s[f]).suffix} — 텍스트로 준다")
        ids.append(s["ID"])
    if len(ids) != len(set(ids)):
        raise ValueError("표본 ID가 겹침")
    results = [_check_one_sample(s, root) for s in items]
    need = min_n(alpha)
    per = {}
    for r in results:
        c = per.setdefault(r["기준"], {"유효": 0, "무효": 0, "최소": need, "부족": 0, "제거": 0, "채우기": 0})
        if r["유효"]:
            c["유효"] += 1
            c[r["변형"]] += 1
        else:
            c["무효"] += 1
    for c in per.values():
        c["부족"] = max(0, need - c["유효"])
    return {"α": alpha, "표본": results, "기준별": per, "무효 수": sum(1 for r in results if not r["유효"])}


def case_roles(table):
    """사례 표 → 역할 분류 (classify_roles). L7을 통과한 표에만 쓴다."""
    cases = [{"구분": c["구분"], "있음": {k for k in table["기준"] if table["칸"][k][c["ID"]]},
              "탈락 이유": {r["기준"] for r in table["탈락 이유"] if r["사례"] == c["ID"]}} for c in table["사례"]]
    return classify_roles(cases, table["기준"])


# ── 실행부: 쌍 판정 (R5, 입력 §4·§7) ─────────────────────────

INSTRUCTION_VERSION = "pair-2"
CLAUDE_FLAGS = ["--tools", "", "--strict-mcp-config", "--no-session-persistence",
                "--setting-sources", "project", "--output-format", "json"]   # R5 U1 시험 (grader §10)
LABEL_POOL = "CDFGHJKLMNPRSTVWXZ"     # A·B처럼 순서를 떠올리게 하는 글자는 뺀다
QUESTIONS = ("기준", "선호")
UNSURE = "판단 불가"

QUESTION_TEXT = {
    "기준": "정의서 판정 기준 {crit}에서 두 후보 중 어느 쪽이 나은가. 그 기준에서 차이가 없으면 \"같음\".",
    "선호": "정의서의 판정자라면 두 후보 중 어느 쪽에 긍정 판정을 내리나. 차이가 없으면 \"같음\".",
}

PROMPT = """너는 아래 판정자 정의서에 적힌 판정자다. 정의서의 판정 기준과 판정 방식으로만 판정한다. 정의서 밖의 기준은 쓰지 않는다.
도구는 없다. 파일을 읽거나 무엇을 실행하지 말고, 아래에 주어진 글만 본다.

## 판정자 정의서
{spec}

## 후보 {l1}
{t1}

## 후보 {l2}
{t2}

## 질문
{question}

## 답 형식
아래 JSON 하나만 출력한다. 다른 글이나 설명을 앞뒤에 붙이지 않는다.
{{"선택": "{l1}" 또는 "{l2}" 또는 "같음" 또는 "판단 불가", "근거": [{{"후보": "<라벨>", "인용": "<그 후보의 원문 그대로>"}}], "이유": "<한 줄>"}}
- "판단 불가"가 아니면 "근거"에 **두 후보 모두** 넣는다: 후보 {l1}에서 하나 이상, 후보 {l2}에서 하나 이상. 고르지 않은 쪽도 판정의 근거가 된 부분을 인용한다. 한쪽만 인용하면 답이 무효가 된다.
- 인용은 그 후보의 원문 그대로 옮긴다 (글자 하나 바꾸지 않고, 요약하지 않고).
"""


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ── 동등화 (입력 §3-1, 규칙 eq-1) ──────────────────────────
# 형식 차이만 없애고 내용은 한 글자도 고치지 않는다. 지우는 것은 내용이 아닌 것뿐 (메타데이터·주석·마크다운 기호·
# 제목 줄 버전 표시). 본문 안의 흔적 의심(버전·초안·AI 문구)은 정당한 내용일 수 있어 지우지 않고 보고한다.

EQUALIZE_VERSION = "eq-1"
TEXT_FORMATS = (".md", ".markdown", ".txt")
_VER = r"(?<![A-Za-z0-9])(?:v\d+(?:\.\d+)*|draft|final)(?![A-Za-z0-9])|초안|최종본?|수정본"
_HEAD_VER = re.compile(r"\s*\(?\s*(?:" + _VER + r")\s*\)?", re.I)
_SUSPECT = re.compile(r"(?i:" + _VER + r")|(?<![A-Za-z])(?:AI|GPT|ChatGPT|Claude|LLM|TODO|TBD)(?![A-Za-z])"
                      r"|인공지능이 작성|작성 중")   # AI 쪽 낱말은 대소문자를 가린다 ("ai"가 든 낱말 오탐 방지)
_PLACEHOLDER = re.compile(r"^\[[^\[\]\n]+\]$")


def equalize(text, personal):
    """후보 원문 → (동등화된 글, 보고). personal: {값: 자리표시} — 모든 후보에 같은 표를 쓴다."""
    removed = {"앞머리 메타데이터": 0, "주석": 0, "마크다운 기호": 0, "제목 줄 버전 표시": 0}
    t = unicodedata.normalize("NFC", text).lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    m = re.match(r"---\n.*?\n---[ \t]*(?:\n|$)", t, re.S)
    if m:
        t = t[m.end():]
        removed["앞머리 메타데이터"] = 1
    t, n = re.subn(r"<!--.*?-->", "", t, flags=re.S)
    removed["주석"] = n
    lines = []
    for line in t.split("\n"):
        orig = line
        if re.match(r"^\s*(```|~~~)", line) or re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", line):
            removed["마크다운 기호"] += 1
            continue
        h = re.match(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
        if h:
            line = h.group(1)
            stripped = _HEAD_VER.sub("", line).strip()
            if stripped != line.strip():
                removed["제목 줄 버전 표시"] += 1
                line = stripped
        line = re.sub(r"^\s{0,3}>\s?", "", line)
        line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"__(.+?)__", r"\1", line)
        line = re.sub(r"(?<![*\w])\*(?![\s*])(.+?)(?<![\s*])\*(?![*\w])", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        line = re.sub(r"\\([*_`#\[\]()>\\])", r"\1", line)
        line = line.rstrip()
        if h or line != orig.rstrip():
            removed["마크다운 기호"] += 1
        lines.append(line)
    t = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")

    counts = {}
    for value, ph in sorted(personal.items(), key=lambda kv: -len(kv[0])):
        v = unicodedata.normalize("NFC", value)
        if not v.strip():
            raise ValueError("개인 정보 값이 비어 있음")
        if not _PLACEHOLDER.match(ph) or v in ph:
            raise ValueError(f"자리표시는 [..] 꼴이고 값을 담지 않아야 함: {value!r} → {ph!r}")
        counts[value] = t.count(v)
        t = t.replace(v, ph)
    suspects = [{"줄": i, "표시": m.group(0), "글": line}
                for i, line in enumerate(t.split("\n"), 1) for m in [_SUSPECT.search(line)] if m]
    return t, {"지운 것": removed, "개인 정보": counts, "흔적 의심": suspects}


def make_plan(run_dir, spec_path, candidates, items, models, rng=None, personal=None):
    """실행 계획을 시작 전에 고정한다 (R5 U2). 이미 계획이 있으면 FileExistsError — 계획을 바꾸려면 새 실행 ID로.
    candidates: {후보 ID: 파일}, items: [{"질문": 기준·선호, "기준": ID(기준일 때), "후보": [ID, ID]}], models: [모델]
    실행 = 항목 × 모델 × 순서 2. 라벨은 실행마다 새로 뽑고 mapping.json에만 둔다."""
    run_dir = Path(run_dir)
    if (run_dir / "plan.json").exists():
        raise FileExistsError(f"계획이 이미 있음: {run_dir} — 끝난 계획은 다시 만들지 않는다 (새 실행 ID로)")
    if not items:
        raise ValueError("비교 항목이 없음")
    if not models:
        raise ValueError("모델이 없음")
    for it in items:
        if it.get("질문") not in QUESTIONS:
            raise ValueError(f"질문 종류: {it.get('질문')!r} (기준·선호만)")
        if it["질문"] == "기준" and not it.get("기준"):
            raise ValueError("질문이 '기준'이면 정의서 기준 ID가 필요함")
        pair = it.get("후보") or []
        if len(pair) != 2 or pair[0] == pair[1] or any(c not in candidates for c in pair):
            raise ValueError(f"후보 쌍이 잘못됨: {pair}")
    _check_tags(items)
    for cid, path in candidates.items():
        if Path(path).suffix.lower() not in TEXT_FORMATS:
            raise ValueError(f"후보 {cid}: 지원하지 않는 형식 {Path(path).suffix} — 모든 후보를 같은 방법으로 "
                             f"텍스트로 뽑아 {', '.join(TEXT_FORMATS)} 로 준다 (입력 §3-1)")
    return _pair_plan_from_texts(run_dir, Path(spec_path).read_text(encoding="utf-8"),
                                 {c: Path(p).read_text(encoding="utf-8") for c, p in candidates.items()},
                                 items, models, rng, personal)


def _pair_plan_from_texts(run_dir, spec_text, raws, items, models, rng=None, personal=None, extra=None):
    run_dir = Path(run_dir)
    rng = rng or random.SystemRandom()
    personal = dict(personal or {})
    texts, cand_info, warnings = {}, {}, []
    for cid, raw in raws.items():
        text, rep = equalize(raw, personal)
        texts[cid] = text
        cand_info[cid] = {"해시": _sha(text), "분량": len(text), "원본 해시": _sha(raw), "원본 분량": len(raw), **rep}
    for value in personal:
        if not any(cand_info[c]["개인 정보"].get(value) for c in cand_info):
            warnings.append(f"개인 정보 값 '{value}'이 어느 후보에도 없음")

    runs, mapping = [], {}
    for idx, it in enumerate(items):
        a, b = it["후보"]
        for m in models:
            for order in ((a, b), (b, a)):
                runs.append({"항목": idx, "모델": m, "순서": list(order)})
    rng.shuffle(runs)
    for n, r in enumerate(runs, 1):
        r["번호"] = n
        labels = rng.sample(LABEL_POOL, 2)
        mapping[str(n)] = {labels[0]: r["순서"][0], labels[1]: r["순서"][1]}

    bundle = {"정의서 해시": _sha(spec_text), "지시 버전": INSTRUCTION_VERSION, "지시 해시": _sha(PROMPT),
              "동등화": EQUALIZE_VERSION, "개인 정보 자리표시": personal,
              "후보": {c: {"해시": i["해시"]} for c, i in cand_info.items()}}
    bundle["묶음 해시"] = _sha(json.dumps(bundle, ensure_ascii=False, sort_keys=True))
    bundle["후보"] = cand_info
    bundle["경고"] = warnings
    plan = {"실행 수": len(runs), "항목": items, "모델": list(models), "실행": runs, **(extra or {}),
            "도구 버전": tool_info()[0], "도구 경로": tool_info()[1]}
    _write_json(run_dir / "input.json", bundle)
    _write_json(run_dir / "texts.json", {"정의서": spec_text, "후보": texts})
    _write_json(run_dir / "mapping.json", mapping)
    _write_json(run_dir / "plan.json", plan)
    return plan


TAGS = {"일치": "Q1", "민감": "Q1", "순위": "Q4"}


def _check_tags(items):
    """집계용 항목 표시(용도). 표시가 있으면 모든 항목에 있어야 하고, Q1(일치·민감)과 Q4(순위)를 섞지 않는다.
    일치: 질문 선호 + "긍정"(후보 중 하나) / 민감: 질문 기준 + "원본"(후보 중 하나) + "변형"(제거·채우기)
    순위: "우리"(후보 중 하나, 모든 항목에서 같음)."""
    tags = [it.get("용도") for it in items]
    if all(t is None for t in tags):
        return None
    if any(t not in TAGS for t in tags):
        raise ValueError(f"용도 표시가 없거나 모름: {sorted(set(map(str, tags)))} (일치·민감·순위)")
    kinds = {TAGS[t] for t in tags}
    if len(kinds) > 1:
        raise ValueError("Q1 항목(일치·민감)과 Q4 항목(순위)을 한 계획에 섞지 않는다")
    for it in items:
        t, pair = it["용도"], it["후보"]
        if t == "일치" and (it["질문"] != "선호" or it.get("긍정") not in pair):
            raise ValueError(f"일치 항목은 질문 '선호'와 후보 중 하나인 '긍정'이 필요함: {it}")
        if t == "민감" and (it["질문"] != "기준" or it.get("원본") not in pair or it.get("변형") not in ("제거", "채우기")):
            raise ValueError(f"민감 항목은 질문 '기준', 후보 중 하나인 '원본', 변형(제거·채우기)이 필요함: {it}")
        if t == "순위" and it.get("우리") not in pair:
            raise ValueError(f"순위 항목은 후보 중 하나인 '우리'가 필요함: {it}")
    if kinds == {"Q4"} and len({it["우리"] for it in items}) != 1:
        raise ValueError("순위 항목의 '우리'가 둘 이상")
    return kinds.pop()


def build_prompt(spec_text, item, labelled):
    """labelled: [(라벨, 원문), (라벨, 원문)] — 제시 순서대로."""
    (l1, t1), (l2, t2) = labelled
    q = QUESTION_TEXT[item["질문"]].format(crit=item.get("기준", ""))
    return PROMPT.format(spec=spec_text.strip(), l1=l1, t1=t1.strip(), l2=l2, t2=t2.strip(), question=q)


_FENCE = re.compile(r"^```(?:json)?[ \t]*\n(.*)\n```$", re.S)


def parse_output(stdout, texts_by_label):
    """claude -p --output-format json 출력 → {"상태": 판정·기술 실패, ...}.
    정해진 JSON 하나만 판정으로 인정한다 (앞뒤 공백, 코드 블록 표시 한 겹만 허용). 형식이 틀리면 기술 실패.
    인용 대조 실패·판단 불가는 판정 결과이며 유효=False (순서 필터에서 동점)."""
    def tech(why):
        return {"상태": "기술 실패", "이유": why}
    try:
        outer = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return tech("바깥 출력이 JSON이 아님")
    if not isinstance(outer, dict) or outer.get("is_error") or not isinstance(outer.get("result"), str):
        return tech("claude 결과가 오류이거나 result가 없음")
    body = outer["result"].strip()
    m = _FENCE.match(body)
    if m:
        body = m.group(1).strip()
    try:
        ans = json.loads(body)
    except json.JSONDecodeError:
        return tech("답이 정해진 JSON이 아님")
    allowed = set(texts_by_label) | {EQUAL, UNSURE}
    if (not isinstance(ans, dict) or ans.get("선택") not in allowed or not isinstance(ans.get("근거"), list)
            or not all(isinstance(q, dict) and isinstance(q.get("인용"), str) for q in ans["근거"])):
        return tech("JSON 칸이 정해진 형식과 다름")
    res = {"상태": "판정", "선택": ans["선택"], "이유": ans.get("이유", ""), "인용 대조": []}
    if ans["선택"] == UNSURE:
        res.update(유효=False, **{"무효 이유": "판단 불가"})
        return res
    quoted = set()
    bad = []
    for q in ans["근거"]:
        ok = q.get("후보") in texts_by_label and quote_ok(q["인용"], texts_by_label[q["후보"]])
        res["인용 대조"].append({"후보": q.get("후보"), "인용": q["인용"], "있음": ok})
        if ok:
            quoted.add(q["후보"])
        else:
            bad.append(q["인용"])
    if bad:
        res.update(유효=False, **{"무효 이유": f"인용 대조 실패 {len(bad)}건"})
    elif quoted != set(texts_by_label):
        res.update(유효=False, **{"무효 이유": "두 후보 모두의 인용이 필요함"})
    else:
        res["유효"] = True
    return res


def _neutral_dir():
    base = "/tmp" if os.path.isdir("/tmp") and os.access("/tmp", os.W_OK) else None
    return tempfile.mkdtemp(prefix="j-", dir=base)


def _child_env():
    return {k: v for k, v in os.environ.items()
            if not (k.startswith("CLAUDE_PROJECT") or k.startswith("DESIGN_GATE"))}


def _attempt(cmd, model, prompt, timeout):
    cwd = _neutral_dir()
    start = time.time()
    try:
        p = subprocess.run(cmd + ["-p", "--model", model] + CLAUDE_FLAGS, input=prompt, capture_output=True,
                           text=True, timeout=timeout, cwd=cwd, env=_child_env())
        return {"종료 코드": p.returncode, "원본 출력": p.stdout, "오류 출력": p.stderr[-2000:],
                "초": round(time.time() - start, 2)}
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return {"종료 코드": None, "원본 출력": out, "오류 출력": f"시간 초과 {timeout}초", "초": round(time.time() - start, 2)}
    except OSError as e:
        return {"종료 코드": None, "원본 출력": "", "오류 출력": f"실행 불가: {e}", "초": round(time.time() - start, 2)}
    finally:
        shutil.rmtree(cwd, ignore_errors=True)


def _run_with_retry(run_dir, number, model, prompt, parse, rec, cmd, timeout, call=None):
    """한 실행: 기술 실패만 같은 입력으로 1회 재시도 (R5 U2). 기록은 runs/<번호>.json, 지우지 않는다.
    call: 실제로 부를 이름 (고정 ID, AI1). 없으면 별칭 model. 기록의 "모델"은 별칭 그대로 (집계 키)."""
    call = call or model
    rec.update({"번호": number, "모델": model, "부른 이름": call, "프롬프트 해시": _sha(prompt), "시도": [],
                "도구 버전": tool_info()[0], "도구 경로": tool_info()[1]})
    verdict = None
    mid = None
    for _ in range(2):
        att = _attempt(cmd, call, prompt, timeout)
        att["시각"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        if att["종료 코드"] != 0:
            parsed = {"상태": "기술 실패", "이유": att["오류 출력"] or f"종료 코드 {att['종료 코드']}"}
        else:
            parsed = parse(att["원본 출력"])
        att["결과"] = parsed["상태"]
        if parsed["상태"] == "기술 실패":
            att["이유"] = parsed["이유"]
        rec["시도"].append(att)
        if parsed["상태"] == "판정":
            verdict = {k: v for k, v in parsed.items() if k != "상태"}
            mid = model_id_from_output(att["원본 출력"], call)
            break
    rec["판정"] = verdict
    rec["모델 ID"] = mid
    if verdict is None:
        rec["상태"] = FAILED
        if call != model:
            rec["안내"] = pinned_hint(call, model)
    else:
        rec["상태"] = "완료" if len(rec["시도"]) == 1 else "재시도 후 완료"
    _write_json(run_dir / "runs" / f"{number}.json", rec)
    return rec["상태"]


def _run_pair(run_dir, run, labels, spec_text, texts, item, cmd, timeout, call=None):
    inv = {cid: lab for lab, cid in labels.items()}
    prompt = build_prompt(spec_text, item, [(inv[cid], texts[cid]) for cid in run["순서"]])
    by_label = {lab: texts[cid] for lab, cid in labels.items()}
    return _run_with_retry(run_dir, run["번호"], run["모델"], prompt, lambda out: parse_output(out, by_label),
                           {"항목": run["항목"]}, cmd, timeout, call=call)


# ── 도구 버전 (v0.5.1 AJ2) ──────────────────────────────────

def tool_info():
    """이 사본(플러그인 루트)의 버전·경로."""
    root = Path(__file__).resolve().parent.parent
    try:
        v = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        v = "?"
    return v, str(root)


def _project_of(path):
    p = Path(path).expanduser().resolve()
    for d in [p, *p.parents]:
        if (d / "design" / "STATE").is_file():
            return d
    return None


def version_mismatch(root):
    """이 프로젝트에서 도는 hook(design/.gate/hook.json)과 이 도구의 버전·경로가 다르면 경고 문장, 같거나 기록이 없으면 None."""
    try:
        h = json.loads((Path(root) / "design" / ".gate" / "hook.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    v, p = tool_info()
    same_path = str(Path(h.get("경로", "")).expanduser().resolve()).casefold() == str(Path(p).resolve()).casefold()
    if h.get("버전") == v and same_path:
        return None
    return (f"⚠ 설계 게이트 버전이 섞임: 도구 v{v} ({p}) ≠ 이 프로젝트의 hook v{h.get('버전')} ({h.get('경로')}) "
            "— 멈추고 사용자에게 알린다 (AJ2)")


# ── 판정 모델 고정 (v0.5.0 AI1) ─────────────────────────────

PINS = "model-ids.json"


def model_id_from_output(stdout, called):
    """claude -p JSON 출력의 modelUsage → 실제 모델 ID 또는 None (AI1 경계 사례 표).
    키 1개 → 그것 / 여러 개 → 부른 이름과 같은 키, 아니면 부른 이름(별칭)이 든 키가 정확히 하나일 때 / 없음·파싱 불가 → None."""
    try:
        outer = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return None
    usage = outer.get("modelUsage") if isinstance(outer, dict) else None
    if not isinstance(usage, dict) or not usage:
        return None
    keys = list(usage)
    if len(keys) == 1:
        return keys[0]
    if called in usage:
        return called
    hit = [k for k in keys if called and called in k]
    return hit[0] if len(hit) == 1 else None


def pinned_hint(call, model):
    return (f"고정 모델 {call}({model})로 부름 — 이 모델을 더 부를 수 없으면 Q1을 다시 "
            f"(제작 중이면 메인이 돌리지 않고 임시 게이트: 피드백 N회 공정성 U3, AI1)")


def read_pins(run_dir):
    p = Path(run_dir) / PINS
    return _read_json(p) if p.is_file() else {}


def _write_pins(run_dir, pins):
    _write_json(Path(run_dir) / PINS, pins)


def run_model_ids(run_dir):
    """실행 기록 → {별칭: {"ID": {…}, "모름": n}}. 판정을 낸 시도만 본다 (실패한 실행·runs-failed/ 제외).
    0.5.0 전 기록(모델 ID 칸 없음)은 판정을 낸 시도의 원본 출력에서 읽는다."""
    out = {}
    runs = Path(run_dir) / "runs"
    for path in sorted(runs.glob("*.json")) if runs.is_dir() else []:
        rec = _read_json(path)
        if rec.get("상태") == FAILED:
            continue
        alias = rec.get("모델")
        if "모델 ID" in rec:
            mid = rec["모델 ID"]
        else:
            att = next((a for a in reversed(rec.get("시도", [])) if a.get("결과") == "판정"), None)
            mid = model_id_from_output(att.get("원본 출력", ""), rec.get("부른 이름") or alias) if att else None
        d = out.setdefault(alias, {"ID": set(), "모름": 0})
        if mid:
            d["ID"].add(mid)
        else:
            d["모름"] += 1
    return out


def check_pins(run_dir):
    """한 실행 폴더 안에서 별칭마다 실제 ID가 하나이고 고정(model-ids.json)과 같은지 → run_model_ids 결과. 아니면 거부."""
    pins, ids, probs = read_pins(run_dir), run_model_ids(run_dir), []
    for alias, d in sorted(ids.items()):
        if len(d["ID"]) > 1:
            probs.append(f"{alias}: 모델 ID가 여럿 {sorted(d['ID'])}")
        elif pins.get(alias) and d["ID"] and d["ID"] != {pins[alias]}:
            probs.append(f"{alias}: 실행 기록 {next(iter(d['ID']))} ≠ 고정 {pins[alias]}")
    if probs:
        raise ValueError("판정 모델 고정과 다름 — " + " / ".join(probs) + " (AI1)")
    return ids


def _one_id(d):
    return next(iter(d["ID"])) if d and len(d["ID"]) == 1 else None


def q1_model_ids(q1_result_path):
    """Q1 결과의 {별칭: ID}. 결과에 없으면 (0.5.0 전) 그 Q1 실행 폴더의 runs/에서 읽는다 (Q1을 다시 돌리지 않음)."""
    q1 = _read_json(q1_result_path)
    if q1.get("모델 ID"):
        return dict(q1["모델 ID"])
    return {m: _one_id(d) for m, d in run_model_ids(Path(q1_result_path).parent).items()}


def _q1_pins(q1_result_path, models):
    """Q1 신뢰를 쓰는 계획의 고정: Q1 때 ID. 모르는 모델이 있으면 계획 전에 거부."""
    ids = q1_model_ids(q1_result_path)
    missing = [m for m in models if not ids.get(m)]
    if missing:
        raise ValueError(f"Q1 모델 ID를 알 수 없음 ({', '.join(missing)}) — Q1을 다시 (AI1)")
    return {m: ids[m] for m in models}


# ── Q1 시운전 — 연기 시험 (v0.5.0 AI3) ───────────────────────

PILOT = "pilot"
PILOT_NOTE = "연기 시험 — 설정이 명백히 망가졌는지만 본다. 표본이 하나씩이라 판단 근거 아님 (통과선 아님)"


def make_pilot(run_dir):
    """Q1 계획에서 시운전 표본: 모델마다 민감 1개(제거 변형의 첫 항목, 없으면 첫 민감 항목) + 첫 모델은
    기준마다 변형 종류마다 1개. 원 계획의 실행(순서 2)을 그대로 <실행 폴더>/pilot/에 옮긴다 (q1-plan.json·result.json 없음)."""
    run_dir = Path(run_dir)
    pdir = run_dir / PILOT
    if (pdir / "plan.json").is_file():
        return _read_json(pdir / "plan.json")
    plan = _read_json(run_dir / "plan.json")
    if _check_tags(plan["항목"]) != "Q1":
        raise ValueError("Q1 계획이 아님")
    sens = [(i, it) for i, it in enumerate(plan["항목"]) if it["용도"] == "민감"]
    if not sens:
        raise ValueError("민감 항목이 없음 — 시운전할 것이 없음")
    models = plan["모델"]
    first = next((i for i, it in sens if it["변형"] == "제거"), sens[0][0])
    pick, seen = {(first, m) for m in models}, set()
    for i, it in sens:
        if (it["기준"], it["변형"]) not in seen:
            seen.add((it["기준"], it["변형"]))
            pick.add((i, models[0]))
    runs = [r for r in plan["실행"] if (r["항목"], r["모델"]) in pick]
    mapping = _read_json(run_dir / "mapping.json")
    pdir.mkdir(parents=True, exist_ok=True)
    for f in ("input.json", "texts.json"):
        shutil.copyfile(run_dir / f, pdir / f)
    _write_json(pdir / "mapping.json", {str(r["번호"]): mapping[str(r["번호"])] for r in runs})
    _write_json(pdir / "pilot-plan.json", {
        "Q1 실행": str(run_dir), "성격": PILOT_NOTE,
        "고른 것": [{"항목": i, "모델": m, "기준": plan["항목"][i]["기준"], "변형": plan["항목"][i]["변형"]}
                  for i, m in sorted(pick)]})
    sub = dict(plan, **{"실행": runs, "실행 수": len(runs)})
    _write_json(pdir / "plan.json", sub)
    return sub


def evaluate_pilot(run_dir):
    """시운전 판정: 정상 / 주의 / 멈춤 (명백히 망가진 것만) → pilot/pilot-result.json."""
    pdir = Path(run_dir) / PILOT
    plan = _read_json(pdir / "plan.json")
    pairs = collect(pdir)
    stops, cautions = [], []
    if any(p["결론"] in (FAILED, "미실행") for p in pairs):
        stops.append("기술 실패 — 사용 한도·환경 확인 (재시도 뒤에도 판정이 안 나옴)")
    for m in plan["모델"]:
        recs = [_read_json(f) for f in (pdir / "runs" / f"{r['번호']}.json" for r in plan["실행"] if r["모델"] == m)
                if f.is_file()]
        done = [x for x in recs if x.get("상태") != FAILED]
        if done and all(not (x.get("판정") or {}).get("유효") for x in done):
            stops.append(f"{m} 답이 모두 무효 (인용·형식) — 판정 지시·출력 확인")
    outs = []
    for p in pairs:
        if p["결론"] in (FAILED, "미실행"):
            continue
        it = plan["항목"][p["항목"]]
        res = p["결론"]
        rel = res if res in (EQUAL, MISMATCH) else ("원본" if res == it["원본"] else "변형")
        outs.append((it["변형"], res, sens_outcome(it["변형"], rel)))
    if outs and all(res in (EQUAL, MISMATCH) for _, res, _ in outs):
        stops.append("판정자가 차이를 보지 않음 — 모든 답이 같음·순서 불일치")
    removal = [o for k, _, o in outs if k == "제거"]
    if removal and "승" not in removal:
        stops.append("판정자가 망가뜨린 글을 한 번도 가려내지 못함 — 판정 설정 확인")
    fill = [o for k, _, o in outs if k == "채우기"]
    if fill and all(o == "패" for o in fill):
        cautions.append("채우기 변형 전부 오답 — 기준이 주제 낱말만 보는지 전체 Q1에서 확인 (시험 2 꼴, 표본 하나 — 판단 근거 아님)")
    result = {"판정": "멈춤" if stops else ("주의" if cautions else "정상"), "멈춤 이유": stops, "주의": cautions,
              "성격": PILOT_NOTE, "쌍": len(pairs), "실행 수": plan["실행 수"], "모델 ID": read_pins(pdir)}
    _write_json(pdir / "pilot-result.json", result)
    return result


def run_pilot(run_dir, claude_cmd=None, timeout=600):
    """시운전 계획 → 실행(기술 실패는 다시) → 판정. 시운전에서 정해진 고정 ID를 Q1 실행 폴더로 넘긴다 (AI1)."""
    run_dir = Path(run_dir)
    make_pilot(run_dir)
    execute(run_dir / PILOT, claude_cmd=claude_cmd, timeout=timeout, retry_failed=True)
    result = evaluate_pilot(run_dir)
    pins = read_pins(run_dir / PILOT)
    if pins and not (run_dir / PINS).is_file():
        _write_pins(run_dir, pins)
    return result


def _pilot_gate(run_dir, pilot_choice=None):
    """0.5.0 Q1 계획("시운전 필요")은 시운전 결과가 있고 멈춤이 아니거나, 사용자 선택이 기록돼야 실행한다 (AI3)."""
    run_dir = Path(run_dir)
    qp = run_dir / "q1-plan.json"
    if not qp.is_file() or not _read_json(qp).get("시운전 필요"):
        return
    pr = run_dir / PILOT / "pilot-result.json"
    if not pr.is_file():
        raise ValueError(f"Q1 시운전을 먼저 — judge.py q1-pilot {run_dir} (AI3, 연기 시험 10~14회)")
    r = _read_json(pr)
    if r["판정"] != "멈춤":
        return
    ch = run_dir / "pilot-choice.json"
    if pilot_choice:
        _write_json(ch, {"원문": pilot_choice, "시각": time.strftime("%Y-%m-%dT%H:%M:%S"),
                         "시운전 판정": r["판정"], "멈춤 이유": r["멈춤 이유"]})
        return
    if ch.is_file():
        return
    raise ValueError("시운전 멈춤: " + " / ".join(r["멈춤 이유"]) + " — 설정을 고쳐 새 Q1 계획으로, 또는 사용자가 그대로 "
                     "전체 실행을 고르면 run --pilot-choice \"<사용자 응답 원문>\" (AI3)")


def _check_frozen(run_dir):
    inp = _read_json(run_dir / "input.json")
    texts = _read_json(run_dir / "texts.json")
    if _sha(texts["정의서"]) != inp["정의서 해시"]:
        raise ValueError("정의서가 계획 때와 다름 — 실행하지 않는다")
    for cid, info in inp["후보"].items():
        if _sha(texts["후보"].get(cid, "")) != info["해시"]:
            raise ValueError(f"후보 {cid}가 계획 때와 다름 — 실행하지 않는다")
    if inp["지시 해시"] != _sha(PROMPT):
        raise ValueError("판정 지시 문구가 계획 때와 다름 — 새 실행 ID로")
    return texts


def execute(run_dir, claude_cmd=None, timeout=600, workers=3, retry_failed=False, pilot_choice=None):
    """plan.json의 실행만 한다. 끝난 실행(runs/<n>.json 있음)은 다시 돌리지 않는다 (R5 U2). 동시 최대 3.
    retry_failed=True (AG5): 상태가 실행 실패(기술 실패 — 판정이 나오지 않음)인 실행만 다시 돌린다. 이전 시도는 기록에 남김.
    모델 고정 (AI1): model-ids.json에 없는 별칭은 첫 실행을 먼저 혼자 돌려 ID를 정하고, 나머지는 그 ID로 부른다.
    0.5.0 Q1 계획은 시운전 전제 (AI3, pilot_choice = 멈춤을 넘기는 사용자 응답 원문)."""
    run_dir = Path(run_dir)
    _pilot_gate(run_dir, pilot_choice)
    plan = _read_json(run_dir / "plan.json")
    full = plan.get("종류") == "전체"
    opinion = plan.get("종류") == "의견"
    mapping = {} if (full or opinion) else _read_json(run_dir / "mapping.json")
    if opinion:
        texts = _check_frozen_opinion(run_dir, plan["질문"])
    else:
        texts = _check_frozen_full(run_dir) if full else _check_frozen(run_dir)
    cmd = shlex.split(claude_cmd or os.environ.get("DESIGN_GATE_CLAUDE", "claude"))
    summary = {"총": plan["실행 수"], "완료": 0, "재시도 후 완료": 0, FAILED: 0, "건너뜀": 0}
    todo = []
    for run in plan["실행"]:
        path = run_dir / "runs" / f"{run['번호']}.json"
        if path.exists() and retry_failed and _read_json(path).get("상태") == FAILED:
            old = _read_json(path)
            hist = run_dir / "runs-failed" / f"{run['번호']}.json"
            prev = _read_json(hist) if hist.is_file() else []
            _write_json(hist, prev + [old])
            path.unlink()
            todo.append(run)
        elif path.exists():
            summary["건너뜀"] += 1
        else:
            todo.append(run)
    pins = read_pins(run_dir)
    if opinion:
        kind = plan["질문"]
        prompt = build_opinion_prompt(kind, texts["정의서"], texts["입력"])
        parser = {"P1": lambda out: parse_p1_output(out, texts["정의서"], list(texts["입력"]["요소"])),
                  "P2-역할": lambda out: parse_p2_roles_output(out, texts["정의서"], list(texts["입력"]["기준"])),
                  "P2-핵심": lambda out: parse_p2_core_output(out, texts["정의서"], list(texts["입력"]["기준"])),
                  "P3": lambda out: parse_p3_output(out, texts["정의서"], texts["입력"])}[kind]

        def job(r):
            return _run_with_retry(run_dir, r["번호"], r["모델"], prompt, parser, {}, cmd, timeout, call=pins.get(r["모델"]))
    elif full:
        spec_info = read_spec(texts["정의서"])
        prompt = build_full_prompt(texts["정의서"], texts["결과물"], texts["동반 자료"])
        sources = {"결과물": texts["결과물"], **texts["동반 자료"]}

        def job(r):
            return _run_with_retry(run_dir, r["번호"], r["모델"], prompt,
                                   lambda out: parse_full_output(out, sources, spec_info), {}, cmd, timeout,
                                   call=pins.get(r["모델"]))
    else:
        def job(r):
            return _run_pair(run_dir, r, mapping[str(r["번호"])], texts["정의서"], texts["후보"],
                             plan["항목"][r["항목"]], cmd, timeout, call=pins.get(r["모델"]))
    first, seen = [], set()
    for r in todo:
        if r["모델"] not in pins and r["모델"] not in seen:
            seen.add(r["모델"])
            first.append(r)
    for r in first:
        summary[job(r)] += 1
        mid = _read_json(run_dir / "runs" / f"{r['번호']}.json").get("모델 ID")
        if mid:
            pins[r["모델"]] = mid
    _write_pins(run_dir, pins)
    rest = [r for r in todo if r not in first]
    with ThreadPoolExecutor(max_workers=max(1, min(workers, 3))) as ex:
        futures = [(r, ex.submit(job, r)) for r in rest]
        hints = []
        for r, f in futures:
            state = f.result()
            summary[state] += 1
            if state == FAILED and pins.get(r["모델"]):
                h = pinned_hint(pins[r["모델"]], r["모델"])
                if h not in hints:
                    hints.append(h)
    if hints:
        summary["안내"] = hints
    if pins:
        summary["고정 모델"] = pins
    return summary


def collect(run_dir):
    """실행 기록 → 쌍 결과 (항목 × 모델마다 순서 필터 1번). 결론: 후보 ID / 같음 / 불일치 / 실행 실패 / 미실행.
    대응표는 여기서만 읽는다. 결과를 pairs.json에 쓴다."""
    run_dir = Path(run_dir)
    plan = _read_json(run_dir / "plan.json")
    if plan.get("종류") == "전체":
        raise ValueError("전체 판정 계획 — 쌍 결과가 아니라 p4로 집계한다")
    mapping = _read_json(run_dir / "mapping.json")
    groups = {}
    for run in plan["실행"]:
        groups.setdefault((run["항목"], run["모델"]), []).append(run["번호"])
    out = []
    for (idx, model), nums in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        verdicts, state = [], None
        for n in sorted(nums):
            path = run_dir / "runs" / f"{n}.json"
            if not path.exists():
                state = "미실행"
                break
            rec = _read_json(path)
            if rec["상태"] == FAILED:
                state = FAILED
                break
            v = rec["판정"]
            if not v["유효"]:
                verdicts.append(None)
            elif v["선택"] == EQUAL:
                verdicts.append(EQUAL)
            else:
                verdicts.append(mapping[str(n)][v["선택"]])
        item = plan["항목"][idx]
        out.append({"항목": idx, "질문": item["질문"], "기준": item.get("기준"), "후보": item["후보"],
                    "모델": model, "실행": sorted(nums),
                    "결론": state or combine_order(verdicts[0], verdicts[1])})
    _write_json(run_dir / "pairs.json", out)
    return out


# ── 전체 판정: 약점 (P4, 정의서 §4·§4-1, 입력 §3-2 G1-a) ────────────

FULL_INSTRUCTION_VERSION = "full-1"
VERDICTS = ("긍정", "부정", UNSURE)
CRIT_RESULTS = ("충족", "미충족", UNSURE)
SEVERITIES = ("탈락 사유 가능", "순위를 낮춤", "영향 작음")
STEP_RULES = {1: ("기준 안", "기준"), 2: ("기준 안", "기준"), 3: ("기준 밖", "5칸"), 4: ("기준 밖", "3칸"),
              5: ("기준 밖", "2칸"), 6: ("정의서 밖", "정의서 밖")}
FULL_MODES = ("완료", "피드백")

FULL_PROMPT = """너는 아래 판정자 정의서에 적힌 판정자다. 정의서의 판정 기준과 판정 방식으로만 판정한다.
도구는 없다. 파일을 읽거나 무엇을 실행하지 말고, 아래에 주어진 글만 본다.

## 판정자 정의서
{spec}

## 결과물
{result}
{companions}
## 할 일
1. 판정: 정의서의 판정자라면 이 결과물에 긍정 판정을 내리나, 부정 판정을 내리나 (모르면 "판단 불가"). 부정이면 그 판정을 정한 기준 ID를 "탈락 기준"에.
2. 기준별: 정의서 4칸의 기준마다 충족 / 미충족 / 판단 불가, 근거가 된 결과물 원문 인용, 해당하는 관찰 표시.
3. 약점: 아래 순서로 정의서를 한 칸씩 결과물에 대 본다. 인상으로 찾지 않는다. 약점이 없는 단계는 억지로 만들지 말고 "약점 없는 단계"에 번호를 적는다. 정의서에서 그 칸이 "찾지 못함"이면 그 단계는 건너뛴다.
   단계 1 — 4칸 최저선 기준(역할 필수·금지)마다: 이 탈락 조건에 걸리는 부분 → 종류 "기준 안", 연결 = 그 기준 ID
   단계 2 — 4칸 나머지 기준마다: 관찰 표시가 빠졌거나 약한 부분 → 종류 "기준 안", 연결 = 그 기준 ID
   단계 3 — 5칸 판정 경향마다: 이 판정자가 감점한다고 적힌 것이 결과물에 있나 → 종류 "기준 밖", 연결 "5칸"
   단계 4 — 3칸 판정 상황: 받는 자료끼리 어긋나는 곳(결과물과 동반 자료, 결과물 안의 앞뒤), 판정자가 보는 방식(분량·첫 부분·형식)에 맞지 않는 곳 → 종류 "기준 밖", 연결 "3칸"
   단계 5 — 2칸 판정자의 목적: 그 목적에 비춰 의심·위험으로 읽힐 부분 → 종류 "기준 밖", 연결 "2칸"
   단계 6 — 위 어디에도 연결되지 않지만 문제로 보이는 것 → 종류 "정의서 밖", 연결 "정의서 밖"
   사실의 참·거짓은 판단하지 않는다 (알 수 없다). 읽고 알 수 있는 것만 본다: 앞뒤 모순, 동반 자료와 어긋남, 근거 없이 큰 주장.
   심각도는 판정에 미치는 영향으로만: "탈락 사유 가능" / "순위를 낮춤" / "영향 작음".

## 답 형식
아래 JSON 하나만 출력한다. 다른 글이나 설명을 앞뒤에 붙이지 않는다.
{{"판정": "긍정" 또는 "부정" 또는 "판단 불가", "탈락 기준": ["<기준 ID>"], "기준별": [{{"기준": "<ID>", "결과": "충족" 또는 "미충족" 또는 "판단 불가", "인용": "<결과물 원문 그대로>", "관찰 표시": "<정의서의 표시>"}}], "약점": [{{"단계": <1~6>, "종류": "기준 안" 또는 "기준 밖" 또는 "정의서 밖", "연결": "<기준 ID 또는 2칸·3칸·5칸·정의서 밖>", "인용": "<결과물 또는 동반 자료의 원문 그대로>", "이유": "<한 줄>", "심각도": "탈락 사유 가능" 또는 "순위를 낮춤" 또는 "영향 작음"}}], "약점 없는 단계": [<번호>]}}
- 인용은 원문 그대로 옮긴다 (글자 하나 바꾸지 않고, 요약하지 않고). "판단 불가"인 기준은 인용을 비워도 된다.
"""


METHODS = ("계산", "판단")   # AH6: 결과물의 숫자만으로 충족이 정해지면 계산


def read_spec(text):
    """정의서(templates/ARBITER.md 꼴) → 4칸 기준 {ID: {원문, 역할, 최저선}}, 2·3·5칸 중 빈 칸 목록.
    최저선 = 역할 칸에 필수·금지·최저선. 빈 칸 = 절이 없거나 내용 줄이 모두 "찾지 못함"."""
    secs, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(\d+)\b", line)
        if m:
            cur = int(m.group(1))
            secs[cur] = []
        elif cur is not None:
            secs[cur].append(line)
    crit, header = {}, None
    for line in secs.get(4, []):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if any(c == "ID" for c in cells):
                header = cells
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        if cells and re.fullmatch(r"[A-Z]+\d+", cells[0]):
            role_i = next((i for i, h in enumerate(header) if h.startswith("역할")), None)
            where_i = next((i for i, h in enumerate(header) if "보는 곳" in h), None)
            src_i = next((i for i, h in enumerate(header) if h.startswith("출처")), None)
            mark_i = next((i for i, h in enumerate(header) if h.startswith("관찰 표시")), None)
            how_i = next((i for i, h in enumerate(header) if h.startswith("판정 방식")), None)
            cell = lambda i: cells[i] if i is not None and i < len(cells) else ""
            role = cell(role_i)
            mark = cell(mark_i).strip()
            how = cell(how_i).strip()
            crit[cells[0]] = {"원문": cells[1] if len(cells) > 1 else "", "역할": role, "보는 곳": cell(where_i),
                              "최저선": any(w in role for w in ("필수", "금지", "최저선")),
                              "추론": bool(re.search(r"(^|·)\s*추론\s*($|·)", cell(src_i))),
                              "같은 종류": bool(re.search(r"(^|·)\s*같은 종류\s*($|·)", cell(src_i))),
                              "확인만": bool(re.search(r"(^|·)\s*확인만\s*($|·)", cell(src_i))),
                              "판정 방식": None if how_i is None else how,
                              "관찰 표시": bool(mark) and not mark.startswith(("표시 없음", "찾지 못함", "<"))}
    if not crit:
        raise ValueError("정의서 4칸 판정 기준 표를 읽을 수 없음 (| ID | 기준 원문 | … | 역할 | … 꼴)")

    def empty(n):
        lines = [re.sub(r"^[-*\s]+", "", l).strip() for l in secs.get(n, [])]
        lines = [l for l in lines if l]
        return not lines or all(l.startswith("찾지 못함") for l in lines)
    _, gap_rows = _md_rows(secs.get(8, []))
    gaps = [r[0] for r in gap_rows if r and r[0] and "<" not in r[0]]
    return {"기준": crit, "빈 칸": [n for n in (2, 3, 5) if empty(n)], "빈칸 목록": gaps}


def build_full_prompt(spec_text, result, companions):
    comp = "".join(f"\n## 동반 자료: {name}\n{t.strip()}\n" for name, t in companions.items())
    return FULL_PROMPT.format(spec=spec_text.strip(), result=result.strip(), companions=comp)


def make_full_plan(run_dir, spec_path, result_path, companions, models, mode="완료", personal=None, extra=None):
    """전체 판정 계획 (P4 §1): 우리 결과물 하나 + 동반 자료 그대로, 모델마다 1회. 피드백은 모델 1개 1회.
    결과물·동반 자료 모두 같은 동등화 규칙(eq-1)·개인 정보 표를 쓴다."""
    run_dir = Path(run_dir)
    if (run_dir / "plan.json").exists():
        raise FileExistsError(f"계획이 이미 있음: {run_dir} — 새 실행 ID로")
    if mode not in FULL_MODES:
        raise ValueError(f"모드: {mode!r} (완료·피드백)")
    if not models or len(set(models)) != len(models):
        raise ValueError("모델 목록이 비었거나 겹침")
    if mode == "피드백" and len(models) != 1:
        raise ValueError("피드백 판정은 모델 1개로 1회 (R5 U3)")
    files = {"결과물": Path(result_path), **{f"동반 자료:{n}": Path(v) for n, v in companions.items()}}
    for key, path in files.items():
        if path.suffix.lower() not in TEXT_FORMATS:
            raise ValueError(f"{key}: 지원하지 않는 형식 {path.suffix} — 같은 방법으로 텍스트로 뽑아 준다")
    return _full_plan_from_texts(run_dir, Path(spec_path).read_text(encoding="utf-8"),
                                 {k: v.read_text(encoding="utf-8") for k, v in files.items()},
                                 list(companions), models, mode, personal, extra)


def _full_plan_from_texts(run_dir, spec_text, raws, companion_names, models, mode, personal, extra=None):
    personal = dict(personal or {})
    read_spec(spec_text)
    texts, info = {}, {}
    for key, raw in raws.items():
        text, rep = equalize(raw, personal)
        texts[key] = text
        info[key] = {"해시": _sha(text), "분량": len(text), "원본 해시": _sha(raw), "원본 분량": len(raw), **rep}
    bundle = {"종류": "전체", "모드": mode, "정의서 해시": _sha(spec_text), "지시 버전": FULL_INSTRUCTION_VERSION,
              "지시 해시": _sha(FULL_PROMPT), "동등화": EQUALIZE_VERSION, "개인 정보 자리표시": personal,
              "텍스트": {k: {"해시": v["해시"]} for k, v in info.items()}}
    bundle["묶음 해시"] = _sha(json.dumps(bundle, ensure_ascii=False, sort_keys=True))
    bundle["텍스트"] = info
    bundle["경고"] = [f"개인 정보 값 '{v}'이 어느 자료에도 없음" for v in personal
                    if not any(i["개인 정보"].get(v) for i in info.values())]
    plan = {"종류": "전체", "모드": mode, "실행 수": len(models), "모델": list(models),
            "도구 버전": tool_info()[0], "도구 경로": tool_info()[1],
            "동반 자료": list(companion_names), "실행": [{"번호": n, "모델": m} for n, m in enumerate(models, 1)],
            **(extra or {})}
    _write_json(run_dir / "input.json", bundle)
    _write_json(run_dir / "texts.json", {"정의서": spec_text, "결과물": texts["결과물"],
                                         "동반 자료": {n: texts[f"동반 자료:{n}"] for n in companion_names}})
    _write_json(run_dir / "plan.json", plan)
    return plan


def _check_frozen_full(run_dir):
    inp = _read_json(run_dir / "input.json")
    texts = _read_json(run_dir / "texts.json")
    now = {"결과물": texts["결과물"], **{f"동반 자료:{n}": t for n, t in texts["동반 자료"].items()}}
    if _sha(texts["정의서"]) != inp["정의서 해시"]:
        raise ValueError("정의서가 계획 때와 다름 — 실행하지 않는다")
    for k, i in inp["텍스트"].items():
        if _sha(now.get(k, "")) != i["해시"]:
            raise ValueError(f"{k}가 계획 때와 다름 — 실행하지 않는다")
    if inp["지시 해시"] != _sha(FULL_PROMPT):
        raise ValueError("판정 지시 문구가 계획 때와 다름 — 새 실행 ID로")
    return texts


def _find_source(quote, sources):
    for name, text in sources.items():
        if quote_ok(quote, text):
            return name
    return None


def parse_full_output(stdout, sources, spec_info):
    """전체 판정 출력 → {"상태": 판정·기술 실패, 판정, 탈락 기준, 기준별, 약점, 약점 없는 단계}.
    sources: {"결과물": 글, 동반 자료 이름: 글}. 형식이 틀리면 기술 실패, 항목 내용이 틀리면 그 항목만 무효."""
    def tech(why):
        return {"상태": "기술 실패", "이유": why}
    try:
        outer = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return tech("바깥 출력이 JSON이 아님")
    if not isinstance(outer, dict) or outer.get("is_error") or not isinstance(outer.get("result"), str):
        return tech("claude 결과가 오류이거나 result가 없음")
    body = outer["result"].strip()
    m = _FENCE.match(body)
    try:
        ans = json.loads(m.group(1).strip() if m else body)
    except json.JSONDecodeError:
        return tech("답이 정해진 JSON이 아님")
    ok = (isinstance(ans, dict) and ans.get("판정") in VERDICTS and isinstance(ans.get("탈락 기준", []), list)
          and isinstance(ans.get("기준별"), list) and isinstance(ans.get("약점"), list)
          and isinstance(ans.get("약점 없는 단계", []), list))
    ok = ok and all(isinstance(c, dict) and isinstance(c.get("기준"), str) and c.get("결과") in CRIT_RESULTS
                    and isinstance(c.get("인용", ""), str) for c in ans["기준별"])
    ok = ok and all(isinstance(w, dict) and type(w.get("단계")) is int and w["단계"] in STEP_RULES
                    and isinstance(w.get("종류"), str) and isinstance(w.get("연결"), str)
                    and isinstance(w.get("인용"), str) and w.get("심각도") in SEVERITIES for w in ans["약점"])
    if not ok:
        return tech("JSON 칸이 정해진 형식과 다름")
    crit, empty = spec_info["기준"], spec_info["빈 칸"]

    per = []
    for c in ans["기준별"]:
        r = {"기준": c["기준"], "결과": c["결과"], "인용": c.get("인용", ""), "관찰 표시": c.get("관찰 표시", "")}
        if c["기준"] not in crit:
            r.update(유효=False, **{"무효 이유": "정의서에 없는 기준"})
        elif c["결과"] != UNSURE and not quote_ok(r["인용"], sources["결과물"]):
            r.update(유효=False, **{"무효 이유": "인용 대조 실패"})
        else:
            r["유효"] = True
        per.append(r)

    weaknesses = []
    for w in ans["약점"]:
        r = {k: w.get(k) for k in ("단계", "종류", "연결", "인용", "이유", "심각도")}
        kind, link = STEP_RULES[w["단계"]]
        src = _find_source(w["인용"], sources)
        reason = None
        if w["종류"] != kind:
            reason = f"단계 {w['단계']}의 종류는 '{kind}'"
        elif link == "기준" and w["연결"] not in crit:
            reason = "연결한 기준이 정의서에 없음"
        elif link != "기준" and w["연결"] != link:
            reason = f"단계 {w['단계']}의 연결은 '{link}'"
        elif link.endswith("칸") and int(link[0]) in empty:
            reason = f"정의서 {link}이 빈 칸 (찾지 못함)"
        elif src is None:
            reason = "인용 대조 실패"
        if reason:
            r.update(유효=False, **{"무효 이유": reason})
        else:
            allowed = (link == "기준" and crit[w["연결"]]["최저선"]) or link == "5칸"
            capped = w["심각도"] == "탈락 사유 가능" and not allowed
            r.update(유효=True, 출처=src, **{"상한 적용": capped})
            if capped:
                r["심각도"] = "순위를 낮춤"
        weaknesses.append(r)
    return {"상태": "판정", "판정": ans["판정"], "탈락 기준": ans.get("탈락 기준", []), "기준별": per,
            "약점": weaknesses, "약점 없는 단계": ans.get("약점 없는 단계", [])}


def _sentence_units(text):
    units = [u for line in text.split("\n") for u in re.split(r"(?<=[.!?。])\s+", line)]
    return [_squash(u) for u in units if _squash(u)]


def _sentence_spans(text):
    """동등화된 글 → 문장(줄바꿈·. ! ? 。 뒤에서 나눔)의 공백 정리된 위치 목록."""
    units = _sentence_units(text)
    spans, pos = [], 0
    for u in units:
        spans.append((pos, pos + len(u)))
        pos += len(u) + 1
    return " ".join(units), spans


def _quote_sentences(quote, spans_info):
    """인용이 걸친 문장 번호 집합. spans_info = _sentence_spans(글)."""
    flat, spans = spans_info
    q = _squash(quote)
    i = flat.find(q) if q else -1
    if i < 0:
        return set()
    return {k for k, (a, b) in enumerate(spans) if a < i + len(q) and i < b}


def changed_sentences(original, variant):
    """원본 → 변형에서 바뀌거나 더해진 변형 쪽 문장 번호 (문장 단위 비교). 지우기만 한 곳은 변형에 문장이 없어 빠진다."""
    a = [_squash(t) for t in _sentence_units(original)]
    b = [_squash(t) for t in _sentence_units(variant)]
    out = set()
    for op, _, _, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ("replace", "insert"):
            out.update(range(j1, j2))
    return out


def group_weaknesses(items, sources):
    """같은 약점 묶기 (P4 §5): 연결이 같고 인용이 같은 문장에 걸치면 같은 약점. items: [{연결, 출처, 인용}]
    → 묶음 목록 (항목 번호 목록)."""
    cache = {name: _sentence_spans(t) for name, t in sources.items()}
    sets = [_quote_sentences(it["인용"], cache[it["출처"]]) for it in items]
    parent = list(range(len(items)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a["연결"] == b["연결"] and a["출처"] == b["출처"] and sets[i] & sets[j]:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(len(items)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def aggregate_p4(run_dir):
    """전체 판정 집계 → result.json: 약점 묶음(확정 = 계획한 모델의 과반, 피드백은 모두 낮음), 기준별·판정 요약,
    무효 항목, 약점 없는 단계, 한계. 실행 실패한 모델도 분모에 넣는다 (실패가 확정을 돕지 않게)."""
    run_dir = Path(run_dir)
    plan = _read_json(run_dir / "plan.json")
    if plan.get("종류") != "전체":
        raise ValueError("전체 판정 계획이 아님")
    check_pins(run_dir)
    texts = _read_json(run_dir / "texts.json")
    sources = {"결과물": texts["결과물"], **texts["동반 자료"]}
    spec_info = read_spec(texts["정의서"])
    total = plan["실행 수"]
    items, invalid, verdicts, none_steps = [], [], {}, {}
    per = {c: {"충족": 0, "미충족": 0, UNSURE: 0, "무효": 0} for c in spec_info["기준"]}
    runs = {"완료": 0, FAILED: 0, "미실행": 0}
    for run in plan["실행"]:
        path = run_dir / "runs" / f"{run['번호']}.json"
        if not path.exists():
            runs["미실행"] += 1
            continue
        rec = _read_json(path)
        if rec["상태"] == FAILED:
            runs[FAILED] += 1
            verdicts[run["모델"]] = FAILED
            continue
        runs["완료"] += 1
        v = rec["판정"]
        verdicts[run["모델"]] = v["판정"]
        none_steps[run["모델"]] = v["약점 없는 단계"]
        for c in v["기준별"]:
            if c["기준"] in per:
                per[c["기준"]]["무효" if not c["유효"] else c["결과"]] += 1
        for w in v["약점"]:
            if w["유효"]:
                items.append({**w, "번호": run["번호"], "모델": run["모델"]})
            else:
                invalid.append({**w, "모델": run["모델"]})
    if runs["미실행"]:
        raise ValueError(f"아직 실행하지 않은 실행 {runs['미실행']}개 — run을 끝까지 한 뒤 집계한다")
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    groups = []
    for g in group_weaknesses(items, sources):
        mem = [items[i] for i in g]
        seen = sorted({m["번호"] for m in mem})
        confirmed = plan["모드"] == "완료" and len(seen) * 2 > total
        groups.append({
            "연결": mem[0]["연결"], "종류": mem[0]["종류"], "단계": mem[0]["단계"], "출처": mem[0]["출처"],
            "심각도": min((m["심각도"] for m in mem), key=rank.get),
            "심각도들": [m["심각도"] for m in mem], "상한 적용": any(m["상한 적용"] for m in mem),
            "확신": "확정" if confirmed else "낮음", "나온 실행 수": len(seen), "전체": total,
            "모델": sorted({m["모델"] for m in mem}), "인용": [m["인용"] for m in mem],
            "이유": [m["이유"] for m in mem]})
    groups.sort(key=lambda g: (g["확신"] != "확정", rank[g["심각도"]], -g["나온 실행 수"]))
    for i, g in enumerate(groups, 1):
        g["번호"] = f"P4-{i}"
    limits = ["기준 밖 약점 검출은 시험되지 않음 (P4 §6)", "사실의 참·거짓은 보지 않음 — 검증 코드(사실 묶음 대조)의 몫 (P4 §3)"]
    if spec_info["빈 칸"]:
        limits.append(f"정의서 빈 칸이라 훑지 못한 단계: {', '.join(f'{n}칸' for n in spec_info['빈 칸'])}")
    if plan["모드"] == "피드백":
        limits.append("피드백 판정 1회 — 모든 약점 낮은 확신")
    result = {"모드": plan["모드"], "모델": plan["모델"], "실행": runs, "판정": verdicts, "기준별": per,
              "도구 버전": tool_info()[0], "도구 경로": tool_info()[1],
              "약점": groups, "무효 약점": invalid, "약점 없는 단계": none_steps, "빈 칸": spec_info["빈 칸"],
              "한계": limits}
    _write_json(run_dir / "result.json", result)
    return result


# ── 약점 검출·오탐 시험 (P4 §6, AB4) — Q1 표본 재사용 ─────────────────

def make_detection_plan(test_dir, q1_dir, q1_result_path):
    """Q1 계획에서 표본을 도구가 고른다: 검출 = 민감 항목의 제거 변형 전부, 오탐 = 일치 항목의 긍정 사례 전부.
    모델 = Q1 결과의 쓸 모델. 표본마다 전체 판정 계획(완료 모드)을 test_dir/<폴더>에 만든다."""
    test_dir, q1_dir = Path(test_dir), Path(q1_dir)
    if (test_dir / "test.json").exists():
        raise FileExistsError(f"시험 계획이 이미 있음: {test_dir} — 새 폴더로")
    q1 = _read_json(q1_result_path)
    if q1.get("신뢰 상태") == "사용 불가" or not q1.get("쓸 모델"):
        raise ValueError("Q1에서 판정자 에이전트 사용 불가 — 약점 시험을 하지 않는다")
    plan = _read_json(q1_dir / "plan.json")
    if _check_tags(plan["항목"]) != "Q1":
        raise ValueError("Q1 계획이 아님")
    texts = _read_json(q1_dir / "texts.json")
    spec_text, cand = texts["정의서"], texts["후보"]
    read_spec(spec_text)
    models = list(q1["쓸 모델"])
    pins = _q1_pins(q1_result_path, models)
    manifest = {"종류": "검출 시험", "Q1 실행": str(q1_dir), "Q1 결과": str(q1_result_path), "모델": models,
                "검출": [], "오탐": []}
    removal = [it for it in plan["항목"] if it["용도"] == "민감" and it["변형"] == "제거"]
    for n, it in enumerate(removal, 1):
        var = next(c for c in it["후보"] if c != it["원본"])
        folder = f"det-{n}"
        _full_plan_from_texts(test_dir / folder, spec_text, {"결과물": cand[var]}, [], models, "완료", None)
        _write_pins(test_dir / folder, pins)
        result = _read_json(test_dir / folder / "texts.json")["결과물"]
        manifest["검출"].append({"폴더": folder, "기준": it["기준"], "원본": it["원본"], "변형": var,
                                 "바뀐 문장": sorted(changed_sentences(equalize(cand[it["원본"]], {})[0], result))})
    positives = sorted({it["긍정"] for it in plan["항목"] if it["용도"] == "일치"})
    for n, cid in enumerate(positives, 1):
        folder = f"fp-{n}"
        _full_plan_from_texts(test_dir / folder, spec_text, {"결과물": cand[cid]}, [], models, "완료", None)
        _write_pins(test_dir / folder, pins)
        manifest["오탐"].append({"폴더": folder, "사례": cid})
    if not removal and not positives:
        raise ValueError("Q1 계획에 제거 변형도 일치 쌍도 없음")
    _write_json(test_dir / "test.json", manifest)
    return manifest


def execute_detection(test_dir, claude_cmd=None, timeout=600, workers=3):
    test_dir = Path(test_dir)
    m = _read_json(test_dir / "test.json")
    total = {"총": 0, "완료": 0, "재시도 후 완료": 0, FAILED: 0, "건너뜀": 0}
    for s in m["검출"] + m["오탐"]:
        for k, v in execute(test_dir / s["폴더"], claude_cmd=claude_cmd, timeout=timeout, workers=workers).items():
            if k == "안내":
                total.setdefault(k, []).extend(x for x in v if x not in total.get(k, []))
            elif k == "고정 모델":
                total.setdefault(k, {}).update(v)
            else:
                total[k] += v
    return total


def aggregate_detection(test_dir):
    """검출 n/m(기준별·모델별, m = 완료된 실행), 기준만 맞음(연결은 맞고 바뀐 문장 인용 없음), 오탐(탈락 사유 가능 약점 수)."""
    test_dir = Path(test_dir)
    m = _read_json(test_dir / "test.json")
    det = {}
    for s in m["검출"]:
        d = det.setdefault(s["기준"], {"검출": 0, "기준만 맞음": 0, "전체": 0, "실행 실패": 0, "변경 문장 없음": 0,
                                       "모델별": {}})
        sub = test_dir / s["폴더"]
        check_pins(sub)
        spans = _sentence_spans(_read_json(sub / "texts.json")["결과물"])
        changed = set(s["바뀐 문장"])
        if not changed:
            d["변경 문장 없음"] += 1
        for run in _read_json(sub / "plan.json")["실행"]:
            path = sub / "runs" / f"{run['번호']}.json"
            if not path.exists():
                raise ValueError(f"아직 실행하지 않은 실행: {path}")
            rec = _read_json(path)
            pm = d["모델별"].setdefault(run["모델"], {"검출": 0, "기준만 맞음": 0, "전체": 0})
            if rec["상태"] == FAILED:
                d["실행 실패"] += 1
                continue
            d["전체"] += 1
            pm["전체"] += 1
            hits = [w for w in rec["판정"]["약점"] if w["유효"] and w["연결"] == s["기준"]]
            if any(w["출처"] == "결과물" and _quote_sentences(w["인용"], spans) & changed for w in hits):
                d["검출"] += 1
                pm["검출"] += 1
            elif hits:
                d["기준만 맞음"] += 1
                pm["기준만 맞음"] += 1
    fp = {"사례 수": len(m["오탐"]), "실행 수": 0, "실행 실패": 0, "탈락 사유 지적": 0, "그중 확정": 0, "사례별": {}}
    for s in m["오탐"]:
        r = aggregate_p4(test_dir / s["폴더"])
        fp["실행 수"] += r["실행"]["완료"]
        fp["실행 실패"] += r["실행"][FAILED]
        hard = [g for g in r["약점"] if g["심각도"] == "탈락 사유 가능"]
        fp["탈락 사유 지적"] += len(hard)
        fp["그중 확정"] += sum(1 for g in hard if g["확신"] == "확정")
        fp["사례별"][s["사례"]] = [{"연결": g["연결"], "확신": g["확신"], "인용": g["인용"][0]} for g in hard]
    hit = sum(d["검출"] for d in det.values())
    tot = sum(d["전체"] for d in det.values())
    limits = ["통과선 없음 — 숫자 그대로 (F6)", "기준 밖 약점 검출은 시험되지 않음 (P4 §6)"]
    if any(d["변경 문장 없음"] for d in det.values()):
        limits.append("바뀐 문장이 없는 변형(지우기만 함)은 인용으로 검출을 확인할 수 없음")
    result = {"모델": m["모델"], "검출": det, "오탐": fp, "한계": limits,
              "요약": f"약점 검출 {hit}/{tot}, 합격 사례에서 탈락 사유 지적 {fp['탈락 사유 지적']}건"}
    _write_json(test_dir / "result.json", result)
    return result


# ── 기준별 상태 표·평가하지 않은 차원 (R2 §8-1~8-4, W1·W2) ───────────────

VERIFY_RESULTS = ("통과", "실패", "측정 불가")
VERIFY_KEYS = ("ID", "판정", "측정값", "통과값", "실행 환경", "로그")
CELL_NAMES = {2: "판정자의 목적", 3: "판정 상황", 5: "판정 경향"}


def _section_table(text, title_re):
    """### 제목(정규식)의 첫 표 → [{머리 칸: 값}]."""
    lines, inside, out = text.splitlines(), False, []
    for line in lines:
        if re.match(r"^#{2,4}\s", line):
            if inside:
                break
            inside = bool(re.search(title_re, line))
            continue
        if inside:
            out.append(line)
    head, rows = _md_rows(out)
    if not head:
        return []
    return [dict(zip(head, (r + [""] * len(head))[:len(head)])) for r in rows]


def _brief_rows(text):
    rows = [r for r in _section_table(text, r"②\s*성공 기준")
            if re.fullmatch(r"A\d+(-\d+)?", r.get("ID", "")) and "<" not in r.get("ID", "")]
    if not rows:
        raise ValueError("BRIEF ② 성공 기준 표를 읽을 수 없음 (| ID | 칸 | 정의서 기준 ID | … | 꼴, ID는 A1-1 등)")
    for r in rows:
        k = r.get("정의서 기준 ID", "")
        r["정의서 기준 ID"] = k if re.fullmatch(r"[A-Z]+\d+", k) else ""
    return rows


def _verify_fixed(root):
    """착수 승인 때 고정된 design/verify/ 와 지금이 같은가 (R2 §8-1 #4). 다르면 ValueError."""
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
    import ledger
    base, unlocked = ledger.baseline(root)
    if base is None:
        raise ValueError("착수 승인 기록(원장)에 고정된 검증 코드가 없음 — 착수 합의 뒤에만 채점한다")
    now = ledger.verify_hashes(root)
    diff = sorted(f for f in set(base) | set(now) if base.get(f) != now.get(f) and f not in unlocked)
    if diff:
        raise ValueError(f"design/verify/ 가 착수 고정본과 다름: {', '.join(diff)} — 채점하지 않음")
    return "착수 고정본과 같음" + (f" (unlock 승인 {len(unlocked)}개 제외)" if unlocked else "")


def _load_verify(path):
    data = _read_json(path)
    items = data.get("결과") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError(f"{path}: {{\"결과\": [...]}} 꼴이 아님")
    for it in items:
        if not isinstance(it, dict) or any(k not in it for k in VERIFY_KEYS) or it["판정"] not in VERIFY_RESULTS:
            raise ValueError(f"{path}: 검증 결과 항목은 {VERIFY_KEYS} 칸, 판정은 통과·실패·측정 불가 — {it}")
    return items


def _status_row(r, by_id, where, q4, q4_result):
    """상태 표 한 행 (R2 §8-2, AF5: A1이 판정자 밖 기준이면 상한 미검증)."""
    rid, crit = r["ID"], r["정의서 기준 ID"]
    row = {"ID": rid, "칸": r.get("칸", ""), "정의서 기준 ID": crit, "지표": r.get("지표", ""),
           "통과값": r.get("통과값", "")}
    if rid in by_id:
        its = by_id[rid]
        res = [i["판정"] for i in its]
        row["판정 출처"] = "측정"
        row["증거"] = [i["로그"] for i in its]
        row["측정값"] = [i["측정값"] for i in its]
        if "실패" in res:
            row["상태"], row["표시"] = "미충족", "검증 코드 실패"
        elif "측정 불가" in res:
            row["상태"], row["표시"] = "미검증", "측정 불가"
        else:
            envs = sorted({i["실행 환경"] for i in its})
            want = where.get(rid, "")
            if want and any(_squash(e) != _squash(want) for e in envs):
                row["상태"], row["표시"] = "부분 충족", f"대리 환경 — 명세 '{want}', 실행 '{', '.join(envs)}'"
            else:
                row["상태"], row["표시"] = "충족", "검증 코드 통과"
    elif rid.startswith("A1") and OUTSIDE in (crit or ""):
        row["판정 출처"] = "대리 판정" if q4 is not None else "없음"
        row["상태"], row["표시"] = "미검증", "판정자 근거 없음 — 상한 미검증 (AF5)"
    elif rid.startswith("A1") and crit and q4 is not None:
        row["판정 출처"] = "대리 판정"
        trust = q4.get("신뢰 상태")
        if trust == "사용 불가":
            state = None
        elif crit in q4.get("기준별", {}):
            state = q4_overall({crit: q4["기준별"][crit]}, q4.get("전체 선호"), trust)
        else:
            state = "판정 불가"
        row["상태"], row["표시"] = a1_state(trust, state)
        row["증거"] = [str(q4_result)]
    else:
        row["판정 출처"] = "없음"
        row["상태"] = "미검증"
        row["표시"] = "실제 판정 대기 (A3)" if rid.startswith("A3") else "결과 없음"
    return row


def status_table(root, q4_result=None, q1_result=None, full_dir=None, verify_path=None):
    """기준별 상태 표·요약·평가하지 않은 차원 → design/results/status.json (W1·W2). grader는 이 표를 옮긴다."""
    root = Path(root)
    fixed = _verify_fixed(root)
    brief = (root / "design" / "BRIEF.md").read_text(encoding="utf-8")
    rows = _brief_rows(brief)
    where = {r["ID"]: r.get("어디서", "") for r in _section_table(brief, r"측정 명세")}
    vpath = Path(verify_path) if verify_path else root / "design" / "results" / "verify.json"
    verify = _load_verify(vpath) if vpath.is_file() else []
    by_id = {}
    for it in verify:
        by_id.setdefault(it["ID"], []).append(it)
    q4 = _read_json(q4_result) if q4_result else None

    table = [_status_row(r, by_id, where, q4, q4_result) for r in rows]
    counts = {k: sum(1 for t in table if t["상태"] == k) for k in ("충족", "부분 충족", "미충족", "미검증")}
    summary = (f"성공 기준 {len(table)}개 중 충족 {counts['충족']}, 부분 충족 {counts['부분 충족']}, "
               f"미충족 {counts['미충족']}, 미검증 {counts['미검증']}")

    items = []
    spec_path = root / "design" / "verify" / "arbiter.md"
    if spec_path.is_file():
        spec = read_spec(spec_path.read_text(encoding="utf-8"))
        measured = {t["정의서 기준 ID"] for t in table if t["정의서 기준 ID"] and t["상태"] != "미검증"}
        for k, c in spec["기준"].items():
            if k not in measured:
                why = next((f"성공 기준 {t['ID']} 미검증" for t in table if t["정의서 기준 ID"] == k), "성공 기준 표에 없음")
                items.append({"종류": "재지 않은 정의서 기준", "항목": f"{k} {c['원문']}", "이유": why})
        comps = _read_json(Path(full_dir) / "plan.json").get("동반 자료", []) if full_dir else []
        for k, c in spec["기준"].items():
            hit = [n for n in comps if n and n in c["보는 곳"]]
            if hit:
                items.append({"종류": "동반 자료 제외로 순위 판정에서 못 본 기준", "항목": f"{k} {c['원문']}",
                              "이유": f"보는 곳 '{c['보는 곳']}' — 순위 판정은 결과물만 (G1-a)"})
        for n in spec["빈 칸"]:
            items.append({"종류": "정의서 빈칸", "항목": f"{n}칸 {CELL_NAMES[n]} (찾지 못함)", "이유": "그 칸으로 약점을 훑지 못함 (P4)"})
        for g in spec["빈칸 목록"]:
            items.append({"종류": "정의서 빈칸", "항목": g, "이유": "정의서 8칸 빈칸 목록"})
    else:
        items.append({"종류": "정의서 없음", "항목": "design/verify/arbiter.md", "이유": "판정자 유형이 측정 장치이거나 정의서가 고정되지 않음"})
    q1 = _read_json(q1_result) if q1_result else {}
    trust = (q4 or {}).get("신뢰 상태") or q1.get("신뢰 상태")
    if trust and trust != "보정됨":
        items.append({"종류": "실제 판정자 일치 미검증", "항목": "판정자 에이전트",
                      "이유": f"{real_agreement_reason(brief)} (신뢰 상태 {trust}, AI2)"})
    if q1_result:
        for k in q1.get("민감 시험 불가", []):
            items.append({"종류": "민감 시험 불가", "항목": k, "이유": "관찰 표시를 변형으로 시험할 수 없음 (O2)"})
        plan_path = Path(q1_result).parent / "plan.json"
        if plan_path.is_file():
            kinds = {}
            for it in _read_json(plan_path)["항목"]:
                if it.get("용도") == "민감":
                    kinds.setdefault(it["기준"], set()).add(it["변형"])
            for k, v in sorted(kinds.items()):
                if v == {"채우기"}:
                    items.append({"종류": "민감 시험 일부만 (채우기 변형만)", "항목": k, "이유": "관찰 표시 없음 — 제거 변형 불가"})
    known = {r["ID"] for r in rows}
    result = {"고정 확인": fixed, "기준별": table, "요약": summary, "평가하지 않은 차원": items,
              "성공 기준 표에 없는 검증 결과": sorted(set(by_id) - known),
              "A1 한계": (q4 or {}).get("한계", []), "검증 결과 파일": str(vpath) if vpath.is_file() else None}
    out = root / "design" / "results" / "status.json"
    _write_json(out, result)
    return result


# ── Q1 계획을 도구가 만든다 (grader §6-2 1~7단계, O1·O2, J3) ───────────────

DEFAULT_MODELS = ["opus", "sonnet", "haiku"]


def make_q1_plan(run_dir, root, samples_path, models=None, rng=None, personal=None, spec_path=None):
    """L4·L7·L5를 먼저 돌리고, 민감 쌍 = L5 유효 표본, 일치 쌍 = 사례 표의 긍정 × 부정 모든 조합으로 Q1 계획을 만든다.
    거부(ValueError): L4·L7 실패, 표본이 있는 기준의 유효 쌍이 최소(α) 미만, 항목이 하나도 없음."""
    root, samples_path = Path(root), Path(samples_path)
    models = list(models or DEFAULT_MODELS)
    alpha = brief_alpha(root)
    if spec_path is None:
        spec_path = _current_spec_path(root)
    spec_path = Path(spec_path)
    l4 = check_spec(spec_path, root)
    if l4["문제"]:
        raise ValueError("L4 정의서 원문 대조 실패 — " + " / ".join(l4["문제"]))
    spec_text = spec_path.read_text(encoding="utf-8")
    crit_ids = list(read_spec(spec_text)["기준"])
    ct_path = root / "design" / "agents" / "case-table.md"
    ct_text = ct_path.read_text(encoding="utf-8")
    table = read_case_table(ct_text)
    l7 = check_case_quotes(table, root)
    if l7:
        raise ValueError("L7 사례 인용 대조 실패 — " + " / ".join(l7))
    l8 = check_criteria(root)
    if l8["문제"]:
        raise ValueError("Q1은 P2에서 핵심 기준(A1)을 정한 뒤, 그 기준만 시험한다 (AG4) — L8 실패: " + " / ".join(l8["문제"]))
    core = l8["핵심 기준"]
    if not core:
        raise ValueError("A1 핵심 기준이 정의서 기준이 아님 (측정 장치 또는 판정자 근거 없음 경로) — Q1 대상이 없다")
    samples = _read_json(samples_path)
    non_core = [x for x in samples.get("민감", []) if x.get("기준") not in core]
    samples = dict(samples, 민감=[x for x in samples.get("민감", []) if x.get("기준") in core])
    l5 = check_samples(samples, root, alpha)
    unknown = sorted({x["기준"] for x in samples["민감"]} - set(crit_ids))
    if unknown:
        raise ValueError(f"표본의 기준이 정의서 4칸에 없음: {unknown}")
    short = [f"{k} 유효 {c['유효']}/{c['최소']}" for k, c in l5["기준별"].items() if c["부족"]]
    if short:
        raise ValueError(f"민감 쌍 부족: {', '.join(short)} — 더 만들어 다시 대조한다 (R4 7단계)")
    valid = {r["ID"] for r in l5["표본"] if r["유효"]}
    raws, items = {}, []
    for x in samples["민감"]:
        if x["ID"] not in valid:
            continue
        o, v = f"{x['ID']}:원본", f"{x['ID']}:변형"
        raws[o] = (root / x["원본"]).read_text(encoding="utf-8")
        raws[v] = (root / x["변형 파일"]).read_text(encoding="utf-8")
        items.append({"용도": "민감", "질문": "기준", "기준": x["기준"], "후보": [o, v], "원본": o, "변형": x["변형"],
                      "표본": x["ID"]})
    pos = [c for c in table["사례"] if c["구분"] != "부정"]
    neg = [c for c in table["사례"] if c["구분"] == "부정"]
    for c in pos + neg:
        t, err = _location_text(c["위치"], root)
        if err:
            raise ValueError(f"사례 {c['ID']} 원문: {err}")
        raws[f"case:{c['ID']}"] = t
    for n in neg:
        for q in pos:
            items.append({"용도": "일치", "질문": "선호", "후보": [f"case:{n['ID']}", f"case:{q['ID']}"],
                          "긍정": f"case:{q['ID']}"})
    if not items:
        raise ValueError("유효한 민감 쌍도 일치 쌍도 없음")
    raws = {k: v for k, v in raws.items() if any(k in it["후보"] for it in items)}
    plan = _pair_plan_from_texts(run_dir, spec_text, raws, items, models, rng, personal, {"기준 목록": core})
    used = {c for it in items if it["용도"] == "일치" for c in it["후보"]}
    rec = {"α": alpha, "모델": models, "정의서": str(spec_path), "정의서 해시": _sha(spec_text),
           "사례 표 해시": _sha(ct_text), "samples.json 해시": _sha(samples_path.read_text(encoding="utf-8")),
           "L4": "통과", "L7": "통과", "L5 기준별": l5["기준별"],
           "제외한 표본": [{"ID": r["ID"], "이유": r["무효 이유"]} for r in l5["표본"] if not r["유효"]]
                         + [{"ID": x.get("ID"), "이유": f"핵심 기준이 아님 ({x.get('기준')}) — Q1은 A1 기준만 (AG4)"} for x in non_core],
           "일치 표본": f"사례 {len(used)}개로 만든 {sum(1 for it in items if it['용도'] == '일치')}쌍",
           "기준 목록": core, "핵심 기준 (L8)": core, "시험 안 함 (핵심 아님)": [k for k in crit_ids if k not in core],
           "시운전 필요": True}
    _write_json(Path(run_dir) / "q1-plan.json", rec)
    return plan


# ── L8 성공 기준 표 대조 (P2 C1~C5, Z1~Z3) ─────────────────────────────

OUTSIDE = "판정자 밖 기준"
NO_BASIS = "판정자 근거 없음 — 위험 수용"


def _no_basis_line(brief_text):
    """BRIEF "판정자 근거 없음 — 위험 수용: <사용자 응답 원문>" 줄의 값 (템플릿 그대로면 None, AF5)."""
    m = re.search(r"판정자 근거 없음\s*—\s*위험 수용\s*[:：]\s*(.+)$", brief_text, re.M)
    val = m.group(1).strip() if m else ""
    return val if val and "<" not in val else None
_TOP = ("탁월", "최고선")


def _arbiter_kind(brief_text):
    m = re.search(r"판정자 유형\s*:\s*(.+)", brief_text)
    if not m:
        return None
    val = re.split(r"\s{2,}|관문", m.group(1))[0].strip()
    if "<" in val:
        return None
    if "측정 장치" in val:
        return "측정 장치"
    if "판정자 에이전트" in val:
        return "판정자 에이전트"
    return None


def check_criteria(root, spec_path=None):
    """L8: BRIEF ② 성공 기준 표가 P2 C1~C5를 지키나 → {"문제": ["[규칙] 행: …"], "결과", "핵심 기준", "적용"}.
    실패하면 방향 카드가 열리지 않는다 (P2 §5)."""
    root = Path(root)
    brief = (root / "design" / "BRIEF.md").read_text(encoding="utf-8")
    problems = []

    def out(applied, core=()):
        return {"결과": "실패" if problems else "통과", "문제": problems, "핵심 기준": list(core), "적용": applied,
                "정의서": _rel(spec_path, root) if spec_path else None}
    kind = _arbiter_kind(brief)
    if kind is None:
        problems.append("[유형] BRIEF '판정자 유형:' 줄이 없거나 미정 (측정 장치 / 판정자 에이전트)")
        return out("판정자 유형 미정")
    rows = [r for r in _section_table(brief, r"②\s*성공 기준") if re.fullmatch(r"A\d+(-\d+)?", r.get("ID", ""))]
    if not rows:
        problems.append("[표] BRIEF ② 성공 기준 표에 행이 없음 (ID A1-1 …)")
        return out(kind)
    if kind == "측정 장치":
        return out("판정자 유형 측정 장치 — C1~C5 적용 안 함 (기준은 규격에서)")
    head = list(rows[0])
    col = {k: next((h for h in head if h.startswith(k)), None) for k in ("정의서 기준", "기준 이름", "지표")}
    missing = [k for k, v in col.items() if v is None]
    if missing:
        problems.append(f"[표] ② 표에 칸이 없음: {missing} (templates/BRIEF.md v0.4.0 꼴)")
        return out(kind)
    if spec_path is None:
        spec_path = _current_spec_path(root)
    if not Path(spec_path).is_file():
        problems.append("[C1] 판정자 정의서가 없음 — 판정자 에이전트 유형이면 기준은 정의서에서만")
        return out(kind)
    spec = read_spec(Path(spec_path).read_text(encoding="utf-8"))["기준"]
    risk = _no_basis_line(brief)
    no_basis_ok = bool(risk) and not any(_candidate(c) for c in spec.values())
    core = []
    for r in rows:
        rid, ref = r["ID"], r[col["정의서 기준"]].strip()
        name = re.sub(r"^[A-Z]\d+\s*[=:·]\s*", "", r[col["기준 이름"]].strip())
        metric = r[col["지표"]]
        is_a1, is_a3 = rid.startswith("A1"), rid.startswith("A3")
        crit = ref if re.fullmatch(r"[A-Z]+\d+", ref) else None
        outside = OUTSIDE in ref or OUTSIDE in r.get("칸", "")
        gate = bool(re.match(r"^(관문|제약)\s*[:：]\s*\S", ref))
        if "<" in "".join(r.values()):
            problems.append(f"[표] {rid}: 자리표시(<…>)가 남아 있음")
            continue
        if is_a3:
            continue
        if outside:
            if is_a1:
                if no_basis_ok:
                    if "판정자 에이전트" not in metric:
                        problems.append(f"[C4] {rid}: A1 지표는 판정자 에이전트의 그 기준 판정 (지금 '{metric}')")
                elif any(_candidate(c) for c in spec.values()):
                    problems.append(f"[C5] {rid}: 판정자 밖 기준은 A1에 올 수 없음 — 정의서에 최고선·미분류 기준이 남아 있음 "
                                    f"(근거 없음 경로 AF5는 그것도 없을 때만)")
                else:
                    problems.append(f"[C5] {rid}: 판정자 밖 기준을 A1에 두려면 BRIEF \"무엇\"에 "
                                    f"'{NO_BASIS}: <사용자 응답 원문>' 줄이 있어야 함 (AF5)")
            continue
        if crit is None:
            if is_a1:
                problems.append(f"[C1] {rid}: A1은 정의서 4칸 기준 ID를 가리켜야 함 (지금 '{ref}')")
            elif not gate:
                problems.append(f"[C1] {rid}: 정의서 기준 ID, '관문: …'·'제약: …', 또는 '{OUTSIDE} (사용자 선택)' 중 하나를 가리켜야 함")
            if is_a1 and "판정자 에이전트" not in metric:
                problems.append(f"[C4] {rid}: A1 지표는 판정자 에이전트의 그 기준 판정 (지금 '{metric}') — 숫자는 최저선·보조로만")
            continue
        if crit not in spec:
            problems.append(f"[C1] {rid}: 정의서 4칸에 없는 기준 {crit}")
            continue
        if not name:
            problems.append(f"[C2] {rid}: 기준 이름이 비었음 — 정의서 {crit} 원문(또는 그 일부)을 쓴다")
        elif not quote_ok(unicodedata.normalize("NFC", name), unicodedata.normalize("NFC", spec[crit]["원문"])):
            problems.append(f"[C2] {rid}: 기준 이름 '{name}'이 정의서 {crit} 원문 '{spec[crit]['원문']}'의 일부가 아님")
        if is_a1:
            role = spec[crit]["역할"]
            if not any(t in role for t in _TOP):
                problems.append(f"[C3] {rid}: A1에는 최고선 역할 기준만 — {crit} 역할 '{role}'")
            if "판정자 에이전트" not in metric:
                problems.append(f"[C4] {rid}: A1 지표는 판정자 에이전트의 {crit} 판정 (지금 '{metric}') — 숫자는 최저선·보조로만")
            if spec[crit].get("판정 방식") == "계산":
                problems.append(f"[C4] {rid}: {crit}는 판정 방식 '계산' — A1(판정자 에이전트 판정)에 두지 않고 A2·A4 숫자 지표로 잰다 (AH6)")
            if crit not in core:
                core.append(crit)
    a1_count = len({r[col["정의서 기준"]].strip() for r in rows if r["ID"].startswith("A1")})
    if not 1 <= a1_count <= 2:
        problems.append(f"[C3] A1: 핵심 기준은 1~2개 (지금 {a1_count}개)")
    outside_a1 = any(r["ID"].startswith("A1") and OUTSIDE in r[col["정의서 기준"]] for r in rows)
    res = out("판정자 에이전트 — C1~C5" + (" (판정자 근거 없음 — 위험 수용, AF5)" if outside_a1 and no_basis_ok else ""), core)
    res["근거 없음"] = outside_a1 and no_basis_ok
    res["위험 수용"] = risk if res["근거 없음"] else None
    return res


# ── 약점 장부와 L9 (P5 AC1~AC5) ────────────────────────────────────

LEDGER_LEFT = ["W-ID", "나온 판정 (실행 ID)", "종류", "연결 칸·기준", "심각도", "확신 (확정/낮음)", "인용"]
LEDGER_RIGHT = ["결과물 처리", "기준 처리", "이유 범주", "이유", "정한 사람"]
LEDGER_COLS = LEDGER_LEFT + LEDGER_RIGHT
REASON_CATS = ("판정자와 무관", "재현 안 됨", "판정자 에이전트의 오독", "사실 대조로 확인됨", "다른 목표와 충돌", "사용자 결정")
WAIT_USER = "사용자 결정 대기"
REOPENED = "→ 다시 나옴"
_SEV_RANK = {s: i for i, s in enumerate(SEVERITIES)}


def _cell(v):
    return str(v).replace("|", "｜").replace("\n", " ")


def read_ledger(text):
    """design/weaknesses.md → {"반영": [판정 폴더], "행": [{칸: 값}]}."""
    m = re.search(r"^반영한 판정\s*:\s*(.*)$", text, re.M)
    done = [x.strip() for x in m.group(1).split(",") if x.strip()] if m and m.group(1).strip() != "없음" else []
    head, rows = _md_rows(text.splitlines())
    if head and head != LEDGER_COLS:
        raise ValueError(f"약점 장부 칸이 정해진 꼴과 다름: {LEDGER_COLS}")
    return {"반영": done, "행": [dict(zip(LEDGER_COLS, (r + [""] * len(LEDGER_COLS))[:len(LEDGER_COLS)])) for r in rows]}


def write_ledger(led):
    lines = ["# 약점 장부", f"반영한 판정: {', '.join(led['반영']) or '없음'}",
             "왼쪽 칸(W-ID~인용)은 `judge.py weaknesses`가 판정 결과에서 쓴다 — 고치거나 지우지 않는다. "
             "메인·사용자는 오른쪽 칸(결과물 처리~정한 사람)만 쓴다 (P5). 확인: `judge.py ledger-check`.",
             "", "| " + " | ".join(LEDGER_COLS) + " |", "|" + "---|" * len(LEDGER_COLS)]
    for r in led["행"]:
        lines.append("| " + " | ".join(_cell(r.get(c, "")) for c in LEDGER_COLS) + " |")
    return "\n".join(lines) + "\n"


def _quotes_overlap(a, b):
    qa, qb = _squash(a), _squash(b)
    if not qa or not qb:
        return False
    return qa in qb or qb in qa or bool(set(_sentence_units(a)) & set(_sentence_units(b)))


def _run_id(root, d):
    return Path(d).resolve().relative_to(Path(root).resolve()).as_posix()


OURS = "ours"


def _target_of(root, run_id):
    """전체 판정의 대상: plan.json "대상" (피드백 계획이 적음), 없으면 우리 결과물 (AH7)."""
    f = Path(root) / run_id / "plan.json"
    if not f.is_file():
        return OURS
    try:
        return _read_json(f).get("대상") or OURS
    except (ValueError, OSError):
        return OURS


def ledger_file(root, target):
    """대상별 약점 장부: 우리 = design/weaknesses.md (메인이 봄), 비교 원고 = design/results/g2a/weaknesses-<대상>.md
    (그 작성자에게만 — 메인은 비교 원고의 약점을 보지 않는다, AH7)."""
    root = Path(root)
    return root / "design" / "weaknesses.md" if target == OURS else root / "design" / "results" / "g2a" / f"weaknesses-{target}.md"


def _load_full_result(root, run_id):
    d = Path(root) / run_id
    plan = _read_json(d / "plan.json") if (d / "plan.json").is_file() else {}
    if plan.get("종류") != "전체":
        raise ValueError(f"{run_id}: 전체 판정 계획이 아님 — 장부에는 P4 전체 판정 결과만 넣는다")
    if not (d / "result.json").is_file():
        raise ValueError(f"{run_id}: result.json 없음 — p4 집계 먼저")
    return _read_json(d / "result.json")


def _wid_map(root, target):
    """W-ID 고정표 (ledger-split이 쓴다): {처음 나온 판정 "실행 ID (번호)": W-ID}. 없으면 차례 번호."""
    f = Path(root) / "design" / "weaknesses-ids.json"
    if target != OURS or not f.is_file():
        return {}
    return _read_json(f).get("고정", {})


def _replay(root, run_ids, idmap=None):
    """반영한 판정을 순서대로 다시 넣어 왼쪽 칸을 계산한다 (L9 대조와 장부 갱신이 같은 계산을 쓴다).
    idmap(ledger-split)이 있으면 그 판정에서 처음 나온 약점은 고정된 W-ID, 새 약점은 고정표·지금까지의 가장 큰 번호 다음.
    → (행 목록, {W-ID: 그 판정에서 다시 나온 판정 목록})."""
    idmap = idmap or {}
    top = max([int(w[1:]) for w in idmap.values()] or [0])
    rows, quotes, again = [], {}, {}
    for rid in run_ids:
        res = _load_full_result(root, rid)
        hit_now = set()
        for g in res.get("약점", []):
            match = next((r for r in rows if r["연결 칸·기준"] == g["연결"]
                          and any(_quotes_overlap(a, b) for a in quotes[r["W-ID"]] for b in g["인용"])), None)
            if match is None:
                key = f"{rid} ({g['번호']})"
                if key in idmap:
                    wid = idmap[key]
                else:
                    top = max([top] + [int(r["W-ID"][1:]) for r in rows]) + 1
                    wid = f"W{top}"
                match = {"W-ID": wid, "나온 판정 (실행 ID)": key, "종류": g["종류"],
                         "연결 칸·기준": g["연결"], "심각도": g["심각도"], "확신 (확정/낮음)": g["확신"],
                         "인용": " / ".join(f'"{q}"' for q in g["인용"])}
                rows.append(match)
                quotes[wid] = list(g["인용"])
                hit_now.add(wid)
                continue
            wid = match["W-ID"]
            quotes[wid].extend(g["인용"])
            if wid not in hit_now:
                match["나온 판정 (실행 ID)"] += f"; 다시 나옴: {rid} ({g['번호']})"
                again.setdefault(wid, []).append(rid)
                hit_now.add(wid)
            if _SEV_RANK[g["심각도"]] < _SEV_RANK[match["심각도"]]:
                match["심각도"] = g["심각도"]
            if g["확신"] == "확정":
                match["확신 (확정/낮음)"] = "확정"
    return rows, again


def update_ledger(root, run_dirs):
    """P4 전체 판정 결과를 대상별 장부에 넣는다 (AH7 — 대상이 다른 판정끼리는 "다시 나옴"으로 합치지 않음).
    → 우리 장부 요약 + "대상별" {대상: 요약}."""
    root = Path(root)
    by = {}
    for d in run_dirs:
        rid = _run_id(root, d)
        _load_full_result(root, rid)
        by.setdefault(_target_of(root, rid), []).append(rid)
    per = {t: _update_one_ledger(root, t, rids) for t, rids in by.items()}
    res = dict(per.get(OURS) or {"새 약점": 0, "다시 나옴": 0, "건너뜀": [], "반영": [], "행 수": 0})
    res["대상별"] = {t: dict(r, 장부=_run_id(root, ledger_file(root, t))) for t, r in per.items()}
    return res


def _update_one_ledger(root, target, run_ids):
    """왼쪽 칸은 도구가 다시 계산, 오른쪽 칸은 W-ID로 보존.
    기준 안 약점의 기준 처리는 "① 기준 ID" (AC1). 고친 약점이 다시 나오면 결과물 처리를 "고침 → 다시 나옴 (판정)" (P5 §7)."""
    path = ledger_file(root, target)
    old = read_ledger(path.read_text(encoding="utf-8")) if path.is_file() else {"반영": [], "행": []}
    ids, skipped = list(old["반영"]), []
    for rid in run_ids:
        if rid in ids:
            skipped.append(rid)
            continue
        ids.append(rid)
    idmap = _wid_map(root, target)
    rows, again = _replay(root, ids, idmap)
    _, again_before = _replay(root, old["반영"], idmap) if old["반영"] else ([], {})
    right = {r["W-ID"]: {c: r.get(c, "") for c in LEDGER_RIGHT} for r in old["행"]}
    new_rows, reappeared = 0, 0
    for r in rows:
        keep = right.get(r["W-ID"])
        if keep is None:
            new_rows += 1
            keep = {c: "" for c in LEDGER_RIGHT}
        new_hits = again.get(r["W-ID"], [])[len(again_before.get(r["W-ID"], [])):]
        if new_hits and r["W-ID"] in right:
            reappeared += 1
            if keep["결과물 처리"].startswith("고침") and REOPENED not in keep["결과물 처리"]:
                keep["결과물 처리"] = f"고침 {REOPENED} ({new_hits[-1]})"
        if r["종류"] == "기준 안" and not keep["기준 처리"]:
            keep["기준 처리"] = f"① {r['연결 칸·기준']}"
        r.update(keep)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(write_ledger({"반영": ids, "행": rows}), encoding="utf-8")
    return {"새 약점": new_rows, "다시 나옴": reappeared, "건너뜀": skipped, "반영": ids, "행 수": len(rows)}


def split_ledger(root):
    """v0.4.0 이전 꼴 장부(우리 장부에 비교 원고 판정이 섞임)를 대상별로 나눈다 (AH7 이전용, 시험 3 #36).
    우리 행은 옛 W-ID와 오른쪽 칸을 그대로 (W-ID 고정표 design/weaknesses-ids.json — GATE-LOG가 W-ID를 가리키므로),
    비교 원고 판정은 대상별 장부로 새로. 옛 장부는 design/results/weaknesses.before-split.md에.
    → {"비교 원고로 옮긴 행": {대상: [옛 W-ID]}, "오른쪽 칸 없는 우리 행": [...], "다시 나옴 표시 지움": [...]}."""
    root = Path(root)
    path = ledger_file(root, OURS)
    if not path.is_file():
        raise ValueError("design/weaknesses.md 없음 — 나눌 장부가 없다")
    text = path.read_text(encoding="utf-8")
    old = read_ledger(text)
    by = {}
    for rid in old["반영"]:
        by.setdefault(_target_of(root, rid), []).append(rid)
    others = {t: r for t, r in by.items() if t != OURS}
    first = lambda r: r["나온 판정 (실행 ID)"].split(";")[0].strip()
    moved = {}
    for r in old["행"]:
        t = _target_of(root, first(r).rsplit(" (", 1)[0])
        if t != OURS:
            moved.setdefault(t, []).append(r["W-ID"])
    res = {"비교 원고로 옮긴 행": moved, "오른쪽 칸 없는 우리 행": [], "다시 나옴 표시 지움": [], "대상별": {}}
    if not others:
        return res
    backup = root / "design" / "results" / "weaknesses.before-split.md"
    if backup.exists():
        backup = backup.with_name(f"weaknesses.before-split-{time.strftime('%Y%m%d-%H%M%S')}.md")
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text(text, encoding="utf-8")
    ours_ids = by.get(OURS, [])
    old_by_first = {first(r): r for r in old["행"]}
    plain, _ = _replay(root, ours_ids)
    top = max([int(r["W-ID"][1:]) for r in old["행"]] or [0])
    idmap = {}
    for r in plain:
        k = first(r)
        if k in old_by_first:
            idmap[k] = old_by_first[k]["W-ID"]
        else:
            top += 1
            idmap[k] = f"W{top}"
    _write_json(root / "design" / "weaknesses-ids.json",
                {"설명": "ledger-split이 쓴 W-ID 고정표 (도구만 쓴다) — 처음 나온 판정 → W-ID", "고정": idmap})
    rows, _ = _replay(root, ours_ids, idmap)
    for r in rows:
        src = old_by_first.get(first(r))
        keep = {c: (src.get(c, "") if src else "") for c in LEDGER_RIGHT}
        if src is None:
            res["오른쪽 칸 없는 우리 행"].append(r["W-ID"])
        m = re.search(re.escape(REOPENED) + r"\s*\((.+?)\)", keep["결과물 처리"])
        if m and _target_of(root, m.group(1).strip()) != OURS:
            keep["결과물 처리"] = "고침"
            res["다시 나옴 표시 지움"].append(r["W-ID"])
        if r["종류"] == "기준 안" and not keep["기준 처리"]:
            keep["기준 처리"] = f"① {r['연결 칸·기준']}"
        r.update(keep)
    path.write_text(write_ledger({"반영": ours_ids, "행": rows}), encoding="utf-8")
    for t, rids in others.items():
        res["대상별"][t] = dict(_update_one_ledger(root, t, rids), 장부=_run_id(root, ledger_file(root, t)))
    res["옛 장부"] = _run_id(root, backup)
    return res


def _full_runs_under(root):
    base = Path(root) / "design" / "results"
    out = []
    for plan in sorted(base.rglob("plan.json")):
        d = plan.parent
        if any((a / "test.json").is_file() for a in [d, *d.parents] if base in [a, *a.parents]):
            continue
        try:
            if _read_json(plan).get("종류") == "전체" and (d / "result.json").is_file():
                out.append(_run_id(root, d))
        except (ValueError, OSError):
            continue
    return out


def _ledger_left_problems(root, led, runs, target):
    """장부 하나: 대상이 다른 판정이 섞였나, 반영 안 된 판정, 왼쪽 칸 ↔ 반영한 판정 재생 (AH7)."""
    problems = []
    for rid in led["반영"]:
        t = _target_of(root, rid)
        if t != target:
            problems.append(f"장부에 대상이 다른 판정이 들어 있음: {rid} (대상 {t}) — 대상별 장부에 (AH7)")
    for rid in runs:
        if rid not in led["반영"]:
            problems.append(f"장부에 반영 안 된 전체 판정: {rid} (judge.py weaknesses)")
    try:
        expected, _ = _replay(root, led["반영"], _wid_map(root, target))
    except ValueError as e:
        return problems + [str(e)]
    have = {r["W-ID"]: r for r in led["행"]}
    for e in expected:
        r = have.get(e["W-ID"])
        if r is None:
            problems.append(f"{e['W-ID']}: 장부에서 빠짐 (판정 결과에는 있음)")
            continue
        for c in LEDGER_LEFT:
            if r.get(c, "") != _cell(e[c]):  # 장부는 _cell로 쓴다 (| → ｜, 줄바꿈 → 빈칸) — 같은 변환으로 비교
                problems.append(f"{e['W-ID']}: 왼쪽 칸 '{c}'이 판정 결과와 다름 (도구만 쓴다)")
    for wid in set(have) - {e["W-ID"] for e in expected}:
        problems.append(f"{wid}: 판정 결과에 없는 행")
    return problems


def check_ledger(root, done=False):
    """L9: 장부 왼쪽 칸 ↔ 반영한 판정 재생, 반영 안 된 전체 판정, 오른쪽 칸 값·이유 범주·정할 수 있는 사람.
    done=True(완료 카드 전)면 처리 칸이 모두 차고 풀리지 않은 "다시 나옴"이 없어야 한다."""
    root = Path(root)
    path = root / "design" / "weaknesses.md"
    problems, waiting = [], []
    by = {}
    for rid in _full_runs_under(root):
        by.setdefault(_target_of(root, rid), []).append(rid)
    for t, rids in sorted(by.items()):
        if t == OURS:
            continue
        f = ledger_file(root, t)
        if not f.is_file():
            problems.append(f"대상 {t}의 장부({_run_id(root, f)})에 반영 안 된 전체 판정: {', '.join(rids)} (judge.py weaknesses)")
            continue
        other = read_ledger(f.read_text(encoding="utf-8"))
        problems += [f"대상 {t}: {p}" for p in _ledger_left_problems(root, other, rids, t)]
    runs = by.get(OURS, [])
    if not path.is_file():
        if runs:
            problems.append(f"약점 장부(design/weaknesses.md)가 없는데 전체 판정 결과가 있음: {', '.join(runs)}")
        return {"결과": "실패" if problems else "통과", "문제": problems, "사용자 결정 대기": [], "행 수": 0}
    led = read_ledger(path.read_text(encoding="utf-8"))
    problems += _ledger_left_problems(root, led, runs, OURS)
    verify = root / "design" / "results" / "verify.json"
    passed = {i["ID"] for i in _load_verify(verify) if i["판정"] == "통과"} if verify.is_file() else set()
    later = (root / "design" / "criteria-later.md")
    later_text = later.read_text(encoding="utf-8") if later.is_file() else ""
    for r in led["행"]:
        wid, kind, link = r["W-ID"], r["종류"], r["연결 칸·기준"]
        res, crit, cat, why, who = (r[c].strip() for c in LEDGER_RIGHT)
        user_only = r["확신 (확정/낮음)"] == "확정" and r["심각도"] in ("탈락 사유 가능", "순위를 낮춤")
        if res and not (res in ("안 고침", WAIT_USER) or res.startswith("고침")):
            problems.append(f"{wid}: 결과물 처리 값 '{res}' (고침 (…) / 안 고침)")
        if REOPENED in res and done:
            problems.append(f"{wid}: 고친 약점이 다시 나옴 — 결과물 처리를 다시 정한다")
        m1 = re.fullmatch(r"①\s*([A-Z]+\d+)", crit)
        if crit and not (m1 or crit in ("② 이번", "③ 나중", "④ 채택 안 함", WAIT_USER)):
            problems.append(f"{wid}: 기준 처리 값 '{crit}' (① 기준 ID / ② 이번 / ③ 나중 / ④ 채택 안 함)")
        if kind == "기준 안" and crit and crit != f"① {link}":
            problems.append(f"{wid}: 기준 안 약점은 기준 처리가 '① {link}' (AC1)")
        if kind != "기준 안" and m1:
            problems.append(f"{wid}: 기준 밖·정의서 밖 약점은 ①을 고를 수 없음 (기준에 있었다면 기준 안 약점)")
        if crit == "③ 나중" and wid not in later_text:
            problems.append(f"{wid}: ③ 나중 — design/criteria-later.md에 {wid}가 없음")
        if crit == "② 이번" and "GATE-LOG #" not in why:
            problems.append(f"{wid}: ② 이번 — 임시 게이트 기록(GATE-LOG #번호)을 이유에 적는다")
        if WAIT_USER in (res, crit, who) and not user_only:
            problems.append(f"{wid}: '{WAIT_USER}'는 사용자만 정할 행(확정 + 탈락 사유 가능·순위를 낮춤)에만")
        if WAIT_USER in (res, crit):
            waiting.append(wid)
        declined = res == "안 고침" or crit.startswith("④")
        if declined and user_only and who != "사용자":
            problems.append(f"{wid}: 확정 + {r['심각도']} — 안 고침·채택 안 함은 사용자만 정한다 (AC3)")
        if declined and not cat:
            problems.append(f"{wid}: 안 고침·채택 안 함에는 이유 범주가 필요함")
        if cat:
            if cat not in REASON_CATS:
                problems.append(f"{wid}: 모르는 이유 범주 '{cat}' ({' / '.join(REASON_CATS)})")
            elif cat == "판정자와 무관" and link != "정의서 밖":
                problems.append(f"{wid}: '판정자와 무관'은 정의서 밖 약점에만 (연결 {link})")
            elif cat == "재현 안 됨" and (r["확신 (확정/낮음)"] != "낮음" or "다시 나옴" in r["나온 판정 (실행 ID)"]):
                problems.append(f"{wid}: '재현 안 됨'은 낮은 확신이고 다시 나온 적 없는 약점에만")
            elif cat == "판정자 에이전트의 오독" and not re.search(r'"[^"]+"|“[^”]+”', why):
                problems.append(f"{wid}: '오독'은 앞뒤 문맥 인용(\"…\")이 필요함")
            elif cat == "사실 대조로 확인됨" and not (set(re.findall(r"A\d+-\d+", why)) & passed):
                problems.append(f"{wid}: '사실 대조로 확인됨'은 통과한 검증 결과 ID(verify.json)를 이유에")
            elif cat == "다른 목표와 충돌" and not re.search(r"\b(?:A\d+-\d+|[A-Z]\d+)\b", why):
                problems.append(f"{wid}: '다른 목표와 충돌'은 충돌하는 기준·제약 ID를 이유에")
            elif cat == "사용자 결정" and (who != "사용자" or not re.search(r'"[^"]+"|“[^”]+”', why)):
                problems.append(f"{wid}: '사용자 결정'은 정한 사람 '사용자' + 사용자 응답 원문(\"…\")")
        if who and who not in ("메인", "사용자", WAIT_USER):
            problems.append(f"{wid}: 정한 사람 값 '{who}' (메인 / 사용자 / {WAIT_USER})")
        if done:
            for c, v in (("결과물 처리", res), ("기준 처리", crit), ("정한 사람", who)):
                if not v:
                    problems.append(f"{wid}: {c}가 비었음 (완료 전에는 모든 행의 처리가 정해져야 함)")
    return {"결과": "실패" if problems else "통과", "문제": problems, "사용자 결정 대기": sorted(set(waiting)),
            "행 수": len(led["행"])}


# ── L2 검증 코드 ↔ 측정 명세, L3 공용 망가진 입력 (grader §2-4, §4 R1) ──────────

RUN_FILE = "RUN"
_ID_MARK = re.compile(r"측정 명세 ID\s*[:：]\s*(A\d+-\d+)")
_CONST_MARK = re.compile(r"통과값\s+(A\d+-\d+)")
_SKIP_VERIFY = ("arbiter.md", "judge-config.json")


def _numbers(text):
    # v0.5.2: '-'는 앞이 글자·숫자·점이 아닐 때만 부호 ("2026-11-28" → 2026·11·28, "-0.5" → -0.5)
    return sorted({float(x) for x in re.findall(r"(?:(?<![\w.])-)?\d+(?:\.\d+)?", text or "")})


def _code_numbers(line, rid):
    line = line.replace(rid, " ")
    return sorted({float(x) for x in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])", line)})


def _verify_sources(root):
    vdir = Path(root) / "design" / "verify"
    for f in sorted(vdir.rglob("*")):
        if not f.is_file() or f.name in _SKIP_VERIFY or f.stat().st_size > 1_000_000:
            continue
        try:
            yield f, f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue


def _code_measured(root):
    """측정 명세 ID 중 검증 코드로 재는 것 (판정자 에이전트 지표·A3 제외) → (ID 목록, ② 행, 판정자 지표 ID)."""
    brief = (Path(root) / "design" / "BRIEF.md").read_text(encoding="utf-8")
    rows = {r["ID"]: r for r in _section_table(brief, r"②\s*성공 기준") if re.fullmatch(r"A\d+-\d+", r.get("ID", ""))}
    spec_rows = [r for r in _section_table(brief, r"측정 명세") if re.fullmatch(r"A\d+-\d+", r.get("ID", ""))]
    spec_ids = [r["ID"] for r in spec_rows]
    metric = lambda i: next((v for k, v in rows.get(i, {}).items() if k.startswith("지표")), "")
    judged = {i for i in spec_ids if "판정자 에이전트" in metric(i)}
    # v0.5.2: 측정 명세 '누가'가 메인뿐인 행(예: 달력으로 재는 완성 날짜)은 검증 코드로 재지 않는다
    by_main = {r["ID"] for r in spec_rows if r.get("누가", "").strip() == "메인"}
    return ([i for i in spec_ids if i not in judged and i not in by_main and not i.startswith("A3")],
            rows, judged, spec_ids)


def check_verify_code(root):
    """L2: 검증 코드 ↔ 측정 명세 — 명세 밖 테스트 ID, 테스트 없는 명세 ID, 판정자 지표에 검증 코드, 통과값 상수 숫자 ↔ BRIEF 통과값,
    verify.json 통과값, RUN 파일."""
    root = Path(root)
    measured, rows, judged, spec_ids = _code_measured(root)
    problems, marked, consts = [], {}, {}
    for f, text in _verify_sources(root):
        rel = f.relative_to(root).as_posix()
        for m in _ID_MARK.finditer(text):
            marked.setdefault(m.group(1), []).append(rel)
        for line in text.splitlines():
            for m in _CONST_MARK.finditer(line):
                consts.setdefault(m.group(1), []).append((rel, _code_numbers(line, m.group(1))))
    for i, files in sorted(marked.items()):
        if i not in spec_ids:
            problems.append(f"{i}: 측정 명세에 없는 테스트 ID ({', '.join(files)}) — 명세에 없는 테스트는 만들지 않는다")
        elif i in judged:
            problems.append(f"{i}: 판정자 에이전트로 재는 지표에 검증 코드 ({', '.join(files)}) — R1은 측정 장치 지표만 (E3)")
    pass_of = lambda i: next((v for k, v in rows.get(i, {}).items() if k.startswith("통과값")), "")
    for i in measured:
        if i not in marked:
            problems.append(f"{i}: 테스트 없는 명세 ID — `측정 명세 ID: {i}` 줄이 있는 파일이 없음")
        want = _numbers(pass_of(i))
        if not want:
            continue
        got = consts.get(i, [])
        if not got:
            problems.append(f"{i}: 통과값 상수 표시 없음 — 상수 줄에 `통과값 {i}` (명세 '{pass_of(i)}')")
            continue
        for rel, nums in got:
            if nums != want:
                problems.append(f"{i}: 통과값 상수 {nums} ({rel})가 명세 '{pass_of(i)}' {want}와 다름 — 완화·변경 금지")
    vj = root / "design" / "results" / "verify.json"
    if vj.is_file():
        for it in _load_verify(vj):
            want = _numbers(pass_of(it["ID"]))
            if want and _numbers(str(it["통과값"])) != want:
                problems.append(f"verify.json {it['ID']}: 통과값 {it['통과값']}이 명세 '{pass_of(it['ID'])}'와 다름")
    run = root / "design" / "verify" / RUN_FILE
    if not run.is_file() or not run.read_text(encoding="utf-8").strip():
        problems.append(f"design/verify/{RUN_FILE} 없음 — 전체 실행 명령 한 줄 (R1 7)")
    return {"결과": "실패" if problems else "통과", "문제": problems, "코드로 재는 ID": measured,
            "테스트 파일": marked}


_MALFORMED = {".json": '{"a": [1, 2,', ".csv": 'a,b,c\n1,"2\n3', ".html": "<html><body><div><p>",
              ".htm": "<html><body><div><p>"}


def _broken_inputs(ext, comparator=None):
    rng = random.Random(0)
    pool = "abcdefghijklmnopqrstuvwxyz0123456789 " + "".join(chr(c) for c in range(0xAC00, 0xAC00 + 200, 7))
    out = {"빈 입력": "", "무작위 문자": "".join(rng.choice(pool) for _ in range(2000)),
           "형식 깨짐": _MALFORMED.get(ext.lower(), "�\x00\x00 <<< >>> ``` �")}
    if comparator:
        out["비교 대상 복사"] = Path(comparator).read_text(encoding="utf-8")
    return out


def check_broken_inputs(root, ext, comparator=None, timeout=600):
    """L3: 공용 망가진 입력마다 RUN 명령을 DESIGN_GATE_TARGET·DESIGN_GATE_RESULTS로 실행 → 결과 대조.
    모든 ID가 통과 / 결과 파일 없음·형식 틀림 / ID 빠짐이면 문제. ID 하나가 통과한 것은 목록으로만."""
    root = Path(root)
    measured = _code_measured(root)[0]
    run = root / "design" / "verify" / RUN_FILE
    if not run.is_file() or not run.read_text(encoding="utf-8").strip():
        return {"결과": "실패", "문제": [f"design/verify/{RUN_FILE} 없음"], "입력": {}, "망가진 입력에서 통과한 ID": {}}
    cmd = run.read_text(encoding="utf-8").strip().splitlines()[0]
    problems, table, passed = [], {}, {}
    tmp = Path(tempfile.mkdtemp(prefix="l3-"))
    try:
        for n, (name, content) in enumerate(_broken_inputs(ext, comparator).items()):
            target, results = tmp / f"broken-{n}{ext}", tmp / f"results-{n}.json"
            target.write_text(content, encoding="utf-8")
            env = dict(os.environ, DESIGN_GATE_TARGET=str(target), DESIGN_GATE_RESULTS=str(results))
            try:
                subprocess.run(cmd, shell=True, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                problems.append(f"'{name}': 시간 초과 {timeout}초")
                continue
            if not results.is_file():
                problems.append(f"'{name}': 결과 파일을 만들지 못함 — 망가진 입력에서도 '측정 불가'로 결과를 남긴다 (에러는 통과가 아님)")
                continue
            try:
                items = _load_verify(results)
            except ValueError as e:
                problems.append(f"'{name}': 결과 형식 틀림 — {e}")
                continue
            verdict = {}
            for it in items:
                prev = verdict.get(it["ID"])
                order = {"실패": 0, "측정 불가": 1, "통과": 2}
                verdict[it["ID"]] = it["판정"] if prev is None or order[it["판정"]] < order[prev] else prev
            table[name] = verdict
            for i in measured:
                if i not in verdict:
                    problems.append(f"'{name}': 결과에서 {i}가 빠짐")
            ok = [i for i in measured if verdict.get(i) == "통과"]
            passed[name] = ok
            if measured and len(ok) == len(measured):
                problems.append(f"'{name}': 모든 ID가 통과 — 검증 코드가 망가진 결과물을 받아들임")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"결과": "실패" if problems else "통과", "문제": problems, "입력": table, "망가진 입력에서 통과한 ID": passed,
            "코드로 재는 ID": measured}


# ── L6 판정 설정 대조 (grader §5 R6, N1~N3, G2·G3, AD3) ─────────────────────

CONFIG_KEYS = {"정의서", "Q1 결과", "판정 모델", "우리 결과물", "비교 대상", "통과 기준 경로", "메타 점검", "동반 자료",
               "동등화", "개인 정보"}
COMP_KEYS = {"ID", "경로", "종류", "출처"}
COMP_KINDS = ("G2-a 비교 원고", "실제 긍정 사례")
META_CHECKS = ("대표성", "최신성", "맥락 적합성", "독립성")


def _numbers_in(obj, path="설정"):
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [path]
    if isinstance(obj, dict):
        return [p for k, v in obj.items() for p in _numbers_in(v, f"{path}.{k}")]
    if isinstance(obj, list):
        return [p for i, v in enumerate(obj) for p in _numbers_in(v, f"{path}[{i}]")]
    return []


def _interface_block(brief):
    lines, out, inside = brief.splitlines(), [], False
    for line in lines:
        if "인터페이스 약속" in line:
            inside = True
            continue
        if inside:
            if not line.strip() or line.startswith("#"):
                break
            out.append(line)
    return "\n".join(out)


def check_config(root, config_path=None, run=False):
    """L6: 판정 설정의 모든 값이 출처를 가리키나 / 도구가 계산한 값과 맞나 (N1·N2). run=True면 경로 파일이 모두 있어야 함."""
    root = Path(root)
    if config_path is None:
        fixed = root / "design" / "verify" / "judge-config.json"
        config_path = fixed if fixed.is_file() else root / "design" / "agents" / "judge-config.json"
    config_path = Path(config_path)
    rel = config_path.resolve().relative_to(root.resolve()).as_posix() if config_path.is_file() else str(config_path)
    problems = []
    res = {"설정": rel, "필요한 비교 대상 수": None, "허용 동점": None}
    if not config_path.is_file():
        problems.append(f"판정 설정 없음: {rel}")
        return dict(res, 결과="실패", 문제=problems)
    cfg = _read_json(config_path)
    for k in sorted(set(cfg) - CONFIG_KEYS):
        problems.append(f"모르는 칸 '{k}' — 설정에는 정해진 칸만 (R6 §5-2)")
    personal = cfg.get("개인 정보", {})
    for p in _numbers_in({k: v for k, v in cfg.items() if k != "개인 정보"}):
        problems.append(f"{p}: 숫자 값 — 설정에 고른 숫자를 넣지 않는다 (N1, 수는 도구가 계산)")
    files = []
    sp = cfg.get("정의서", {})
    spec_file = root / str(sp.get("경로", ""))
    spec_text = ""
    if not spec_file.is_file():
        problems.append(f"정의서 없음: {sp.get('경로')}")
    else:
        spec_text = spec_file.read_text(encoding="utf-8")
        if _sha(spec_text) != sp.get("해시"):
            problems.append("정의서 해시가 실제 파일과 다름")
    alpha = None
    try:
        alpha = brief_alpha(root)
    except (ValueError, OSError) as e:
        problems.append(f"BRIEF 등급 줄: {e}")
    q1p = root / str(cfg.get("Q1 결과", ""))
    models = cfg.get("판정 모델", [])
    if not q1p.is_file():
        problems.append(f"Q1 결과 없음: {cfg.get('Q1 결과')}")
    else:
        q1 = _read_json(q1p)
        if q1.get("신뢰 상태") == "사용 불가":
            problems.append("Q1 신뢰 상태가 사용 불가 — 판정자 에이전트로 판정하지 않는다")
        if sorted(models) != sorted(q1.get("쓸 모델", [])):
            problems.append(f"판정 모델 {models}이 Q1 결과의 쓸 모델 {q1.get('쓸 모델')}과 다름")
        if alpha is not None and q1.get("α") is not None and q1["α"] != alpha:
            problems.append(f"Q1 α {q1['α']}이 BRIEF 등급의 α {alpha}와 다름")
    ours = cfg.get("우리 결과물", {})
    brief = (root / "design" / "BRIEF.md").read_text(encoding="utf-8") if (root / "design" / "BRIEF.md").is_file() else ""
    if not ours.get("경로") or ours["경로"] not in _interface_block(brief):
        problems.append(f"우리 결과물 경로 '{ours.get('경로')}'가 BRIEF 인터페이스 약속에 없음")
    files.append(ours.get("경로", ""))
    comps = cfg.get("비교 대상", [])
    ids = [c.get("ID") for c in comps]
    if len(ids) != len(set(ids)):
        problems.append("비교 대상 ID가 겹침")
    positives = set()
    ct = root / "design" / "agents" / "case-table.md"
    if ct.is_file():
        try:
            positives = {f"case:{c['ID']}" for c in read_case_table(ct.read_text(encoding="utf-8"))["사례"]
                         if c["구분"] != "부정"}
        except ValueError as e:
            problems.append(f"사례 표: {e}")
    for c in comps:
        for k in sorted(set(c) - COMP_KEYS):
            problems.append(f"비교 대상 {c.get('ID')}: 모르는 칸 '{k}'")
        if c.get("종류") not in COMP_KINDS:
            problems.append(f"비교 대상 {c.get('ID')}: 종류 '{c.get('종류')}' ({' / '.join(COMP_KINDS)})")
        elif c["종류"] == "실제 긍정 사례" and c.get("출처") not in positives:
            problems.append(f"비교 대상 {c.get('ID')}: 출처 '{c.get('출처')}'가 사례 표의 긍정 사례가 아님")
        elif c["종류"] == "G2-a 비교 원고":
            files.append(c.get("출처", ""))
        files.append(c.get("경로", ""))
    route, meta_path = cfg.get("통과 기준 경로"), cfg.get("메타 점검")
    meta_ok = None
    if meta_path:
        mp = root / meta_path
        if not mp.is_file():
            problems.append(f"메타 점검 파일 없음: {meta_path}")
        else:
            meta = _read_json(mp)
            missing = [k for k in META_CHECKS if k not in meta]
            if missing:
                problems.append(f"메타 점검에 없는 항목: {missing}")
            meta_ok = not missing and all(meta[k].get("결과") == "예" for k in META_CHECKS)
    if route not in ("G2-a", "G2-b"):
        problems.append(f"통과 기준 경로 '{route}' (G2-a / G2-b)")
    elif route == "G2-b":
        if meta_ok is None:
            problems.append("G2-b는 메타 점검 파일이 필요함 (4개 모두 예)")
        elif not meta_ok:
            problems.append("메타 점검이 모두 '예'가 아님 → 통과 기준 경로는 G2-a (G2)")
        if not any(c.get("종류") == "실제 긍정 사례" for c in comps):
            problems.append("G2-b인데 비교 대상에 실제 긍정 사례가 없음")
    elif meta_ok:
        problems.append("메타 점검이 4개 모두 '예' → 통과 기준 경로는 G2-b (G2)")
    need = required_comparators(len(models), alpha) if models and alpha is not None else None
    g2a = [c["ID"] for c in comps if c.get("종류") == "G2-a 비교 원고"]
    real = [c["ID"] for c in comps if c.get("종류") == "실제 긍정 사례"]
    if route == "G2-b":
        passing = real if need is not None and len(real) >= need else real + g2a     # AD3
    else:
        passing = g2a                                                             # 실제 사례는 진단 (입력 §6-1)
    res["통과 기준 비교 대상"] = sorted(passing)
    res["진단 비교 대상"] = sorted(c["ID"] for c in comps if c.get("ID") not in passing)
    if need is not None:
        res["필요한 비교 대상 수"] = need
        res["허용 동점"] = ties_allowed(len(models) * len(passing), alpha)
        if len(passing) < need:
            problems.append(f"통과 기준 비교 대상 수 {len(passing)} < 필요한 수 {need} (모델 {len(models)}, α {alpha}, "
                            f"{route}) — G2-a는 G2-a 원고만 센다, G2-b가 모자라면 G2-a 원고를 더한다 (AD3)")
    cell3 = "\n".join(_spec_sections(spec_text).get(3, []))
    for comp in cfg.get("동반 자료", []):
        if comp.get("이름") not in cell3:
            problems.append(f"동반 자료 '{comp.get('이름')}'가 정의서 3칸 '받는 것'에 없음")
        files.append(comp.get("경로", ""))
    if cfg.get("동등화") != EQUALIZE_VERSION:
        problems.append(f"동등화 버전 '{cfg.get('동등화')}' ≠ 도구의 {EQUALIZE_VERSION}")
    for v, ph in personal.items():
        if not _PLACEHOLDER.match(str(ph)):
            problems.append(f"개인 정보 자리표시 '{ph}'는 [..] 꼴")
    if run:
        for f in files:
            if f and not (root / f).is_file():
                problems.append(f"파일 없음 (판정 실행 전 필요): {f}")
    return dict(res, 결과="실패" if problems else "통과", 문제=problems)


# ── 판정 설정에서 계획을 만든다 (R6 N2, Q4 §3, 입력 §6-1, AD2·AD3, U3) ─────────────

def _config_ready(root, run):
    r = check_config(root, run=run)
    if r["문제"]:
        raise ValueError("L6 판정 설정 대조 실패 — " + " / ".join(r["문제"]))
    path = Path(root) / r["설정"]
    return _read_json(path), r, path.read_text(encoding="utf-8")


def _feedback_counts(root):
    """끝난 피드백 판정 수 (대상별) — G2-a 비교 원고도 우리와 같은 N회 (U3)."""
    counts = {}
    for plan in (Path(root) / "design" / "results").rglob("plan.json"):
        try:
            p = _read_json(plan)
        except (ValueError, OSError):
            continue
        if p.get("종류") != "전체" or p.get("모드") != "피드백" or "대상" not in p:
            continue
        rec = plan.parent / "runs" / "1.json"
        if rec.is_file() and _read_json(rec).get("상태") != FAILED:
            counts[p["대상"]] = counts.get(p["대상"], 0) + 1
    return counts


def make_q4_plan(run_dir, root, rng=None):
    """Q4 순위 판정 계획: L6(--run)·L8 통과가 전제. 핵심 기준(L8) × 비교 대상, 보정됨이면 전체 선호 (AD2).
    통과 기준 밖 비교 대상은 "진단" 표시 (집계에서 뺌). G2-a 원고의 피드백 횟수가 우리와 다르면 거부."""
    root = Path(root)
    cfg, l6, cfg_text = _config_ready(root, run=True)
    l8 = check_criteria(root)
    if l8["문제"]:
        raise ValueError("L8 성공 기준 표 대조 실패 — " + " / ".join(l8["문제"]))
    core = l8["핵심 기준"]
    trust = _read_json(root / cfg["Q1 결과"])["신뢰 상태"]
    pins = _q1_pins(root / cfg["Q1 결과"], cfg["판정 모델"])
    counts = _feedback_counts(root)
    g2a = [c["ID"] for c in cfg["비교 대상"] if c["종류"] == "G2-a 비교 원고"]
    n = counts.get("ours", 0)
    off = [f"{c} {counts.get(c, 0)}회" for c in g2a if counts.get(c, 0) != n]
    if off:
        raise ValueError(f"피드백 횟수가 다름: 우리 {n}회, {', '.join(off)} — G2-a 비교 원고는 우리와 같은 횟수 N (U3, 입력 §6)")
    raws = {"ours": (root / cfg["우리 결과물"]["경로"]).read_text(encoding="utf-8")}
    for c in cfg["비교 대상"]:
        raws[c["ID"]] = (root / c["경로"]).read_text(encoding="utf-8")
    diag = set(l6["진단 비교 대상"])
    items = []
    questions = [("기준", k) for k in core] + ([("선호", None)] if trust == "보정됨" else [])
    for q, k in questions:
        for c in cfg["비교 대상"]:
            it = {"용도": "순위", "질문": q, "후보": ["ours", c["ID"]], "우리": "ours"}
            if k:
                it["기준"] = k
            if c["ID"] in diag:
                it["진단"] = True
            items.append(it)
    spec_text = (root / cfg["정의서"]["경로"]).read_text(encoding="utf-8")
    plan = _pair_plan_from_texts(run_dir, spec_text, raws, items, cfg["판정 모델"], rng, cfg.get("개인 정보"),
                                 {"설정 해시": _sha(cfg_text)})
    _write_pins(run_dir, pins)
    _write_json(Path(run_dir) / "q4-plan.json", {
        "L6": "통과", "L8": "통과", "핵심 기준": core, "신뢰 상태": trust, "모델": cfg["판정 모델"],
        "통과 기준 비교 대상": l6["통과 기준 비교 대상"], "진단 비교 대상": l6["진단 비교 대상"],
        "필요한 비교 대상 수": l6["필요한 비교 대상 수"], "허용 동점": l6["허용 동점"],
        "피드백 횟수": {"ours": n, **{c: counts.get(c, 0) for c in g2a}}, "설정 해시": _sha(cfg_text)})
    return plan


def _cfg_companions(root, cfg):
    return {c["이름"]: Path(root) / c["경로"] for c in cfg.get("동반 자료", [])}


def make_final_plan(run_dir, root):
    """완료 직전 전체 판정 (P4): 우리 결과물 + 동반 자료 전부, 판정 모델 전부, 모드 완료. L6(--run) 통과가 전제."""
    root = Path(root)
    cfg, _, cfg_text = _config_ready(root, run=True)
    pins = _q1_pins(root / cfg["Q1 결과"], cfg["판정 모델"])
    plan = make_full_plan(run_dir, root / cfg["정의서"]["경로"], root / cfg["우리 결과물"]["경로"],
                          _cfg_companions(root, cfg), cfg["판정 모델"], "완료", cfg.get("개인 정보"),
                          {"대상": "ours", "설정 해시": _sha(cfg_text)})
    _write_pins(run_dir, pins)
    return plan


def make_feedback_plan(run_dir, root, target="ours", model=None):
    """제작 중 피드백 판정 1회 (R5 U3): 대상 = 우리 또는 G2-a 비교 원고, 모델 = 판정 모델 중 하나. 대상이 기록돼 N을 센다."""
    root = Path(root)
    cfg, _, cfg_text = _config_ready(root, run=False)
    if target == "ours":
        path = cfg["우리 결과물"]["경로"]
    else:
        comp = next((c for c in cfg["비교 대상"] if c["ID"] == target), None)
        if comp is None:
            raise ValueError(f"판정 설정에 없는 대상: {target}")
        if comp["종류"] != "G2-a 비교 원고":
            raise ValueError(f"{target}: 실제 긍정 사례는 피드백을 받지 않는다 (피드백은 우리 것과 G2-a 비교 원고만)")
        path = comp["경로"]
    model = model or cfg["판정 모델"][0]
    if model not in cfg["판정 모델"]:
        raise ValueError(f"모델 {model}은 판정 설정의 판정 모델이 아님 {cfg['판정 모델']}")
    if not (root / path).is_file():
        raise ValueError(f"대상 파일 없음: {path}")
    pins = _q1_pins(root / cfg["Q1 결과"], [model])
    plan = make_full_plan(run_dir, root / cfg["정의서"]["경로"], root / path, _cfg_companions(root, cfg), [model],
                          "피드백", cfg.get("개인 정보"), {"대상": target, "설정 해시": _sha(cfg_text)})
    _write_pins(run_dir, pins)
    return plan


# ── 의견 판정 공통 (P1·P2 의견·P3) — 근거가 붙은 의견, 통계 관문이 아님 (Y1) ─────────────

OPINION_VERSIONS = {"P1": "opinion-p1-1", "P2-역할": "opinion-p2r-1", "P2-핵심": "opinion-p2c-1", "P3": "opinion-p3-1"}
_QUOTE_RE = re.compile(r'"[^"]+"|“[^”]+”')


def _nfc(t):
    return unicodedata.normalize("NFC", t or "")


def make_opinion_plan(run_dir, kind, spec_text, inputs, models, extra=None):
    """의견 판정 계획: 모델마다 1회 (같은 입력). 입력·정의서는 texts.json에 고정, 바뀌면 실행 거부."""
    run_dir = Path(run_dir)
    if (run_dir / "plan.json").exists():
        raise FileExistsError(f"계획이 이미 있음: {run_dir} — 새 실행 ID로")
    if not models or len(set(models)) != len(models):
        raise ValueError("모델 목록이 비었거나 겹침")
    prompt = build_opinion_prompt(kind, spec_text, inputs)
    bundle = {"종류": "의견", "질문": kind, "정의서 해시": _sha(spec_text), "지시 버전": OPINION_VERSIONS[kind],
              "지시 해시": _sha(prompt), "입력 해시": _sha(json.dumps(inputs, ensure_ascii=False, sort_keys=True))}
    plan = {"종류": "의견", "질문": kind, "실행 수": len(models), "모델": list(models),
            "도구 버전": tool_info()[0], "도구 경로": tool_info()[1],
            "실행": [{"번호": n, "모델": m} for n, m in enumerate(models, 1)], **(extra or {})}
    _write_json(run_dir / "input.json", bundle)
    _write_json(run_dir / "texts.json", {"정의서": spec_text, "입력": inputs})
    _write_json(run_dir / "plan.json", plan)
    return plan


def _check_frozen_opinion(run_dir, kind):
    inp = _read_json(run_dir / "input.json")
    texts = _read_json(run_dir / "texts.json")
    if _sha(texts["정의서"]) != inp["정의서 해시"]:
        raise ValueError("정의서가 계획 때와 다름 — 실행하지 않는다")
    if _sha(json.dumps(texts["입력"], ensure_ascii=False, sort_keys=True)) != inp["입력 해시"]:
        raise ValueError("입력이 계획 때와 다름 — 실행하지 않는다")
    if _sha(build_opinion_prompt(kind, texts["정의서"], texts["입력"])) != inp["지시 해시"]:
        raise ValueError("판정 지시 문구가 계획 때와 다름 — 새 실행 ID로")
    return texts


def _opinion_answer(stdout):
    """바깥 JSON → 답 dict, 아니면 (None, 이유)."""
    try:
        outer = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return None, "바깥 출력이 JSON이 아님"
    if not isinstance(outer, dict) or outer.get("is_error") or not isinstance(outer.get("result"), str):
        return None, "claude 결과가 오류이거나 result가 없음"
    body = outer["result"].strip()
    m = _FENCE.match(body)
    try:
        ans = json.loads(m.group(1).strip() if m else body)
    except json.JSONDecodeError:
        return None, "답이 정해진 JSON이 아님"
    return (ans, None) if isinstance(ans, dict) else (None, "답이 JSON 객체가 아님")


def _majority(votes, total):
    """votes: [값] (유효한 실행만), total: 계획한 모델 수 → (값 또는 None, 확신, 표)."""
    table = {}
    for v in votes:
        table[v] = table.get(v, 0) + 1
    best = max(table.items(), key=lambda kv: kv[1]) if table else (None, 0)
    if best[1] * 2 > total:
        return best[0], "확정", table
    return None, "판정 갈림", table


# ── P1 목표 판정 (P1 §2~§8, Y1~Y4) ───────────────────────────────────

P1_LINKS = ("기준", "목적·상황", "정의서 밖", "수단·제약")
P1_SUFFICIENT = ("예", "아니오", UNSURE)

P1_PROMPT = """너는 아래 판정자 정의서에 적힌 판정자를 대신해 의견을 낸다. 정의서에 적힌 것만 근거로 쓴다.
도구는 없다. 파일을 읽거나 무엇을 실행하지 말고, 아래에 주어진 글만 본다.

## 판정자 정의서
{spec}

## 목적
{purpose}

## 목표
{goal}
{elements}

## 할 일
1. 목표 요소마다, 그 요소가 정의서의 어디와 이어지는지 하나를 고른다.
   - "기준": 4칸 판정 기준 중 하나와 이어짐 — "기준"에 그 기준 ID, "인용"에 그 기준 원문에서 옮긴 부분
   - "목적·상황": 2칸(판정자의 목적)이나 3칸(판정 상황)과 이어짐 — "인용"에 그 칸에서 옮긴 부분
   - "정의서 밖": 정의서에 이을 곳이 없음
   - "수단·제약": 판정자가 확인하는 것이 아니라 결과물을 만드는 방법·조건
2. 빠진 목적: 2칸 판정자의 목적 가운데 어느 목표 요소와도 이어지지 않는 것 — 2칸에서 옮긴 부분
3. 충분한가: 목표 요소가 전부 이뤄진 결과물을 받으면 이 판정자가 긍정 판정을 내리나 — "예" / "아니오" / "판단 불가" (정의서 빈칸 때문에 모르면 판단 불가). 근거는 정의서에서 옮긴 부분

## 답 형식
아래 JSON 하나만 출력한다. 다른 글이나 설명을 앞뒤에 붙이지 않는다.
{{"요소": [{{"ID": "G1", "연결": "기준" 또는 "목적·상황" 또는 "정의서 밖" 또는 "수단·제약", "기준": "<연결이 기준일 때 기준 ID>", "인용": "<정의서 원문 그대로>"}}], "빠진 목적": [{{"인용": "<2칸 원문 그대로>"}}], "충분": {{"답": "예" 또는 "아니오" 또는 "판단 불가", "근거": "<정의서 원문 그대로>", "이유": "<한 줄>"}}}}
- 목표 요소 {ids}를 하나도 빠뜨리지 않고 한 번씩 답한다. 인용은 정의서 원문 그대로 옮긴다 (글자 하나 바꾸지 않고).
"""


def build_opinion_prompt(kind, spec_text, inputs):
    if kind == "P3":
        lines = lambda d: "\n".join(f"{k}: {v}" for k, v in d.items()) or "없음"
        cases = "\n\n".join(f"### {k} ({'부정' if c['구분'] == '부정' else '긍정'}"
                             f"{'' if c['구분'] in ('긍정', '부정') else ' · ' + c['구분']})\n{c['글']}"
                             for k, c in inputs["사례"].items()) or "사례 없음 — 격차는 빈 목록으로"
        return P3_PROMPT.format(spec=spec_text.strip(), purpose=inputs["목적"], goal=inputs["목표"],
                                elements="\n".join(f"{k}. {v}" for k, v in inputs["요소"].items()),
                                core=lines(inputs["핵심"]), floor=lines(inputs["최저선"]), facts=lines(inputs["사실"]),
                                cases=cases, core_ids=", ".join(inputs["핵심"]),
                                floor_ids=", ".join(inputs["최저선"]) or "(없음)")
    if kind == "P2-핵심":
        return P2C_PROMPT.format(spec=spec_text.strip(), purpose=inputs["목적"], goal=inputs["목표"],
                                 elements="\n".join(f"{k}. {v}" for k, v in inputs["요소"].items()),
                                 crits="\n".join(f"{k}: {v}" for k, v in inputs["기준"].items()),
                                 ids=" / ".join(inputs["기준"]))
    if kind == "P2-역할":
        crits = "\n".join(f"{k}: {v}" for k, v in inputs["기준"].items())
        return P2R_PROMPT.format(spec=spec_text.strip(), purpose=inputs["목적"], goal=inputs["목표"],
                                 elements="\n".join(f"{k}. {v}" for k, v in inputs["요소"].items()), crits=crits,
                                 ids=", ".join(inputs["기준"]))
    if kind == "P1":
        els = "\n".join(f"{k}. {v}" for k, v in inputs["요소"].items())
        return P1_PROMPT.format(spec=spec_text.strip(), purpose=inputs["목적"], goal=inputs["목표"], elements=els,
                                ids=", ".join(inputs["요소"]))
    raise ValueError(f"의견 판정 종류: {kind!r}")


def read_goal(brief_text):
    """BRIEF ① → {"목적", "목표", "요소": {G1: 글}} — ⚑ 표시는 지운다 (P1 §4). 자리표시가 남았으면 오류."""
    lines = brief_text.splitlines()
    purpose = None
    start = next((i for i, l in enumerate(lines) if re.match(r"^#{2,4}\s.*①\s*목적", l)), None)
    if start is not None:
        for l in lines[start + 1:]:
            if re.match(r"^#{2,4}\s", l):
                break
            t = l.strip()
            if t and not t.startswith(("(", "**", "-", "판정자")):
                purpose = t
                break
    if not purpose or "[" in purpose:
        raise ValueError("BRIEF ① 목적 문장이 없거나 템플릿 그대로")
    gi = next((i for i, l in enumerate(lines) if "**목표**" in l), None)
    if gi is None:
        raise ValueError("BRIEF에 **목표** 블록이 없음")
    clean = lambda t: re.sub(r"\s*\(?⚑[^)\n]*\)?", "", t).replace("`", "").strip()
    j = next((k for k in range(gi + 1, len(lines)) if lines[k].strip()), None)
    goal = clean(lines[j]) if j is not None else ""
    elements = {}
    for l in lines[j + 1:] if j is not None else []:
        m = re.match(r"^\s*-\s*(G\d+)\.\s*(.+)$", l)
        if not m:
            break
        elements[m.group(1)] = clean(m.group(2))
    if not goal or "<" in goal or not elements or any("<" in v for v in elements.values()):
        raise ValueError("BRIEF 목표 문장·요소(G1…)가 없거나 템플릿 그대로")
    return {"목적": purpose, "목표": goal, "요소": elements}


def _place_crit(place):
    """"최고선 C2" → "C2". 기준 자리가 아니면 (목적·상황, 정의서 밖, 수단·제약, 갈림) None."""
    parts = (place or "").split()
    return parts[1] if len(parts) == 2 and parts[0] in ("최고선", "최저선", "미분류") else None


def _role_place(role):
    if any(t in role for t in _TOP):
        return "최고선"
    if any(t in role for t in ("필수", "금지", "최저선")):
        return "최저선"
    return "미분류"


def parse_p1_output(stdout, spec_text, ids):
    ans, why = _opinion_answer(stdout)
    if ans is None:
        return {"상태": "기술 실패", "이유": why}
    els, miss, suf = ans.get("요소"), ans.get("빠진 목적", []), ans.get("충분")
    ok = (isinstance(els, list) and isinstance(miss, list) and isinstance(suf, dict)
          and suf.get("답") in P1_SUFFICIENT
          and all(isinstance(e, dict) and isinstance(e.get("ID"), str) and e.get("연결") in P1_LINKS
                  and isinstance(e.get("인용", ""), str) for e in els)
          and all(isinstance(m, dict) and isinstance(m.get("인용"), str) for m in miss))
    if not ok:
        return {"상태": "기술 실패", "이유": "JSON 칸이 정해진 형식과 다름"}
    spec = read_spec(spec_text)
    secs = _spec_sections(spec_text)
    cell = {n: _nfc("\n".join(secs.get(n, []))) for n in (2, 3)}
    out, seen = [], set()
    for e in els:
        r = {"ID": e["ID"], "연결": e["연결"], "기준": e.get("기준"), "인용": e.get("인용", ""), "자리": None}
        q = _nfc(r["인용"])
        reason = None
        if e["ID"] not in ids:
            reason = "목표에 없는 요소"
        elif e["ID"] in seen:
            reason = "같은 요소를 두 번 답함"
        elif e["연결"] == "기준":
            c = spec["기준"].get(e.get("기준"))
            if c is None:
                reason = "정의서에 없는 기준"
            elif not quote_ok(q, _nfc(c["원문"])):
                reason = "인용이 그 기준 원문에 없음"
            else:
                r["자리"] = f"{_role_place(c['역할'])} {e['기준']}"
        elif e["연결"] == "목적·상황":
            if not (quote_ok(q, cell[2]) or quote_ok(q, cell[3])):
                reason = "인용이 정의서 2·3칸에 없음"
            else:
                r["자리"] = "목적·상황"
        else:
            r["자리"] = e["연결"]
        seen.add(e["ID"])
        r["유효"] = reason is None
        if reason:
            r["무효 이유"] = reason
        out.append(r)
    linked = {r["기준"] for r in out if r["유효"] and r["연결"] == "기준"}
    tops = [k for k, c in spec["기준"].items() if _role_place(c["역할"]) == "최고선"]
    gaps = [{"인용": m["인용"], "유효": quote_ok(_nfc(m["인용"]), cell[2])} for m in miss]
    s = {"답": suf["답"], "근거": suf.get("근거", ""), "이유": suf.get("이유", "")}
    s["유효"] = suf["답"] == UNSURE or quote_ok(_nfc(s["근거"]), _nfc(spec_text))
    valid_ids = {r["ID"] for r in out if r["유효"]}
    return {"상태": "판정", "요소": out, "판정 없는 요소": [i for i in ids if i not in valid_ids],
            "빠진 최고선": sorted(k for k in tops if k not in linked), "빠진 목적": gaps, "충분": s}


def _opinion_models(q1_result=None, models=None):
    """의견 판정 모델 (AG4): 지정 > Q1 쓸 모델(있고 사용 가능할 때) > 기본. 의견은 Q1을 전제로 하지 않는다."""
    if models:
        return list(models), "지정"
    if q1_result and Path(q1_result).is_file():
        q1 = _read_json(q1_result)
        if q1.get("신뢰 상태") != "사용 불가" and q1.get("쓸 모델"):
            return list(q1["쓸 모델"]), "Q1 쓸 모델"
    return list(DEFAULT_MODELS), "기본 (Q1 전 의견)"


def _current_spec_path(root):
    """L8·P1·Q1이 볼 정의서: 초안 design/agents/arbiter.md 와 고정본 design/verify/arbiter.md 중 지금 유효한 것.

    - 옛 프로젝트(STATE에 phase가 있음): phase=design(방향 합의 중, reopen 포함)이면 초안, 아니면 고정본
      — 방향을 다시 열면 고정본은 옛 판이라 새 기준이 안 보인다 (2026-11-25, 사용자 승인).
    - v1.0(phase 없음): 나중에 쓴 쪽. 방향을 다시 열면 초안을, 제작 전 준비에서는 고정본을 다시 쓰기 때문이다.
      시각으로 고른 것이라 무엇을 봤는지 결과의 "정의서"에 남긴다.
    """
    root = Path(root)
    draft = root / "design" / "agents" / "arbiter.md"
    fixed = root / "design" / "verify" / "arbiter.md"
    state = root / "design" / "STATE"
    m = re.search(r"^phase=(\w+)", state.read_text(encoding="utf-8"), re.M) if state.is_file() else None
    if draft.is_file() and fixed.is_file():
        reopened = m.group(1) == "design" if m else draft.stat().st_mtime > fixed.stat().st_mtime
        return draft if reopened else fixed
    return fixed if fixed.is_file() else draft


def _rel(path, root):
    """결과에 적을 경로: 프로젝트 안이면 상대 경로."""
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return str(path)


def make_p1_plan(run_dir, root, q1_result=None, models=None):
    """P1 계획: BRIEF 목적·목표, 정의서(_current_spec_path), 모델 = _opinion_models (AG4, Y2)."""
    root = Path(root)
    models, how = _opinion_models(q1_result, models)
    goal = read_goal((root / "design" / "BRIEF.md").read_text(encoding="utf-8"))
    spec_path = _current_spec_path(root)
    spec_text = spec_path.read_text(encoding="utf-8")
    read_spec(spec_text)
    return make_opinion_plan(run_dir, "P1", spec_text, goal, models, {"Q1 결과": str(q1_result) if q1_result else None,
                                                                     "모델 출처": how, "정의서": _rel(spec_path, root)})


def _opinion_records(run_dir):
    plan = _read_json(Path(run_dir) / "plan.json")
    recs, failed = [], 0
    for run in plan["실행"]:
        path = Path(run_dir) / "runs" / f"{run['번호']}.json"
        if not path.exists():
            raise ValueError(f"아직 실행하지 않은 실행: {path}")
        rec = _read_json(path)
        if rec["상태"] == FAILED:
            failed += 1
        else:
            recs.append((run["모델"], rec["판정"]))
    return plan, recs, failed


def aggregate_p1(run_dir):
    """P1 집계 (§5~§6): 항목마다 계획한 모델의 과반 → 확정, 아니면 판정 갈림. 결과 = 맞음 / 고칠 것 있음 / 판단 불가."""
    run_dir = Path(run_dir)
    plan, recs, failed = _opinion_records(run_dir)
    if plan.get("질문") != "P1":
        raise ValueError("P1 계획이 아님")
    texts = _read_json(run_dir / "texts.json")
    ids = list(texts["입력"]["요소"])
    spec = read_spec(texts["정의서"])
    total = plan["실행 수"]
    elements = {}
    for gid in ids:
        votes = [e["자리"] for _, v in recs for e in v["요소"] if e["ID"] == gid and e["유효"]]
        place, sure, table = _majority(votes, total)
        elements[gid] = {"자리": place, "확신": sure, "표": table}
    confirmed_links = {_place_crit(el["자리"]) for el in elements.values() if el["확신"] == "확정"} - {None}
    maybe = {_place_crit(k) for el in elements.values() if el["확신"] != "확정" for k in el["표"]} - {None}
    tops = [k for k, c in spec["기준"].items() if _role_place(c["역할"]) == "최고선"]
    missing = sorted(k for k in tops if k not in confirmed_links and k not in maybe)
    uncertain_missing = sorted(k for k in tops if k not in confirmed_links and k in maybe)
    suf, suf_sure, suf_table = _majority([v["충분"]["답"] for _, v in recs if v["충분"]["유효"]], total)
    gaps = [{"인용": g["인용"], "모델": m} for m, v in recs for g in v["빠진 목적"] if g["유효"]]
    fixes = []
    for gid, el in elements.items():
        if el["확신"] == "확정" and el["자리"] in ("정의서 밖", "수단·제약"):
            fixes.append(f"{gid} {el['자리']}")
    fixes += [f"빠진 최고선 {k}" for k in missing]
    if suf_sure == "확정" and suf == "아니오":
        fixes.append("충분하지 않음")
    if all(el["확신"] == "확정" and el["자리"] and el["자리"].startswith("최저선") for el in elements.values()):
        fixes.append("최저선에만 연결된 요소가 목표의 전부")
    split = [g for g, el in elements.items() if el["확신"] != "확정"] + uncertain_missing
    if fixes:
        verdict = "고칠 것 있음"
    elif split or suf_sure != "확정" or suf == UNSURE:
        verdict = "판단 불가"
    else:
        verdict = "맞음"
    limits = ["의견 — 목표 문장을 판정하는 능력은 Q1로 시험되지 않음 (Y1), 목표는 사용자가 정한다"]
    if total == 1:
        limits.append("모델 1개 — 과반이 의미 없음")
    result = {"결과": verdict, "요소": elements, "빠진 최고선": missing, "빠진 최고선 (갈림)": uncertain_missing,
              "빠진 목적 (참고)": gaps, "충분": {"답": suf, "확신": suf_sure, "표": suf_table}, "고칠 것": fixes,
              "판정 갈림": split, "모델": plan["모델"], "실행 실패": failed, "한계": limits,
              "요소 글": texts["입력"]["요소"], "정의서 기준": {k: c["원문"] for k, c in spec["기준"].items()}}
    _write_json(run_dir / "result.json", result)
    return result


# ── P2 §3-1 미분류 기준의 역할 (의견) + 사용자 확정 (Z4, X1) ───────────────────

P2_WORST = ("부정", "부정 아님", UNSURE)
P2_BEST = ("더 좋아짐", "문턱", UNSURE)
P2_CELLS = (2, 3, 4, 5)
P2_PLACES = ("최고선", "최저선", "최고선 겸 최저선", "제외")
_P2_TABLE = {("부정", "더 좋아짐"): "최고선 겸 최저선", ("부정", "문턱"): "최저선",
             ("부정 아님", "더 좋아짐"): "최고선", ("부정 아님", "문턱"): "제외 후보"}

P2R_PROMPT = """너는 아래 판정자 정의서에 적힌 판정자를 대신해 의견을 낸다. 정의서에 적힌 것만 근거로 쓴다.
도구는 없다. 파일을 읽거나 무엇을 실행하지 말고, 아래에 주어진 글만 본다.

## 판정자 정의서
{spec}

## 목적
{purpose}

## 목표
{goal}
{elements}

## 물을 기준
{crits}

## 할 일
위 기준마다 두 질문에 답한다. 답마다 근거를 정의서 2칸(판정자의 목적) / 3칸(판정 상황) / 4칸(판정 기준 원문·배점) / 5칸(판정 경향) 중 한 칸에서 원문 그대로 옮긴다. 옮길 곳이 없으면 "판단 불가".
1. 최악 테스트: 이 기준이 전혀 충족되지 않은 결과물을 받으면, 다른 기준이 좋아도 부정 판정을 내리나? — "부정" / "부정 아님" / "판단 불가"
2. 최고 테스트: 이 기준에서 문턱을 넘은 뒤 더 잘할수록 판정이 더 좋아지나, 문턱만 넘으면 그만인가? — "더 좋아짐" / "문턱" / "판단 불가"

## 답 형식
아래 JSON 하나만 출력한다. 다른 글이나 설명을 앞뒤에 붙이지 않는다.
{{"기준": [{{"ID": "<기준 ID>", "최악": {{"답": "부정" 또는 "부정 아님" 또는 "판단 불가", "칸": <2·3·4·5 중 하나>, "인용": "<그 칸의 원문 그대로>"}}, "최고": {{"답": "더 좋아짐" 또는 "문턱" 또는 "판단 불가", "칸": <2·3·4·5 중 하나>, "인용": "<그 칸의 원문 그대로>"}}}}]}}
- 기준 {ids}를 하나도 빠뜨리지 않고 한 번씩 답한다. 인용은 글자 하나 바꾸지 않고 옮긴다.
"""


def p2_role_class(worst, best):
    """P2 §3-1 분류표. 판단 불가·무효(None)가 있으면 판단 불가."""
    return _P2_TABLE.get((worst, best), UNSURE)


def _unclassified(spec_text):
    return {k: c["원문"] for k, c in read_spec(spec_text)["기준"].items() if c["역할"].strip() == "미분류"}


def parse_p2_roles_output(stdout, spec_text, ids):
    ans, why = _opinion_answer(stdout)
    if ans is None:
        return {"상태": "기술 실패", "이유": why}
    items = ans.get("기준")

    def test_ok(t, answers):
        return (isinstance(t, dict) and t.get("답") in answers and isinstance(t.get("인용", ""), (str, type(None)))
                and (t.get("칸") is None or (type(t.get("칸")) is int and t["칸"] in P2_CELLS)))
    if not (isinstance(items, list) and all(isinstance(c, dict) and isinstance(c.get("ID"), str)
                                            and test_ok(c.get("최악"), P2_WORST) and test_ok(c.get("최고"), P2_BEST)
                                            for c in items)):
        return {"상태": "기술 실패", "이유": "JSON 칸이 정해진 형식과 다름"}
    secs = _spec_sections(spec_text)
    cells = {n: _nfc("\n".join(secs.get(n, []))) for n in P2_CELLS}

    def check(t):
        r = {"답": t["답"], "칸": t.get("칸"), "인용": t.get("인용") or ""}
        r["유효"] = t["답"] == UNSURE or (r["칸"] in cells and quote_ok(_nfc(r["인용"]), cells[r["칸"]]))
        if not r["유효"]:
            r["무효 이유"] = f"인용이 정의서 {r['칸']}칸에 없음"
        return r
    out, seen = [], set()
    for c in items:
        w, b = check(c["최악"]), check(c["최고"])
        r = {"ID": c["ID"], "최악": w, "최고": b}
        if c["ID"] not in ids or c["ID"] in seen:
            r.update(유효=False, 분류=None, **{"무효 이유": "물은 기준이 아니거나 두 번 답함"})
        else:
            r["유효"] = True
            r["분류"] = p2_role_class(w["답"] if w["유효"] else None, b["답"] if b["유효"] else None)
        seen.add(c["ID"])
        out.append(r)
    valid = {r["ID"] for r in out if r["유효"]}
    return {"상태": "판정", "기준": out, "판정 없는 기준": [i for i in ids if i not in valid]}


def make_p2_roles_plan(run_dir, root, q1_result=None, models=None):
    """P2 §3-1 계획: 정의서 역할이 "미분류"인 기준만, 입력 = 정의서·목적·목표 (우리 쪽 사실·메인 제안 없음), 모델 = AG4."""
    root = Path(root)
    models, how = _opinion_models(q1_result, models)
    spec_text = (root / "design" / "agents" / "arbiter.md").read_text(encoding="utf-8")
    crits = _unclassified(spec_text)
    if not crits:
        raise ValueError("정의서에 미분류 기준이 없음 — P2 §3-1 의견이 필요 없다")
    goal = read_goal((root / "design" / "BRIEF.md").read_text(encoding="utf-8"))
    return make_opinion_plan(run_dir, "P2-역할", spec_text, dict(goal, 기준=crits), models,
                             {"Q1 결과": str(q1_result) if q1_result else None, "모델 출처": how})


def aggregate_p2_roles(run_dir):
    run_dir = Path(run_dir)
    plan, recs, failed = _opinion_records(run_dir)
    if plan.get("질문") != "P2-역할":
        raise ValueError("P2 §3-1 계획이 아님")
    texts = _read_json(run_dir / "texts.json")
    crits = texts["입력"]["기준"]
    total = plan["실행 수"]
    per = {}
    for k in crits:
        votes = [c["분류"] for _, v in recs for c in v["기준"] if c["ID"] == k and c["유효"]]
        place, sure, table = _majority(votes, total)
        per[k] = {"분류": place, "확신": sure, "표": table}
    limits = ["의견 — 기준의 역할을 판정하는 능력은 Q1로 시험되지 않음, 사용자가 확정한다 (Z4)"]
    if total == 1:
        limits.append("모델 1개 — 과반이 의미 없음")
    result = {"기준": per, "기준 원문": crits, "모델": plan["모델"], "실행 실패": failed, "한계": limits}
    _write_json(run_dir / "result.json", result)
    return result


def confirm_p2_roles(root, places, response, date=None):
    """사용자 확정을 정의서 4칸 역할 칸에 "판단 분류 — 사용자 확인 <날짜>: <자리>"로 쓴다 — 역할이 "미분류"인 칸만 (X1).
    응답 원문을 design/agents/p2-confirm.json에 남긴다."""
    root = Path(root)
    if not (response or "").strip():
        raise ValueError("사용자 응답 원문이 필요함")
    path = root / "design" / "agents" / "arbiter.md"
    text = path.read_text(encoding="utf-8")
    current = read_spec(text)["기준"]
    for k, v in places.items():
        if v not in P2_PLACES:
            raise ValueError(f"{k}: 자리 '{v}' ({' / '.join(P2_PLACES)})")
        if k not in current:
            raise ValueError(f"{k}: 정의서 4칸에 없는 기준")
        if current[k]["역할"].strip() != "미분류":
            raise ValueError(f"{k}: 역할이 '{current[k]['역할']}' — 미분류 칸만 사용자 확정으로 쓴다")
    date = date or time.strftime("%Y-%m-%d")
    lines, sec, role_i = text.split("\n"), None, None
    for i, line in enumerate(lines):
        m = re.match(r"^##\s+(\d+)\b", line)
        if m:
            sec, role_i = int(m.group(1)), None
            continue
        if sec != 4 or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if role_i is None and "ID" in cells:
            role_i = next((j for j, h in enumerate(cells) if h.startswith("역할")), None)
            continue
        if role_i is not None and cells and cells[0] in places:
            cells[role_i] = f"판단 분류 — 사용자 확인 {date}: {places[cells[0]]}"
            lines[i] = "| " + " | ".join(cells) + " |"
    path.write_text("\n".join(lines), encoding="utf-8")
    log = root / "design" / "agents" / "p2-confirm.json"
    entries = _read_json(log) if log.is_file() else []
    rec = {"시각": time.strftime("%Y-%m-%dT%H:%M:%S"), "날짜": date, "자리": dict(places), "응답": response}
    entries.append(rec)
    _write_json(log, entries)
    return rec


# ── P2 §3-2 핵심 기준 선택 — ① 배점 순서 (도구) → ② 판정자 에이전트 의견 → ③ 사용자 (Z4) ──────────

_SCORE_RE = re.compile(r"[\s(（]*(\d+(?:\.\d+)?)\s*(%|점)\s*[)）]?\s*$")

P2C_PROMPT = """너는 아래 판정자 정의서에 적힌 판정자를 대신해 의견을 낸다. 정의서에 적힌 것만 근거로 쓴다.
도구는 없다. 파일을 읽거나 무엇을 실행하지 말고, 아래에 주어진 글만 본다.

## 판정자 정의서
{spec}

## 목적
{purpose}

## 목표
{goal}
{elements}

## 후보 기준
{crits}

## 할 일
이 판정자의 목적(정의서 2칸)에 비춰, 위 후보 기준 가운데 어느 기준의 차이가 판정을 가장 크게 가르나 하나를 고른다.
근거는 정의서 2칸(판정자의 목적)에서 원문 그대로 옮긴다. 2칸에서 옮길 곳이 없으면 "판단 불가".

## 답 형식
아래 JSON 하나만 출력한다. 다른 글이나 설명을 앞뒤에 붙이지 않는다.
{{"기준": "<후보 기준 ID 하나: {ids}>" 또는 "판단 불가", "인용": "<정의서 2칸 원문 그대로>", "이유": "<한 줄>"}}
- 인용은 글자 하나 바꾸지 않고 옮긴다.
"""


def criterion_score(text):
    """기준 원문 끝의 배점 "n%" / "n점" (괄호 허용) → (값, 단위). 끝이 아니면 배점이 아님 (기준 안의 문턱 숫자)."""
    m = _SCORE_RE.search(_nfc(text))
    return (float(m.group(1)), m.group(2)) if m else None


def core_order(spec_text):
    """P2 §3-2 ①: 후보 = 역할이 최고선인 기준. 후보 전부에 같은 단위 배점 → 높은 순 (같으면 한 묶음).
    1위가 한 기준으로 정해지지 않으면 "의견 필요" = 그 기준들 (배점이 없거나 섞이면 후보 전부)."""
    crit = read_spec(spec_text)["기준"]
    left = [k for k, c in crit.items() if c["역할"].strip() == "미분류"]
    if left:
        raise ValueError(f"미분류 기준이 남음 ({', '.join(left)}) — P2 §3-1 역할 확정(p2-confirm) 먼저")
    cands = {k: c["원문"] for k, c in crit.items() if any(t in c["역할"] for t in _TOP)}
    if not cands:
        raise ValueError("정의서에 최고선 역할 기준이 없음 — A1 핵심 기준을 고를 수 없다 (C3)")
    scores = {k: criterion_score(v) for k, v in cands.items()}
    shown = {k: (f"{s[0]:g}{s[1]}" if s else None) for k, s in scores.items()}
    out = {"후보": cands, "배점": shown}
    if len(cands) == 1:
        return dict(out, 방법="후보 하나", 순서=[list(cands)], **{"의견 필요": []})
    if all(scores.values()) and len({s[1] for s in scores.values()}) == 1:
        groups = []
        for v in sorted({s[0] for s in scores.values()}, reverse=True):
            groups.append([k for k in cands if scores[k][0] == v])
        return dict(out, 방법="배점", 순서=groups, **{"의견 필요": groups[0] if len(groups[0]) > 1 else []})
    return dict(out, 방법="의견", 순서=[], **{"의견 필요": list(cands)})


def parse_p2_core_output(stdout, spec_text, ids):
    ans, why = _opinion_answer(stdout)
    if ans is None:
        return {"상태": "기술 실패", "이유": why}
    pick, quote = ans.get("기준"), ans.get("인용", "")
    if not isinstance(pick, str) or not isinstance(quote, (str, type(None))):
        return {"상태": "기술 실패", "이유": "JSON 칸이 정해진 형식과 다름"}
    quote = quote or ""
    r = {"상태": "판정", "선택": pick, "인용": quote, "이유": str(ans.get("이유", ""))}
    cell2 = _nfc("\n".join(_spec_sections(spec_text).get(2, [])))
    if pick == UNSURE:
        r["유효"] = True
    elif pick not in ids:
        r.update(유효=False, **{"무효 이유": f"후보 기준이 아님: {pick}"})
    elif not quote_ok(_nfc(quote), cell2):
        r.update(유효=False, **{"무효 이유": "인용이 정의서 2칸에 없음"})
    else:
        r["유효"] = True
    return r


def make_p2_core_plan(run_dir, root, q1_result=None, models=None):
    """P2 §3-2 ② 계획: 배점으로 1위가 정해지지 않을 때만, 후보 = 의견 필요 기준, 입력 = 정의서·목적·목표, 모델 = AG4."""
    root = Path(root)
    models, how = _opinion_models(q1_result, models)
    spec_text = (root / "design" / "agents" / "arbiter.md").read_text(encoding="utf-8")
    order = core_order(spec_text)
    if not order["의견 필요"]:
        how = "배점 순서" if order["방법"] == "배점" else "후보가 하나"
        raise ValueError(f"{how}로 정해짐 — 의견이 필요 없다 (p2-core-order 결과를 카드에)")
    if 2 in read_spec(spec_text)["빈 칸"]:
        raise ValueError("정의서 2칸(판정자의 목적)이 비어 의견의 근거가 없음 — 사용자가 정한다")
    goal = read_goal((root / "design" / "BRIEF.md").read_text(encoding="utf-8"))
    crits = {k: order["후보"][k] for k in order["의견 필요"]}
    return make_opinion_plan(run_dir, "P2-핵심", spec_text, dict(goal, 기준=crits), models,
                             {"Q1 결과": str(q1_result) if q1_result else None, "모델 출처": how,
                              "순서 방법": order["방법"]})


def aggregate_p2_core(run_dir):
    run_dir = Path(run_dir)
    plan, recs, failed = _opinion_records(run_dir)
    if plan.get("질문") != "P2-핵심":
        raise ValueError("P2 §3-2 계획이 아님")
    crits = _read_json(run_dir / "texts.json")["입력"]["기준"]
    total = plan["실행 수"]
    valid = [(m, v) for m, v in recs if v["유효"]]
    pick, sure, table = _majority([v["선택"] for _, v in valid], total)
    limits = ["의견 — 기준의 무게를 판정하는 능력은 Q1로 시험되지 않음, 핵심 기준은 사용자가 정한다 (Z4)"]
    if total == 1:
        limits.append("모델 1개 — 과반이 의미 없음")
    result = {"순서 근거": "판정자 에이전트 의견", "후보": crits, "가장 크게 가르는 기준": pick, "확신": sure,
              "표": table, "근거": [{"모델": m, "기준": v["선택"], "인용": v["인용"], "이유": v["이유"]} for m, v in valid],
              "무효": len(recs) - len(valid), "모델": plan["모델"], "실행 실패": failed, "한계": limits}
    _write_json(run_dir / "result.json", result)
    return result


# ── P3 도달 가능성 — 재료·걸림·격차 (의견) + 비용 (도구 계산) (AA1~AA4) ─────────────────

P3_MATERIAL = ("있음", "약함", "없음", UNSURE)
P3_BLOCK = ("걸림", "안 걸림", UNSURE)
_CONFIRMED = ("✔", "✓", "예", "확인")

P3_PROMPT = """너는 아래 판정자 정의서에 적힌 판정자를 대신해 의견을 낸다. 정의서에 적힌 것만 근거로 쓴다.
도구는 없다. 파일을 읽거나 무엇을 실행하지 말고, 아래에 주어진 글만 본다.
아직 결과물은 없다. 결과물을 만들 재료(우리 쪽 사실)만 보고 판단한다.

## 판정자 정의서
{spec}

## 목적
{purpose}

## 목표
{goal}
{elements}

## 핵심 기준
{core}

## 최저선 기준
{floor}

## 우리 쪽 사실 (사실 묶음)
{facts}

## 판정 사례
{cases}

## 할 일
1. 재료: 핵심 기준마다, 그 기준에서 판정자가 보는 것을 만들 수 있는 사실이 사실 묶음에 있나 — "있음" / "약함" / "없음" / "판단 불가"
   - "있음"·"약함"은 "사실"에 사실 ID. "약함"은 왜 약한가를 정의서에서 옮긴 "인용"
2. 걸림: 최저선 기준마다, 사실 묶음의 사실 중 이 탈락 조건에 걸리는 것이 있나 — "걸림" / "안 걸림" / "판단 불가"
   - "걸림"은 "사실"에 사실 ID, "인용"에 그 탈락 조건을 정의서에서 옮긴 부분
3. 격차: 긍정 사례들에 공통으로 있고 사실 묶음에는 없는 요소 — 요소마다 그 요소가 보이는 긍정 사례 문장을 사례 ID와 함께 옮긴다.
   이 요소와 관련된 사실(예: 그것이 없다는 사실)이 묶음에 있으면 "사실"에 ID. 판정 사례가 없으면 빈 목록.

## 답 형식
아래 JSON 하나만 출력한다. 다른 글이나 설명을 앞뒤에 붙이지 않는다.
{{"재료": [{{"기준": "<핵심 기준 ID>", "답": "있음" 또는 "약함" 또는 "없음" 또는 "판단 불가", "사실": ["F…"], "인용": "<정의서 원문 그대로>", "이유": "<한 줄>"}}], "걸림": [{{"기준": "<최저선 기준 ID>", "답": "걸림" 또는 "안 걸림" 또는 "판단 불가", "사실": ["F…"], "인용": "<정의서 원문 그대로>"}}], "격차": [{{"요소": "<한 줄>", "근거": [{{"사례": "<긍정 사례 ID>", "인용": "<그 사례 원문 그대로>"}}], "사실": ["F…"]}}]}}
- 핵심 기준 {core_ids}와 최저선 기준 {floor_ids}를 하나도 빠뜨리지 않고 한 번씩 답한다. 인용은 글자 하나 바꾸지 않고 옮긴다.
"""


def read_facts(text):
    """design/facts.md → {F: {사실, 바꿀 수 있나(있음·없음), 바꿀 수 있나 원문}}. 모든 행이 사용자 확인이어야 한다 (AA2)."""
    head, rows = _md_rows(text.splitlines())
    if not head:
        raise ValueError("사실 묶음 표가 없음 (| ID | 사실 | 출처 | 바꿀 수 있나 | 사용자 확인 |)")
    col = {k: next((i for i, h in enumerate(head) if h.startswith(k)), None) for k in ("ID", "사실", "바꿀 수 있나", "사용자 확인")}
    if None in col.values():
        raise ValueError(f"사실 묶음 칸이 없음: {[k for k, v in col.items() if v is None]}")
    facts, unconfirmed = {}, []
    for r in rows:
        r = r + [""] * (len(head) - len(r))
        fid = r[col["ID"]]
        if not re.fullmatch(r"F\d+", fid):
            continue
        if not any(t in r[col["사용자 확인"]] for t in _CONFIRMED):
            unconfirmed.append(fid)
        raw = r[col["바꿀 수 있나"]].strip()
        can = "있음" if raw.startswith("있음") else "없음" if raw.startswith("없음") else None
        if can is None:
            raise ValueError(f"{fid}: '바꿀 수 있나'는 있음… / 없음… (사용자가 정함) — 지금 '{raw}'")
        facts[fid] = {"사실": r[col["사실"]], "바꿀 수 있나": can, "바꿀 수 있나 원문": raw}
    if not facts:
        raise ValueError("사실 묶음에 사실 행(F1…)이 없음")
    if unconfirmed:
        raise ValueError(f"사용자 확인 안 된 사실: {', '.join(unconfirmed)} — 사용자가 한 줄씩 확인한 뒤 (AA2)")
    return facts


def parse_p3_output(stdout, spec_text, inputs):
    ans, why = _opinion_answer(stdout)
    if ans is None:
        return {"상태": "기술 실패", "이유": why}
    strs = lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)
    mats, blocks, gaps = ans.get("재료"), ans.get("걸림"), ans.get("격차", [])
    item = lambda x, answers: (isinstance(x, dict) and isinstance(x.get("기준"), str) and x.get("답") in answers
                               and strs(x.get("사실", [])) and isinstance(x.get("인용") or "", str))
    gap_ok = lambda g: (isinstance(g, dict) and isinstance(g.get("요소"), str) and strs(g.get("사실", []))
                        and isinstance(g.get("근거"), list)
                        and all(isinstance(c, dict) and isinstance(c.get("사례"), str) and isinstance(c.get("인용"), str)
                                for c in g["근거"]))
    if not (isinstance(mats, list) and isinstance(blocks, list) and isinstance(gaps, list)
            and all(item(x, P3_MATERIAL) for x in mats) and all(item(x, P3_BLOCK) for x in blocks)
            and all(gap_ok(g) for g in gaps)):
        return {"상태": "기술 실패", "이유": "JSON 칸이 정해진 형식과 다름"}
    spec_n, facts, cases = _nfc(spec_text), inputs["사실"], inputs["사례"]

    def judged(x, ids, need_facts, need_quote):
        r = {"기준": x["기준"], "답": x["답"], "사실": list(x.get("사실", [])), "인용": x.get("인용") or ""}
        bad = [f for f in r["사실"] if f not in facts]
        if x["기준"] not in ids:
            why = "물은 기준이 아님"
        elif bad:
            why = f"사실 묶음에 없는 ID: {', '.join(bad)}"
        elif x["답"] in need_facts and not r["사실"]:
            why = f"'{x['답']}'에는 사실 ID가 필요함"
        elif x["답"] in need_quote and not quote_ok(_nfc(r["인용"]), spec_n):
            why = "인용이 정의서에 없음"
        else:
            why = None
        r["유효"] = why is None
        if why:
            r["무효 이유"] = why
        return r
    out_m = [judged(x, inputs["핵심"], ("있음", "약함"), ("약함",)) for x in mats]
    out_b = [judged(x, inputs["최저선"], ("걸림",), ("걸림",)) for x in blocks]
    out_g = []
    for g in gaps:
        r = {"요소": g["요소"], "근거": g["근거"], "사실": list(g.get("사실", []))}
        bad = [f for f in r["사실"] if f not in facts]
        wrong = [c for c in g["근거"] if c["사례"] not in cases or cases[c["사례"]]["구분"] == "부정"
                 or not _case_quote_ok(c["인용"], _nfc(cases[c["사례"]]["글"]))]
        r["유효"] = bool(g["근거"]) and not bad and not wrong
        if not r["유효"]:
            r["무효 이유"] = (f"사실 묶음에 없는 ID: {', '.join(bad)}" if bad else
                          "긍정 사례 인용이 없거나 그 사례 원문에 없음")
        out_g.append(r)
    for rows in (out_m, out_b):
        seen = set()
        for r in rows:
            if r["기준"] in seen:
                r.update(유효=False, **{"무효 이유": "두 번 답함"})
            seen.add(r["기준"])
    return {"상태": "판정", "재료": out_m, "걸림": out_b, "격차": out_g}


def _p3_inputs(root):
    """P3 입력을 지금 파일에서 → (정의서 글, 입력, 바꿀 수 있나). 계획과 방향 카드 전제(지금 입력과 같은가)가 같이 쓴다."""
    root = Path(root)
    l8 = check_criteria(root)
    if l8["문제"]:
        raise ValueError("L8 성공 기준 표 대조 실패 — " + " / ".join(l8["문제"]))
    if not l8["핵심 기준"]:
        raise ValueError("핵심 기준이 없음 (판정자 유형 측정 장치?) — P3 판정자 의견 대상이 아님")
    facts_path = root / "design" / "facts.md"
    if not facts_path.is_file():
        raise ValueError("사실 묶음 design/facts.md가 없음 — 방향 합의 11단계(사실 묶음) 먼저")
    facts = read_facts(facts_path.read_text(encoding="utf-8"))
    spec_text = (root / "design" / "agents" / "arbiter.md").read_text(encoding="utf-8")
    crit = read_spec(spec_text)["기준"]
    cases = {}
    table_path = root / "design" / "agents" / "case-table.md"
    if table_path.is_file():
        for c in read_case_table(table_path.read_text(encoding="utf-8"))["사례"]:
            text, err = _location_text(c["위치"], root)
            if err:
                raise ValueError(f"사례 {c['ID']}: {err}")
            cases[c["ID"]] = {"구분": c["구분"], "글": text.strip()}
    goal = read_goal((root / "design" / "BRIEF.md").read_text(encoding="utf-8"))
    inputs = dict(goal, 핵심={k: crit[k]["원문"] for k in l8["핵심 기준"]},
                  최저선={k: c["원문"] for k, c in crit.items() if c["최저선"]},
                  사실={k: f["사실"] for k, f in facts.items()}, 사례=cases)
    return spec_text, inputs, {k: f["바꿀 수 있나"] for k, f in facts.items()}


def make_p3_plan(run_dir, root, q1_result=None, models=None):
    """P3 계획: L8 통과(핵심 기준), 최저선 = 정의서 역할, 사실 묶음(사용자 확인), 사례 표의 판정 사례, 모델 = AG4.
    받지 않는 것: 메인의 의견·계획, 초안 (§3)."""
    models, how = _opinion_models(q1_result, models)
    spec_text, inputs, can = _p3_inputs(root)
    return make_opinion_plan(run_dir, "P3", spec_text, inputs, models,
                             {"Q1 결과": str(q1_result) if q1_result else None, "모델 출처": how, "바꿀 수 있나": can})


def p3_cost(root, q1_result, core, feedback=None):
    """P3 d (§7, AA4): Q1 호출 + N × (우리 1 + 비교 원고 수) + 최종 순위(질문 수 × 비교 원고 수 × 모델 × 순서 2) + 전체 판정(모델).
    비교 원고 수 = G2-a 필요 수(α·모델 수). N(예상 피드백 횟수)은 사용자가 정한다. 숫자만 — 통과·실패 없음."""
    q1 = _read_json(q1_result)
    models = len(q1["쓸 모델"])
    comps = required_comparators(models, brief_alpha(root))
    plan = Path(q1_result).parent / "plan.json"
    q1_calls = _read_json(plan)["실행 수"] if plan.is_file() else 0
    questions = len(core) + (1 if q1.get("신뢰 상태") == "보정됨" else 0)
    final = questions * comps * models * 2
    out = {"Q1": q1_calls, "비교 원고 수": comps, "최종 순위": final, "전체 판정": models,
           "고정": q1_calls + final + models, "피드백 1회": 1 + comps,
           "가정": "G2-a 비교 원고 (G2-b 실제 사례면 비교 원고의 피드백이 없음)"}
    if feedback is not None:
        out["피드백 횟수"] = feedback
        out["합계"] = out["고정"] + feedback * out["피드백 1회"]
    return out


def aggregate_p3(run_dir):
    run_dir = Path(run_dir)
    plan, recs, failed = _opinion_records(run_dir)
    if plan.get("질문") != "P3":
        raise ValueError("P3 계획이 아님")
    inp = _read_json(run_dir / "texts.json")["입력"]
    can = plan["바꿀 수 있나"]
    total = plan["실행 수"]

    def per(kind, ids):
        res = {}
        for k in ids:
            rows = [r for _, v in recs for r in v[kind] if r["기준"] == k and r["유효"]]
            ans, sure, table = _majority([r["답"] for r in rows], total)
            fs = sorted({f for r in rows if r["답"] == ans for f in r["사실"]}, key=lambda f: int(f[1:]))
            res[k] = {"답": ans, "확신": sure, "표": table, "사실": {f: can[f] for f in fs},
                      "인용": sorted({r["인용"] for r in rows if r["답"] == ans and r["인용"]})}
        return res
    mats, blocks = per("재료", inp["핵심"]), per("걸림", inp["최저선"])
    for b in blocks.values():
        b["바꿀 수 없는 사실"] = [f for f, c in b["사실"].items() if c == "없음"]
    clusters = []
    for m, v in recs:
        for g in (g for g in v["격차"] if g["유효"]):
            cl = next((c for c in clusters if any(a["사례"] == b["사례"] and _quotes_overlap(a["인용"], b["인용"])
                                                for a in c["근거"] for b in g["근거"])), None)
            if cl is None:
                cl = {"요소": [], "근거": [], "모델": set(), "사실": set()}
                clusters.append(cl)
            cl["요소"].append(g["요소"])
            cl["근거"] += g["근거"]
            cl["모델"].add(m)
            cl["사실"] |= set(g["사실"])
    gaps = []
    for c in clusters:
        fs = {f: can[f] for f in sorted(c["사실"], key=lambda f: int(f[1:]))}
        vals = set(fs.values())
        fill = (vals.pop() if len(vals) == 1 else "사실마다 다름 — 사용자 확인") if fs else "모름 — 사실 묶음에 없음"
        gaps.append({"요소": c["요소"], "사례": sorted({a["사례"] for a in c["근거"]}), "모델 수": len(c["모델"]),
                     "확신": "확정" if len(c["모델"]) * 2 > total else "판정 갈림", "사실": fs, "메울 수": fill})
    sure_gaps = [g for g in gaps if g["확신"] == "확정"]
    if (any(x["확신"] == "확정" and x["답"] == "없음" for x in mats.values())
            or any(x["확신"] == "확정" and x["답"] == "걸림" and x["바꿀 수 없는 사실"] for x in blocks.values())):
        verdict = "도달 어려움"
    elif any(x["확신"] != "확정" or x["답"] == UNSURE for x in list(mats.values()) + list(blocks.values())):
        verdict = "판단 불가"
    elif (any(x["답"] == "약함" for x in mats.values()) or any(g["메울 수"] != "있음" for g in sure_gaps)
          or any(x["답"] == "걸림" for x in blocks.values())):
        verdict = "조건부"
    else:
        verdict = "도달 가능"
    limits = ["의견 — 재료를 보고 판정하는 능력은 Q1로 시험되지 않음 (AA1). 도달 가능이 아니면 사용자가 4선택지 중 하나를 정한다",
              "메울 수 있나는 사실 묶음 '바꿀 수 있나'(사용자가 정함)로만 나눈다"]
    if total == 1:
        limits.append("모델 1개 — 과반이 의미 없음")
    if not inp["사례"]:
        limits.append("판정 사례 없음 — 격차(c)를 보지 않음")
    result = {"결과": verdict, "재료": mats, "걸림": blocks, "격차": gaps, "핵심 기준 원문": inp["핵심"],
              "최저선 기준 원문": inp["최저선"], "모델": plan["모델"], "실행 실패": failed, "한계": limits,
              "Q1 결과": plan["Q1 결과"]}
    _write_json(run_dir / "result.json", result)
    return result


# ── 카드 전제 조건 (v0.4.0 구현 6단계, B3 D3) — gate-card·승인 hook이 부른다 ─────────────────

P3_CHOICES = ("재료를 만든다", "목표·기준을 바꾼다", "그대로 간다", "그만둔다")


def _latest_opinion(root, kind, match):
    """design/ 아래 의견 판정 중 질문이 kind이고 match(texts, plan)가 참이며 result.json이 있는 것 → (폴더, result) 가장 새것."""
    found = []
    for plan_path in (Path(root) / "design").rglob("plan.json"):
        d = plan_path.parent
        if ".gate" in d.parts or not (d / "result.json").is_file() or not (d / "texts.json").is_file():
            continue
        try:
            plan = _read_json(plan_path)
            if plan.get("종류") != "의견" or plan.get("질문") != kind:
                continue
            if match(_read_json(d / "texts.json"), plan):
                found.append(((d / "result.json").stat().st_mtime, d))
        except (ValueError, OSError, KeyError):
            continue
    if not found:
        return None, None
    d = max(found)[1]
    return d, _read_json(d / "result.json")


def _p3_choice(brief_text):
    """BRIEF "도달 가능성 (P3)" 줄의 "사용자 선택: …" → 4선택지 중 하나 또는 None."""
    for line in brief_text.splitlines():
        if "도달 가능성 (P3)" in line:
            m = re.search(r"사용자 선택\s*:\s*(.+)$", line)
            val = m.group(1).strip() if m else ""
            return next((c for c in P3_CHOICES if val.startswith(c)), None)
    return None


Q1_PASS = ("보정됨", "민감만 확인")
Q1_DEFER = "Q1을 착수 전으로 미룬다"
Q1_BACK = ("핵심 기준을 바꾼다", "정의서 다시 쓰기", "판정자 근거 없음", "중단")


def latest_q1(root, core):
    """지금 정의서(design/verify 또는 agents)·핵심 기준으로 계획한 Q1 결과 → (폴더, result) 가장 새것 (AH1)."""
    root = Path(root)
    hashes = {_sha(f.read_text(encoding="utf-8")) for f in (root / "design" / "verify" / "arbiter.md",
                                                            root / "design" / "agents" / "arbiter.md") if f.is_file()}
    found = []
    for qp in (root / "design").rglob("q1-plan.json"):
        d = qp.parent
        if ".gate" in d.parts or not (d / "result.json").is_file():
            continue
        try:
            rec = _read_json(qp)
        except (ValueError, OSError):
            continue
        if rec.get("정의서 해시") in hashes and set(rec.get("핵심 기준 (L8)") or rec.get("기준 목록") or []) == set(core):
            found.append(((d / "result.json").stat().st_mtime, d))
    if not found:
        return None, None
    d = max(found)[1]
    return d, _read_json(d / "result.json")


def _q1_choice(brief_text):
    """BRIEF "판정자 시험 (Q1)" 줄의 "사용자 선택: …" → 선택지 중 하나 또는 None (AH1)."""
    for line in brief_text.splitlines():
        if "판정자 시험 (Q1)" in line:
            m = re.search(r"사용자 선택\s*:\s*(.+)$", line)
            val = m.group(1).strip() if m else ""
            return next((c for c in (Q1_DEFER, *Q1_BACK) if val.startswith(c)), None)
    return None


def arbiter_membership(brief_text):
    """BRIEF "판정자 집단 소속 (사용자): 예|아니오 — …" → 예·아니오·None (AI2)."""
    m = re.search(r"판정자 집단 소속\s*\(사용자\)\s*:\s*(예|아니오)", brief_text or "")
    return m.group(1) if m else None


def real_agreement_reason(brief_text):
    """신뢰 상태가 보정됨이 아닐 때 "실제 판정자 일치: 미검증"의 이유 (AI2)."""
    m = arbiter_membership(brief_text)
    if m == "아니오":
        return "실제 판정자의 판정을 얻을 길 없음 — 실제 결과(A3)가 나올 때까지"
    if m == "예":
        return "사용자 판정을 보정 표본으로 쓰는 길은 아직 없음 (다음 제안)"
    return "판정자 집단 소속 답 없음 — 실제 결과(A3)가 나올 때까지"


def _brief_text(root):
    b = Path(root) / "design" / "BRIEF.md"
    return b.read_text(encoding="utf-8") if b.is_file() else ""


def _q1_line(root, core):
    d, q = latest_q1(root, core)
    state = q.get("신뢰 상태") if q else None
    where = f" ({_run_id(root, d)})" if d else ""
    models = ", ".join(q.get("쓸 모델") or []) if q else ""
    line = f"판정자 에이전트 신뢰 (Q1): {state or '시험 안 함'}" + (f" — 통과 모델 {models}" if models else "") + where
    if state and state != "보정됨":
        line += f" / 실제 판정자 일치: 미검증 — {real_agreement_reason(_brief_text(root))}"
    if d and (d / "pilot-choice.json").is_file():
        line += f" / ⚠ 시운전 멈춤을 사용자 선택으로 넘김: {_read_json(d / 'pilot-choice.json')['원문']}"
    return state, line


def kickoff_ready(root):
    """착수 카드 전제 (판정 도구 쪽): 방향 카드에서 Q1을 미뤘으면 지금 정의서·핵심 기준으로 통과한 Q1 (AH1)."""
    root = Path(root)
    b = root / "design" / "BRIEF.md"
    if not b.is_file():
        return [], []
    brief = b.read_text(encoding="utf-8")
    if _arbiter_kind(brief) != "판정자 에이전트" or _q1_choice(brief) != Q1_DEFER:
        return [], []
    core = check_criteria(root)["핵심 기준"]
    if not core:
        return [], []
    state, line = _q1_line(root, core)
    if state in Q1_PASS:
        return [], [line + " — 방향 카드에서 미룬 시험 통과"]
    return [f"Q1: 방향 카드에서 '{Q1_DEFER}'를 골랐음 — 지금 정의서·핵심 기준({', '.join(core)})으로 통과한 Q1이 없음 "
            f"({state or '시험 안 함'}). Q1을 돌리거나(judge.py q1-plan → run → q1) 방향 합의로 돌아간다 (AH1)"], [line]


def direction_ready(root):
    """방향 카드 전제 → (문제, 카드 본문 줄). L8 (Z1) / 판정자 에이전트면 P2 §3-2 의견(필요할 때)·지금 입력의 P3·
    "도달 가능"이 아니면 BRIEF P3 줄의 사용자 선택 (AA1). 본문은 결과 파일에서 도구가 만든다."""
    root = Path(root)
    probs, body = [], []
    l8 = check_criteria(root)
    if l8["문제"]:
        return [f"L8 {p}" for p in l8["문제"]], body
    core = l8["핵심 기준"]
    body.append(f"L8 성공 기준 표: 통과 ({l8['적용']})" + (f" — 핵심 기준 {', '.join(core)}" if core else ""))
    if l8.get("근거 없음"):
        body.append(f"⚠ 판정자 근거 없음 — A1은 판정자 밖 기준 (사용자 선택), 상태 상한 미검증. 위험 수용: {l8['위험 수용']}")
    if not core:
        return probs, body
    spec_text = (root / "design" / "agents" / "arbiter.md").read_text(encoding="utf-8")
    crit = read_spec(spec_text)["기준"]
    for k in core:
        if crit.get(k, {}).get("같은 종류"):
            body.append(f"⚠ 대리 근거 {k} \"{crit[k]['원문']}\" — 같은 종류 판정자의 평가 기준 (이 판정자 본인 기준 아님, AG1)")
    for k, c in crit.items():
        if c.get("확인만"):
            body.append(f"⚠ 확인만 {k} \"{c['원문']}\" — 메인·에이전트가 보여 준 문구를 사용자가 확인함 (판정자 쪽 말이 아님, AH5)")
    try:
        order = core_order(spec_text)
    except ValueError as e:
        probs.append(f"P2 §3-2: {e}")
    else:
        scores = ", ".join(f"{k} {order['배점'][k] or '배점 없음'}" for k in order["후보"])
        body.append(f"핵심 기준 선택 (P2 §3-2): 후보 {scores} — 방법 {order['방법']}"
                    + (" — 순서 " + " > ".join(" = ".join(g) for g in order["순서"]) if order["순서"] else ""))
        need = order["의견 필요"]
        if need:
            _, r = _latest_opinion(root, "P2-핵심", lambda t, pl: _sha(t["정의서"]) == _sha(spec_text)
                                   and list(t["입력"]["기준"]) == need)
            if r is None:
                probs.append(f"P2 §3-2: 배점으로 1위가 정해지지 않음({', '.join(need)}) — 지금 정의서로 낸 판정자 에이전트 의견이 "
                             f"없음 (judge.py p2-core-plan → run → p2-core)")
            else:
                body.append(f"  판정자 에이전트 의견: {r['가장 크게 가르는 기준'] or '판정 갈림'} ({r['확신']}, {r['표']})")
    state, line = _q1_line(root, core)
    body.append(line)
    if state not in Q1_PASS:
        choice = _q1_choice((root / "design" / "BRIEF.md").read_text(encoding="utf-8"))
        if choice == Q1_DEFER:
            body.append(f"  → 사용자 선택: {Q1_DEFER} — 착수 카드 전에 Q1 통과가 필요")
        else:
            probs.append(f"Q1: 지금 정의서·핵심 기준({', '.join(core)})으로 통과한 판정자 시험이 없음 ({state or '시험 안 함'}) — "
                         f"Q1을 돌리거나(judge.py q1-plan → run → q1), {' / '.join(Q1_BACK)} 중 하나로 돌아가거나, "
                         f"BRIEF '판정자 시험 (Q1)' 줄에 '사용자 선택: {Q1_DEFER}'를 둔다 (사용자가 정함, AH1)")
    try:
        p3_spec, p3_in, can = _p3_inputs(root)
    except ValueError as e:
        probs.append(f"P3: {e}")
        return probs, body
    _, r = _latest_opinion(root, "P3", lambda t, pl: t["정의서"] == p3_spec and t["입력"] == p3_in
                           and pl.get("바꿀 수 있나") == can)
    if r is None:
        probs.append("P3: 지금 입력(정의서·목표·핵심 기준·사실 묶음·사례)으로 낸 도달 가능성 결과가 없음 "
                     "(judge.py p3-plan → run → p3) — 입력이 바뀌었을 때만 다시 돌린다")
        return probs, body
    body.append(f"도달 가능성 (P3): {r['결과']} — 판정 모델 {len(r['모델'])}개")
    for k, x in r["재료"].items():
        fs = ", ".join(f"{f}(바꿀 수 {c})" for f, c in x["사실"].items())
        body.append(f"  {k} \"{r['핵심 기준 원문'][k]}\": 재료 {x['답'] or '판정 갈림'} ({x['확신']})" + (f" — {fs}" if fs else ""))
    for k, x in r["걸림"].items():
        body.append(f"  최저선 {k}: {x['답'] or '판정 갈림'} ({x['확신']})")
    for g in r["격차"]:
        body.append(f"  격차 {' / '.join(g['요소'])} — 사례 {', '.join(g['사례'])} ({g['확신']}), 메울 수 {g['메울 수']}")
    if r["결과"] != "도달 가능":
        choice = _p3_choice((root / "design" / "BRIEF.md").read_text(encoding="utf-8"))
        if choice is None:
            probs.append(f"P3 결과가 '{r['결과']}' — BRIEF '도달 가능성 (P3)' 줄에 '사용자 선택: <{' / '.join(P3_CHOICES)}>' "
                         f"중 하나가 있어야 한다 (사용자가 정함, AA1)")
        else:
            body.append(f"  → 사용자 선택: {choice}")
    return probs, body


def completion_ready(root):
    """완료 카드 전제 → (문제, 카드 본문 줄). L9 --done (P5) + 도구가 계산한 상태 표 status.json (평가하지 않은 차원, D3)."""
    root = Path(root)
    probs, body = [], []
    l9 = check_ledger(root, done=True)
    probs += [f"L9 {p}" for p in l9["문제"]]
    st = root / "design" / "results" / "status.json"
    if not st.is_file():
        probs.append("상태 표 design/results/status.json이 없음 — grader R2 `judge.py status` (평가하지 않은 차원은 도구가 계산)")
    else:
        v = root / "design" / "results" / "verify.json"
        if v.is_file() and v.stat().st_mtime > st.stat().st_mtime:
            probs.append("status.json이 verify.json보다 오래됨 — `judge.py status` 다시")
        data = _read_json(st)
        body.append(f"상태 (도구 계산): {data.get('요약', '')}")
        items = data.get("평가하지 않은 차원", [])
        body.append("평가하지 않은 차원:" + ("" if items else " 없음"))
        body += [f"- [{i['종류']}] {i['항목']} — {i['이유']}" for i in items]
    if l9["사용자 결정 대기"]:
        body.append(f"약점 장부 사용자 결정 대기: {', '.join(l9['사용자 결정 대기'])}")
    return probs, body


# ── 부담 측정 (정본 §11 7단계: 방향 합의 소요 시간, 호출 수, 잘못 막힌 횟수) ─────────────────

def _ts(text):
    return time.mktime(time.strptime(text[:19], "%Y-%m-%dT%H:%M:%S"))


IDLE_CAP_MIN = 15   # AH2: 사건 사이 간격이 이보다 길면 이만큼만 일한 것으로 (사용자 답·한도 대기를 뺌 — 추정)
PHASES = ("첫 방향 승인 전", "방향 승인 ~ 첫 착수", "착수 ~ 완료", "완료 뒤")


def _active_minutes(times, until=None):
    ts = sorted(t for t in times if until is None or t <= until)
    return round(sum(min(b - a, IDLE_CAP_MIN * 60) for a, b in zip(ts, ts[1:])) / 60, 1)


def burden_report(root):
    """원장·판정 실행·막힘·프롬프트 시각에서 부담 숫자만 → design/results/burden.json. 잘못 막혔는지는 사용자가 표시한다.
    단계는 원장의 카드 승인 시각으로 나눈다 (첫 방향 승인 / 첫 착수 승인 / 첫 완료 승인, AH2). 판정 호출의 시각 = 시도 시각."""
    root = Path(root)
    gate = root / "design" / ".gate"
    read_lines = lambda f: [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else []
    ledger_rows = read_lines(gate / "ledger.jsonl")
    refusals = read_lines(gate / "refusals.jsonl")
    prompts = read_lines(gate / "prompts.jsonl")
    start = ledger_rows[0]["ts"] if ledger_rows else None
    first = lambda card: next((e["ts"] for e in ledger_rows if e.get("kind") == "approve" and e.get("card") == card), None)
    approved, kicked, done = first("direction"), first("kickoff"), first("completion")
    cuts = [_ts(x) if x else None for x in (approved, kicked, done)]

    def phase(t):
        for name, cut in zip(PHASES, cuts):
            if cut is None or t < cut:
                return name
        return PHASES[-1]
    runs, per = [], {name: {"호출": 0, "초": 0.0} for name in PHASES}
    call_times = []
    for plan_path in sorted((root / "design").rglob("plan.json")):
        d = plan_path.parent
        if ".gate" in d.parts or not (d / "runs").is_dir():
            continue
        plan = _read_json(plan_path)
        recs = [_read_json(f) for f in sorted((d / "runs").glob("*.json"))]
        tries = [a for r in recs for a in r.get("시도", [])]
        for a in tries:
            if a.get("시각"):
                t = _ts(a["시각"])
                call_times.append(t)
                per[phase(t)]["호출"] += 1
                per[phase(t)]["초"] = round(per[phase(t)]["초"] + a.get("초", 0), 1)
        runs.append({"폴더": _run_id(root, d), "종류": plan.get("질문") or plan.get("종류") or "쌍",
                     "계획 실행 수": plan.get("실행 수"), "호출": len(tries), "초": round(sum(a.get("초", 0) for a in tries), 1),
                     "실행 실패": sum(1 for r in recs if r.get("상태") == FAILED)})
    events = [_ts(e["ts"]) for e in ledger_rows + refusals + prompts if e.get("ts")] + call_times
    result = {"원장 시작": start, "방향 승인": approved, "착수 승인": kicked, "완료 승인": done,
              "방향 승인까지 (분)": round((_ts(approved) - _ts(start)) / 60, 1) if start and approved else None,
              "첫 방향 승인까지 실제 작업 (분, 추정)": _active_minutes(events, cuts[0]) if cuts[0] else None,
              "전체 실제 작업 (분, 추정)": _active_minutes(events),
              "작업 시간 추정": f"사건(프롬프트·원장·막힘·판정 호출) 사이 간격 합, 간격은 {IDLE_CAP_MIN}분에서 자름"
                         + ("" if prompts else " — 프롬프트 시각 기록 없음 (v0.4.0 AH2 이전 프로젝트), 덜 잡힘"),
              "단계별": per, "판정 실행": runs, "판정 호출 합계": sum(r["호출"] for r in runs),
              "판정 시간 합계 (초)": round(sum(r["초"] for r in runs), 1),
              "에이전트 기록": sum(1 for e in ledger_rows if e.get("kind") == "agent"),
              "카드 막힘": refusals}
    _write_json(root / "design" / "results" / "burden.json", result)
    return result


# ── 집계 연결: pairs → Q1·Q4 result.json ────────────────────

def brief_alpha(project):
    """프로젝트 design/BRIEF.md 등급 줄 → α (grader가 적지 않고 도구가 읽음, R6 §5-2)."""
    text = (Path(project) / "design" / "BRIEF.md").read_text(encoding="utf-8")
    line = next((l for l in text.splitlines() if re.match(r"\s*등급\s*:", l)), "")
    return alpha_for_grade(line)


def _pairs_for(run_dir, kind):
    run_dir = Path(run_dir)
    plan = _read_json(run_dir / "plan.json")
    if _check_tags(plan["항목"]) != kind:
        raise ValueError(f"이 계획은 {kind} 항목(용도 표시)이 아님")
    pairs = collect(run_dir)
    missing = [p for p in pairs if p["결론"] == "미실행"]
    if missing:
        raise ValueError(f"아직 실행하지 않은 쌍 {len(missing)}개 — run을 끝까지 한 뒤 집계한다")
    return plan, pairs


def aggregate_q1(run_dir, alpha, criteria=None):
    """Q1 판정자 시험 집계 → result.json (Q1 §4 5~6단계, §5).
    criteria: 시험해야 할 정의서 기준 ID 전체 (주면 표본이 없는 기준이 "시험 불가"로 남는다)."""
    run_dir = Path(run_dir)
    plan, pairs = _pairs_for(run_dir, "Q1")
    if criteria is None:
        criteria = plan.get("기준 목록")
    tested = sorted({it["기준"] for it in plan["항목"] if it["용도"] == "민감"})
    if criteria is not None and set(tested) - set(criteria):
        raise ValueError(f"시험한 기준이 기준 목록에 없음: {sorted(set(tested) - set(criteria))}")
    all_crit = list(criteria) if criteria is not None else tested
    models = {}
    for m in plan["모델"]:
        sens = {c: [] for c in all_crit}
        picks = {c: 0 for c in all_crit}
        agree = []
        for p in (p for p in pairs if p["모델"] == m):
            it = plan["항목"][p["항목"]]
            res = p["결론"]
            if it["용도"] == "민감":
                if res == FAILED:
                    sens[it["기준"]].append(FAILED)
                    continue
                rel = res if res in (EQUAL, MISMATCH) else ("원본" if res == it["원본"] else "변형")
                sens[it["기준"]].append(sens_outcome(it["변형"], rel))
                picks[it["기준"]] += rel == "원본"
            else:
                pid = "|".join(sorted(it["후보"]))
                if res == FAILED:
                    agree.append((pid, FAILED))
                else:
                    agree.append((pid, pair_outcome(res, it["긍정"])))
        models[m] = q1_model(sens, agree, alpha, picks=picks)
    state, usable = trust_state(models)
    try:
        ids = check_pins(run_dir)
    except ValueError as e:
        raise ValueError(f"Q1 도중 모델이 바뀜 — Q1을 다시: {e}") from e
    agree_items = [it for it in plan["항목"] if it["용도"] == "일치"]
    result = {
        "α": alpha, "신뢰 상태": state, "쓸 모델": usable, "모델별": models,
        "민감 시험 불가": sorted({c for r in models.values() for c in r["민감 시험 불가"]}),
        "일치 표본": {"사례 수": len({c for it in agree_items for c in it["후보"]}), "쌍 수": len(agree_items)},
        "실행 실패 쌍": sum(1 for p in pairs if p["결론"] == FAILED),
        "동점(순서 불일치·무효) 쌍": sum(1 for p in pairs if p["결론"] == MISMATCH),
        "모델 ID": {m: _one_id(ids.get(m)) for m in plan["모델"]},
        "규칙 버전": "q1-2", "도구 버전": tool_info()[0], "도구 경로": tool_info()[1],
    }
    unknown = {m: ids[m]["모름"] for m in plan["모델"] if ids.get(m) and ids[m]["모름"]}
    if unknown:
        result["ID 모름"] = unknown
    _write_json(run_dir / "result.json", result)
    return result


def aggregate_q4(run_dir, alpha, q1_result_path):
    """Q4 순위 판정 집계 → result.json (Q4 §5·§7, R2 §8-2, AD2). Q1 결과의 신뢰 상태와 쓸 모델을 따른다."""
    run_dir = Path(run_dir)
    q1 = _read_json(q1_result_path)
    trust = q1["신뢰 상태"]
    if q1.get("α") is not None and q1["α"] != alpha:
        raise ValueError(f"Q1의 α({q1['α']})와 지금 α({alpha})가 다름")
    plan, pairs = _pairs_for(run_dir, "Q4")
    ids, q1ids = check_pins(run_dir), q1_model_ids(q1_result_path)
    off = [f"{m}: {next(iter(d['ID']))} ≠ Q1 때 {q1ids[m]}" for m, d in sorted(ids.items())
           if d["ID"] and q1ids.get(m) and d["ID"] != {q1ids[m]}]
    if off:
        raise ValueError("판정 모델이 Q1 때와 다름 — " + " / ".join(off) + " (AI1: Q1을 다시, 제작 중이면 임시 게이트)")
    result = {"α": alpha, "신뢰 상태": trust, "Q1 결과": str(q1_result_path), "모델": plan["모델"],
              "도구 버전": tool_info()[0], "도구 경로": tool_info()[1]}
    if trust == "사용 불가":
        state, note = a1_state(trust, None)
        result["A1"] = {"상태": state, "표시": note}
        _write_json(run_dir / "result.json", result)
        return result
    extra = sorted(set(plan["모델"]) - set(q1["쓸 모델"]))
    if extra:
        raise ValueError(f"Q1을 통과하지 않은 모델로 판정함: {extra}")
    ours = plan["항목"][0]["우리"]
    per, pref, diag = {}, [], {}
    for p in pairs:
        it = plan["항목"][p["항목"]]
        comp = next(c for c in it["후보"] if c != ours)
        out = FAILED if p["결론"] == FAILED else pair_outcome(p["결론"], ours)
        if it.get("진단"):
            d = diag.setdefault(it.get("기준") or "전체 선호", {}).setdefault(comp, {"승": 0, "패": 0, "동점": 0, FAILED: 0})
            d[out] += 1
            continue
        rec = {"모델": p["모델"], "비교 대상": comp, "결과": out}
        (per.setdefault(it["기준"], []) if it["질문"] == "기준" else pref).append(rec)
    for d in diag.values():
        for v in d.values():
            if not v[FAILED]:
                del v[FAILED]
    crit = {c: q4_criterion(recs, alpha) for c, recs in sorted(per.items())}
    pref_res = q4_criterion(pref, alpha) if pref else None
    overall = q4_overall(crit, pref_res, trust)
    state, note = a1_state(trust, overall)
    comps = sorted({next(c for c in it["후보"] if c != ours) for it in plan["항목"] if not it.get("진단")})
    n_total = len(plan["모델"]) * len(comps)
    limits = ["같은 계열 모델 — p값은 실제보다 낙관적"]
    if trust == "민감만 확인":
        limits.append("판정자 일치 미검증")
    result.update({
        "기준별": crit, "전체 선호": pref_res,
        "전체 선호 쓰임": "통과 조건" if trust == "보정됨" else ("참고" if pref_res else "없음"),
        "Q4 결과": overall, "A1": {"상태": state, "표시": note},
        "비교 대상": comps, "필요한 비교 대상 수": required_comparators(len(plan["모델"]), alpha),
        "허용 동점": ties_allowed(n_total, alpha), "한계": limits,
        "진단 비교": diag,
    })
    _write_json(run_dir / "result.json", result)
    return result


def _cases_cli(root):
    path = root / "design" / "agents" / "case-table.md"
    text = path.read_text(encoding="utf-8")
    try:
        table = read_case_table(text)
    except ValueError as e:
        print(f"사례 표 형식 오류 ({path}): {e}\n형식: templates/CASE-TABLE.md")
        return 1
    problems = check_case_quotes(table, root)
    if problems:
        print(f"L7 사례 인용 대조 실패 {len(problems)}건 — 역할을 계산하지 않음:")
        for p in problems:
            print(f"- {p}")
        return 1
    roles = case_roles(table)
    counts = {t: sum(1 for c in table["사례"] if c["구분"] == t) for t in TIERS}
    out = {"사례 표": str(path), "사례 표 해시": _sha(text), "사례 수": counts, "역할": roles,
           "추가 요소": table["추가 요소"], "L7": "통과"}
    spec = root / "design" / "agents" / "arbiter.md"
    if spec.is_file():
        new_text, rep = fill_spec_roles(spec.read_text(encoding="utf-8"), roles)
        if rep["채움"]:
            spec.write_text(new_text, encoding="utf-8")
        out["정의서 역할 칸"] = rep
    _write_json(root / "design" / "agents" / "case-roles.json", out)
    print(f"L7 통과 — 사례 {len(table['사례'])}개 ({', '.join(f'{t} {n}' for t, n in counts.items())})")
    for k, r in roles.items():
        print(f"  {k}: {' · '.join(r)}")
    rep = out.get("정의서 역할 칸")
    if rep:
        print(f"정의서 역할 칸: 채움 {', '.join(rep['채움']) or '없음'}")
        for d in rep["다름"]:
            print(f"  다름 (고치지 않음): {d['기준']} 정의서 '{d['정의서']}' / 도구 '{d['도구']}'")
        if rep["사례 표에 없음"]:
            print(f"  사례 표에 없는 정의서 기준: {', '.join(rep['사례 표에 없음'])}")
        if rep["정의서에 없음"]:
            print(f"  정의서에 없는 사례 표 기준: {', '.join(rep['정의서에 없음'])}")
    print(f"→ {root / 'design' / 'agents' / 'case-roles.json'}")
    return 0


def _samples_cli(root, path):
    try:
        r = check_samples(_read_json(path), root, brief_alpha(root))
    except ValueError as e:
        print(f"L5 대조하지 않음: 표본 0개이거나 형식 오류 — {e}" if "0개" in str(e) else f"L5 대조하지 않음: {e}")
        return 1
    r["samples.json 해시"] = _sha(path.read_text(encoding="utf-8"))
    out = path.parent / "samples-check.json"
    _write_json(out, r)
    print(f"L5 변형 범위 대조: 표본 {len(r['표본'])}개, 무효 {r['무효 수']}개 (α {r['α']})")
    for x in r["표본"]:
        if not x["유효"]:
            print(f"- 무효 {x['ID']} ({x['기준']} {x['변형']}): {x['무효 이유']}")
    for k, c in r["기준별"].items():
        short = f" — 부족 {c['부족']}건 (더 만든다)" if c["부족"] else ""
        print(f"  {k}: 유효 {c['유효']} (제거 {c['제거']}, 채우기 {c['채우기']}) / 최소 {c['최소']}{short}")
    print(f"→ {out}")
    return 1 if r["무효 수"] else 0


def _spec_check_cli(root, spec=None):
    spec_path = Path(spec) if spec else root / "design" / "agents" / "arbiter.md"
    r = check_spec(spec_path, root)
    in_agents = spec_path.resolve().parent == (root / "design" / "agents").resolve()
    out = (root / "design" / "agents" if in_agents else root / "design" / "results") / "spec-check.json"
    r["시각"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _write_json(out, r)
    if r["문제"]:
        print(f"L4 실패 — 정의서 {spec_path} 문제 {len(r['문제'])}건:")
        for p in r["문제"]:
            print(f"- {p}")
        print(f"→ {out}")
        return 1
    print(f"L4 통과 — 기준 {r['기준 수']}개 원문·출처·역할 대조, 정의서 해시 {r['정의서 해시'][:12]} → {out}")
    e = r["판정 근거"]
    if e:
        print(f"판정 근거 점검 (AF1): 최고선·미분류 기준 {e['최고선·미분류']}개 중 관찰 표시 있음 {e['관찰 표시 있음']}개, "
              f"사례 긍정 {e['사례']['긍정']}·부정 {e['사례']['부정']}"
              + (f", 같은 종류 판정자 기준 {', '.join(e['같은 종류 기준'])}" if e["같은 종류 기준"] else ""))
        if not e["Q1 가능"]:
            print("⚠ Q1 불가 — 판정 근거 얇음 (재고 가를 기준이 없음). 사용자에게 묻는다: "
                  "① 판정 결과가 붙은 사례를 낸다 ② 같은 종류 판정자의 공개 평가 기준을 찾아 정의서를 다시 쓴다 (AG1, 관찰 표시는 "
                  "판정자 본인 자료로 구체화 AG2) ③ 판정자 근거 없음으로 진행한다 (위험 수용, AF5)")
        if r.get("확인만"):
            print(f"⚠ 확인만 (AH5): {', '.join(r['확인만'])} — 문구는 메인·에이전트가 보여 준 것을 사용자가 확인함 (판정자 쪽 말이 아님)")
        if not r.get("판정 방식 칸"):
            print("⚠ 판정 방식 칸 없음 (AH6) — 기준마다 계산 / 판단을 적어야 계산 기준이 A1(판정자 에이전트 판정)에 가는 것을 막는다")
        print("→ 사용자에게 기준 목록(판정 방식 포함)을 보여 주고 묻는다 (AG3): 판정자가 실제로 이걸로 가를 것 같아? "
              "빠졌거나 이상한 기준이 있어?")
    return 0


def _status_cli(root, rest):
    opts = {}
    it = iter(rest)
    for a in it:
        if a in ("--q4", "--q1", "--full", "--verify"):
            opts[a[2:]] = next(it, None)
    try:
        r = status_table(root, q4_result=opts.get("q4"), q1_result=opts.get("q1"), full_dir=opts.get("full"),
                         verify_path=opts.get("verify"))
    except ValueError as e:
        print(f"채점하지 않음: {e}")
        return 1
    print(f"고정 확인: {r['고정 확인']}")
    print(r["요약"])
    print("| ID | 칸 | 판정 출처 | 상태 | 표시 | 증거 |")
    print("|---|---|---|---|---|---|")
    for t in r["기준별"]:
        print(f"| {t['ID']} | {t['칸']} | {t['판정 출처']} | {t['상태']} | {t['표시']} | {', '.join(t.get('증거', []))} |")
    print("평가하지 않은 차원:" + ("" if r["평가하지 않은 차원"] else " 없음"))
    for i in r["평가하지 않은 차원"]:
        print(f"- [{i['종류']}] {i['항목']} — {i['이유']}")
    if r["성공 기준 표에 없는 검증 결과"]:
        print(f"성공 기준 표에 없는 검증 결과: {', '.join(r['성공 기준 표에 없는 검증 결과'])}")
    print(f"→ {root / 'design' / 'results' / 'status.json'}")
    return 0


def _opinion_cli_args(rest):
    """[Q1 result.json] [--models a,b] → (경로 또는 None, 모델 목록 또는 None)."""
    q1, models, i = None, None, 0
    while i < len(rest):
        if rest[i] == "--models" and i + 1 < len(rest):
            models, i = rest[i + 1].split(","), i + 2
            continue
        if not rest[i].startswith("--") and q1 is None:
            q1 = Path(rest[i])
        i += 1
    return q1, models


def _main(argv):
    """버전 섞임 경고를 stderr 처음과 stdout 끝 두 곳에 (v0.5.1 AJ2, 막지 않음)."""
    import sys
    root = _project_of(argv[1]) if len(argv) >= 2 else None
    warn = version_mismatch(root) if root else None
    if warn:
        print(warn, file=sys.stderr)
    rc = _main_cmd(argv)
    if warn:
        print(warn)
    return rc


def _main_cmd(argv):
    import sys
    if len(argv) < 2 or argv[0] not in ("plan", "full-plan", "run", "collect", "q1", "q1-pilot", "q4", "p4", "p4-test-plan", "p4-test-run", "p4-test",
                                          "cases", "status", "spec-check", "sentences", "samples-check",
                                          "q1-plan", "criteria-check", "weaknesses",
                                          "ledger-check", "ledger-split", "verify-check", "broken-check",
                                          "config-check", "q4-plan", "final-plan", "feedback-plan", "p1-plan", "p1",
                                          "p2-roles-plan", "p2-roles", "p2-confirm",
                                          "p2-core-order", "p2-core-plan", "p2-core", "p3-plan", "p3", "burden"):
        print(__doc__, file=sys.stderr)
        return 2
    cmd, run_dir = argv[0], Path(argv[1])
    if cmd == "cases":
        return _cases_cli(run_dir)
    if cmd == "status":
        return _status_cli(run_dir, argv[2:])
    if cmd == "q1-plan":
        if len(argv) < 4:
            print("q1-plan <실행 폴더> <프로젝트> <samples.json> [--models a,b,c] [--spec 정의서]", file=sys.stderr)
            return 2
        rest = argv[4:]
        opt = {rest[i][2:]: rest[i + 1] for i in range(0, len(rest) - 1, 2) if rest[i].startswith("--")}
        try:
            plan = make_q1_plan(run_dir, Path(argv[2]), Path(argv[3]),
                                opt["models"].split(",") if "models" in opt else None, spec_path=opt.get("spec"))
        except ValueError as e:
            print(f"Q1 계획하지 않음: {e}")
            return 1
        rec = _read_json(run_dir / "q1-plan.json")
        sens = sum(1 for it in plan["항목"] if it["용도"] == "민감")
        print(f"Q1 계획 고정: 민감 쌍 {sens} (제외 {len(rec['제외한 표본'])}), 일치 {rec['일치 표본']}, "
              f"모델 {', '.join(rec['모델'])}, α {rec['α']} → 총 호출 {plan['실행 수']}회")
        for x in rec["제외한 표본"]:
            print(f"- 제외 {x['ID']}: {x['이유']}")
        return 0
    if cmd == "p2-roles-plan":
        if len(argv) < 3:
            print("p2-roles-plan <실행 폴더> <프로젝트> [Q1 result.json] [--models a,b]", file=sys.stderr)
            return 2
        q1_arg, mdl = _opinion_cli_args(argv[3:])
        try:
            plan = make_p2_roles_plan(run_dir, Path(argv[2]), q1_arg, mdl)
        except ValueError as e:
            print(f"계획하지 않음: {e}")
            return 1
        crits = _read_json(run_dir / "texts.json")["입력"]["기준"]
        print(f"P2 §3-1 계획 고정: 미분류 기준 {', '.join(crits)}, 모델 {', '.join(plan['모델'])} → 총 호출 {plan['실행 수']}회")
        return 0
    if cmd == "p2-roles":
        r = aggregate_p2_roles(run_dir)
        print(f"P2 §3-1 미분류 기준의 역할 (판정자 에이전트 의견, 모델 {len(r['모델'])}개, 실행 실패 {r['실행 실패']}) — 사용자가 확정:")
        for k, v in r["기준"].items():
            print(f"  {k} \"{r['기준 원문'][k]}\" → 판단 분류: {v['분류'] or '판정 갈림'} ({v['확신']}, {v['표']})")
        print(f"→ {run_dir / 'result.json'}  확정: judge.py p2-confirm <프로젝트> C…=<자리> --response \"<사용자 응답 원문>\"")
        return 0
    if cmd == "p2-core-order":
        try:
            r = core_order((run_dir / "design" / "agents" / "arbiter.md").read_text(encoding="utf-8"))
        except ValueError as e:
            print(f"순서를 계산하지 않음: {e}")
            return 1
        _write_json(run_dir / "design" / "agents" / "p2-core-order.json", r)
        print(f"P2 §3-2 핵심 기준 후보 (최고선 역할) — 방법: {r['방법']}")
        for k, v in r["후보"].items():
            print(f"  {k} \"{v}\" 배점 {r['배점'][k] or '없음'}")
        if r["순서"]:
            print("  순서: " + " > ".join(" = ".join(g) for g in r["순서"]))
        if r["의견 필요"]:
            print(f"  1위가 정해지지 않음 → 판정자 에이전트 의견: judge.py p2-core-plan <실행 폴더> <프로젝트> "
                  f"({', '.join(r['의견 필요'])})")
        print("  → 사용자가 핵심 기준(1~2개)을 정한다 (방향 카드)")
        return 0
    if cmd == "p2-core-plan":
        if len(argv) < 3:
            print("p2-core-plan <실행 폴더> <프로젝트> [Q1 result.json] [--models a,b]", file=sys.stderr)
            return 2
        q1_arg, mdl = _opinion_cli_args(argv[3:])
        try:
            plan = make_p2_core_plan(run_dir, Path(argv[2]), q1_arg, mdl)
        except ValueError as e:
            print(f"계획하지 않음: {e}")
            return 1
        crits = _read_json(run_dir / "texts.json")["입력"]["기준"]
        print(f"P2 §3-2 계획 고정: 후보 {', '.join(crits)}, 모델 {', '.join(plan['모델'])} → 총 호출 {plan['실행 수']}회")
        return 0
    if cmd == "p2-core":
        r = aggregate_p2_core(run_dir)
        print(f"P2 §3-2 가장 크게 가르는 기준 (판정자 에이전트 의견, 모델 {len(r['모델'])}개, 무효 {r['무효']}, "
              f"실행 실패 {r['실행 실패']}): {r['가장 크게 가르는 기준'] or '판정 갈림'} ({r['확신']}, {r['표']})")
        for g in r["근거"]:
            print(f"  {g['모델']}: {g['기준']} — \"{g['인용']}\"")
        print(f"→ {run_dir / 'result.json'}  사용자가 핵심 기준(1~2개)을 정한다 (방향 카드)")
        return 0
    if cmd == "p3-plan":
        if len(argv) < 3:
            print("p3-plan <실행 폴더> <프로젝트> [Q1 result.json] [--models a,b]", file=sys.stderr)
            return 2
        q1_arg, mdl = _opinion_cli_args(argv[3:])
        try:
            plan = make_p3_plan(run_dir, Path(argv[2]), q1_arg, mdl)
        except ValueError as e:
            print(f"계획하지 않음: {e}")
            return 1
        inp = _read_json(run_dir / "texts.json")["입력"]
        print(f"P3 계획 고정: 핵심 {', '.join(inp['핵심'])}, 최저선 {', '.join(inp['최저선']) or '없음'}, "
              f"사실 {len(inp['사실'])}, 사례 {len(inp['사례'])}, 모델 {', '.join(plan['모델'])} → 총 호출 {plan['실행 수']}회")
        return 0
    if cmd == "p3":
        rest = argv[2:]
        fb = int(rest[rest.index("--feedback") + 1]) if "--feedback" in rest else None
        r = aggregate_p3(run_dir)
        print(f"도달 가능성 (P3: {r['결과']} — 판정 모델 {len(r['모델'])}개, 실행 실패 {r['실행 실패']})")
        for k, x in r["재료"].items():
            fs = ", ".join(f"{f}(바꿀 수 {c})" for f, c in x["사실"].items()) or "-"
            print(f"  {k} \"{r['핵심 기준 원문'][k]}\": 재료 {x['답'] or '판정 갈림'} ({x['확신']}, {x['표']}) — {fs}")
        for k, x in r["걸림"].items():
            print(f"  최저선 {k}: {x['답'] or '판정 갈림'} ({x['확신']}) {', '.join(x['사실']) or ''}")
        for g in r["격차"]:
            print(f"  격차 {' / '.join(g['요소'])} — 사례 {', '.join(g['사례'])}, 모델 {g['모델 수']}개 ({g['확신']}), "
                  f"메울 수 {g['메울 수']}")
        if r["Q1 결과"] is None:
            # v0.5.2: Q1을 미룬 프로젝트 — 판정 모델 수·Q1 호출 수를 몰라 비용을 낼 수 없다 (결과는 그대로 유효)
            print("  비용: 계산 안 함 — Q1 결과 없음 (Q1을 미뤘으면 Q1 뒤 `p3 <실행 폴더> --feedback N`으로 다시 본다)")
            proj = None
        else:
            root = Path(r["Q1 결과"]).resolve()
            proj = next((p for p in root.parents if (p / "design" / "BRIEF.md").is_file()), None)
        if proj is not None:
            c = p3_cost(proj, r["Q1 결과"], list(r["핵심 기준 원문"]), fb)
            tail = f" → 합계 {c['합계']}회" if "합계" in c else " (N = 예상 피드백 횟수, 사용자가 정함: --feedback N)"
            print(f"  비용: 판정 호출 고정 {c['고정']} (Q1 {c['Q1']} + 최종 순위 {c['최종 순위']} + 전체 판정 {c['전체 판정']})"
                  f" + N × {c['피드백 1회']}{tail} — {c['가정']}")
        if r["결과"] != "도달 가능":
            print("  → 사용자 결정: 재료를 만든다 / 목표·기준을 바꾼다 / 그대로 간다 / 그만둔다 (AA1)")
        return 0
    if cmd == "burden":
        r = burden_report(run_dir)
        print(f"부담 (7단계): 원장 시작 {r['원장 시작']} → 방향 승인 {r['방향 승인'] or '아직'}"
              f" ({r['방향 승인까지 (분)'] if r['방향 승인까지 (분)'] is not None else '-'}분)")
        print(f"  실제 작업 (추정): 첫 방향 승인까지 {r['첫 방향 승인까지 실제 작업 (분, 추정)'] or '-'}분, "
              f"전체 {r['전체 실제 작업 (분, 추정)']}분 — {r['작업 시간 추정']}")
        print(f"  판정 호출 {r['판정 호출 합계']}회, {r['판정 시간 합계 (초)']}초 (실행 {len(r['판정 실행'])}개), "
              f"에이전트 기록 {r['에이전트 기록']}건")
        for name, x in r["단계별"].items():
            print(f"  [{name}] 판정 호출 {x['호출']}회, {x['초']}초")
        for x in r["판정 실행"]:
            print(f"  - {x['폴더']} [{x['종류']}] 호출 {x['호출']} / 계획 {x['계획 실행 수']}, {x['초']}초, 실행 실패 {x['실행 실패']}")
        print(f"  카드 막힘 {len(r['카드 막힘'])}회 — 잘못 막힘인지 사용자가 표시:")
        for n, x in enumerate(r["카드 막힘"], 1):
            print(f"  {n}. {x['ts']} {x['card']} ({x['via']}): " + " / ".join(x["문제"])[:300])
        print(f"→ {run_dir / 'design' / 'results' / 'burden.json'}")
        return 0
    if cmd == "p2-confirm":
        places, response = {}, None
        rest = argv[2:]
        i = 0
        while i < len(rest):
            if rest[i] == "--response" and i + 1 < len(rest):
                response, i = rest[i + 1], i + 2
                continue
            k, _, v = rest[i].partition("=")
            places[k] = v
            i += 1
        try:
            rec = confirm_p2_roles(run_dir, places, response)
        except ValueError as e:
            print(f"기록하지 않음: {e}")
            return 1
        print("정의서 역할 칸에 사용자 확정 기록: " + ", ".join(f"{k} → 판단 분류: {v}" for k, v in rec["자리"].items()))
        return 0
    if cmd == "p1-plan":
        if len(argv) < 3:
            print("p1-plan <실행 폴더> <프로젝트> [Q1 result.json] [--models a,b]", file=sys.stderr)
            return 2
        q1_arg, mdl = _opinion_cli_args(argv[3:])
        try:
            plan = make_p1_plan(run_dir, Path(argv[2]), q1_arg, mdl)
        except ValueError as e:
            print(f"계획하지 않음: {e}")
            return 1
        print(f"P1 계획 고정: 모델 {', '.join(plan['모델'])} → 총 호출 {plan['실행 수']}회")
        return 0
    if cmd == "p1":
        r = aggregate_p1(run_dir)
        print(f"P1 판정: {r['결과']} — 판정 모델 {len(r['모델'])}개 (실행 실패 {r['실행 실패']})")
        for gid, el in r["요소"].items():
            place = el["자리"] or "판정 갈림"
            crit = _place_crit(place)
            name = f" \"{r['정의서 기준'][crit]}\"" if crit else ""
            print(f"  {gid} {r['요소 글'][gid]} → {place}{name} ({el['확신']}, {el['표']})")
        for k in r["빠진 최고선"]:
            print(f"  ⚠ 빠진 최고선: {k} \"{r['정의서 기준'][k]}\"")
        print(f"  충분한가: {r['충분']['답'] or '판정 갈림'} ({r['충분']['확신']}, {r['충분']['표']})")
        for f in r["고칠 것"]:
            print(f"  고칠 것: {f}")
        print(f"→ {run_dir / 'result.json'}")
        return 0
    if cmd in ("q4-plan", "final-plan", "feedback-plan"):
        if len(argv) < 3:
            print(f"{cmd} <실행 폴더> <프로젝트>" + (" [--target ours|ID] [--model m]" if cmd == "feedback-plan" else ""),
                  file=sys.stderr)
            return 2
        rest = argv[3:]
        opt = {rest[i][2:]: rest[i + 1] for i in range(0, len(rest) - 1, 2) if rest[i].startswith("--")}
        try:
            if cmd == "q4-plan":
                plan = make_q4_plan(run_dir, Path(argv[2]))
                rec = _read_json(run_dir / "q4-plan.json")
                print(f"Q4 계획 고정: 핵심 기준 {', '.join(rec['핵심 기준'])}, 통과 기준 비교 대상 {len(rec['통과 기준 비교 대상'])}"
                      f" (진단 {len(rec['진단 비교 대상'])}), 모델 {', '.join(rec['모델'])}, 피드백 N={rec['피드백 횟수']['ours']}"
                      f" → 총 호출 {plan['실행 수']}회, 허용 동점 {rec['허용 동점']}")
            elif cmd == "final-plan":
                plan = make_final_plan(run_dir, Path(argv[2]))
                print(f"완료 전체 판정 계획 고정: 모델 {', '.join(plan['모델'])} → 총 호출 {plan['실행 수']}회")
            else:
                plan = make_feedback_plan(run_dir, Path(argv[2]), target=opt.get("target", "ours"), model=opt.get("model"))
                print(f"피드백 판정 계획 고정: 대상 {plan['대상']}, 모델 {plan['모델'][0]} → 총 호출 1회")
        except ValueError as e:
            print(f"계획하지 않음: {e}")
            return 1
        return 0
    if cmd == "config-check":
        r = check_config(run_dir, run="--run" in argv)
        r["시각"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write_json(run_dir / "design" / "results" / "config-check.json", r)
        if r["문제"]:
            print(f"L6 실패 — 판정 설정({r['설정']}) 문제 {len(r['문제'])}건:")
            for x in r["문제"]:
                print(f"- {x}")
            return 1
        print(f"L6 통과 — {r['설정']}, 필요한 비교 대상 {r['필요한 비교 대상 수']}개, 허용 동점 {r['허용 동점']}")
        return 0
    if cmd in ("verify-check", "broken-check",
                                          "config-check", "q4-plan", "final-plan", "feedback-plan", "p1-plan", "p1",
                                          "p2-roles-plan", "p2-roles", "p2-confirm",
                                          "p2-core-order", "p2-core-plan", "p2-core", "p3-plan", "p3", "burden"):
        rest = argv[2:]
        opt = {rest[i][2:]: rest[i + 1] for i in range(0, len(rest) - 1, 2) if rest[i].startswith("--")}
        if cmd == "verify-check":
            r, tag = check_verify_code(run_dir), "L2"
        else:
            r, tag = check_broken_inputs(run_dir, opt.get("ext", ".md"), opt.get("comparator")), "L3"
        r["시각"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write_json(run_dir / "design" / "results" / f"{cmd}.json", r)
        if r["문제"]:
            print(f"{tag} 실패 — 문제 {len(r['문제'])}건:")
            for x in r["문제"]:
                print(f"- {x}")
            return 1
        print(f"{tag} 통과 — 코드로 재는 ID {', '.join(r['코드로 재는 ID']) or '없음'}")
        for name, ids in r.get("망가진 입력에서 통과한 ID", {}).items():
            if ids:
                print(f"  '{name}'에서 통과한 ID (엄격성은 착수 직전 비평이 본다): {', '.join(ids)}")
        return 0
    if cmd == "weaknesses":
        if len(argv) < 3:
            print("weaknesses <프로젝트> <전체 판정 폴더…>", file=sys.stderr)
            return 2
        r = update_ledger(run_dir, [Path(a) for a in argv[2:]])
        for t, x in r["대상별"].items():
            print(f"약점 장부 ({'우리 결과물' if t == OURS else '비교 원고 ' + t}): 새 약점 {x['새 약점']}, "
                  f"다시 나옴 {x['다시 나옴']}, 건너뜀 {len(x['건너뜀'])}, 전체 {x['행 수']}행 → {x['장부']}"
                  + ("" if t == OURS else " — 그 작성자에게만 전달, 메인은 열지 않는다 (AH7)"))
        return 0
    if cmd == "ledger-split":
        r = split_ledger(run_dir)
        if not r["대상별"]:
            print("나눌 것 없음 — 우리 장부에 비교 원고 판정이 없다")
            return 0
        print(f"약점 장부를 대상별로 나눔 (AH7 이전용) — 옛 장부: {r['옛 장부']}")
        for t, ids in r["비교 원고로 옮긴 행"].items():
            x = r["대상별"][t]
            print(f"- 비교 원고 {t}: 옛 행 {', '.join(ids)} → {x['장부']} ({x['행 수']}행, 그 작성자에게만 — 메인은 열지 않는다)")
        print("- 우리 장부: 옛 W-ID·오른쪽 칸 그대로 (고정표 design/weaknesses-ids.json)")
        if r["오른쪽 칸 없는 우리 행"]:
            print(f"- 오른쪽 칸을 다시 정할 우리 행: {', '.join(r['오른쪽 칸 없는 우리 행'])}")
        if r["다시 나옴 표시 지움"]:
            print(f"- 비교 원고 판정 때문에 붙었던 '다시 나옴' 표시를 지운 행: {', '.join(r['다시 나옴 표시 지움'])}")
        print("→ GATE-LOG에 기록하고 `judge.py ledger-check`로 확인")
        return 0
    if cmd == "ledger-check":
        r = check_ledger(run_dir, done="--done" in argv)
        if r["문제"]:
            print(f"L9 실패 — 약점 장부 문제 {len(r['문제'])}건" + (" (완료 카드를 열지 않는다)" if "--done" in argv else "") + ":")
            for x in r["문제"]:
                print(f"- {x}")
            return 1
        print(f"L9 통과 — {r['행 수']}행" + (f", 사용자 결정 대기 {', '.join(r['사용자 결정 대기'])}" if r["사용자 결정 대기"] else ""))
        return 0
    if cmd == "criteria-check":
        r = check_criteria(run_dir, argv[2] if len(argv) > 2 else None)
        r["시각"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        r["BRIEF 해시"] = _sha((run_dir / "design" / "BRIEF.md").read_text(encoding="utf-8"))
        _write_json(run_dir / "design" / "agents" / "criteria-check.json", r)
        if r["문제"]:
            print(f"L8 실패 — 성공 기준 표 문제 {len(r['문제'])}건 (방향 카드를 열지 않는다):")
            for x in r["문제"]:
                print(f"- {x}")
            return 1
        print(f"L8 통과 — {r['적용']}, 핵심 기준 {', '.join(r['핵심 기준']) or '없음'}")
        return 0
    if cmd == "sentences":
        for n, t in numbered_sentences(run_dir.read_text(encoding="utf-8")):
            print(f"{n}: {t}")
        return 0
    if cmd == "samples-check":
        if len(argv) < 3:
            print("samples-check <프로젝트> <samples.json>", file=sys.stderr)
            return 2
        return _samples_cli(run_dir, Path(argv[2]))
    if cmd == "spec-check":
        return _spec_check_cli(run_dir, argv[2] if len(argv) > 2 else None)
    if cmd == "plan":
        if len(argv) < 3:
            print("plan <실행 폴더> <계획 입력.json>", file=sys.stderr)
            return 2
        spec = _read_json(argv[2])
        plan = make_plan(run_dir, spec["정의서"], spec["후보"], spec["비교"], spec["모델"],
                         personal=spec.get("개인 정보"))
        print(f"계획 고정: {run_dir / 'plan.json'} — 총 호출 {plan['실행 수']}회 (재시도 최대 {plan['실행 수']}회 추가)")
        inp = _read_json(run_dir / "input.json")
        for w in inp["경고"]:
            print(f"경고: {w}")
        for cid, info in inp["후보"].items():
            sus = info["흔적 의심"]
            if sus:
                print(f"흔적 의심 (지우지 않음, 정당한 내용일 수 있음): 후보 {cid} {len(sus)}줄 — 전체는 input.json")
                for x in sus[:3]:
                    print(f"  {x['줄']}줄 '{x['표시']}' — {x['글'][:60]}")
        return 0
    if cmd == "full-plan":
        if len(argv) < 3:
            print("full-plan <실행 폴더> <계획 입력.json>", file=sys.stderr)
            return 2
        spec = _read_json(argv[2])
        plan = make_full_plan(run_dir, spec["정의서"], spec["결과물"], spec.get("동반 자료", {}), spec["모델"],
                              mode=spec.get("모드", "완료"), personal=spec.get("개인 정보"))
        print(f"전체 판정 계획 고정 ({plan['모드']}): 총 호출 {plan['실행 수']}회 → {run_dir / 'plan.json'}")
        for w in _read_json(run_dir / "input.json")["경고"]:
            print(f"경고: {w}")
        return 0
    if cmd == "p4-test-plan":
        if len(argv) < 4:
            print("p4-test-plan <시험 폴더> <Q1 실행 폴더> <Q1 result.json>", file=sys.stderr)
            return 2
        m = make_detection_plan(run_dir, argv[2], argv[3])
        n = (len(m["검출"]) + len(m["오탐"])) * len(m["모델"])
        print(f"약점 시험 계획: 검출 표본 {len(m['검출'])}, 오탐 표본 {len(m['오탐'])}, 모델 {len(m['모델'])} → 총 호출 {n}회")
        return 0
    if cmd == "p4-test-run":
        print(json.dumps(execute_detection(run_dir), ensure_ascii=False))
        return 0
    if cmd == "p4-test":
        r = aggregate_detection(run_dir)
        print(f"{r['요약']} → {run_dir / 'result.json'}")
        return 0
    if cmd == "p4":
        r = aggregate_p4(run_dir)
        sure = sum(1 for g in r["약점"] if g["확신"] == "확정")
        print(f"약점 {len(r['약점'])}개 (확정 {sure}, 낮음 {len(r['약점']) - sure}), 무효 {len(r['무효 약점'])}개, "
              f"실행 실패 {r['실행'][FAILED]} → {run_dir / 'result.json'}")
        return 0
    if cmd == "run":
        choice = argv[argv.index("--pilot-choice") + 1] if "--pilot-choice" in argv[:-1] else None
        try:
            s = execute(run_dir, retry_failed="--retry-failed" in argv, pilot_choice=choice)
        except ValueError as e:
            print(f"실행하지 않음: {e}")
            return 1
        print(json.dumps(s, ensure_ascii=False))
        return 0
    if cmd == "q1-pilot":
        r = run_pilot(run_dir)
        print(f"Q1 시운전: {r['판정']} — 실행 {r['실행 수']}회, 고정 모델 "
              f"{', '.join(f'{k}={v}' for k, v in r['모델 ID'].items()) or '없음'} ({r['성격']})")
        for x in r["멈춤 이유"]:
            print(f"- 멈춤: {x}")
        for x in r["주의"]:
            print(f"- 주의: {x}")
        if r["판정"] == "멈춤":
            print(f"전체 Q1은 돌지 않는다 — 설정을 고쳐 새 Q1 계획으로, 또는 사용자 선택: run {run_dir} --pilot-choice \"<사용자 응답 원문>\"")
            return 1
        return 0
    if cmd == "q1":
        if len(argv) < 3:
            print("q1 <실행 폴더> <프로젝트> [기준 ID,기준 ID…]", file=sys.stderr)
            return 2
        crit = argv[3].split(",") if len(argv) > 3 else None
        r = aggregate_q1(run_dir, brief_alpha(argv[2]), criteria=crit)
        print(f"Q1 신뢰 상태: {r['신뢰 상태']} — 쓸 모델: {', '.join(r['쓸 모델']) or '없음'}"
              f" — 민감 시험 불가: {', '.join(r['민감 시험 불가']) or '없음'} → {run_dir / 'result.json'}")
        return 0
    if cmd == "q4":
        if len(argv) < 4:
            print("q4 <실행 폴더> <프로젝트> <Q1 result.json>", file=sys.stderr)
            return 2
        r = aggregate_q4(run_dir, brief_alpha(argv[2]), argv[3])
        print(f"A1: {r['A1']['상태']} — {r['A1']['표시']} → {run_dir / 'result.json'}")
        return 0
    pairs = collect(run_dir)
    counts = {}
    for p in pairs:
        key = p["결론"] if p["결론"] in (EQUAL, MISMATCH, FAILED, "미실행") else "한쪽 선택"
        counts[key] = counts.get(key, 0) + 1
    print(f"쌍 결과 {len(pairs)}개 → {run_dir / 'pairs.json'} — {json.dumps(counts, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv[1:]))

"""공용 판정 도구 bin/judge.py — 동등화 (v0.4.0, 입력 §3-1, 규칙 eq-1).

후보끼리 형식 차이를 없애되 내용은 한 글자도 고치지 않는다.
- 형식: 유니코드 NFC, 줄바꿈 \\n, BOM 제거, 줄 끝 공백, 빈 줄 3개 이상 → 2개
- 흔적(내용이 아닌 것만 지움): 앞머리 메타데이터, HTML 주석, 마크다운 기호(머리말 #, 강조, 코드, 링크, 인용 >, 구분선),
  제목 줄의 버전 표시
- 본문의 흔적 의심(버전·초안·AI 문구)은 지우지 않고 보고만 한다 (본문을 지우면 내용이 바뀐다)
- 개인 정보: 주어진 값을 모든 후보에서 같은 자리표시로 (긴 값 먼저), 남으면 오류
- 분량: 원본·동등화 뒤 분량을 기록
실행: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import random
import tempfile
import unicodedata
import unittest
from pathlib import Path

from test_guards import ROOT
from test_guards import tearDownModule  # noqa: F401

_spec = importlib.util.spec_from_file_location("judge", ROOT / "bin" / "judge.py")
judge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge)


def eq(text, personal=None):
    return judge.equalize(text, personal or {})


class Format(unittest.TestCase):
    def test_nfc(self):
        nfd = unicodedata.normalize("NFD", "연구실 적합성")
        self.assertNotEqual(nfd, "연구실 적합성")
        self.assertEqual(eq(nfd)[0], "연구실 적합성")

    def test_newlines_bom_trailing_spaces(self):
        self.assertEqual(eq("﻿첫 줄  \r\n둘째 줄\t\r\n")[0], "첫 줄\n둘째 줄")

    def test_blank_lines_collapsed(self):
        self.assertEqual(eq("가\n\n\n\n나")[0], "가\n\n나")

    def test_content_kept_exactly(self):
        body = "저는 장비을 설계했읍니다. 분량이 넘치는 문장도 그대로 둡니다 — 오탈자 포함, 3 * 4 = 12."
        self.assertEqual(eq(body)[0], body)

    def test_list_markers_and_tables_kept(self):
        body = "- 첫째\n- 둘째\n1. 하나\n| 가 | 나 |\n|---|---|\n| 1 | 2 |"
        self.assertEqual(eq(body)[0], body)


class Traces(unittest.TestCase):
    def test_front_matter_and_comments(self):
        t = "---\ntitle: 초안\nauthor: x\n---\n본문 <!-- 메모: 고칠 것 -->입니다.\n<!--\n여러 줄\n-->\n끝"
        out, rep = eq(t)
        self.assertEqual(out, "본문 입니다.\n\n끝")
        self.assertEqual(rep["지운 것"]["앞머리 메타데이터"], 1)
        self.assertEqual(rep["지운 것"]["주석"], 2)

    def test_markdown_symbols(self):
        t = ("# 자기소개서\n## 지원 동기\n**굵게** 쓴 말과 __밑줄__ 말, *기울임* 말.\n"
             "`코드` 와 [연구실 누리집](https://lab.example) 링크.\n> 인용한 문장\n\n---\n```\n블록 안\n```")
        out, _ = eq(t)
        self.assertEqual(out, "자기소개서\n지원 동기\n굵게 쓴 말과 밑줄 말, 기울임 말.\n"
                              "코드 와 연구실 누리집 링크.\n인용한 문장\n\n블록 안")

    def test_heading_version_marks_removed(self):
        out, rep = eq("# 자기소개서 v3 (최종본)\n본문")
        self.assertEqual(out, "자기소개서\n본문")
        self.assertEqual(rep["지운 것"]["제목 줄 버전 표시"], 1)

    def test_body_suspects_reported_not_removed(self):
        t = "본문 초안입니다.\nPython v3를 썼습니다.\nAI 반도체에 관심이 있습니다.\n평범한 줄"
        out, rep = eq(t)
        self.assertEqual(out, t)
        lines = [s["줄"] for s in rep["흔적 의심"]]
        self.assertEqual(lines, [1, 2, 3])

    def test_same_content_different_format_becomes_identical(self):
        a = "# 지원서 v2\n\n**저는** 장비를 설계했습니다.\r\n\n\n\n- 경험: 지도 배치\n"
        b = "지원서\n\n저는 장비를 설계했습니다.\n\n- 경험: 지도 배치"
        self.assertEqual(eq(a)[0], eq(b)[0])

    def test_ai_words_case_sensitive(self):
        _, rep = eq("Mail 서버를 썼습니다.\nai를 붙인 낱말 없음\nDraft 표시")
        self.assertEqual([s["줄"] for s in rep["흔적 의심"]], [3])

    def test_idempotent(self):
        t = "# 제목 v2\n**굵게** [링크](u) `x`\n\n\n\n> 인용"
        once = eq(t)[0]
        self.assertEqual(eq(once)[0], once)


class Personal(unittest.TestCase):
    def test_replaced_longest_first(self):
        out, rep = eq("홍길동입니다. 홍길 선배와 함께. 학번 00001234.",
                      {"홍길": "[이름]", "홍길동": "[지원자]", "00001234": "[학번]"})
        self.assertEqual(out, "[지원자]입니다. [이름] 선배와 함께. 학번 [학번].")
        self.assertEqual(rep["개인 정보"], {"홍길동": 1, "홍길": 1, "00001234": 1})

    def test_placeholder_must_be_bracketed(self):
        with self.assertRaises(ValueError):
            eq("홍길동", {"홍길동": "김철수"})
        with self.assertRaises(ValueError):
            eq("홍길동", {"": "[지원자]"})

    def test_nfd_value_matches(self):
        name = unicodedata.normalize("NFD", "홍길동")
        self.assertEqual(eq("홍길동입니다", {name: "[지원자]"})[0], "[지원자]입니다")


class PlanIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="je-"))
        self.spec = self.tmp / "arbiter.md"
        self.spec.write_text("# 정의서\n", encoding="utf-8")

    def write(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def plan(self, cands, personal=None, name="r"):
        items = [{"질문": "선호", "후보": ["ours", "c1"]}]
        return judge.make_plan(self.tmp / name, self.spec, cands, items, ["haiku"],
                               rng=random.Random(1), personal=personal)

    def test_texts_are_equalized_and_recorded(self):
        cands = {"ours": self.write("ours.md", "# 자소서 v2\n**홍길동**입니다. 초안 문장.\n"),
                 "c1": self.write("c1.txt", "자소서\n김철수입니다.\n")}
        self.plan(cands, personal={"홍길동": "[지원자]", "김철수": "[지원자]"})
        texts = json.loads((self.tmp / "r" / "texts.json").read_text(encoding="utf-8"))
        self.assertEqual(texts["후보"]["ours"], "자소서\n[지원자]입니다. 초안 문장.")
        self.assertEqual(texts["후보"]["c1"], "자소서\n[지원자]입니다.")
        inp = json.loads((self.tmp / "r" / "input.json").read_text(encoding="utf-8"))
        self.assertEqual(inp["동등화"], judge.EQUALIZE_VERSION)
        o = inp["후보"]["ours"]
        self.assertEqual(o["분량"], len("자소서\n[지원자]입니다. 초안 문장."))
        self.assertEqual(o["원본 분량"], len("# 자소서 v2\n**홍길동**입니다. 초안 문장.\n"))
        self.assertEqual(len(o["원본 해시"]), 64)
        self.assertEqual(o["흔적 의심"][0]["줄"], 2)
        self.assertEqual(inp["개인 정보 자리표시"], {"홍길동": "[지원자]", "김철수": "[지원자]"})

    def test_unused_personal_value_is_warned(self):
        cands = {"ours": self.write("ours.md", "가"), "c1": self.write("c1.md", "나")}
        self.plan(cands, personal={"없는이름": "[지원자]"})
        inp = json.loads((self.tmp / "r" / "input.json").read_text(encoding="utf-8"))
        self.assertEqual(inp["경고"], ["개인 정보 값 '없는이름'이 어느 후보에도 없음"])

    def test_unsupported_format_refused(self):
        for ext in (".pdf", ".docx", ".hwp"):
            cands = {"ours": self.write("ours" + ext, "x"), "c1": self.write("c1.md", "y")}
            with self.assertRaises(ValueError, msg=ext):
                self.plan(cands, name="u" + ext[1:])

    def test_quote_checked_against_equalized_text(self):
        # 판정자가 보는 것은 동등화된 글 — 인용 대조도 그 글로 (마크다운 기호 없이 인용해도 맞음)
        cands = {"ours": self.write("ours.md", "**저는** 장비를 설계했습니다."), "c1": self.write("c1.md", "y")}
        self.plan(cands)
        texts = json.loads((self.tmp / "r" / "texts.json").read_text(encoding="utf-8"))
        self.assertTrue(judge.quote_ok("저는 장비를", texts["후보"]["ours"]))


if __name__ == "__main__":
    unittest.main()

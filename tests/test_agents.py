"""에이전트 정의 형식 검사 (v0.4.0).

- 모든 agents/*.md 에 name·description·tools·model 머리말이 있다
- 판정자 설계자는 쓰기 도구가 Write 하나이고 Bash가 없다 (정의서만 쓰고 시험·실행은 하지 않음)
- 읽기 전용 에이전트(researcher, design-critic)에는 쓰기 도구가 없다
- design-critic에 v0.3.0 도출 비평 모드가 남아 있지 않다 (정합 점검 B2)
"""
import re
import unittest
from pathlib import Path

AGENTS = Path(__file__).resolve().parent.parent / "agents"


def front(path):
    m = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
    assert m, path
    return dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)


def tools(path):
    return {t.strip() for t in front(path)["tools"].split(",")}


class AgentDefinitions(unittest.TestCase):
    def test_frontmatter(self):
        files = sorted(AGENTS.glob("*.md"))
        self.assertEqual({f.stem for f in files}, {"arbiter-designer", "design-critic", "grader", "researcher"})
        for f in files:
            fm = front(f)
            for k in ("name", "description", "tools", "model"):
                self.assertTrue(fm.get(k, "").strip(), (f.name, k))
            self.assertEqual(fm["name"].strip(), f.stem)

    def test_arbiter_designer_cannot_run_or_edit(self):
        t = tools(AGENTS / "arbiter-designer.md")
        self.assertIn("Write", t)
        self.assertFalse(t & {"Bash", "Edit", "WebSearch", "WebFetch"})

    def test_read_only_agents(self):
        for name in ("researcher", "design-critic"):
            self.assertFalse(tools(AGENTS / f"{name}.md") & {"Write", "Edit", "Bash"}, name)

    def test_critic_has_no_derivation_mode(self):
        text = (AGENTS / "design-critic.md").read_text(encoding="utf-8")
        self.assertNotIn("도출 비평 모드", text)
        self.assertIn("조사 검증 모드", text)

    def test_researcher_has_fixed_question_set(self):
        text = (AGENTS / "researcher.md").read_text(encoding="utf-8")
        for qid in ("A1", "A2", "B1", "B2", "B3", "C1", "C2", "D1", "E1", "F1", "F2", "F3", "F4", "G1"):
            self.assertRegex(text, rf"\| {qid} \|", qid)


if __name__ == "__main__":
    unittest.main()

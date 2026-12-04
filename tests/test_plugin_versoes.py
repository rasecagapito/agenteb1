import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


class TestPluginVersoes(unittest.TestCase):
    def test_versoes_iguais(self):
        v = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
        plugin = json.loads((RAIZ / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        mkt = json.loads((RAIZ / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(v, plugin["version"])
        self.assertEqual(v, mkt["plugins"][0]["version"])

    def test_skills_com_frontmatter(self):
        skills = sorted((RAIZ / "skills").glob("*/SKILL.md"))
        self.assertTrue(skills)
        for f in skills:
            txt = f.read_text(encoding="utf-8")
            m = re.match(r"---\r?\n(.*?)\r?\n---", txt, re.S)
            self.assertIsNotNone(m, str(f))
            fm = m.group(1)
            self.assertRegex(fm, r"(?m)^name:\s*\S", str(f))
            self.assertRegex(fm, r"(?m)^description:\s*\S", str(f))


if __name__ == "__main__":
    unittest.main()

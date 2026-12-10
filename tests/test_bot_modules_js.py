"""Tests for the discord.js module templates."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import bot_modules


class JsFilesTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_js_build_creates_modules_and_loader(self):
        files = bot_modules.build_files(["moderation", "welcome", "tickets"],
                                        "Hello {member}", "Support",
                                        language="js")
        self.assertIn("modules/moderation.js", files)
        self.assertIn("modules/welcome.js", files)
        self.assertIn("modules/tickets.js", files)
        self.assertIn("modules/index.js", files)
        self.assertIn("modules/README.txt", files)

    def test_python_is_still_the_default(self):
        files = bot_modules.build_files(["moderation"])
        self.assertIn("cogs/moderation.py", files)

    def test_js_files_start_with_js_comment(self):
        files = bot_modules.build_files(["welcome"], language="js")
        code = files["modules/welcome.js"]
        self.assertTrue(code.lstrip().startswith("//"))
        self.assertNotIn("\n# ", code)

    def test_welcome_text_and_ticket_title_are_embedded(self):
        files = bot_modules.build_files(["welcome", "tickets"],
                                        'Ahoj "nový" člen', "Podpora",
                                        language="js")
        self.assertIn("Ahoj", files["modules/welcome.js"])
        self.assertIn("Podpora", files["modules/tickets.js"])

    def test_js_uses_slash_commands(self):
        files = bot_modules.build_files(["moderation", "tickets"], language="js")
        self.assertIn("SlashCommandBuilder", files["modules/moderation.js"])
        self.assertIn("SlashCommandBuilder", files["modules/tickets.js"])

    def test_bot_language_detection(self):
        (self.root / "index.js").write_text("// bot\n", encoding="utf-8")
        self.assertEqual(bot_modules.bot_language(str(self.root)), "js")
        (self.root / "index.js").unlink()
        (self.root / "bot.py").write_text("print(1)\n", encoding="utf-8")
        self.assertEqual(bot_modules.bot_language(str(self.root)), "py")


if __name__ == "__main__":
    unittest.main()

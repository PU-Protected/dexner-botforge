"""Testy generátora SBOM."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_sbom():
    path = ROOT / "tools" / "sbom.py"
    spec = importlib.util.spec_from_file_location("sbom_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SbomTest(unittest.TestCase):
    def setUp(self):
        self.sbom = load_sbom()
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _requirements(self, text):
        path = self.dir / "requirements.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def test_parse_pinned_and_comments(self):
        path = self._requirements(
            "# komentar\n"
            "requests==2.34.2\n"
            "customtkinter==6.0.0  # inline\n"
            "\n"
            "-r other.txt\n"
            "pystray==0.19.5\n")
        rows = self.sbom.parse_requirements(path)
        names = [row["name"] for row in rows]
        self.assertEqual(names, ["requests", "customtkinter", "pystray"])
        self.assertTrue(all(row["version"] for row in rows))

    def test_build_has_cyclonedx_shape(self):
        rows = [{"name": "requests", "version": "2.34.2",
                 "specifier": "==2.34.2"}]
        document = self.sbom.build(rows, version="v1.5.2")
        self.assertEqual(document["bomFormat"], "CycloneDX")
        self.assertEqual(document["specVersion"], "1.5")
        self.assertTrue(document["serialNumber"].startswith("urn:uuid:"))
        self.assertEqual(document["metadata"]["component"]["version"], "1.5.2")
        component = document["components"][0]
        self.assertEqual(component["purl"], "pkg:pypi/requests@2.34.2")
        self.assertEqual(component["bom-ref"], component["purl"])

    def test_main_writes_file(self):
        requirements = self._requirements("requests==2.34.2\n")
        output = self.dir / "out" / "sbom.json"
        code = self.sbom.main(["--requirements", str(requirements),
                               "--output", str(output)])
        self.assertEqual(code, 0)
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(len(data["components"]), 1)

    def test_main_fails_without_requirements(self):
        code = self.sbom.main(["--requirements", str(self.dir / "missing.txt"),
                               "--output", str(self.dir / "sbom.json")])
        self.assertEqual(code, 1)

    def test_real_requirements_file_parses(self):
        rows = self.sbom.parse_requirements(ROOT / "requirements.txt")
        self.assertTrue(rows)
        self.assertTrue(any(row["name"] == "pystray" for row in rows))


if __name__ == "__main__":
    unittest.main()

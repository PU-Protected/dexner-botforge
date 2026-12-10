"""Testy autostartu (fake winreg - do registra sa nič nezapisuje)."""

import unittest

import autostart


class FakeKey:
    def __init__(self, registry, name):
        self.registry = registry
        self.name = name

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    def OpenKey(self, root, path, reserved=0, access=0):
        if path not in self.values:
            raise FileNotFoundError(path)
        return FakeKey(self, path)

    def CreateKey(self, root, path):
        self.values.setdefault(path, {})
        return FakeKey(self, path)

    def QueryValueEx(self, key, name):
        try:
            return self.values[key.name][name], self.REG_SZ
        except KeyError:
            raise FileNotFoundError(name)

    def SetValueEx(self, key, name, reserved, kind, value):
        self.values[key.name][name] = value

    def DeleteValue(self, key, name):
        try:
            del self.values[key.name][name]
        except KeyError:
            raise FileNotFoundError(name)


class AutostartTest(unittest.TestCase):
    def setUp(self):
        self.registry = FakeWinreg()

    def test_disabled_by_default(self):
        self.assertFalse(autostart.is_enabled(self.registry))
        self.assertEqual(autostart.current_value(self.registry), "")

    def test_enable_then_disable(self):
        ok, _message = autostart.enable(self.registry)
        self.assertTrue(ok)
        self.assertTrue(autostart.is_enabled(self.registry))
        value = autostart.current_value(self.registry)
        self.assertTrue(value)
        self.assertIn("python", value.lower())

        ok, _message = autostart.disable(self.registry)
        self.assertTrue(ok)
        self.assertFalse(autostart.is_enabled(self.registry))

    def test_disable_when_missing_is_fine(self):
        ok, _message = autostart.disable(self.registry)
        self.assertTrue(ok)

    def test_set_enabled_switches(self):
        autostart.set_enabled(True, self.registry)
        self.assertTrue(autostart.is_enabled(self.registry))
        autostart.set_enabled(False, self.registry)
        self.assertFalse(autostart.is_enabled(self.registry))

    def test_command_is_quoted(self):
        command = autostart.command()
        self.assertTrue(command.startswith('"'))
        self.assertGreaterEqual(command.count('"'), 2)

    def test_points_elsewhere_detects_old_path(self):
        self.registry.values[autostart.RUN_KEY] = {
            autostart.VALUE_NAME: '"C:/old/DexnerBotForge.exe"'}
        self.assertTrue(autostart.points_elsewhere(self.registry))
        autostart.enable(self.registry)
        self.assertFalse(autostart.points_elsewhere(self.registry))


if __name__ == "__main__":
    unittest.main()

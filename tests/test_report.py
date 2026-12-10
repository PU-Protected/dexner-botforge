"""Testy "Nahlásiť problém" (bez siete a bez zápisu do AppData)."""

import unittest

import report


class ReportTest(unittest.TestCase):
    def test_build_report_contains_context(self):
        subject, body = report.build_report("Bot sa nespustí",
                                            "1. otvor Runner", True)
        self.assertIn("Bot sa nespustí", subject)
        self.assertIn("Bot sa nespustí", body)
        self.assertIn("1. otvor Runner", body)
        self.assertIn("Python", body)
        self.assertIn(report.APP_VERSION, body)
        self.assertIn(report.tr("Priložená"), body)

    def test_build_report_without_diagnostics(self):
        _subject, body = report.build_report("Chyba", "", False)
        self.assertIn(report.tr("Nepriložená"), body)

    def test_empty_description_is_rejected(self):
        with self.assertRaises(ValueError):
            report.build_report("   ")

    def test_submit_creates_ticket_and_attachment(self):
        calls = {}

        class FakeTickets:
            @staticmethod
            def create_ticket(email, subject, body, category=None):
                calls["ticket"] = (email, subject, category)
                return "T1"

            @staticmethod
            def upload_attachment(ticket_id, path):
                calls["upload"] = (ticket_id, str(path))
                return {"name": "bundle.zip", "size": 10, "type": "zip"}

            @staticmethod
            def add_message(ticket_id, email, body, attachments=None):
                calls["message"] = (ticket_id, len(attachments or []))

        class FakeDiagnostics:
            @staticmethod
            def build_bundle(path):
                with open(path, "wb") as handle:
                    handle.write(b"PK")
                return path

        old_tickets, old_diag = report.tickets, report.diagnostics
        report.tickets, report.diagnostics = FakeTickets, FakeDiagnostics
        try:
            result = report.submit("Padá pri štarte", "a@b.sk", "krok 1", True)
        finally:
            report.tickets, report.diagnostics = old_tickets, old_diag

        self.assertEqual(result["ticket"], "T1")
        self.assertTrue(result["attachment"])
        self.assertEqual(calls["ticket"][0], "a@b.sk")
        self.assertEqual(calls["upload"][0], "T1")
        self.assertEqual(calls["message"], ("T1", 1))

    def test_submit_survives_broken_diagnostics(self):
        class FakeTickets:
            @staticmethod
            def create_ticket(email, subject, body, category=None):
                return "T2"

        class BrokenDiagnostics:
            @staticmethod
            def build_bundle(path):
                raise RuntimeError("boom")

        old_tickets, old_diag = report.tickets, report.diagnostics
        report.tickets, report.diagnostics = FakeTickets, BrokenDiagnostics
        try:
            result = report.submit("Chyba", "a@b.sk")
        finally:
            report.tickets, report.diagnostics = old_tickets, old_diag

        self.assertEqual(result["ticket"], "T2")
        self.assertFalse(result["attachment"])


if __name__ == "__main__":
    unittest.main()

# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo.tests.common import TransactionCase


class TestForeignCurrency(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal_model = cls.env["account.journal"]
        cls.sek = cls.env.ref("base.SEK")

    def test_active_currency(self):
        self.sek.active = True
        self.assertEqual(
            self.journal_model._statement_line_import_foreign_currency("SEK"),
            self.sek,
        )

    def test_inactive_currency_is_activated(self):
        self.sek.active = False
        self.assertEqual(
            self.journal_model._statement_line_import_foreign_currency("SEK"),
            self.sek,
        )
        self.assertTrue(self.sek.active)

    def test_unknown_currency(self):
        self.assertFalse(
            self.journal_model._statement_line_import_foreign_currency("ZZZ")
        )

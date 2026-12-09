# Copyright 2022 AGEPoly
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
import base64
import difflib
import pprint
import tempfile

from odoo.tests.common import TransactionCase
from odoo.tools.misc import file_path


class TestParser(TransactionCase):
    """Tests for the mrx parser itself."""

    def setUp(self):
        super().setUp()
        self.parser = self.env["account.statement.import.mrx.parser"]

    def _do_parse_test(self, inputfile, goldenfile):
        testfile = file_path(f"account_statement_import_mrx/test_files/{inputfile}")
        with open(testfile, "rb") as data:
            res = self.parser.parse(data.read())
            with tempfile.NamedTemporaryFile(mode="w+", suffix=".pydata") as temp:
                pprint.pprint(res, temp, width=160)
                goldenfile_res = file_path(
                    f"account_statement_import_mrx/test_files/{goldenfile}"
                )
                with open(goldenfile_res) as golden:
                    temp.seek(0)
                    diff = list(
                        difflib.unified_diff(
                            golden.readlines(), temp.readlines(), golden.name, temp.name
                        )
                    )
                    if len(diff) > 2:
                        self.fail(
                            "actual output doesn't match expected "
                            + "output:\n{}".format("".join(diff))
                        )

    def test_parse(self):
        self._do_parse_test("MRX-v1-5-Sample-CH.xml", "MRX-v1-5-Sample-CH.pydata")


class TestImport(TransactionCase):
    """Tests for a statement with a transaction paid in another currency."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.chf = cls.env.ref("base.CHF")
        cls.chf.active = True
        cls.nok = cls.env.ref("base.NOK")
        with open(
            file_path("account_statement_import_mrx/test_files/MRX-v1-5-Sample-CH.xml"),
            "rb",
        ) as data:
            cls.sample = data.read()
        bank_account = cls.env["res.partner.bank"].create(
            {"acc_number": "241765", "partner_id": cls.env.company.partner_id.id}
        )
        cls.journal = cls.env["account.journal"].create(
            {
                "name": "Card payments",
                "type": "bank",
                "code": "MRX",
                "currency_id": cls.chf.id,
                "bank_account_id": bank_account.id,
            }
        )

    def _import_with_currency(self, currency_code):
        """Import the sample with its first transaction paid in the currency."""
        amount = b'<aTrxOC c="CHF" e="2">50.000000000</aTrxOC>'
        self.assertIn(amount, self.sample)
        data = self.sample.replace(
            amount, b'<aTrxOC c="%s" e="2">500.000000000</aTrxOC>' % currency_code, 1
        )
        self.env["account.statement.import"].create(
            {
                "statement_filename": "MRX-v1-5-Sample-CH.xml",
                "statement_file": base64.b64encode(data),
            }
        ).import_file_button()
        lines = self.env["account.bank.statement.line"].search(
            [("journal_id", "=", self.journal.id)]
        )
        self.assertEqual(len(lines), 25)
        return lines

    def test_inactive_currency(self):
        self.nok.active = False
        lines = self._import_with_currency(b"NOK")
        line = lines.filtered("foreign_currency_id")
        self.assertEqual(len(line), 1)
        self.assertEqual(line.amount, 50.0)
        self.assertEqual(line.foreign_currency_id, self.nok)
        self.assertEqual(line.amount_currency, 500.0)
        self.assertTrue(self.nok.active)

    def test_unknown_currency(self):
        lines = self._import_with_currency(b"ZZZ")
        self.assertFalse(lines.filtered("foreign_currency_id"))
        self.assertFalse(any(lines.mapped("amount_currency")))

from pathlib import Path
import unittest
from xml.etree import ElementTree as ET
from panwos_einvoice import ubl_to_cii, epc_payload

sample = Path("examples/demo.xml").read_bytes()


class Mapping(unittest.TestCase):
    def test_invoice(self):
        doc = ET.fromstring(ubl_to_cii(sample))
        for tag, value in (("DuePayableAmount", "11.90"), ("BilledQuantity", "2"),
                           ("TaxTotalAmount", "1.90"), ("TypeCode", "380")):
            self.assertEqual(doc.findtext(".//{*}" + tag), value)

    def test_credit(self):
        raw = sample.replace(b"Invoice", b"CreditNote").replace(b"CreditNotedQuantity", b"CreditedQuantity").replace(b"380", b"381")
        self.assertIn(b">381<", ubl_to_cii(raw, "EN16931"))

    def test_invalid(self):
        for raw in (b"<x/>", b"<", b"<!DOCTYPE Invoice>"+sample, b" "*2000001,
                    sample.replace(b"InvoiceLine", b"Other"),
                    sample.replace(b"</Invoice>", b"<cac:AllowanceCharge/></Invoice>")):
            with self.subTest(raw_length=len(raw)), self.assertRaises(ValueError):
                ubl_to_cii(raw)

    def test_transfer(self):
        bank = dict(holder="Demo", iban="DE89370400440532013000")
        self.assertIn("EUR11.90", epc_payload(bank, "EUR", "11.90", "Demo"))
        for amount in ("NaN", "0", "1.005", "-1"):
            self.assertFalse(epc_payload(bank, "EUR", amount, "Demo"))
        bank["iban"] = "DE00370400440532013000"
        self.assertFalse(epc_payload(bank, "EUR", "11.90", "Demo"))

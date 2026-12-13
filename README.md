# Panwos eInvoice

Experimental Python library for mapping a limited UBL 2 Invoice or CreditNote to CII XML. Apache-2.0. Python 3.10+. No ERP or network service required.

## Try it locally

Run from the checkout in a virtual environment.

```sh
python -m pip install .
python -m unittest discover -s tests
python - <<'PY'
from pathlib import Path
from panwos_einvoice import ubl_to_cii
xml = ubl_to_cii(Path("examples/demo.xml").read_bytes(), "EN16931")
Path("demo-cii.xml").write_bytes(xml)
PY
```

The synthetic demo illustrates field mapping only. Use externally validated UTF-8 input up to 2 MB. Select XRECHNUNG (default) or EN16931 for the guideline identifier. The mapper copies selected lines, parties, VAT and totals without recalculation. It rejects AllowanceCharge, DTDs and malformed XML. Other fields may be dropped, including attachments and extra payment accounts. Restrict experiments to simple single-currency documents. Compare all relevant fields and independently validate both files before use. No KoSIT validation, PDF embedding, UBL generation or production suitability is claimed.

epc_payload(bank, currency, amount, reference) returns EPC text for a German IBAN and EUR, or an empty string on invalid payment details. Use a dict with holder, iban and optional bic. No image or transfer is created. Independently verify account ownership.

## Deutsch

Installation und Beispiel siehe oben. Die Bibliothek überträgt ausgewählte Daten aus UBL-Rechnungen und Gutschriften nach CII. Das Beispiel ist eine vereinfachte Testdatei. Profilkennungen bestätigen keine Konformität. Weitere Felder können verloren gehen. Zu- und Abschläge werden abgewiesen. Bitte Ein- und Ausgabe extern validieren und fachlich vergleichen. Kein PDF-Export. Nur für Tests.

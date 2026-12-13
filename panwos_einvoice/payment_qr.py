"""EPC069-12 v3.1 SEPA credit transfer QR payload; no external payment service."""

import re
from decimal import Decimal, InvalidOperation


def epc_payload(bank, currency, amount, reference):
    """Only a verified-format German IBAN, EUR and a positive exact two-decimal amount.

    The selected receivables account comes from the same frozen print facts as the footer.
    Missing/invalid facts never create a payment instruction.
    """
    if currency != 'EUR':
        return ''
    iban = ''.join(str(bank.get('iban') or '').split()).upper()
    bic = str(bank.get('bic') or '').strip().upper()
    holder = ' '.join(str(bank.get('holder') or '').split())
    reference = ' '.join(str(reference or '').split())
    if not re.fullmatch(r'DE[0-9]{20}', iban) or not 1 <= len(holder) <= 70 or not 1 <= len(reference) <= 140:
        return ''
    if bic and not re.fullmatch(r'[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?', bic):
        return ''
    digits = iban[4:] + '1314' + iban[2:4]
    if int(digits) % 97 != 1:
        return ''
    try:
        value = Decimal(str(amount))
        if not value.is_finite() or not Decimal('0.01') <= value <= Decimal('999999999.99'):
            return ''
        if value != value.quantize(Decimal('0.01')):
            return ''
    except InvalidOperation:
        return ''
    result = '\n'.join(('BCD', '002', '1', 'SCT', bic, holder, iban, 'EUR' + format(value, '.2f'), '', '', reference))
    return result if len(result.encode('utf-8')) <= 331 else ''


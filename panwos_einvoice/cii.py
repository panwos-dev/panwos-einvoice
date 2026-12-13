"""C-2: EN 16931 CII (XRechnung CII / ZUGFeRD-Factur-X EN 16931) from the validated UBL.

One business source: the KoSIT-validated UBL artifact. This module only maps
its elements to UN/CEFACT CII D16B in schema order; it never re-derives
prices, taxes or parties.
"""

import xml.etree.ElementTree as E

from .safe_xml import parse_xml

UBL = {
    'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
    'cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
}
RSM = 'urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100'
RAM = 'urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100'
UDT = 'urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100'
GUIDELINES = {
    'XRECHNUNG': 'urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0',
    'EN16931': 'urn:cen.eu:en16931:2017',
}
for prefix, uri in (('rsm', RSM), ('ram', RAM), ('udt', UDT)):
    E.register_namespace(prefix, uri)


def _t(node, path):
    found = node.find(path, UBL) if node is not None else None
    return (found.text or '').strip() if found is not None and found.text else ''


def _el(parent, tag, text=None, **attrs):
    ns = UDT if tag.startswith('udt:') else RAM if tag.startswith('ram:') else RSM
    child = E.SubElement(parent, '{%s}%s' % (ns, tag.split(':', 1)[1]), attrs)
    if text is not None:
        child.text = str(text)
    return child


def _date(parent, tag, value):
    holder = _el(parent, tag)
    _el(holder, 'udt:DateTimeString', value.replace('-', ''), format='102')


def _party(parent, tag, party):
    node = _el(parent, tag)
    _el(node, 'ram:Name', _t(party, 'cac:PartyLegalEntity/cbc:RegistrationName') or _t(party, 'cac:PartyName/cbc:Name'))
    contact = party.find('cac:Contact', UBL)
    if contact is not None:
        defined = _el(node, 'ram:DefinedTradeContact')
        _el(defined, 'ram:PersonName', _t(contact, 'cbc:Name'))
        _el(_el(defined, 'ram:TelephoneUniversalCommunication'), 'ram:CompleteNumber', _t(contact, 'cbc:Telephone'))
        _el(_el(defined, 'ram:EmailURIUniversalCommunication'), 'ram:URIID', _t(contact, 'cbc:ElectronicMail'))
    address = _el(node, 'ram:PostalTradeAddress')
    _el(address, 'ram:PostcodeCode', _t(party, 'cac:PostalAddress/cbc:PostalZone'))
    _el(address, 'ram:LineOne', _t(party, 'cac:PostalAddress/cbc:StreetName'))
    _el(address, 'ram:CityName', _t(party, 'cac:PostalAddress/cbc:CityName'))
    _el(address, 'ram:CountryID', _t(party, 'cac:PostalAddress/cac:Country/cbc:IdentificationCode'))
    endpoint = party.find('cbc:EndpointID', UBL)
    if endpoint is not None and endpoint.text:
        _el(
            _el(node, 'ram:URIUniversalCommunication'),
            'ram:URIID',
            endpoint.text.strip(),
            schemeID=endpoint.get('schemeID', 'EM'),
        )
    vat = _t(party, 'cac:PartyTaxScheme/cbc:CompanyID')
    if vat:
        _el(_el(node, 'ram:SpecifiedTaxRegistration'), 'ram:ID', vat, schemeID='VA')


def _tax(parent, category, rate, basis=None, amount=None, cur=None):
    node = _el(parent, 'ram:ApplicableTradeTax')
    if amount is not None:
        _el(node, 'ram:CalculatedAmount', amount)
    _el(node, 'ram:TypeCode', 'VAT')
    if basis is not None:
        _el(node, 'ram:BasisAmount', basis)
    _el(node, 'ram:CategoryCode', category or 'S')
    _el(node, 'ram:RateApplicablePercent', rate)
    return node


def ubl_to_cii(raw, guideline='XRECHNUNG'):
    if guideline not in GUIDELINES:
        raise ValueError("Unsupported profile")
    root = parse_xml(raw)
    if root.tag not in {f'{{urn:oasis:names:specification:ubl:schema:xsd:{k}-2}}{k}' for k in ('Invoice', 'CreditNote')}:
        raise ValueError("Expected UBL Invoice or CreditNote")
    credit = root.tag.endswith('}CreditNote')
    for role in ("Supplier", "Customer"):
        if root.find(f"cac:Accounting{role}Party/cac:Party", UBL) is None:
            raise ValueError("Missing party")
    line_tag, qty_tag = (
        ('cac:CreditNoteLine', 'cbc:CreditedQuantity') if credit else ('cac:InvoiceLine', 'cbc:InvoicedQuantity')
    )
    cur = _t(root, 'cbc:DocumentCurrencyCode')
    if not cur or not _t(root, 'cbc:ID') or root.find(line_tag, UBL) is None:
        raise ValueError("Missing currency, document ID or lines")
    if root.findall('.//cac:AllowanceCharge', UBL):
        raise ValueError("Allowances and charges are unsupported")
    out = E.Element('{%s}CrossIndustryInvoice' % RSM)
    context = _el(out, 'rsm:ExchangedDocumentContext')
    if _t(root, 'cbc:ProfileID'):  # BT-23 business process (PEPPOL-EN16931-R001 in XRechnung)
        _el(_el(context, 'ram:BusinessProcessSpecifiedDocumentContextParameter'), 'ram:ID', _t(root, 'cbc:ProfileID'))
    _el(_el(context, 'ram:GuidelineSpecifiedDocumentContextParameter'), 'ram:ID', GUIDELINES[guideline])
    header = _el(out, 'rsm:ExchangedDocument')
    _el(header, 'ram:ID', _t(root, 'cbc:ID'))
    _el(header, 'ram:TypeCode', _t(root, 'cbc:CreditNoteTypeCode') or _t(root, 'cbc:InvoiceTypeCode') or ('381' if credit else '380'))
    _date(header, 'ram:IssueDateTime', _t(root, 'cbc:IssueDate'))
    for note in root.findall('cbc:Note', UBL):
        if note.text:
            _el(_el(header, 'ram:IncludedNote'), 'ram:Content', note.text)
    trade = _el(out, 'rsm:SupplyChainTradeTransaction')
    for line in root.findall(line_tag, UBL):
        item = _el(trade, 'ram:IncludedSupplyChainTradeLineItem')
        _el(_el(item, 'ram:AssociatedDocumentLineDocument'), 'ram:LineID', _t(line, 'cbc:ID'))
        product = _el(item, 'ram:SpecifiedTradeProduct')
        if _t(line, 'cac:Item/cac:BuyersItemIdentification/cbc:ID'):
            _el(product, 'ram:BuyerAssignedID', _t(line, 'cac:Item/cac:BuyersItemIdentification/cbc:ID'))  # BT-156
        _el(product, 'ram:Name', _t(line, 'cac:Item/cbc:Name'))
        price = _el(_el(item, 'ram:SpecifiedLineTradeAgreement'), 'ram:NetPriceProductTradePrice')
        _el(price, 'ram:ChargeAmount', _t(line, 'cac:Price/cbc:PriceAmount'))
        base = line.find('cac:Price/cbc:BaseQuantity', UBL)
        if base is not None and base.text:
            _el(price, 'ram:BasisQuantity', base.text, unitCode=base.get('unitCode', 'C62'))
        quantity = line.find(qty_tag, UBL)
        if quantity is None or not quantity.text or not quantity.get("unitCode"):
            raise ValueError("Missing quantity or unit")
        _el(
            _el(item, 'ram:SpecifiedLineTradeDelivery'),
            'ram:BilledQuantity',
            quantity.text,
            unitCode=quantity.get('unitCode', 'C62'),
        )
        settlement = _el(item, 'ram:SpecifiedLineTradeSettlement')
        _tax(
            settlement,
            _t(line, 'cac:Item/cac:ClassifiedTaxCategory/cbc:ID'),
            _t(line, 'cac:Item/cac:ClassifiedTaxCategory/cbc:Percent'),
        )
        for charge in line.findall('cac:AllowanceCharge', UBL):
            node = _el(settlement, 'ram:SpecifiedTradeAllowanceCharge')
            _el(_el(node, 'ram:ChargeIndicator'), 'udt:Indicator', _t(charge, 'cbc:ChargeIndicator'))
            _el(node, 'ram:ActualAmount', _t(charge, 'cbc:Amount'))
            _el(node, 'ram:Reason', _t(charge, 'cbc:AllowanceChargeReason'))
        _el(
            _el(settlement, 'ram:SpecifiedTradeSettlementLineMonetarySummation'),
            'ram:LineTotalAmount',
            _t(line, 'cbc:LineExtensionAmount'),
        )
    agreement = _el(trade, 'ram:ApplicableHeaderTradeAgreement')
    if _t(root, 'cbc:BuyerReference'):
        _el(agreement, 'ram:BuyerReference', _t(root, 'cbc:BuyerReference'))
    _party(agreement, 'ram:SellerTradeParty', root.find('cac:AccountingSupplierParty/cac:Party', UBL))
    _party(agreement, 'ram:BuyerTradeParty', root.find('cac:AccountingCustomerParty/cac:Party', UBL))
    delivery = _el(trade, 'ram:ApplicableHeaderTradeDelivery')
    if _t(root, 'cac:Delivery/cbc:ActualDeliveryDate'):
        _date(
            _el(delivery, 'ram:ActualDeliverySupplyChainEvent'),
            'ram:OccurrenceDateTime',
            _t(root, 'cac:Delivery/cbc:ActualDeliveryDate'),
        )
    money = _el(trade, 'ram:ApplicableHeaderTradeSettlement')
    _el(money, 'ram:InvoiceCurrencyCode', cur)
    means = root.find('cac:PaymentMeans', UBL)
    if means is not None:
        node = _el(money, 'ram:SpecifiedTradeSettlementPaymentMeans')
        _el(node, 'ram:TypeCode', _t(means, 'cbc:PaymentMeansCode'))
        iban = _t(means, 'cac:PayeeFinancialAccount/cbc:ID')
        if iban:
            _el(_el(node, 'ram:PayeePartyCreditorFinancialAccount'), 'ram:IBANID', iban)
    for subtotal in root.findall('cac:TaxTotal/cac:TaxSubtotal', UBL):
        _tax(
            money,
            _t(subtotal, 'cac:TaxCategory/cbc:ID'),
            _t(subtotal, 'cac:TaxCategory/cbc:Percent'),
            basis=_t(subtotal, 'cbc:TaxableAmount'),
            amount=_t(subtotal, 'cbc:TaxAmount'),
        )
    for charge in root.findall('cac:AllowanceCharge', UBL):
        node = _el(money, 'ram:SpecifiedTradeAllowanceCharge')
        _el(_el(node, 'ram:ChargeIndicator'), 'udt:Indicator', _t(charge, 'cbc:ChargeIndicator'))
        _el(node, 'ram:ActualAmount', _t(charge, 'cbc:Amount'))
        if _t(charge, 'cbc:AllowanceChargeReason'):
            _el(node, 'ram:Reason', _t(charge, 'cbc:AllowanceChargeReason'))
        category = _el(node, 'ram:CategoryTradeTax')
        _el(category, 'ram:TypeCode', 'VAT')
        _el(category, 'ram:CategoryCode', _t(charge, 'cac:TaxCategory/cbc:ID') or 'S')
        _el(category, 'ram:RateApplicablePercent', _t(charge, 'cac:TaxCategory/cbc:Percent'))
    due = _t(root, 'cbc:DueDate') or _t(root, 'cac:PaymentMeans/cbc:PaymentDueDate')
    terms_note = _t(root, 'cac:PaymentTerms/cbc:Note')
    if due or terms_note:
        terms = _el(money, 'ram:SpecifiedTradePaymentTerms')
        if terms_note:
            _el(terms, 'ram:Description', terms_note)
        if due:
            _date(terms, 'ram:DueDateDateTime', due)
    total = _el(money, 'ram:SpecifiedTradeSettlementHeaderMonetarySummation')
    _el(total, 'ram:LineTotalAmount', _t(root, 'cac:LegalMonetaryTotal/cbc:LineExtensionAmount'))
    for ubl_tag, cii_tag in (
        ('ChargeTotalAmount', 'ChargeTotalAmount'),
        ('AllowanceTotalAmount', 'AllowanceTotalAmount'),
    ):
        if _t(root, 'cac:LegalMonetaryTotal/cbc:' + ubl_tag):
            _el(total, 'ram:' + cii_tag, _t(root, 'cac:LegalMonetaryTotal/cbc:' + ubl_tag))
    _el(total, 'ram:TaxBasisTotalAmount', _t(root, 'cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount'))
    _el(total, 'ram:TaxTotalAmount', _t(root, 'cac:TaxTotal/cbc:TaxAmount'), currencyID=cur)
    _el(total, 'ram:GrandTotalAmount', _t(root, 'cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount'))
    if _t(root, 'cac:LegalMonetaryTotal/cbc:PrepaidAmount'):
        _el(total, 'ram:TotalPrepaidAmount', _t(root, 'cac:LegalMonetaryTotal/cbc:PrepaidAmount'))
    _el(total, 'ram:DuePayableAmount', _t(root, 'cac:LegalMonetaryTotal/cbc:PayableAmount'))
    reference = root.find('cac:BillingReference/cac:InvoiceDocumentReference', UBL)
    if reference is not None:
        node = _el(money, 'ram:InvoiceReferencedDocument')
        _el(node, 'ram:IssuerAssignedID', _t(reference, 'cbc:ID'))
        if _t(reference, 'cbc:IssueDate'):
            holder = _el(node, 'ram:FormattedIssueDateTime')
            E.SubElement(
                holder, '{urn:un:unece:uncefact:data:standard:QualifiedDataType:100}DateTimeString', {'format': '102'}
            ).text = _t(reference, 'cbc:IssueDate').replace('-', '')
    return E.tostring(out, encoding='utf-8', xml_declaration=True)


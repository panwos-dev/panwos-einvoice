"""Bounded XML parsing; no DTD, entity expansion, external reads or raw errors."""

from defusedxml.ElementTree import fromstring as protected_fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError


def parse_xml(value, *, max_bytes=2_000_000):
    if not isinstance(value, (bytes, str)):
        raise ValueError("Invalid XML input")
    try:
        raw = value.encode("utf-8") if isinstance(value, str) else value
        if not 0 < len(raw) <= max_bytes:
            raise ValueError("XML input outside limits")
        return protected_fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except (DefusedXmlException, ParseError, UnicodeError):
        raise ValueError("Unsafe or malformed XML") from None


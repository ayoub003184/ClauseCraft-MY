"""Create small synthetic .docx fixtures for testing scripts/extract_docx.py.

All text is invented for testing; it is not a real agreement.
Creates in tests/fixtures/docx/:
  01_tenancy.docx     title, contents list, automatic Word numbering on three levels (1. / 1.1 / (a)),
                      a heading, a table with a merged cell, amounts, dates, negation,
                      a content control (w:sdt),
                      and two schedules at the end (the second with a numbered line)
  02_corrupted.docx   a file with a .docx name that is not a Word file
  03_numbering.docx   lists sharing one numbering definition (count continues) and a restarted list
Usage:
  python tests/make_docx_fixtures.py
"""
import datetime
from pathlib import Path

import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

OUT = Path(__file__).resolve().parent / "fixtures" / "docx"
NUM_ID = 90  # our own multi-level list: level 0 "1.", level 1 "1.1", level 2 "(a)"


def add_multilevel_list(document):
    numbering = document.part.numbering_part.element
    numbering.append(parse_xml(
        f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{NUM_ID}">'
        '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl>'
        '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1.%2"/></w:lvl>'
        '<w:lvl w:ilvl="2"><w:start w:val="1"/><w:numFmt w:val="lowerLetter"/><w:lvlText w:val="(%3)"/></w:lvl>'
        '</w:abstractNum>'))
    numbering.append(parse_xml(
        f'<w:num {nsdecls("w")} w:numId="{NUM_ID}"><w:abstractNumId w:val="{NUM_ID}"/></w:num>'))


def numbered(document, text, level):
    """Paragraph with automatic numbering: the number is NOT part of the paragraph text."""
    p = document.add_paragraph(text)
    p._p.get_or_add_pPr().append(parse_xml(
        f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{level}"/><w:numId w:val="{NUM_ID}"/></w:numPr>'))
    return p


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = docx.Document()
    d.core_properties.author = "test"
    fixed = datetime.datetime(2027, 1, 1)  # fixed dates so the fixture text is the same every run
    d.core_properties.created = fixed
    d.core_properties.modified = fixed
    d.add_heading("TENANCY AGREEMENT", level=0)
    d.add_paragraph("Contents")
    d.add_paragraph("Schedule 1 .......... 3")
    d.add_paragraph("Schedule 2 .......... 3")
    d.add_paragraph("This Agreement is made on 1 January 2027 between LANDLORD_1 (the \"Landlord\") "
                    "and TENANT_1 (the \"Tenant\").")
    add_multilevel_list(d)
    numbered(d, "RENT", 0)
    numbered(d, "The Tenant shall pay a monthly rental of RM1,800.00 on or before the 7th day of each month.", 1)
    numbered(d, "Late payment shall bear interest at 8% per annum, except where the Landlord agrees otherwise.", 1)
    numbered(d, "DEPOSITS", 0)
    numbered(d, "The Tenant shall pay:", 1)
    numbered(d, "a security deposit of RM3,600.00; and", 2)
    numbered(d, "a utility deposit of RM900.00.", 2)
    numbered(d, "The deposits shall not be treated as payment of rent.", 1)
    numbered(d, "TERMINATION", 0)
    numbered(d, "Either party may terminate this Agreement by giving not less than sixty (60) days' written notice.", 1)
    # A content control (w:sdt), as used by many Word templates for fill-in fields
    sdt = parse_xml(
        f'<w:sdt {nsdecls("w")}><w:sdtPr><w:alias w:val="Special conditions"/></w:sdtPr><w:sdtContent>'
        '<w:p><w:r><w:t>Special condition: no smoking is allowed in the premises.</w:t></w:r></w:p>'
        '</w:sdtContent></w:sdt>')
    d.element.body.insert(d.element.body.index(d.paragraphs[-1]._p) + 1, sdt)
    d.add_heading("Execution", level=1)
    d.add_paragraph("IN WITNESS WHEREOF the parties have signed this Agreement.")

    d.add_paragraph("SCHEDULE 1")
    d.add_paragraph("Particulars of the Premises and Rent")
    t = d.add_table(rows=4, cols=2)
    t.style = "Table Grid"
    t.cell(0, 0).text, t.cell(0, 1).text = "Item", "Details"
    t.cell(1, 0).text, t.cell(1, 1).text = "Premises", "UNIT_1, ADDRESS_1"
    t.cell(2, 0).text, t.cell(2, 1).text = "Monthly rent", "RM1,800.00"
    merged = t.cell(3, 0).merge(t.cell(3, 1))
    merged.text = "Security deposit RM3,600.00 and utility deposit RM900.00"
    d.add_paragraph("SCHEDULE 2")
    d.add_paragraph("Inventory: one (1) refrigerator, two (2) air-conditioners.")
    d.add_paragraph("1. The Tenant shall return all inventory items in good condition.")
    d.save(OUT / "01_tenancy.docx")

    (OUT / "02_corrupted.docx").write_bytes(b"This is not a Word file.")

    # Numbering: list B continues list A (same abstract definition), list C restarts at 1.
    n = docx.Document()
    n.core_properties.created = fixed
    n.core_properties.modified = fixed
    add_multilevel_list(n)
    numbering = n.part.numbering_part.element
    numbering.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="91"><w:abstractNumId w:val="{NUM_ID}"/></w:num>'))
    numbering.append(parse_xml(
        f'<w:num {nsdecls("w")} w:numId="92"><w:abstractNumId w:val="{NUM_ID}"/>'
        '<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>'))
    for text, num in [("List A first", NUM_ID), ("List A second", NUM_ID), ("List B continues", 91),
                      ("List C restarts", 92)]:
        p = n.add_paragraph(text)
        p._p.get_or_add_pPr().append(parse_xml(
            f'<w:numPr {nsdecls("w")}><w:ilvl w:val="0"/><w:numId w:val="{num}"/></w:numPr>'))
    n.save(OUT / "03_numbering.docx")
    print(f"Created 3 fixtures in {OUT}")


if __name__ == "__main__":
    main()

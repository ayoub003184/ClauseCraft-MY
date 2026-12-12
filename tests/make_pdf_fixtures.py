"""Create small synthetic PDF fixtures for testing scripts/extract_pdf.py.

All text is invented for testing; it is not a real agreement.
Creates in tests/fixtures/pdf/:
  01_searchable.pdf  3 pages, repeated header/footer, page numbers, a hyphenated line break (pay-/ment) and a
                     compound split across lines (non-/exclusive),
                     amounts, dates, a percentage and negation
  02_scanned.pdf     1 page that is only an image (no text layer), clean 200 dpi scan
  07_lone_number.pdf 3 pages, no page numbers; page 2 starts with a clause number "5" set as
                     its own block, which must not be removed as a page number
  06_poor_scan.pdf   1 image-only page of poor quality (60 dpi, skewed, speckle noise) to test
                     that low OCR confidence is flagged
  03_rotated.pdf     1 page rotated 90 degrees
  04_corrupted.pdf   truncated file that cannot be opened
  05_password.pdf    password-protected file
Usage:
  python tests/make_pdf_fixtures.py
"""
import io
import random
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parent / "fixtures" / "pdf"
HEADER = "SYNTHETIC TENANCY AGREEMENT - TEST FIXTURE"
FOOTER = "Initials: ______ / ______"

PAGES = [
    [
        "TENANCY AGREEMENT",
        "This Agreement is made on 1 January 2027 between LANDLORD_1 (the \"Landlord\") and TENANT_1 (the \"Tenant\").",
        "1. RENT",
        "1.1 The Tenant shall pay a monthly rental of RM1,800.00 on or before the 7th day of each month. Late pay-\nment shall bear interest at 8% per annum.",
    ],
    [
        "2. DEPOSITS",
        "2.1 The Tenant shall pay a security deposit of RM3,600.00 and a utility deposit of RM900.00.",
        "2.2 The deposits shall not be treated as payment of rent.",
    ],
    [
        "3. TERMINATION",
        "3.1 Either party may terminate this Agreement by giving not less than sixty (60) days' written notice.",
        "3.2 The Landlord grants the Tenant a non-\nexclusive right to use the car park.",
        "IN WITNESS WHEREOF the parties have signed this Agreement.",
    ],
]


def add_page(doc, blocks, page_no, total, rotate=0):
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 40), HEADER, fontsize=9)
    y = 90
    for text in blocks:
        rect = pymupdf.Rect(72, y, 523, y + 120)
        page.insert_textbox(rect, text, fontsize=11)
        y += 30 + 14 * (len(text) // 70 + text.count("\n"))
    page.insert_text((72, 800), FOOTER, fontsize=9)
    page.insert_text((290, 820), str(page_no), fontsize=9)
    if rotate:
        page.set_rotation(rotate)


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open()
    for i, blocks in enumerate(PAGES, 1):
        add_page(doc, blocks, i, len(PAGES))
    doc.save(OUT / "01_searchable.pdf")
    good_bytes = (OUT / "01_searchable.pdf").read_bytes()

    # Scanned: render page 2 to an image and place only the image on a new page
    src = pymupdf.open(OUT / "01_searchable.pdf")
    pix = src[1].get_pixmap(dpi=200)
    scanned = pymupdf.open()
    page = scanned.new_page(width=595, height=842)
    page.insert_image(page.rect, pixmap=pix)
    scanned.save(OUT / "02_scanned.pdf")

    rotated = pymupdf.open()
    add_page(rotated, PAGES[2], 1, 1, rotate=90)
    rotated.save(OUT / "03_rotated.pdf")

    (OUT / "04_corrupted.pdf").write_bytes(good_bytes[: len(good_bytes) // 3])

    protected = pymupdf.open(OUT / "01_searchable.pdf")
    protected.save(OUT / "05_password.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256,
                   owner_pw="owner-test", user_pw="user-test")
    # Poor scan: low resolution, slight skew, blur and random speckles (fixed seed = same file every run)
    low = src[1].get_pixmap(dpi=60)
    img = Image.frombytes("RGB", (low.width, low.height), low.samples).convert("L")
    img = img.rotate(2.5, expand=False, fillcolor=255).filter(ImageFilter.GaussianBlur(0.8))
    rng = random.Random(42)
    px = img.load()
    for _ in range(img.width * img.height // 40):
        px[rng.randrange(img.width), rng.randrange(img.height)] = rng.choice((0, 90, 160))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    poor = pymupdf.open()
    page = poor.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=buf.getvalue())
    poor.save(OUT / "06_poor_scan.pdf")
    # Lone clause number as its own block at the top of a page, no page numbers anywhere:
    # it must be kept (only numbers that appear on most pages are page numbers).
    lone = pymupdf.open()
    for i, text in enumerate(["4. The Tenant shall keep the premises clean.",
                              None,
                              "6. The Landlord shall insure the building."], 1):
        page = lone.new_page(width=595, height=842)
        if text is None:
            page.insert_text((72, 72), "5", fontsize=11)
            page.insert_text((96, 110), "The Tenant shall pay all utility charges.", fontsize=11)
        else:
            page.insert_text((72, 72), text, fontsize=11)
    lone.save(OUT / "07_lone_number.pdf")
    print(f"Created 7 fixtures in {OUT}")


if __name__ == "__main__":
    main()

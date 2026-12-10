"""Writes a text-only PDF: 300 pages of "line 1", "line 2", ... totalling about 1 MB of text."""

import sys

PAGES = 300
TARGET_CHARS = 1_000_000
LEADING = 10
FONT_SIZE = 8
MARGIN = 36

out_path = sys.argv[1]
# Every Nth line becomes a clickable link; 0 makes none.
LINK_EVERY = int(sys.argv[2]) if len(sys.argv) > 2 else 0
LINK_WIDTH = 60

# Enough lines that the text (each line plus its line break) reaches the target.
total = 0
count = 0
while total < TARGET_CHARS:
    count += 1
    total += len(f"line {count}") + 1

per_page = -(-count // PAGES)
page_height = per_page * LEADING + 2 * MARGIN
page_width = 300

objects = []  # object bodies, numbered from 1


def add(body: bytes) -> int:
    objects.append(body)
    return len(objects)


font_id = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
pages_id = add(b"")  # filled in once the pages exist
page_ids = []
for page in range(PAGES):
    first = page * per_page + 1
    last = min(count, first + per_page - 1)
    if first > last:
        break
    parts = [f"BT /F1 {FONT_SIZE} Tf {LEADING} TL {MARGIN} {page_height - MARGIN} Td".encode()]
    parts.append(f"(line {first}) Tj".encode())
    for n in range(first + 1, last + 1):
        parts.append(f"(line {n}) '".encode())
    parts.append(b"ET")
    stream = b"\n".join(parts)
    content_id = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    annot_ids = []
    if LINK_EVERY:
        for n in range(first, last + 1):
            if n % LINK_EVERY:
                continue
            baseline = page_height - MARGIN - (n - first) * LEADING
            rect = f"{MARGIN} {baseline - 2} {MARGIN + LINK_WIDTH} {baseline + FONT_SIZE}"
            annot_ids.append(
                add(
                    f"<< /Type /Annot /Subtype /Link /Rect [{rect}] /Border [0 0 0] "
                    f"/A << /S /URI /URI (https://example.com/line-{n}) >> >>".encode()
                )
            )
    annots = f" /Annots [{' '.join(f'{a} 0 R' for a in annot_ids)}]" if annot_ids else ""
    page_ids.append(
        add(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {page_width} {page_height}] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R{annots} >>".encode()
        )
    )
    links_made = globals().get("links_made", 0) + len(annot_ids)
kids = " ".join(f"{pid} 0 R" for pid in page_ids)
objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()
info_id = add(b"<< /Title (Sample) /Producer (make_sample_pdf.py) >>")
catalog_id = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode())

data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
offsets = []
for number, body in enumerate(objects, start=1):
    offsets.append(len(data))
    data += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
xref = len(data)
data += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
for offset in offsets:
    data += f"{offset:010d} 00000 n \n".encode()
data += (
    f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R /Info {info_id} 0 R >>\n"
    f"startxref\n{xref}\n%%EOF\n"
).encode()

with open(out_path, "wb") as f:
    f.write(data)

print(f"links={globals().get('links_made', 0)} pages={len(page_ids)} lines={count} per_page={per_page} text_chars={total} file_bytes={len(data)}")

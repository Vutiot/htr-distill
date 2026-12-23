import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from extract_lines import HEIGHT, crop, keep


def line(x0, x1, y):
    return {"baseline": [[x0, y], [x1, y]], "boundary": [[x0, y - 20], [x1, y - 20], [x1, y + 5], [x0, y + 5]]}


def test_keep_drops_folio_numbers_and_the_credit_line():
    assert keep(line(100, 800, 500), 1000, 1500, 0.08)
    assert not keep(line(900, 940, 30), 1000, 1500, 0.08)
    assert not keep(line(390, 610, 1470), 1000, 1500, 0.08)
    # A long last line of text at the same height stays.
    assert keep(line(100, 900, 1470), 1000, 1500, 0.08)


def test_crop_hides_the_neighbouring_line():
    page = Image.new("RGB", (400, 200), (230, 220, 200))
    page.paste((0, 0, 0), (50, 100, 300, 110))
    page.paste((0, 0, 0), (50, 60, 300, 66))
    out = crop(page, [[40, 90], [310, 90], [310, 75], [330, 75], [330, 120], [40, 120]], 2)
    assert out.height == HEIGHT
    # Top-left corner of the crop lies outside the polygon: paper colour, not ink.
    assert min(out.getpixel((2, 2))) > 180

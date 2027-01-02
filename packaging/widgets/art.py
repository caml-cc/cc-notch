"""Makes Art.swift (the notch's icons, from Glyph.qml) and Dots.ttf (DotClock.qml's digits as a font, because on a widget only text can count by itself). Run it after changing either; it needs fontTools. tests/test_mac.py notices when Art.swift is out of date."""
import json, re
from pathlib import Path
HERE = Path(__file__).resolve().parent; UI = HERE.parents[1] / "src/ui"

def icons():
    rows = re.findall(r'^\s+"([a-z-]+)": \["([^"]*)", "([^"]*)"\]', (UI / "Glyph.qml").read_text(), re.M)
    return "// Made by art.py from Glyph.qml: the lines and the filled parts of each icon, on 24 by 24\nlet art: [String: [String]] = [\n" + "".join(f'    "{n}": ["{a}", "{b}"],\n' for n, a, b in rows) + "]\n"
def digits():
    found = re.search(r"shapes: \(\{(.*?)\}\)", (UI / "DotClock.qml").read_text(), re.S).group(1)
    return {k: json.loads(v) for k, v in re.findall(r'"(.)": (\[[^]]*\])', found) if k.isalnum() or k == ":"}  # not the minus and degree sign, which are only for the notch's own
def font(to):
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    def draw(rows, across):  # a dot is 100 wide with 30 between, so at size s it is s / 10
        pen = TTGlyphPen(None); k = 20.7
        for y, row in enumerate(rows):
            for x in range(across):
                if row >> (across - 1 - x) & 1:
                    cx, cy = x * 130 + 50, 830 - y * 130; ring = [(0, 50), (k, 50), (35.36, 35.36), (50, k), (50, 0), (50, -k), (35.36, -35.36), (k, -50), (0, -50), (-k, -50), (-35.36, -35.36), (-50, -k), (-50, 0), (-50, k), (-35.36, 35.36), (-k, 50)]
                    pts = [(round(cx + a), round(cy + b)) for a, b in ring]; pen.moveTo(pts[0])
                    for i in range(1, 16, 2): pen.qCurveTo(pts[i], pts[(i + 1) % 16])
                    pen.closePath()
        return pen.glyph()
    names = {c: "colon" if c == ":" else "digit" + c for c in digits()}; fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder([".notdef", "space", *names.values()])
    fb.setupCharacterMap({32: "space", **{ord(c): n for c, n in names.items()}}); empty = TTGlyphPen(None).glyph()
    drawn = {names[c]: draw(r, 1 if c == ":" else 5) for c, r in digits().items()}; fb.setupGlyf({".notdef": empty, "space": empty, **drawn})
    fb.setupHorizontalMetrics({".notdef": (780, 0), "space": (260, 0), **{n: (260 if c == ":" else 780, drawn[n].xMin) for c, n in names.items()}}); fb.setupHorizontalHeader(ascent=880, descent=0)
    fb.setupNameTable({"familyName": "CCNotchDots", "styleName": "Regular", "fullName": "CCNotchDots", "psName": "CCNotchDots"}); fb.setupOS2(sTypoAscender=880, sTypoDescender=0, sTypoLineGap=0, usWinAscent=880, usWinDescent=0); fb.setupPost(); fb.updateHead(created=0, modified=0); fb.font.recalcTimestamp = False; fb.save(to)
if __name__ == "__main__": (HERE / "Art.swift").write_text(icons()); font(HERE / "Dots.ttf")

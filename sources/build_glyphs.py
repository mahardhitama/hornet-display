"""Draw the scripted glyphs and ligatures; write them to the UFOs, the SVGs and the shipped fonts.

Run from the repository root:
    pip install 'fonttools[woff]' shapely ufoLib2
    python sources/build_glyphs.py

Shapes are centrelines in SVG units (x = 0 at the cell centre, y = 0 at cap height, y = 21 at the
baseline), expanded with bevelled joins. Glyphs not defined here are left untouched.
"""
import re
import unicodedata as ud
from fontTools.agl import UV2AGL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union
from ufoLib2 import Font

VERSION = 1, 100     # major, minor (three digits); raise it for every release
K = 100 / 3          # font units per SVG unit
CELL = 16.5          # advance width in SVG units
X = CELL / 2
TOP, BOT = -6, 25.5  # box drawing fills the full line height (ascender + descender + line gap)
MID = (TOP + BOT) / 2
SPACER = "liga.spacer"

ACCENTED = "ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝŸŠŽ"
MARKS = {0x300: "grave", 0x301: "acute", 0x302: "circumflex", 0x303: "tilde", 0x308: "dieresis",
         0x30A: "ring", 0x30C: "caron", 0x327: "cedilla"}

# Ligatures, longest first within a shared prefix. Every one is drawn in LIGA_DRAWN or listed here as
# nudges: per character, how far it moves towards its neighbours.
NUDGED = {"&&": (1.2, -1.2), "||": (4, -4), "::": (3.5, -3.5), ":=": (3, -1.5), "++": (1.5, -1.5),
          "--": (1.5, -1.5), "**": (1.5, -1.5), "//": (3, -3), "///": (3, 0, -3), "/*": (0, -2),
          "*/": (2, 0), "..": (3.5, -3.5), "...": (3.5, 0, -3.5), "??": (1.5, -1.5), "?.": (1.5, -3),
          ">>": (2.5, -2.5), "<<": (2.5, -2.5), ">>>": (3, 0, -3), "<<<": (3, 0, -3),
          ">>=": (3.5, 0, -1.5), "<<=": (3.5, 0, -1.5), "</": (2, -1), "/>": (1, -2), "</>": (2, 0, -2),
          "!!": (4, -4), ";;": (4, -4), "<>": (1.5, -1.5), "##": (1.2, -1.2)}
MARKUP = {"</", "/>", "</>", "<!--", "-->"}


def n2(c):
    return UV2AGL.get(ord(c), "uni%04X" % ord(c))


def mirror(p):
    return [(-x, y) for x, y in p]


def flip(p):
    return [(x, 21 - y) for x, y in p]


def shift(p, dx=0, dy=0):
    return [(x + dx, y + dy) for x, y in p]


def octagon(x, y0, y1, c):
    p = [(x, y0 + c), (x - c, y0), (c - x, y0), (-x, y0 + c), (-x, y1 - c), (c - x, y1), (x - c, y1), (x, y1 - c)]
    return p + p[:2]


def characters(W):
    """char -> dict(s=strokes, t=half stroke, f=filled polygons, r=rings (x, y, outer, inner), c=components)"""
    bold = W == "Bold"
    t = 1 if bold else .5
    T, B, M = t, 21 - t, 10.5
    u = .75 if bold else .5            # half stroke for small, dense glyphs
    G = {}

    def s(ch, *strokes, t=t, **k):
        G[ch] = dict(s=strokes, t=t, **k)

    bowl = [(6, T + 3), (3, T), (-3, T), (-6, T + 3), (-6, B - 3), (-3, B), (3, B), (6, B - 3)]
    ring = lambda x, y, r=1.5: (x, y, r, 0 if bold else r - 1)
    mark = dict(
        grave=dict(s=[[(-1.6, -3.6), (1.2, -2)]]), acute=dict(s=[[(1.6, -3.6), (-1.2, -2)]]),
        circumflex=dict(s=[[(-2.5, -1.8), (0, -3.5), (2.5, -1.8)]]),
        caron=dict(s=[[(-2.5, -3.6), (0, -1.9), (2.5, -3.6)]]),
        tilde=dict(s=[[(-3, -1.9), (-1.6, -3.3), (-.7, -3.3), (.7, -2.2), (1.6, -2.2), (3, -3.6)]]),
        dieresis=dict(r=[ring(-3, -3), ring(3, -3)]),
        ring=dict(r=[(0, -2.6, 1.9, .6 if bold else .9)]),
        cedilla=dict(s=[[(.6, B), (-.6, 23.6)]]))
    for n, g in mark.items():
        G[n + "comb.case"] = dict(t=t, **g)
    for ch in ACCENTED:
        base, m = ud.normalize("NFD", ch)
        G[ch] = dict(c=[(base, 0, 0), (MARKS[ord(m)] + "comb.case", 0, 0)])

    # Letters
    s("Æ", [(6.5, T), (-3, T), (-6, T + 3), (-6, 21)], [(0, T), (0, B), (6.5, B)], [(-6, M), (5.5, M)])
    s("Œ", [(6.5, T), (-3, T), (-6, T + 3), (-6, B - 3), (-3, B), (6.5, B)], [(0, T), (0, B)], [(0, M), (5.5, M)])
    s("Ø", octagon(6, T, B, 3), [(-6.6, 21.7), (6.6, -.7)])
    s("Ð", [(-1, T), (-6, T), (-6, B), (3, B), (6, B - 3), (6, T + 3), (3, T), (-3, T)], [(-X, M), (-1, M)])
    s("Þ", [(-6, 0), (-6, 21)], [(-6, 4.5), (3, 4.5), (6, 7.5), (6, 13), (3, 16), (-6, 16)])
    s("ẞ", [(-6, 21), (-6, T + 3), (-3, T), (5.5, T), (.5, 8.5), (3, 8.5), (6, 11.5), (6, B - 3), (3, B), (-2.5, B)])
    for ch in ACCENTED + "ÆŒØÐÞ":
        G[ch.lower()] = dict(G[ch]) if "c" in G[ch] else dict(c=[(ch, 0, 0)])
    G["ß"] = dict(c=[("ẞ", 0, 0)])

    # Currency
    s("¢", bowl, [(0, -2.5), (0, 23.5)])
    s("£", [(6, T + 3), (3, T), (0, T), (-3, T + 3), (-3, B)], [(-6.5, B), (6.5, B)], [(-6.5, M), (3, M)])
    s("¤", octagon(4, 6.5, 14.5, 1.8), *[[(a * 2.8, M + b * 2.8), (a * 5.5, M + b * 5.5)] for a in (1, -1) for b in (1, -1)])
    G["¥"] = dict(s=[[(-5, 12.5), (5, 12.5)], [(-5, 16.5), (5, 16.5)]], t=t, c=[("Y", 0, 0)])
    s("€", bowl, [(-X, 8.3), (2, 8.3)], [(-X, 12.7), (2, 12.7)])
    s("ƒ", [(5.5, T), (3, T), (1, T + 2), (-2, B - 2), (-4, B), (-6.5, B)], [(-4, 8.5), (4.5, 8.5)])

    # Punctuation
    G["¡"] = dict(c=[("!", 0, 0, True)])
    G["¿"] = dict(c=[("?", 0, 0, True)])
    s("¦", [(0, -2.5), (0, 8)], [(0, 13), (0, 23.5)])
    hook = [(4.5, T + 2), (2.5, T), (-2.5, T), (-4.5, T + 2), (-4.5, 4), (-2.5, 6)]
    s("§", hook, [(-x, 21 - y) for x, y in hook], octagon(4.5, 6, 15, 2))
    s("¶", [(6.5, T), (-3, T), (-6, T + 3), (-6, 7.5), (-3, M), (0, M)], [(0, T), (0, 21)], [(4.5, T), (4.5, 21)])
    s("©", octagon(7, 2.5, 18.5, 4), [(2.7, 8.6), (1.2, 7), (-1.2, 7), (-2.7, 8.5), (-2.7, 12.5), (-1.2, 14), (1.2, 14), (2.7, 12.4)], t=u)
    s("®", octagon(7, 2.5, 18.5, 4), [(-2.3, 14.7), (-2.3, 6.8), (1, 6.8), (2.4, 8.1), (2.4, 9.8), (1, 11), (-2.3, 11)], [(0, 11), (2.5, 14.7)], t=u)
    s("™", [(-7.6, u), (-2.4, u)], [(-5, u), (-5, 8.5)], [(-.4, 8.5), (-.4, 0)], [(-.4, u), (3.2, 5.5), (6.8, u)], [(6.8, 0), (6.8, 8.5)], t=u)
    s("ª", [(-3, 9), (-3, u + 1.8), (-1.5, u), (1.5, u), (3, u + 1.8), (3, 9)], [(-3, 5.4), (3, 5.4)], [(-3.5, 12), (3.5, 12)], t=u)
    s("º", octagon(3, u, 9 - u, 1.8), [(-3.5, 12), (3.5, 12)], t=u)
    chev = [(2.2, 5.5), (-2.2, M), (2.2, 15.5)]
    s("‹", chev), s("›", mirror(chev))
    s("«", shift(chev, -2.8), shift(chev, 2.8)), s("»", mirror(shift(chev, -2.8)), mirror(shift(chev, 2.8)))
    G["·"] = dict(r=[ring(0, M, 2 if bold else 1.5)])
    G["•"] = dict(r=[(0, M, 4.2 if bold else 3.5, 0)])
    G["…"] = dict(r=[ring(x, 19.5) for x in (-5.5, 0, 5.5)])
    s("–", [(-7, M), (7, M)]), s("—", [(-X, M), (X, M)])
    tick = [(1.1, .3), (-1.1, 6)]
    for a, b, one in (("’", "”", tick), ("‘", "“", mirror(tick)), ("‚", "„", shift(tick, 0, 17.7))):
        s(a, one), s(b, shift(one, -2.3), shift(one, 2.3))
    s("†", [(0, 0), (0, 21)], [(-4.5, 6), (4.5, 6)])
    s("‡", [(0, 0), (0, 21)], [(-4.5, 6), (4.5, 6)], [(-4.5, 15), (4.5, 15)])
    s("‰", [(-6.4, 18.5), (3, .8)], r=[(x, y, 2.6, 2.6 - 2 * u) for x, y in ((-5, 3.1), (-.6, 17.9), (5.2, 17.9))], t=u)
    s("´", [(1.5, .4), (-1.5, 4.4)]), s("¯", [(-3, T), (3, T)])
    for ch, m in (("¨", "dieresis"), ("ˆ", "circumflex"), ("˜", "tilde")):
        G[ch] = dict(c=[(m + "comb.case", 0, 4.5)])
    G["¸"] = dict(c=[("cedillacomb.case", 0, 0)])
    s("␣", [(-6, 17), (-6, B), (6, B), (6, 17)])

    # Superiors and fractions
    E = 9.5 - u
    sup = {"1": [[(-2.2, 2.6), (0, u), (0, 9.5)]],
           "2": [[(-2.5, u + 1.7), (-1, u), (1, u), (2.5, u + 1.7), (2.5, 3.8), (-2.5, E), (3, E)]],
           "3": [[(-2.5, u + 1.5), (-1.2, u), (1.2, u), (2.5, u + 1.2), (2.5, 3.7), (1.4, 4.75), (2.5, 5.8), (2.5, E - 1.2), (1.2, E), (-1.2, E), (-2.5, E - 1.5)], [(-.6, 4.75), (1.4, 4.75)]],
           "4": [[(-.4, 0), (-2.6, 6.4), (3, 6.4)], [(1.4, 3.2), (1.4, 9.5)]]}
    for ch, d in zip("¹²³", "123"):
        s(ch, *sup[d], t=u)
    for ch, (a, b) in {"¼": "14", "½": "12", "¾": "34"}.items():
        s(ch, *[shift(p, -4.6) for p in sup[a]], *[shift(p, 4.6, 11.5) for p in sup[b]], [(-7.3, 15), (7.3, 6)], t=u)

    # Mathematics
    wave = [(-5.5, 12), (-3, 9.5), (-1, 9.5), (1, 11.5), (3, 11.5), (5.5, 9)]
    eq = [[(-5.5, 8), (5.5, 8)], [(-5.5, 13), (5.5, 13)]]
    le = [(5.5, 2.5), (-5, 7.5), (5.5, 12.5)]
    G["−"] = dict(c=[("-", 0, 0)])
    s("±", [(0, 3), (0, 14)], [(-5.5, 8.5), (5.5, 8.5)], [(-5.5, 18), (5.5, 18)])
    s("×", [(-4.2, 6.3), (4.2, 14.7)], [(-4.2, 14.7), (4.2, 6.3)])
    s("÷", [(-5.5, M), (5.5, M)], r=[ring(0, 5.5), ring(0, 15.5)])
    s("¬", [(-5.5, 8.5), (5, 8.5), (5, 14)])
    s("≠", *eq, [(3, 3.5), (-3, 17.5)]), s("≡", *[[(-5.5, y), (5.5, y)] for y in (5.5, M, 15.5)])
    s("≤", le, [(-5.5, 17), (5.5, 17)]), s("≥", mirror(le), [(-5.5, 17), (5.5, 17)])
    s("≈", shift(wave, 0, -2.6), shift(wave, 0, 2.6))
    loop = [(0, M), (-2.5, 7.5), (-5, 7.5), (-7, 9.5), (-7, 11.5), (-5, 13.5), (-2.5, 13.5), (0, M)]
    s("∞", loop, mirror(loop))
    s("√", [(-7.5, 11), (-4.8, 11), (-1.8, 20.3), (2.8, T), (7.5, T)])
    s("∑", [(5.5, T), (-5.5, T), (1.5, M), (-5.5, B), (5.5, B)])
    s("∏", [(-6.5, T), (6.5, T)], [(-4.5, T), (-4.5, 21)], [(4.5, T), (4.5, 21)])
    s("∂", [(-4, T), (2, T), (5, T + 3), (5, B - 3), (2, B), (-2, B), (-5, B - 3), (-5, 11.5), (-2, 8.5), (5, 8.5)])
    s("∫", [(5, T + 2), (3.3, T), (2, T), (0, T + 2), (0, B - 2), (-2, B), (-3.3, B), (-5, B - 2)])
    tri = [(3, M), (0, T), (-6.2, B), (6.2, B), (0, T), (-3, M)]
    s("∆", tri), s("∇", flip(tri))
    s("Ω", [(-6.5, B), (-2.8, B), (-2.8, 17), (-6, 13.5), (-6, T + 3), (-3, T), (3, T), (6, T + 3), (6, 13.5), (2.8, 17), (2.8, B), (6.5, B)])
    s("µ", [(-5.5, 23.8), (-5.5, 6)], [(-5.5, B - 2.5), (-3, B), (2.5, B), (5.5, B - 3)], [(5.5, 6), (5.5, 21)])
    s("π", [(-6.5, 7), (6.5, 7)], [(-3.5, 7), (-3.5, 21)], [(3.5, 7), (3.5, 21)])
    s("λ", [(-5, T), (-3, T), (5.5, 20.8)], [(.4, 8.9), (-5.5, 20.8)])
    s("∀", [(-6, .3), (0, 20.4), (6, .3)], [(-3.8, 8), (3.8, 8)])
    s("∃", [(-5.5, T), (5.5, T), (5.5, B), (-5.5, B)], [(-4, M), (5.5, M)])
    sub = [(5.5, 4.5), (-2, 4.5), (-5.5, 8), (-5.5, 13), (-2, 16.5), (5.5, 16.5)]
    s("∈", sub, [(-5.5, M), (4.5, M)]), s("⊂", sub), s("⊃", mirror(sub))
    s("∅", octagon(5.5, 5, 16, 3), [(-6.5, 18.3), (6.5, 2.7)])
    wedge = [(-5, 16), (0, 5), (5, 16)]
    cup = [(-5, 4.5), (-5, 13.5), (-2, 16.5), (2, 16.5), (5, 13.5), (5, 4.5)]
    s("∧", wedge), s("∨", flip(wedge)), s("∪", cup), s("∩", flip(cup))

    # Arrows
    head = [(2, 6), (6.5, M), (2, 15)]
    up = [(-4.5, 6.8), (0, 2.3), (4.5, 6.8)]
    s("→", [(-7, M), (6.5, M)], head), s("←", [(7, M), (-6.5, M)], mirror(head))
    s("↔", [(-6.5, M), (6.5, M)], shift([(3, 7), (6.5, M), (3, 14)]), [(-3, 7), (-6.5, M), (-3, 14)])
    s("↑", [(0, 2.3), (0, 18.7)], up), s("↓", [(0, 2.3), (0, 18.7)], flip(up))
    s("↕", [(0, 2.3), (0, 18.7)], up, flip(up))
    dh = [(1.5, 4.5), (6.5, M), (1.5, 16.5)]
    rails = lambda a, b: [[(a, 8), (b, 8)], [(a, 13), (b, 13)]]
    s("⇒", *rails(-7, 4.4), dh), s("⇐", *rails(7, -4.4), mirror(dh))
    s("⇔", *rails(-4.4, 4.4), dh, mirror(dh))
    s("↵", [(6, 4), (6, 13), (-6, 13)], [(-1.8, 8.8), (-6, 13), (-1.8, 17.2)])

    # Geometric shapes and marks
    sq = [(-5.5, 5), (5.5, 5), (5.5, 16), (-5.5, 16)]
    tr = [(-5.5, 4), (6, M), (-5.5, 17)]
    tu = [(-6.5, 16), (0, 4.5), (6.5, 16)]
    dia = [(0, 4), (6.5, M), (0, 17), (-6.5, M)]
    for full, empty, p in (("■", "□", sq), ("▶", "▷", tr), ("◀", "◁", mirror(tr)), ("▲", "△", tu),
                           ("▼", "▽", flip(tu)), ("◆", "◇", dia)):
        G[full] = dict(f=[p])
        q = Polygon(p)
        G[empty] = dict(f=[q], cut=[q.buffer(-2 * t, join_style="mitre", mitre_limit=20)])
    G["●"] = dict(r=[(0, M, 5.5, 0)])
    G["○"] = dict(r=[(0, M, 5.5, 5.5 - 2 * t)])
    s("✓", [(-6, 12), (-2, 16.5), (6, 4.5)]), s("✗", [(-5, 5), (5, 16)], [(5, 5), (-5, 16)])
    G["zero.zero"] = dict(s=[octagon(6, T, B, 3), [(-3, 15.6), (3, 5.4)]], t=t)

    # Superscripts and subscripts share one 9.5-unit-high drawing; subscripts sit 14 units lower
    six = [(2.3, u + 1.2), (1.1, u), (-1.1, u), (-2.5, u + 1.4), (-2.5, E - 1.4), (-1.1, E), (1.1, E), (2.5, E - 1.4), (2.5, 5.4), (1.3, 4.2), (-2.5, 4.2)]
    arch = [(-2.4, 4.6), (-.9, 3.2), (.9, 3.2), (2.4, 4.6), (2.4, 9.5)]
    paren = [(1.2, 0), (-1, 2.2), (-1, 7.2), (1.2, 9.4)]
    sup.update({
        "0": [octagon(2.7, u, E, 1.5)],
        "5": [[(2.7, u), (-2.3, u), (-2.3, 3.9), (1.2, 3.9), (2.6, 5.3), (2.6, E - 1.3), (1.3, E), (-1.2, E), (-2.6, E - 1.3)]],
        "6": [six], "7": [[(-2.7, u), (2.7, u), (-.8, 9.5)]],
        "8": [octagon(2.3, u, 4.6, 1.2), octagon(2.6, 4.6, E, 1.3)],
        "9": [[(-x, 9.5 - y) for x, y in six]],
        "+": [[(-2.8, 5), (2.8, 5)], [(0, 2.2), (0, 7.8)]], "−": [[(-2.8, 5), (2.8, 5)]],
        "=": [[(-2.8, 3.5), (2.8, 3.5)], [(-2.8, 6.5), (2.8, 6.5)]], "(": [paren], ")": [mirror(paren)],
        "a": [[(-2.2, 3.2), (1.2, 3.2), (2.4, 4.4), (2.4, 9.5)], [(2.4, 6), (-1.2, 6), (-2.5, 7.2), (-2.5, E - .9), (-1.3, E), (2.4, E)]],
        "e": [[(-2.5, 6.2), (2.5, 6.2), (2.5, 4.6), (1.1, 3.2), (-1.1, 3.2), (-2.5, 4.6), (-2.5, E - 1.4), (-1.1, E), (2.2, E)]],
        "h": [[(-2.4, 0), (-2.4, 9.5)], arch], "i": [[(0, 3.4), (0, 9.5)]],
        "j": [[(.8, 3.4), (.8, 8.4), (-.4, 9.6 - u / 2), (-1.8, 9.6 - u / 2)]],
        "k": [[(-2.3, 0), (-2.3, 9.5)], [(2.3, 3), (-2.3, 6.8)], [(-.4, 5.4), (2.5, 9.5)]],
        "l": [[(-.8, 0), (-.8, E - 1), (.2, E), (1.5, E)]],
        "m": [[(-3.6, 2.7), (-3.6, 9.5)], [(-3.6, 3.2), (2.4, 3.2), (3.6, 4.4), (3.6, 9.5)], [(0, 3.2), (0, 9.5)]],
        "n": [[(-2.4, 2.7), (-2.4, 9.5)], arch], "o": [octagon(2.6, 3.2, E, 1.5)],
        "p": [[(-2.4, 2.7), (-2.4, 10)], [(-2.4, 3.2), (1.1, 3.2), (2.5, 4.6), (2.5, 6.4), (1.1, 7.8), (-2.4, 7.8)]],
        "r": [[(-1.8, 2.7), (-1.8, 9.5)], [(-1.8, 4.8), (-.2, 3.2), (2.2, 3.2)]],
        "s": [[(2.4, 4.3), (1.3, 3.2), (-1.3, 3.2), (-2.4, 4.3), (-2.4, 5.1), (-1.4, 6.1), (1.4, 6.1), (2.5, 7.1), (2.5, E - 1), (1.4, E), (-1.4, E), (-2.5, E - 1)]],
        "t": [[(-.7, 1), (-.7, E - 1), (.3, E), (2, E)], [(-2.6, 3.4), (2, 3.4)]],
        "u": [[(-2.4, 2.7), (-2.4, E - 1.4), (-1, E), (1, E), (2.4, E - 1.4), (2.4, 2.7)]],
        "v": [[(-2.5, 2.7), (0, 9), (2.5, 2.7)]], "x": [[(-2.4, 2.7), (2.4, 9.5)], [(2.4, 2.7), (-2.4, 9.5)]]})
    dots = {"i": (0, 1), "j": (.8, 1)}
    for chars, keys, dy in (("⁰⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ", "0456789+−=()ni", 0),
                            ("₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓₕₖₗₘₙₚₛₜᵢⱼᵣᵤᵥ", "0123456789+−=()aeoxhklmnpstijruv", 14)):
        for ch, key in zip(chars, keys, strict=True):
            s(ch, *[shift(p, 0, dy) for p in sup[key]], t=u, r=[(x, y + dy, 1, 0) for x, y in [dots[key]]] if key in dots else ())

    # Greek. Unlike Latin, lowercase is drawn as lowercase, because its meaning differs from the capital's.
    H, D = 7, 23.8                     # x-height and descender
    for ch, base in zip("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ", "ABEZHIKMNOPTYX", strict=True):
        G[ch] = dict(c=[(base, 0, 0)])
    G["\u0394"], G["\u03a3"] = dict(c=[("∆", 0, 0)]), dict(c=[("∑", 0, 0)])
    G["\u03bc"] = dict(c=[("µ", 0, 0)])
    s("Γ", [(-5, 21), (-5, T), (6, T)])
    s("Θ", octagon(6, T, B, 3), [(-3, M), (3, M)])
    s("Λ", [(-6, 20.8), (0, .8), (6, 20.8)])
    s("Ξ", [(-6, T), (6, T)], [(-4, M), (4, M)], [(-6, B), (6, B)])
    s("Π", [(-6, 21), (-6, T), (6, T), (6, 21)])
    s("Φ", octagon(6.5, 4, 17, 3), [(0, 0), (0, 21)])
    s("Ψ", [(-6, 0), (-6, 9.5), (-3, 12.5), (3, 12.5), (6, 9.5), (6, 0)], [(0, 0), (0, 21)])
    small = octagon(5.5, H, B, 3)
    tail = [(-3, 18), (3, 18), (5, 20), (5, 21.3), (3.2, 23.1)]
    s("α", [(6.5, H - .2), (1.5, B), (-3, B), (-6, B - 3), (-6, H + 3), (-3, H), (1.5, H), (6.5, 20.8)])
    s("β", [(-6, D), (-6, T + 3), (-3, T), (2, T), (5, T + 3), (5, 6.5), (2, 9.5), (-2, 9.5)], [(2, 9.5), (3, 9.5), (6, 12.5), (6, B - 3), (3, B), (-3, B), (-6, B - 3)])
    s("γ", [(-6, H - .5), (0, 17.5), (6, H - .5)], [(0, 17), (0, D)])
    s("δ", octagon(5.5, 8.5, B, 3), [(4.5, T), (-1, T), (-3, T + 2), (-3, 5), (1, 8.5)])
    s("ε", [(5.5, 8.5), (4, H), (-2.5, H), (-5, 9), (-5, 11.3), (-3, 13.3), (2.5, 13.3)], [(-3, 13.3), (-5.5, 15.3), (-5.5, B - 2.5), (-3, B), (4, B), (5.5, B - 1.5)])
    s("ζ", [(-5, T), (5, T), (-5.5, 11.5), (-5.5, 15.5)] + tail)
    s("η", [(-5.5, H - .5), (-5.5, 21)], [(-5.5, H + 3), (-2.5, H), (2.5, H), (5.5, H + 3), (5.5, D)])
    s("θ", octagon(5, T, B, 3), [(-5, M), (5, M)])
    s("ι", [(0, H - .5), (0, B - 2), (2, B), (4, B)])
    s("κ", [(-5, H - .5), (-5, 21)], [(5, H - .2), (-5, 14.5)], [(-1.2, 11.7), (5.4, 20.8)])
    s("ν", [(-5.5, H - .5), (0, 19.7), (5.5, H - .5)])
    s("ξ", [(4.5, T), (-2.5, T), (-4.5, T + 2), (-4.5, 6), (-2.5, 8), (3, 8)], [(-2.5, 8), (-5.5, 10.8), (-5.5, 15.5)] + tail)
    s("ο", small)
    s("ρ", [(-5.5, D), (-5.5, H + 3), (-2.5, H), (2.5, H), (5.5, H + 3), (5.5, B - 3), (2.5, B), (-2.5, B), (-5.5, B - 3)])
    s("σ", shift(octagon(5.2, H, B, 3), -1), [(0, H), (7, H)])
    s("ς", [(5.5, H + 2), (3.5, H), (-2.5, H), (-5.5, H + 3), (-5.5, 15.5)] + tail)
    s("τ", [(-6, H), (6, H)], [(0, H), (0, B - 2), (2, B), (4, B)])
    s("υ", [(-5.5, H - .5), (-5.5, B - 3), (-2.5, B), (2.5, B), (5.5, B - 3), (5.5, H - .5)])
    s("φ", [(-3, H), (-6, H + 3), (-6, B - 3), (-3, B), (3, B), (6, B - 3), (6, H + 3), (3, H), (0, H + 3), (0, D)])
    s("χ", [(-5.5, H - .3), (5.5, D - .5)], [(5.5, H - .3), (-5.5, D - .5)])
    s("ψ", [(-6, H - .5), (-6, 14.5), (-3, 17.5), (3, 17.5), (6, 14.5), (6, H - .5)], [(0, 4), (0, D)])
    s("ω", [(-4, H), (-6.5, H + 3), (-6.5, B - 2.5), (-4.2, B), (-2.3, B), (0, B - 2.5), (2.3, B), (4.2, B), (6.5, B - 2.5), (6.5, H + 3), (4, H)], [(0, 12), (0, B - 2.5)])
    s("ϑ", [(-6.8, 10.5), (-4.5, 12.5), (6.8, 12.5)], [(-4.5, 12.5), (-4.5, B - 3), (-1.5, B), (1.5, B), (4.5, B - 3), (4.5, T + 3), (2, T), (-1, T), (-3, T + 2), (-3, 6), (-1, 8), (4.5, 8)])
    s("ϕ", octagon(6, H, B, 3), [(0, 3), (0, D)])
    s("ϵ", [(5, H), (-2, H), (-5.5, H + 3.5), (-5.5, B - 3.5), (-2, B), (5, B)], [(-5.5, 13.7), (4, 13.7)])

    # Scientific notation
    prime = [(1.2, .3), (-.8, 6.5)]
    for ch, xs in (("′", (0,)), ("″", (-2, 2)), ("‴", (-3.8, 0, 3.8))):
        s(ch, *[shift(prime, x) for x in xs])
    G["⋅"], G["∙"], G["∗"] = dict(c=[("·", 0, 0)]), dict(c=[("·", 0, 0)]), dict(c=[("*", 0, 0)])
    G["∘"] = dict(r=[(0, M, 3.2, 3.2 - 2 * t)])
    s("∝", [(6.5, H), (4.5, H), (-1.5, 14), (-4, 14), (-6, 12), (-6, 9), (-4, H), (-1.5, H), (4.5, 14), (6.5, 14)])
    s("∓", [(-5.5, 3), (5.5, 3)], [(-5.5, 12.5), (5.5, 12.5)], [(0, 7), (0, 18)])
    less = [(1.5, 4.5), (-6.5, M), (1.5, 16.5)]
    s("≪", less, shift(less, 5.5)), s("≫", mirror(less), mirror(shift(less, 5.5)))
    s("∼", wave), s("≃", shift(wave, 0, -2.8), [(-5.5, 14), (5.5, 14)])
    s("≅", shift(wave, 0, -5), [(-5.5, 11.5), (5.5, 11.5)], [(-5.5, 16), (5.5, 16)])
    s("≲", le, shift(wave, 0, 6.5)), s("≳", mirror(le), shift(wave, 0, 6.5))
    s("≢", *[[(-5.5, y), (5.5, y)] for y in (5.5, M, 15.5)], [(3, 1.5), (-3, 19.5)])
    s("≐", *eq, r=[ring(0, 3.8)])
    s("∠", [(5.5, 4.5), (-5.5, 16.5), (6.5, 16.5)])
    s("⊥", [(-6, 17), (6, 17)], [(0, 4), (0, 17)]), s("∥", [(-2.8, 2), (-2.8, 19)], [(2.8, 2), (2.8, 19)])
    G["∴"] = dict(r=[ring(0, 6), ring(-4.5, 15), ring(4.5, 15)])
    G["∵"] = dict(r=[ring(0, 15), ring(-4.5, 6), ring(4.5, 6)])
    disc = octagon(6.5, 4, 17, 3.8)
    s("⊕", disc, [(-6.5, M), (6.5, M)], [(0, 4), (0, 17)])
    s("⊗", disc, [(-4.6, 5.9), (4.6, 15.1)], [(4.6, 5.9), (-4.6, 15.1)]), s("⊙", disc, r=[(0, M, 1.8, 0)])
    integral = [(3, T + 1.8), (2, T), (1.4, T), (0, T + 1.8), (0, B - 1.8), (-1.4, B), (-2, B), (-3, B - 1.8)]
    s("∬", shift(integral, -2.8), shift(integral, 2.8), t=u)
    s("∭", *[shift(integral, x) for x in (-4.6, 0, 4.6)], t=u)
    s("∮", *G["∫"]["s"], octagon(3.8, 6.8, 14.2, 2.2))
    for ch, d in (("∛", "3"), ("∜", "4")):
        root = unary_union([LineString(p).buffer(t, cap_style="flat", join_style="bevel") for p in G["√"]["s"]])
        G[ch] = dict(f=[root], s=[[(x * .8 - 5.2, y * .8 + .2) for x, y in p] for p in sup[d]], t=u)
    slash = [(3.5, 1.5), (-3.5, 19.5)]
    s("∉", *G["∈"]["s"], slash), s("⊄", sub, slash), s("∋", mirror(sub), [(5.5, M), (-4.5, M)])
    s("⊆", shift(sub, 0, -2.5), [(-5.5, 18), (5.5, 18)]), s("⊇", mirror(shift(sub, 0, -2.5)), [(-5.5, 18), (5.5, 18)])
    s("∄", *G["∃"]["s"], [(4, -2), (-4, 23)]), s("∖", [(-4, 3), (4, 18)])
    s("⊢", [(-5.5, 3), (-5.5, 18)], [(-5.5, M), (6, M)]), s("⊨", [(-5.5, 3), (-5.5, 18)], [(-5.5, 8), (6, 8)], [(-5.5, 13), (6, 13)])
    F = 21 - u
    stem = [(-6.5, u), (-3.2, u), (-3.2, F), (-6.5, F), (-6.5, u), (-3.2, u)]
    s("ℕ", stem, [(-3.2, u), (6, F - .3)], [(6, 0), (6, 21)], t=u)
    s("ℤ", [(-6, u), (6, u), (-2.6, F), (6, F)], [(2.6, u), (-6, F), (-2.6, F)], t=u)
    s("ℙ", stem, [(-3.2, u), (3, u), (6, u + 3), (6, 8.5), (3, 11.5), (-3.2, 11.5)], t=u)
    s("ℝ", *G["ℙ"]["s"], [(.8, 11.5), (6, 20.8)], t=u)
    s("ℂ", [(6, u + 3), (3, u), (-3, u), (-6, u + 3), (-6, F - 3), (-3, F), (3, F), (6, F - 3)], [(-2.6, u), (-2.6, F)], t=u)
    s("ℚ", octagon(6, u, F, 3), [(-2.6, u), (-2.6, F)], [(1.5, 15), (6.8, 21.8)], t=u)
    s("ℎ", [(-5, 0), (-5, 21)], [(-5, 11), (-2, 8), (2.5, 8), (5.5, 11), (5.5, 21)])
    s("ℏ", *G["ℎ"]["s"], [(-8, 5), (.5, 3)])
    s("ℓ", [(-4.8, 15), (3, 6), (3, T + 2), (1.5, T), (0, T), (-1.8, T + 2.2), (-1.8, B - 2.5), (0, B), (2.5, B), (4.5, B - 2)])
    s("⟨", [(2.5, -1.5), (-2.5, M), (2.5, 22.5)]), s("⟩", [(-2.5, -1.5), (2.5, M), (-2.5, 22.5)])
    s("‖", [(-2.4, -2.5), (-2.4, 23.5)], [(2.4, -2.5), (2.4, 23.5)])
    ceil = [(4, -1.5), (-2.5, -1.5), (-2.5, 22.5)]
    s("⌈", ceil), s("⌉", mirror(ceil)), s("⌊", flip(ceil)), s("⌋", mirror(flip(ceil)))
    barb = [(-7, 8), (6.8, 8), (2.3, 3.5)]
    turned = [(-x, 21 - y) for x, y in barb]
    s("⇌", barb, turned), s("⇋", mirror(barb), mirror(turned))
    s("↦", [(-7, M), (6.5, M)], head, [(-6.5, 6.5), (-6.5, 14.5)])
    ne = [[(-5.5, 16), (5.5, 5)], [(-1.5, 5), (5.5, 5), (5.5, 12)]]
    s("↗", *ne), s("↘", *map(flip, ne)), s("↖", *map(mirror, ne)), s("↙", *[mirror(flip(p)) for p in ne])

    # Technical drawing: geometric tolerances and hole callouts
    s("⌀", [(-5.8, 19.3), (5.8, 1.7)], r=[(0, M, 6, 6 - 2 * t)])
    s("⌖", [(-7.8, M), (7.8, M)], [(0, 2.7), (0, 18.3)], r=[(0, M, 4.8, 4.8 - 2 * t)])
    skew = [(-7, 15.5), (-2.5, 5.5), (7, 5.5), (2.5, 15.5)]
    s("⏥", skew + skew[:2]), s("⏤", [(-7, M), (7, M)])
    dome = [(-6.5, 15), (-6.5, 11), (-3, 6.5), (3, 6.5), (6.5, 11), (6.5, 15)]
    s("⌒", dome), s("⌓", dome + dome[:2])
    side = lambda k: [(k * 4.1 - 4, 10.5 + k * 2.4 + 6.8), (k * 4.1 + 4, 10.5 + k * 2.4 - 6.8)]
    s("⌭", side(-1), side(1), r=[(0, M, 4, 4 - 2 * t)])
    s("⌯", [(-3.8, 6), (3.8, 6)], [(-7.2, M), (7.2, M)], [(-3.8, 15), (3.8, 15)])
    run = [[(-6.8, 16.5), (.2, 5.5)], [(-3.6, 7), (.2, 5.5), (.8, 9.8)]]
    s("⌰", *run, *[shift(p, 5.8) for p in run], [(-6.8, 16.5), (-1, 16.5)], t=u)
    G["⏊"] = dict(c=[("⊥", 0, 0)])
    s("⌴", [(-6, 5), (-6, 16), (6, 16), (6, 5)]), s("⌵", [(-6, 5), (0, 16), (6, 5)])
    s("↧", [(-5, 3.5), (5, 3.5)], [(0, 3.5), (0, 17.5)], [(-4.2, 13), (0, 17.5), (4.2, 13)])

    # Powerline
    s("\ue0a0", [(-4, 0), (-4, 21)], [(4.5, 3), (4.5, 9), (-4, 15)], [(1, 6), (4.5, 2), (8, 6)])
    wide = [(-X, TOP), (X, MID), (-X, BOT)]
    G["\ue0b0"], G["\ue0b2"] = dict(f=[wide]), dict(f=[mirror(wide)])
    s("\ue0b1", wide), s("\ue0b3", mirror(wide))
    for g in ("\ue0b1", "\ue0b3"):
        G[g]["clip"] = box(-X, TOP, X, BOT)
    for c in range(0x2500, 0x2580):
        G[chr(c)] = box_drawing(ud.name(chr(c))[13:], t)
    G.update(blocks())
    return G


def box_drawing(name, t):
    clip = box(-X, TOP, X, BOT)
    if "DIAGONAL" in name:
        a, b = [(-X, BOT), (X, TOP)], [(-X, TOP), (X, BOT)]
        a, b = [[(x * 1.2, MID + (y - MID) * 1.2) for x, y in p] for p in (a, b)]
        return dict(s=[a] if "UPPER RIGHT" in name else [b] if "UPPER LEFT" in name else [a, b], t=t, clip=clip)
    if "ARC" in name:
        sx, sy = 1 if "RIGHT" in name else -1, 1 if "DOWN" in name else -1
        return dict(s=[[(0, BOT if sy > 0 else TOP), (0, MID + 4 * sy), (4 * sx, MID), (X * sx, MID)]], t=t)
    th = {"LIGHT": 2 * t, "SINGLE": 2 * t, "HEAVY": 4 * t}
    arms = {}
    parts = [p.split() for p in name.split(" AND ")]
    weight = lambda p: next((w for w in p if w in (*th, "DOUBLE") and not ("DASH" in p and w == "DOUBLE")), None)
    if "DASH" in name:
        p = name.split()
        n = {"DOUBLE": 2, "TRIPLE": 3, "QUADRUPLE": 4}[p[1]]
        h = th[p[0]] / 2
        lo, size = (-X, CELL) if "HORIZONTAL" in p else (TOP, BOT - TOP)
        seg = size / n
        f = [(lo + seg * (i + .2), lo + seg * (i + .8)) for i in range(n)]
        return dict(f=[box(a, MID - h, b, MID + h) if "HORIZONTAL" in p else box(-h, a, h, b) for a, b in f])
    default = next(w for w in map(weight, parts) if w)
    for p in parts:
        for word in p:
            for d in {"HORIZONTAL": "LR", "VERTICAL": "UD", "LEFT": "L", "RIGHT": "R", "UP": "U", "DOWN": "D"}.get(word, ""):
                arms[d] = weight(p) or default
    o = 3.5 * t if t < 1 else 2.6      # offset of each rail of a double line
    ray = {"R": (1, 0), "L": (-1, 0), "D": (0, 1), "U": (0, -1)}

    def bar(d, start, h):
        dx, dy = ray[d]
        end = X if dx else (BOT - MID)
        if dx:
            return box(min(dx * start, dx * end), MID - h, max(dx * start, dx * end), MID + h)
        return box(-h, MID + min(dy * start, dy * end), h, MID + max(dy * start, dy * end))

    band, channel, single = [], [], []
    for d, w in arms.items():
        cross = [arms.get(k) for k in ("UD" if d in "LR" else "LR")]
        opposite = arms.get({"L": "R", "R": "L", "U": "D", "D": "U"}[d])
        if w == "DOUBLE":
            if "DOUBLE" in cross:
                band.append(bar(d, -o - t, o + t)), channel.append(bar(d, -o + t, o - t))
            else:
                start = -t if any(cross) else 0
                band.append(bar(d, start, o + t)), channel.append(bar(d, start, o - t))
        else:
            if "DOUBLE" in cross:
                start = 0 if opposite else o if all(cross) else -o - t
            else:
                start = -max([th[c] / 2 for c in cross if c], default=0)
            single.append(bar(d, start, th[w] / 2))
    shape = unary_union(band).difference(unary_union(channel)) if band else Polygon()
    return dict(f=[unary_union([shape, *single])])


def blocks():
    G = {}
    H = BOT - TOP
    r = lambda x0, y0, x1, y1: box(-X + CELL * x0, TOP + H * y0, -X + CELL * x1, TOP + H * y1)
    G["▀"], G["▐"] = r(0, 0, 1, .5), r(.5, 0, 1, 1)
    for i in range(1, 9):
        G[chr(0x2580 + i)] = r(0, 1 - i / 8, 1, 1)
        G[chr(0x2590 - i)] = r(0, 0, i / 8, 1)
    G["▔"], G["▕"] = r(0, 0, 1, 1 / 8), r(7 / 8, 0, 1, 1)
    q = [r(0, 0, .5, .5), r(.5, 0, 1, .5), r(0, .5, .5, 1), r(.5, .5, 1, 1)]   # UL UR LL LR
    for c, k in zip(range(0x2596, 0x25A0), ((2,), (3,), (0,), (0, 2, 3), (0, 3), (0, 1, 2), (0, 1, 3), (1,), (1, 2), (1, 2, 3))):
        G[chr(c)] = unary_union([q[i] for i in k])
    nx, ny = 6, 12
    dot = lambda i, j, m: r((i + .5 - m) / nx, (j + .5 - m) / ny, (i + .5 + m) / nx, (j + .5 + m) / ny)
    grid = [(i, j) for i in range(nx) for j in range(ny)]
    G["░"] = unary_union([dot(i, j, .22) for i, j in grid])
    G["▒"] = unary_union([dot(i, j, .35) for i, j in grid])
    G["▓"] = r(0, 0, 1, 1).difference(unary_union([dot(i, j, .25) for i, j in grid]))
    return {k: dict(f=[v]) for k, v in G.items()}


def drawn_ligatures(W):
    """Strokes centred on the middle of the whole sequence."""
    t = 1 if W == "Bold" else .5
    M = 10.5
    half = lambda n: (n - 1) * X + 6.5
    L = {}

    def arrow(seq, left, right, double=False):
        h = half(len(seq))
        tip = [(h - 5, 5.5), (h, M), (h - 5, 15.5)] if not double else [(h - 6, 3.8), (h, M), (h - 6, 17.2)]
        if double:
            a, b = (-h + 2.3 if left else -h), (h - 2.3 if right else h)
            s = [[(a, 8), (b, 8)], [(a, 13), (b, 13)]]
        else:
            s = [[(-h, M), (h, M)]]
        L[seq] = s + [tip] * right + [mirror(tip)] * left

    for seq in ("->", "-->", "<-", "<--", "<->", "<-->"):
        arrow(seq, seq[0] == "<", seq[-1] == ">")
    for seq in ("=>", "==>", "<==", "<=>", "<==>"):
        arrow(seq, seq[0] == "<", seq[-1] == ">", True)
    for seq, ys in (("==", (8, 13)), ("===", (5.5, M, 15.5)), ("!=", (8, 13)), ("!==", (5.5, M, 15.5))):
        h = half(len(seq)) - 1
        L[seq] = [[(-h, y), (h, y)] for y in ys] + ([[(3.5, 2), (-3.5, 19)]] if seq[0] == "!" else [])
    ge = [(-8.5, 2), (8.5, 7.5), (-8.5, 13)]
    L[">="], L["<="] = [ge, [(-9, 17.5), (9, 17.5)]], [mirror(ge), [(-9, 17.5), (9, 17.5)]]
    pipe = [(-4, 15), (-8, 17.2), (-8, 3.8), (8, M), (-8, 17.2), (-8, 6)]
    L["|>"], L["<|"] = [pipe], [mirror(pipe)]
    a = -1.5 * CELL
    L["<!--"] = [[(a + 2 * CELL - 5.5, M), (-a + 5.5, M)]]
    return t, L


LIGATURES = sorted([*NUDGED, *drawn_ligatures("Regular")[1]], key=lambda q: (-len(q), q))


def liga_name(seq):
    return "_".join(map(n2, seq)) + ".liga"


def features():
    """Each ligature keeps its cells: leading characters become empty spacers and the last one carries
    the whole drawing. Runs of operators that are not exactly the ligature are left alone."""
    out = ["languagesystem DFLT dflt;", "languagesystem latn dflt;", ""]
    for k, seq in enumerate(LIGATURES):
        g = [n2(c) for c in seq]
        before = {seq[0]} if seq in MARKUP | {"::", "..", "..."} else {seq[0], *"=<>|!:+-*/&"} 
        after = {seq[-1]} if seq in MARKUP | {"::", "&&", "||", "??", "!!"} else {seq[-1], *"=<>|"}
        cls = lambda s: "[" + " ".join(sorted(map(n2, s))) + "]"
        marked = " ".join(x + "'" for x in g)
        out += [f"lookup liga_{k} {{", f"  ignore sub {cls(before)} {marked};", f"  ignore sub {marked} {cls(after)};"]
        for i in reversed(range(len(g))):
            to = liga_name(seq) if i == len(g) - 1 else SPACER
            out.append("  sub " + " ".join([SPACER] * i + [g[i] + "'"] + g[i + 1:]) + f" by {to};")
        out += [f"}} liga_{k};", ""]
    out += ["feature calt {"] + [f"  lookup liga_{k};" for k in range(len(LIGATURES))] + ["} calt;", ""]
    out += ["feature zero {", "  sub zero by zero.zero;", "} zero;", "", "feature ss01 {", "  sub zero.zero by zero;", "} ss01;", ""]
    return "\n".join(out)


def ligature_glyphs(W):
    t, drawn = drawn_ligatures(W)
    G = {SPACER: {}}
    for seq in LIGATURES:
        n = len(seq)
        if seq in drawn:
            G[liga_name(seq)] = dict(s=[shift(p, -(n - 1) * X) for p in drawn[seq]], t=t)
            if seq == "<!--":
                G[liga_name(seq)]["c"] = [("<", -3 * CELL + 1.5, 0), ("!", -2 * CELL, 0)]
        else:
            G[liga_name(seq)] = dict(c=[(c, (i - n + 1) * CELL + d, 0) for i, (c, d) in enumerate(zip(seq, NUDGED[seq]))])
    return G


# --- Outlines -----------------------------------------------------------------------------------

def play(contour, pen):
    for op, args in contour:
        getattr(pen, op)(*args)


def circle(x, y, r):
    k = r * .5522847
    return [("moveTo", ((x + r, y),)),
            ("curveTo", ((x + r, y + k), (x + k, y + r), (x, y + r))), ("curveTo", ((x - k, y + r), (x - r, y + k), (x - r, y))),
            ("curveTo", ((x - r, y - k), (x - k, y - r), (x, y - r))), ("curveTo", ((x + k, y - r), (x + r, y - k), (x + r, y))),
            ("closePath", ())]


def contours(g):
    """Integer font-unit contours, outer ones counter-clockwise."""
    parts = [LineString(p).buffer(g["t"], cap_style="flat", join_style="bevel") for p in g.get("s", ())]
    parts += [p if hasattr(p, "geom_type") else Polygon(p) for p in g.get("f", ())]
    shape = unary_union(parts)
    if g.get("cut"):
        shape = shape.difference(unary_union(g["cut"]))
    if g.get("clip") is not None:
        shape = shape.intersection(g["clip"])
    pt = lambda p: (round(275 + p[0] * K), round(700 - p[1] * K))
    out = []
    for poly in getattr(shape, "geoms", [shape]):
        if poly.is_empty:
            continue
        for ring, hole in [(poly.exterior, False), *((r, True) for r in poly.interiors)]:
            q = [pt(p) for p in ring.coords[:-1]]
            q = [p for i, p in enumerate(q) if p != q[i - 1]]
            q = [p for i, p in enumerate(q) if (p[0] - q[i - 1][0]) * (q[(i + 1) % len(q)][1] - p[1]) != (p[1] - q[i - 1][1]) * (q[(i + 1) % len(q)][0] - p[0])]
            if len(q) > 2:
                out.append(([("moveTo", (q[0],))] + [("lineTo", (p,)) for p in q[1:]] + [("closePath", ())], hole))
    for x, y, r, inner in g.get("r", ()):
        for rad, hole in ((r, False), (inner, True)):
            if rad:
                out.append(([(op, tuple(map(pt, a))) for op, a in circle(x, y, rad)], hole))
    result = []
    for c, hole in out:
        area = AreaPen()
        play(c, area)
        if (area.value > 0) == hole:
            rec = RecordingPen()
            play(c, ReverseContourPen(rec))
            c = rec.value
        result.append(c)
    return result


def transforms(g):
    for base, dx, dy, *turn in g.get("c", ()):
        name = n2(base) if len(base) == 1 else base
        yield name, (-1, 0, 0, -1, 550, 700) if turn else (1, 0, 0, 1, round(dx * K), round(-dy * K))


def svg(ufo, glyph, path):
    rec = DecomposingRecordingPen(ufo)
    glyph.draw(rec)
    b = BoundsPen(None)
    rec.replay(b)
    x0, y0, x1, y1 = b.bounds
    f = lambda v: ("%.6f" % (v + 0.0)).rstrip("0").rstrip(".")
    p = SVGPathPen(None, ntos=lambda v: "0" if f(v) == "-0" else f(v))
    rec.replay(TransformPen(p, (1 / K, 0, 0, -1 / K, -x0 / K, y1 / K)))
    w, h = f((x1 - x0) / K), f((y1 - y0) / K)
    with open(path, "w") as fh:
        fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg width="{w}" height="{h}" fill="none" version="1.1" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">\n    <path d="{p.getCommands()}" fill="#000"/>\n</svg>\n')


def main():
    fea = features()
    for W in ("Regular", "Bold"):
        chars = characters(W)
        todo = [((n2(k) if len(k) == 1 else k), [ord(k)] if len(k) == 1 else [], g) for k, g in chars.items()]
        todo += [(k, [], g) for k, g in ligature_glyphs(W).items()]
        # The digit 0 is slashed; the original plain "zero" glyph is reached through ss01.
        todo = [(n, [0x30] if n == "zero.zero" else codes, g) for n, codes, g in todo]
        outlines = {n: contours(g) for n, _, g in todo}

        path = f"sources/HornetDisplay-{W}.ufo"
        ufo = Font.open(path)
        ufo["space"].unicodes, ufo["hyphen"].unicodes = [0x20, 0xA0], [0x2D, 0xAD, 0x2010, 0x2011]
        ufo["zero"].unicodes = []
        for n, codes, g in todo:
            gl = ufo[n] if n in ufo else ufo.newGlyph(n)
            gl.clear()
            gl.width, gl.unicodes = 550, codes
            pen = gl.getPen()
            for c in outlines[n]:
                play(c, pen)
            for base, tr in transforms(g):
                pen.addComponent(base, tr)
        ufo.glyphOrder = list(dict.fromkeys([*ufo.glyphOrder, *(n for n, *_ in todo)]))
        ufo.features.text = fea
        ufo.info.versionMajor, ufo.info.versionMinor = VERSION
        ufo.save(path, overwrite=True)

        for n, codes, g in todo:
            # Lowercase shares the capital's drawing; box drawing, blocks and Powerline depend on cell position.
            if codes and not (0x2500 <= codes[0] < 0x25A0 or codes[0] >= 0xE000) and not (chr(codes[0]).islower() and "c" in g):
                svg(ufo, ufo[n], "svg/%s-%s.svg" % ("0-slashed" if n == "zero.zero" else ud.name(chr(codes[0])).lower().replace(" ", "-"), W))

        for ext in ("ttf", "woff", "woff2"):
            file = f"HornetDisplay-{W}.{ext}"
            f = TTFont(file, recalcTimestamp=False)
            for n, codes, g in todo:
                pen = TTGlyphPen(f["glyf"])
                quad = Cu2QuPen(pen, .5, reverse_direction=True)
                for c in outlines[n]:
                    play(c, quad)
                comps = list(transforms(g))
                if comps and outlines[n]:          # TrueType glyphs cannot mix contours and components
                    gs = f.getGlyphSet()
                    for base, tr in comps:
                        gs[base].draw(TransformPen(pen, tr))
                else:
                    for base, tr in comps:
                        pen.addComponent(base, tr)
                gl = pen.glyph()
                f["glyf"][n] = gl
                gl.recalcBounds(f["glyf"])
                f["hmtx"][n] = (550, getattr(gl, "xMin", 0))
                f["GDEF"].table.GlyphClassDef.classDefs[n] = 1
                for sub in f["cmap"].tables:
                    if sub.platformID != 1:
                        for c in codes:
                            sub.cmap[c] = n
            for sub in f["cmap"].tables:
                if sub.platformID != 1:
                    sub.cmap[0xA0] = "space"
                    sub.cmap.update(dict.fromkeys((0xAD, 0x2010, 0x2011), "hyphen"))
            f.setGlyphOrder(list(f["glyf"].glyphOrder))
            addOpenTypeFeaturesFromString(f, fea, tables=["GSUB"])
            f["OS/2"].recalcUnicodeRanges(f)
            f["OS/2"].recalcCodePageRanges(f)
            f["OS/2"].usMaxContext = 5
            version = "%d.%03d" % VERSION
            f["head"].fontRevision = float(version)
            for rec in f["name"].names:
                if rec.nameID in (3, 5):
                    rec.string = re.sub(r"Version \d+\.\d+", "Version " + version, rec.toUnicode())
            f.save(file)
        print(W, len(todo), "scripted glyphs,", len(LIGATURES), "ligatures")


if __name__ == "__main__":
    main()

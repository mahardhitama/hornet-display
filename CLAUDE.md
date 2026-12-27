# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Hornet Display is a monospaced display typeface in two weights, Regular and Bold (MIT licensed). The repository holds glyph outlines in `svg/`, editable UFO masters in `sources/` and the compiled fonts (`HornetDisplay-{Regular,Bold}.{ttf,woff,woff2}`) in the root. `index.html` is a standalone specimen built around technical drawing, avionics and programming, and loads the WOFF2 files next to it. Its `<script id="flight">` both drives the cockpit display and is printed on the page as the code sample. The F/A-18 blueprint is hand-traced from NASA drawing EG-0037 in that image's pixel coordinates (69.9 per metre); the plan and front views hold one half each, and the script mirrors them. There is no linter, test suite or package manifest.

## How SVGs, sources and fonts relate

The fonts were originally exported from FontLab 8 (version string `FL801`), and the FontLab project file is not in the repository. `sources/build_glyphs.py` is the source for every glyph beyond printable ASCII and `°`, and for the ligatures. It writes them to the UFOs, the SVGs and all six shipped fonts, leaves other glyphs untouched, and is safe to rerun. Its `VERSION` constant sets the version in the fonts and UFOs; raise it for every release:

```
pip install 'fonttools[woff]' shapely ufoLib2
python sources/build_glyphs.py
```

Edit those glyphs in the script, not in the UFOs, or the next run overwrites the change. After adding characters or ligatures, also add them to the `groups` and `ligatures` lists and the counts in `index.html`.

The UFOs in `sources/` are a reconstruction made from the SVGs and TTFs, not the original project: one UFO per weight plus a designspace file, which FontLab can open. Editing an SVG does not change the sources or the fonts. A glyph change is complete only when the SVG, the UFO and the TTF, WOFF and WOFF2 files for that weight have all been updated; if they cannot be, say so.

Compile test TTFs from the sources (requires `pip install fontmake`):

```
fontmake -u sources/*.ufo -o ttf --output-dir build --keep-overlaps
```

The result matches the shipped fonts except for slight differences in curved glyphs and the absence of TrueType hinting, which the shipped fonts have for their original glyphs.

## SVG conventions

- One file per glyph per weight: `svg/<name>-<Weight>.svg`. Every glyph exists in both weights. Lowercase letters, box drawing, blocks, Powerline symbols and ligatures have no SVGs.
- `<name>` is the character itself for `A`–`Z` and `0`–`9`, and the hyphenated lowercase Unicode character name for symbols (`full-stop`, `low-line`, `solidus`). The apostrophe is `apostrophe`. `0` is the plain zero and `0-slashed` the default slashed one.
- Each file contains a single `<path>` with `fill="#000"`. Shapes are filled outlines, not strokes.
- `width`, `height` and `viewBox` are cropped to the glyph's bounds, so the SVGs carry no side bearings or baseline position. Those exist only in the fonts.
- Capitals and digits are 21 units tall. Straight stems are 1 unit thick in Regular and 2 units in Bold.

## Font metrics

- 1000 units per em, ascender 850, descender -100, line gap 100.
- 21 SVG units map to the 700-unit cap height, so 1 SVG unit is about 33.33 font units.
- Every printable character, including space, has an advance width of 550. Capitals are centred in that width.
- Lowercase `a`–`z` are mapped to glyphs with the same outlines as the capitals and have no SVGs of their own. In the UFOs they are components of the capitals; in the shipped fonts they are separate copies, so a change to a capital there must also be made to its lowercase glyph.
- Coverage: printable ASCII, Windows-1252 (Western European), `ẞ`, Greek without accents, superscripts and subscripts, maths and scientific symbols, geometric tolerance symbols, arrows and shapes, box drawing and block elements (U+2500–U+259F) and five Powerline symbols.
- Lowercase Greek and the superscript and subscript letters are drawn as true lowercase, unlike Latin.
- Accented letters are components: base letter plus a `*comb.case` mark.
- Box drawing and block glyphs span -150 to 900, the full line height including the line gap, so they join vertically.
- Ligatures are in `calt`. The leading characters become an empty `liga.spacer` and the last one becomes a wide glyph (`*.liga`) that extends to the left, so every cell stays 550 wide. The digit 0 maps to the slashed `zero.zero` glyph; `ss01` gives the original plain `zero`.
- Only space, letters, digits and `" % ' ( ) * + , - . / : = ? \ _ °` come from the original FontLab export. All other glyphs were added with fontTools. They have no TrueType hinting, and a fresh export from the original FontLab project would drop them.

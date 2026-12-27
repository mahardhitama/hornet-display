# Hornet Display

[![Hornet Display lettering beside a blueprint of an F/A-18](preview.png)](https://mahardhitama.github.io/hornet-display/)

A monospaced typeface for technical drawing, avionics and programming, modelled on the cockpit displays of the F/A-18 Hornet. Two weights, one line thickness, capitals only.

**[See the interactive specimen](https://mahardhitama.github.io/hornet-display/)**

## Download

| Weight | Desktop | Web |
| --- | --- | --- |
| Regular | [TTF](HornetDisplay-Regular.ttf) | [WOFF2](HornetDisplay-Regular.woff2), [WOFF](HornetDisplay-Regular.woff) |
| Bold | [TTF](HornetDisplay-Bold.ttf) | [WOFF2](HornetDisplay-Bold.woff2), [WOFF](HornetDisplay-Bold.woff) |

Use Bold for small text and screen readouts. Regular draws a line half as thick and suits large sizes.

## What's in it

- 613 characters: ASCII, Western European (Windows-1252), Greek, superscripts and subscripts, maths, technical drawing symbols, arrows, box drawing, block elements and five Powerline symbols.
- 48 programming ligatures, such as `->`, `=>`, `!==` and `<=`. They are on by default and never shift a column.
- A slashed zero by default. Stylistic set `ss01` brings back the plain one.
- No Latin lowercase. Lowercase letters are drawn as capitals, so `Foo` and `foo` look the same. Lowercase Greek has its own shapes.

## Use on the web

```css
@font-face {
  font-family: "Hornet Display";
  src: url("HornetDisplay-Regular.woff2") format("woff2");
  font-weight: 400;
}
@font-face {
  font-family: "Hornet Display";
  src: url("HornetDisplay-Bold.woff2") format("woff2");
  font-weight: 700;
}

.readout {
  font-family: "Hornet Display", monospace;
  /* font-feature-settings: "ss01";   plain zero */
  /* font-variant-ligatures: none;    no ligatures */
}
```

## On a display

The original cockpit lettering next to both weights:

![Radar display in the original lettering, Hornet Display Regular and Hornet Display Bold](https://user-images.githubusercontent.com/61280817/210307895-1222a5d7-a69e-431f-93b3-36e8fb358095.png)

## Build

`sources/` holds UFO masters for font editors that read UFO, such as FontLab, Fontra and FontForge. They were reconstructed from the published fonts and SVGs. `svg/` holds most outlines as separate files.

Most characters beyond ASCII, and all the ligatures, are drawn by a script. To change them, edit the script and run:

```sh
pip install 'fonttools[woff]' shapely ufoLib2
python sources/build_glyphs.py
```

This updates the UFOs, the SVGs and all six font files.

## Credits

The original typeface is by [Mørkvitnir (0x408)](https://github.com/0x408/hornet-display). This fork adds the extended character set, ligatures, sources and specimen. The aircraft outline is traced from a public-domain NASA drawing, EG-0037.

Released under the [MIT licence](LICENSE).

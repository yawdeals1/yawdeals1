"""Builds the profile README artwork (assets/*.svg) for github.com/yawdeals1.

Text is converted to outlines with fontTools so the SVGs render identically everywhere
(GitHub serves README images through a proxy that can't load web fonts).

Run:  python -I tools/build.py
"""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "fonts" / "Archivo.ttf"
OUT = ROOT / "assets"


# ---------------------------------------------------------------- type

class Face:
    def __init__(self, wght, wdth):
        f = instantiateVariableFont(TTFont(FONT), {"wght": wght, "wdth": wdth})
        self.upm = f["head"].unitsPerEm
        self.cmap = f.getBestCmap()
        self.hmtx = f["hmtx"]
        self.glyphs = f.getGlyphSet()
        self.kern = self._kerning(f)

    def _kerning(self, f):
        pairs, classes = {}, []
        if "GPOS" not in f:
            return lambda a, b: 0
        for lookup in f["GPOS"].table.LookupList.Lookup:
            for st in lookup.SubTable:
                if lookup.LookupType == 9:
                    if st.ExtensionLookupType != 2:
                        continue
                    st = st.ExtSubTable
                elif lookup.LookupType != 2:
                    continue
                cov = st.Coverage.glyphs
                if st.Format == 1:
                    for i, first in enumerate(cov):
                        for rec in st.PairSet[i].PairValueRecord:
                            v = getattr(rec.Value1, "XAdvance", 0) if rec.Value1 else 0
                            if v:
                                pairs.setdefault((first, rec.SecondGlyph), v)
                else:
                    classes.append((set(cov), st.ClassDef1.classDefs, st.ClassDef2.classDefs, st.Class1Record))

        def kern(a, b):
            if (a, b) in pairs:
                return pairs[(a, b)]
            for cov, c1, c2, recs in classes:
                if a in cov:
                    r = recs[c1.get(a, 0)].Class2Record[c2.get(b, 0)]
                    v = getattr(r.Value1, "XAdvance", 0) if r.Value1 else 0
                    if v:
                        return v
            return 0
        return kern

    def _names(self, text):
        return [self.cmap.get(ord(c), ".notdef") for c in text]

    def width(self, text, size, tracking=0):
        names = self._names(text)
        units = sum(self.hmtx[n][0] for n in names)
        units += sum(self.kern(a, b) for a, b in zip(names, names[1:]))
        return units * size / self.upm + tracking * max(len(text) - 1, 0)

    def path(self, text, size, x, y, anchor="start", tracking=0):
        """SVG path data for `text` with its baseline at y."""
        w = self.width(text, size, tracking)
        if anchor == "middle":
            x -= w / 2
        elif anchor == "end":
            x -= w
        s = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        names = self._names(text)
        cx = x
        for i, n in enumerate(names):
            self.glyphs[n].draw(TransformPen(pen, (s, 0, 0, -s, cx, y)))
            cx += self.hmtx[n][0] * s + tracking
            if i + 1 < len(names):
                cx += self.kern(n, names[i + 1]) * s
        return pen.getCommands()

    def wrap(self, text, size, max_w):
        lines, cur = [], ""
        for word in text.split():
            trial = f"{cur} {word}".strip()
            if cur and self.width(trial, size) > max_w:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        return lines + ([cur] if cur else [])


WIDE = Face(820, 125)      # the name, project names
NARROW = Face(560, 72)     # pin labels
TEXT = Face(400, 100)      # body copy
TEXT_MED = Face(560, 100)  # small facts
MARK = Face(500, 112)      # etched lines on the chip


# ---------------------------------------------------------------- palette
# Mirrors GitHub's own foreground/border colours so the art sits natively on the page.
# The one accent is gold: ENIG-plated pads, and a nod to the Gold Coast.

THEMES = {
    "light": dict(fg="#1F2328", muted="#59636E", faint="#818B98", border="#D1D9E0",
                  body="#24272C", body_edge="#3A3F46", mark="#CDD1D6", mark_dim="#8D949C",
                  leg="#A3AAB2", gold="#B7860B", gold_text="#8A6300", pulse="#FFD95A"),
    "dark":  dict(fg="#F0F6FC", muted="#9198A1", faint="#6E7681", border="#3D444D",
                  body="#262B33", body_edge="#4A525C", mark="#D8DCE1", mark_dim="#8B939C",
                  leg="#8B939C", gold="#E3B341", gold_text="#E3B341", pulse="#FFF3C4"),
}

LANG = {"Rust": "#DEA584", "TypeScript": "#3178C6"}


def p(d, fill, extra=""):
    return f'<path d="{d}" fill="{fill}"{extra}/>'


# ---------------------------------------------------------------- hero: the pinout

LEFT_PINS = ["Rust", "TypeScript", "Tauri", "React", "Python", "Java", "Cloudflare Workers", "Postgres"]
RIGHT_PINS = ["Hivetty", "Lectern", "Splitr", "Verbis", "Deploro", "Formwisp", "Spoolr", "Slot Vane"]


def hero(t):
    W, H = 900, 430
    bx0, bx1, by0, by1 = 262, 638, 44, 386
    pitch = 42
    ys = [by0 + 24 + i * pitch for i in range(8)]
    leg = 22
    pad_l, pad_r = 172, 728
    out = []

    # traces + legs + pads + labels, in DIP pin order (1..8 down the left, 9..16 up the right)
    order = []
    for i, y in enumerate(ys):
        order.append(("L", i + 1, y, LEFT_PINS[i]))
    for i, y in enumerate(reversed(ys)):
        order.append(("R", 9 + i, y, RIGHT_PINS[7 - i]))

    for k, (side, num, y, label) in enumerate(order):
        delay = 0.25 + k * 0.07
        if side == "L":
            x_leg, x_tip = bx0 - leg, bx0 - leg
            x1, x2 = pad_l + 6, x_tip
            label_path = NARROW.path(label, 18, pad_l - 16, y + 6.3, anchor="end")
            num_path = TEXT_MED.path(str(num), 10.5, x_tip - 6, y - 7, anchor="end")
            pad_x = pad_l
            legx = bx0 - leg
        else:
            x1, x2 = bx1 + leg, pad_r - 6
            label_path = NARROW.path(label, 18, pad_r + 16, y + 6.3)
            num_path = TEXT_MED.path(str(num), 10.5, bx1 + leg + 6, y - 7)
            pad_x = pad_r
            legx = bx1
        length = abs(x2 - x1)
        # line runs from the chip outward, so the pulse travels from the package to the pad
        lx1, lx2 = (x2, x1) if side == "L" else (x1, x2)
        line = f'x1="{lx1}" y1="{y}" x2="{lx2}" y2="{y}"'
        out.append(
            f'<rect x="{legx}" y="{y - 5}" width="{leg}" height="10" rx="1.5" fill="{t["leg"]}"/>'
            f'<line {line} stroke="{t["gold"]}" stroke-width="2.5"/>'
            # the one moment of motion: a pulse runs out along each trace, in pin order.
            # Both ends of the animation are invisible, so a frozen frame still shows the whole chip.
            f'<line class="pulse" {line} stroke="{t["pulse"]}" stroke-width="3" stroke-linecap="round" '
            f'stroke-dasharray="16 {length + 32}" stroke-dashoffset="{-length - 16}" '
            f'style="--len:{length}px;--d:{delay:.2f}s"/>'
            f'<circle cx="{pad_x}" cy="{y}" r="5.5" fill="none" stroke="{t["gold"]}" stroke-width="2.5"/>'
            + p(num_path, t["faint"]) + p(label_path, t["fg"])
        )

    # package
    notch_r = 13
    cx = (bx0 + bx1) / 2
    body = (f'M{bx0 + 6},{by0} H{cx - notch_r} A{notch_r},{notch_r} 0 0 0 {cx + notch_r},{by0} '
            f'H{bx1 - 6} Q{bx1},{by0} {bx1},{by0 + 6} V{by1 - 6} Q{bx1},{by1} {bx1 - 6},{by1} '
            f'H{bx0 + 6} Q{bx0},{by1} {bx0},{by1 - 6} V{by0 + 6} Q{bx0},{by0} {bx0 + 6},{by0} Z')
    out.insert(0, f'<path d="{body}" fill="{t["body"]}" stroke="{t["body_edge"]}" stroke-width="1.5"/>')

    # pin-1 dimple
    out.append(f'<circle cx="{bx0 + 26}" cy="{by0 + 26}" r="7" fill="{t["gold"]}"/>')

    # marking: fit the name to the package
    inner = bx1 - bx0 - 64
    def fit(text, face, start, tracking=0):
        size = start
        while face.width(text, size, tracking) > inner:
            size -= 0.5
        return size
    s1 = fit("CALEB YAW", WIDE, 54, 1)
    s2 = fit("MENSAH", WIDE, 54, 1)
    s = min(s1, s2)
    out.append(p(WIDE.path("CALEB YAW", s, cx, 192, "middle", 1), t["mark"]))
    out.append(p(WIDE.path("MENSAH", s, cx, 192 + s * 1.02, "middle", 1), t["mark"]))
    out.append(p(MARK.path("COMPUTER ENGINEERING", 12.5, cx, 290, "middle", 2.2), t["mark_dim"]))
    out.append(p(MARK.path("UNIVERSITY OF GHANA", 12.5, cx, 310, "middle", 2.2), t["mark_dim"]))
    out.append(p(MARK.path("GH 2650", 11, bx1 - 22, by1 - 20, "end", 1.6), t["mark_dim"]))
    out.append(p(MARK.path("CYM-16", 11, bx0 + 22, by1 - 20, "start", 1.6), t["mark_dim"]))

    # column captions, so the pin groups explain themselves
    out.append(p(TEXT.path("What I build with", 13, pad_l - 16, 22, "end"), t["muted"]))
    out.append(p(TEXT.path("What I've built", 13, pad_r + 16, 22), t["muted"]))

    style = (".pulse{animation:pulse .7s cubic-bezier(.4,0,.6,1) var(--d) both}"
             "@keyframes pulse{from{stroke-dashoffset:16px}to{stroke-dashoffset:calc(-1 * var(--len) - 16px)}}"
             "@media (prefers-reduced-motion:reduce){.pulse{animation:none}}")
    return svg(W, H, "Caleb Yaw Mensah, drawn as a 16-pin chip", style, out)


# ---------------------------------------------------------------- project panels

PROJECTS = [
    dict(slug="hivetty", name="Hivetty", lang="Rust", version="v0.5.0", source="Open source, MIT",
         text="A Windows terminal for running AI coding agents side by side. It tells you when one needs you."),
    dict(slug="lectern", name="Lectern", lang="Rust", version="v0.7.0", source="Installers on GitHub",
         text="A desktop study teacher. It explains your documents, draws on them and talks you through them out loud."),
    dict(slug="splitr", name="Splitr", lang="Rust", version="v0.1.4", source="Source on GitHub",
         text="Splits one PDF into many files by chapter, invoice or student. Rule-based splits run fully offline."),
    dict(slug="verbis", name="Verbis", lang="TypeScript", version=None, source="Source on GitHub",
         text="Reads PDFs, Word documents and scanned books aloud, highlighting each word as it's spoken."),
]


def mini_chip(x, y, t):
    """The hero's package in miniature: ties each project back to the pinout."""
    parts = [f'<rect x="{x}" y="{y}" width="30" height="22" rx="2.5" fill="{t["body"]}" stroke="{t["body_edge"]}"/>']
    for i in range(3):
        yy = y + 4 + i * 6.5
        parts.append(f'<rect x="{x - 5}" y="{yy - 1.2}" width="5" height="2.4" fill="{t["leg"]}"/>')
        parts.append(f'<rect x="{x + 30}" y="{yy - 1.2}" width="5" height="2.4" fill="{t["leg"]}"/>')
    parts.append(f'<circle cx="{x + 6}" cy="{y + 6}" r="2" fill="{t["gold"]}"/>')
    return "".join(parts)


def panel(proj, t):
    W, H = 420, 178
    out = [f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="12" fill="none" stroke="{t["border"]}" stroke-width="1.5"/>']
    out.append(mini_chip(29, 26, t))
    out.append(p(WIDE.path(proj["name"], 25, 78, 46), t["fg"]))
    for i, line in enumerate(TEXT.wrap(proj["text"], 15.5, W - 56)[:3]):
        out.append(p(TEXT.path(line, 15.5, 28, 90 + i * 23), t["fg"]))
    # facts row: language (with GitHub's own language colour), version, source status
    y = H - 26
    out.append(f'<circle cx="34" cy="{y - 4.5}" r="6" fill="{LANG[proj["lang"]]}"/>')
    x = 47
    out.append(p(TEXT_MED.path(proj["lang"], 13.5, x, y), t["muted"]))
    x += TEXT_MED.width(proj["lang"], 13.5) + 18
    if proj["version"]:
        out.append(p(TEXT_MED.path(proj["version"], 13.5, x, y), t["muted"]))
    out.append(p(TEXT_MED.path(proj["source"], 13.5, W - 28, y, "end"), t["gold_text"]))
    return svg(W, H, f'{proj["name"]}: {proj["text"]}', "", out)


# ---------------------------------------------------------------- output

def svg(w, h, title, style, parts):
    css = f"<style>{style}</style>" if style else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{css}{"".join(parts)}</svg>\n')


def main():
    OUT.mkdir(exist_ok=True)
    for theme, t in THEMES.items():
        (OUT / f"pinout-{theme}.svg").write_text(hero(t), encoding="utf-8")
        for proj in PROJECTS:
            (OUT / f'{proj["slug"]}-{theme}.svg').write_text(panel(proj, t), encoding="utf-8")
    print("wrote", sorted(f.name for f in OUT.glob("*.svg")))


if __name__ == "__main__":
    main()

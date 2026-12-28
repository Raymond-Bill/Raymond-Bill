"""Draws assets/noise-day.svg and assets/noise-night.svg.

A wall of noise has a sentence hidden in ordinary phrases. A highlighter
finds the words, the noise drops away, and the words come together. The words
are in the wall from the first frame.

To change the story, edit the block marked "the story". Usage:
  python build/noise.py path/to/Archivo-variable.woff2
Needs: fonttools brotli
"""
import io, os, random, sys
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

W, H, T = 1280, 556, 27
CAP_Y = 516
OUT = os.environ.get("OUT") or os.path.join(os.path.dirname(__file__), "..", "assets")
R = random.Random(11)


def static(wght, wdth):
    f = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": wght, "wdth": wdth})
    return dict(gs=f.getGlyphSet(), cmap=f.getBestCmap(), hmtx=f["hmtx"], upm=f["head"].unitsPerEm)


BOLD, NAME = static(800, 74), static(800, 62)
VOICES = [BOLD, static(430, 88), static(600, 70), static(500, 105)]


def width(f, s, size):
    return sum(f["hmtx"][f["cmap"][ord(c)]][0] for c in s) * size / f["upm"]


def text(f, s, size, x, y, anchor="start", nd=1):
    """Text as outlines, because an SVG used as an image can't load web fonts."""
    k = size / f["upm"]
    x -= {"start": 0, "middle": .5, "end": 1}[anchor] * width(f, s, size)
    pen = SVGPathPen(f["gs"], ntos=lambda v: f"{v:.{nd}f}".rstrip("0").rstrip(".") if nd else str(round(v)))
    for c in s:
        g = f["cmap"][ord(c)]
        f["gs"][g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += f["hmtx"][g][0] * k
    return pen.getCommands()


GLYPHS = {}                     # each letter shape is stored once and reused


def phrase(f, s, size, x, y, cls="", op=1):
    v, k, at, out = VOICES.index(f), size / f["upm"], 0, ""
    for c in s:
        if c != " ":
            key = (v, c)
            if key not in GLYPHS:
                pen = SVGPathPen(f["gs"], ntos=lambda q: str(round(q)))
                f["gs"][f["cmap"][ord(c)]].draw(pen)
                GLYPHS[key] = (f"g{len(GLYPHS)}", pen.getCommands())
            out += f'<use href="#{GLYPHS[key][0]}" x="{at}"/>'
        at += f["hmtx"][f["cmap"][ord(c)]][0]
    return f'<g{cls}{"" if op == 1 else f" fill-opacity={chr(34)}{op}{chr(34)}"} transform="translate({x:.1f} {y:.1f}) scale({k:.4f} {-k:.4f})">{out}</g>'


# --- the wall ------------------------------------------------------------------------
NOISE = """BREAKING|sources say|per my last email|see slide 47|unconfirmed|42% (est.)|circling back|FWD: FWD: RE:|no comment
trending now|file_final_v7|10,482 results|ALERT|as discussed|new dashboard|low confidence|you may also like|update available
cc: everyone|TBD|source needed|17 unread|pls advise|see attached|log in to view|as of last year|image unavailable|quick sync?
meeting moved|page 1 of 212|+3.1%|sponsored|refresh|does not match|duplicate entry|synergy|reply all|out of office|error 404
rounding error|draft 9|any updates?|best practices|hot take|terms apply|bumping this|low battery|see appendix C|sorted by date
deep dive|in the weeds|per the report|metrics|unsubscribe|remind me later|-0.4%|column AF|old link|FYI|re-sending|offline""".replace("\n", "|").split("|")
R.shuffle(NOISE)
ROWS = [27, 42, 25, 45, 29, 41, 26, 45, 28, 42, 26]
# --- the story ---
# row: words before, the hidden words, words after, where the hidden words start
HIDDEN = {3: ("", "Find", "my device", 250), 7: ("BREAKING:", "the story", "is developing", 610)}
LINES = [["Find"], ["the story"]]
TAG = "I find the story through the noise."
CAPS = [("c1", 4.2, 9.0, "There’s a story in here somewhere.")]
# --- end of the story ---
FIND = [9.3 + 4.2 * i / max(1, len(HIDDEN) - 1) for i in range(len(HIDDEN))]


def line_width(words, size):
    return width(BOLD, " ".join(words), size)


BIG = min(158, 158 * 1170 / max(line_width(w, 158) + width(BOLD, ".", 158) for w in LINES))
LEAD = BIG * 1.02
TOP = 221 - LEAD * (len(LINES) - 1) / 2 + BIG * .34

home = {}
for i, words in enumerate(LINES):
    space = width(BOLD, " ", BIG)
    x = (W - line_width(words, BIG)) / 2
    for w in words:
        home[w] = (x, TOP + i * LEAD); x += width(BOLD, w, BIG) + space
stop = (x - space, TOP + LEAD * (len(LINES) - 1))

pool = iter(NOISE * 3)
rows, y = [], 6
order = [h[1] for h in HIDDEN.values()]
for i, size in enumerate(ROWS):
    y += size * .93
    bits, gap = [], size * .85
    f = VOICES[i % 4] if i not in HIDDEN else BOLD

    def fill(x, step):
        voice = i
        while -330 < x < W + 330:
            s = next(pool); voice += 1
            v = BOLD if i in HIDDEN and voice % 2 else VOICES[voice % 4]
            w = width(v, s, size)
            if step < 0:
                x -= w
            bits.append(f'<g class="f{R.randrange(6)}">{phrase(v, s, size, x, y, op=R.choice((.55, .75, 1)))}</g>')
            x = x - gap if step < 0 else x + w + gap

    word = ""
    if i in HIDDEN:
        a, w, b, x = HIDDEN[i]
        sp = size * .235
        left = x - (width(BOLD, a, size) + sp if a else 0)
        if a:
            bits.append(phrase(BOLD, a, size, left, y))
        right = x + width(BOLD, w, size) + sp
        bits.append(phrase(BOLD, b, size, right, y))
        fill(right + width(BOLD, b, size) + gap, 1); fill(left - gap, -1)
        word = (w, x, y, size / BIG)
    else:
        fill(-R.uniform(250, 320), 1)
    rows.append((bits, word, (-1) ** i * R.uniform(180, 320)))
    y += size * .235
print("wall ends at", round(y))

# --- timing -----------------------------------------------------------------------------
pc = lambda t: f"{100 * t / T:.2f}%"
EASE = "animation-timing-function:cubic-bezier(.65,0,.15,1)"


def frames(name, prop, *stops):
    return f"@keyframes {name}{{" + "".join(f"{pc(t)}{{{prop}:{v}}}" for t, v in stops) + "}"


def caption(k, a, b):
    return f".{k}{{opacity:0;animation:{k} {T}s linear infinite}}" + frames(k, "opacity", (0, 0), (a, 0), (a + .4, 1), (b - .4, 1), (b, 0), (T, 0))


DIM, GO, JOIN, JOINED, GONE, BACK = .13, 3.2, 14.6, 16.7, 21.2, 22.6
THEMES = {
    "day": dict(bg="#ffffff", ink="#16203a", noise="#3c4a60", mark="#ffc061", on="#16203a"),
    "night": dict(bg="#0d1117", ink="#f4f7fb", noise="#b9c6d6", mark="#ffb347", on="#16203a"),
}

for theme, c in THEMES.items():
    css = [f".n{{fill:{c['noise']};animation:n {T}s linear infinite}}",
           frames("n", "opacity", (0, DIM), (GO - .6, DIM), (GO + 1, 1), (9.2, 1), (10.6, .34), (13.6, .2), (JOIN + .3, 0), (BACK - .6, 0), (BACK + 1.4, DIM), (T, DIM)),
           f".h{{opacity:0;animation:h {T}s linear infinite}}",
           frames("h", "opacity", (0, 1), (GO - .5, 1), (GO + .7, 0), (BACK - 1, 0), (BACK, 1), (T, 1)),
           f".dot{{opacity:0;animation:dot {T}s linear infinite}}",
           frames("dot", "opacity", (0, 0), (JOINED - .1, 0), (JOINED + .1, 1), (GONE - .5, 1), (GONE, 0), (T, 0))]
    for i, (_, _, d) in enumerate(rows):
        css.append(f".r{i}{{animation:r{i} {T}s infinite}}@keyframes r{i}{{0%{{transform:translate({d:.0f}px);animation-timing-function:cubic-bezier(.3,0,.3,1)}}{pc(8.8)},{pc(BACK - .8)}{{transform:none}}{pc(BACK - .7)},100%{{transform:translate({d:.0f}px)}}}}")
    for i, (a, b) in enumerate(((1.9, .35), (2.6, .5), (3.3, .3), (2.2, .6), (4.1, .4), (2.9, .45))):
        css.append(f".f{i}{{animation:f{i} {a}s ease-in-out -{i * .7:.1f}s infinite alternate}}@keyframes f{i}{{0%,55%{{opacity:1}}100%{{opacity:{b}}}}}")
    for k, a, b, _ in CAPS:
        css.append(caption(k, a, b))
    wall, stars = "", {}
    for i, (bits, word, _) in enumerate(rows):
        g = f'<g class="n">{"".join(bits)}</g>'
        if word:
            w, x, y, k = word; j = order.index(w); t = FIND[j]; X, Y = home[w]; ww = width(BOLD, w, BIG)
            at, big = f"translate({x:.1f}px,{y:.1f}px) scale({k:.4f})", f"translate({X:.1f}px,{Y:.1f}px) scale(1)"
            lag = j * .16
            css += [f".w{j}{{transform:{at};animation:w{j} {T}s infinite}}@keyframes w{j}{{0%,{pc(JOIN + lag)}{{transform:{at};{EASE}}}{pc(JOINED - .7 + lag)},{pc(GONE + .1)}{{transform:{big};animation-timing-function:step-end}}{pc(GONE + .2)},100%{{transform:{at}}}}}",
                    f".o{j}{{animation:o{j} {T}s linear infinite}}" + frames(f"o{j}", "opacity", (0, DIM), (GO - .6, DIM), (GO + 1, 1), (GONE - .5, 1), (GONE, 0), (BACK - .6, 0), (BACK + 1.4, DIM), (T, DIM)),
                    f".i{j}{{fill:{c['noise']};animation:i{j} {T}s linear infinite}}" + frames(f"i{j}", "fill", (0, c["noise"]), (t + .1, c["noise"]), (t + .35, c["on"]), (GONE, c["on"]), (GONE + .1, c["noise"]), (T, c["noise"])),
                    f".m{j}{{transform:scaleX(0);animation:m{j} {T}s infinite}}@keyframes m{j}{{0%,{pc(t)}{{transform:scaleX(0);animation-timing-function:cubic-bezier(.3,0,.2,1)}}{pc(t + .5)},{pc(GONE)}{{transform:scaleX(1);animation-timing-function:step-end}}{pc(GONE + .1)},100%{{transform:scaleX(0)}}}}"]
            pad = .082 * BIG
            mark = f'M0{-.75 * BIG:.0f}L{ww + 2 * pad:.0f}{-.785 * BIG:.0f}L{ww + 2 * pad - 5:.0f} {.165 * BIG:.0f}L4 {.196 * BIG:.0f}Z'
            g += (f'<g class="o{j}"><g class="w{j}"><g transform="translate({-pad})"><path class="m{j}" d="{mark}" fill="{c["mark"]}"/></g><path class="i{j}" d="{text(BOLD, w, BIG, 0, 0)}"/></g></g>')
        wall += f'<g class="r{i}">{g}</g>'
    css.append(".still{display:none}@media (prefers-reduced-motion:reduce){*{animation:none!important}.n{opacity:.13}.h{opacity:1}" + "".join(f".o{j}{{opacity:1}}.m{j}{{transform:none}}.i{j}{{fill:{c['on']}}}" for j in range(len(HIDDEN))) + ".still{display:inline}.h{display:none}.n{opacity:.4}}")
    size = 100 * 1190 / width(NAME, "BILL RAYMOND", 100)
    caps = "".join(f'<path class="{k}" d="{text(BOLD, s, 56, W / 2, CAP_Y, "middle")}" fill="{c["ink"]}"/>' for k, _, _, s in CAPS)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">Bill Raymond</title>
<desc id="d">A wall of everyday noise: emails, alerts, dashboards. A highlighter picks out words hidden in it, the rest falls away, and they come together: {" ".join(" ".join(w) for w in LINES)}.</desc>
<style>{"".join(css)}</style>
<defs>{"".join(f'<path id="{i}" d="{d}"/>' for i, d in GLYPHS.values())}</defs>
<rect width="{W}" height="{H}" fill="{c["bg"]}"/>
<svg width="{W}" height="442" viewBox="0 0 {W} 442">{wall}<path class="dot" d="{text(BOLD, ".", BIG, *stop)}" fill="{c["ink"]}"/></svg>
<g class="h"><path d="{text(NAME, "BILL RAYMOND", size, W / 2, 226 + size * .345, "middle")}" fill="{c["ink"]}"/><path d="{text(BOLD, TAG, 56, W / 2, CAP_Y, "middle")}" fill="{c["ink"]}"/></g>
{caps}
<path class="still" d="{text(BOLD, "Bill Raymond. " + TAG, 50, W / 2, CAP_Y, "middle")}" fill="{c["ink"]}"/>
</svg>
'''
    with open(os.path.join(OUT, f"noise-{theme}.svg"), "w") as fh:
        fh.write(svg)
    print(theme, len(svg) // 1024, "KB")

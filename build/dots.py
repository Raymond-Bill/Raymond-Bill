"""Draws assets/dots-day.svg and assets/dots-night.svg.

One set of dots takes three shapes: the name, a scatter, and a chart. Each dot
is one truck, so the chart always adds up to the same number of dots.

Usage: python build/dots.py path/to/Archivo-variable.woff2
Needs: fonttools brotli numpy scipy pillow
"""
import io, os, sys
import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

W, H, T = 1280, 560, 26
R, STEP = 4.7, 10.6             # dot radius and spacing in the name
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
rng = np.random.default_rng(3)


def static(wght, wdth):
    f = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": wght, "wdth": wdth})
    f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return f, b


bold, _ = static(800, 74)
label, _ = static(560, 88)
_, name_bytes = static(840, 62)


def text(font, s, size, x, y, anchor="start"):
    """Text as outlines, because an SVG used as an image can't load web fonts."""
    gs, cmap, hmtx, k = font.getGlyphSet(), font.getBestCmap(), font["hmtx"], size / font["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    x -= {"start": 0, "middle": .5, "end": 1}[anchor] * sum(hmtx[n][0] for n in names) * k
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for n in names:
        gs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += hmtx[n][0] * k
    return pen.getCommands()


# --- shape 1: the name. Rows of dots, spread evenly across each stroke of each letter
size = 100
f = ImageFont.truetype(name_bytes, size)
TRACK = 3
wide = lambda q: sum(q.getlength(c) + TRACK for c in "BILL RAYMOND") - TRACK
while wide(f) < 1206:
    size += 1; name_bytes.seek(0); f = ImageFont.truetype(name_bytes, size)
img = Image.new("L", (W, 460), 0); d = ImageDraw.Draw(img)
x = (W - wide(f)) / 2
for c in "BILL RAYMOND":
    d.text((x, 334), c, font=f, fill=255, anchor="ls"); x += f.getlength(c) + TRACK
ink = np.asarray(img) > 127
ys = np.where(ink.any(1))[0]
rows = np.linspace(ys[0] + R, ys[-1] - R, int(round((ys[-1] - ys[0] - 2 * R) / STEP)) + 1)
name = []
for y in rows:
    line = np.r_[0, ink[int(round(y))].astype(int), 0]
    for a, b in zip(np.where(np.diff(line) == 1)[0], np.where(np.diff(line) == -1)[0]):
        if b - a < R * 1.3:
            continue
        n = max(1, int(round((b - a - 2 * R) / STEP)) + 1)
        name += [((a + b) / 2, y)] if n == 1 else [(q, y) for q in np.linspace(a + R, b - R, n)]
name = np.array(name); N = len(name)

# --- shape 2: a scatter with no pattern in it
scatter = []
while len(scatter) < N:
    p = rng.uniform((24, 18), (W - 24, 440))
    if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > 14 ** 2 for q in scatter):
        scatter.append(p)
scatter = np.array(scatter)
drift = np.clip(scatter + rng.normal(0, 13, scatter.shape), (12, 12), (W - 12, 442))

# --- shape 3: trucks per day for 18 days, then nothing
DAYS, SHOWN, X0, DX, BASE = 18, 28, 52, 42.6, 392
mean = N / DAYS
count = np.round(mean + rng.normal(0, mean * .11, DAYS)).astype(int)
while count.sum() != N:
    count[rng.integers(DAYS)] += np.sign(N - count.sum())
PER, GAP = 3, 11.2
chart, day = [], []
for i, n in enumerate(count):
    for j in range(n):
        chart.append((X0 + i * DX + (j % PER) * GAP, BASE - 12 - (j // PER) * GAP)); day.append(i)
chart, day = np.array(chart), np.array(day)
top = chart[:, 1].min()

# give every dot a short trip between shapes
_, k = linear_sum_assignment(cdist(name, scatter) + rng.uniform(0, 130, (N, N)))
scatter, drift = scatter[k], drift[k]
_, k = linear_sum_assignment(cdist(scatter, chart) + .8 * cdist(name, chart))
chart, day = chart[k], day[k]

p = lambda v: f"{v[0]:.0f}px,{v[1]:.0f}px"
q1 = lambda v: f"{v[0]:.1f}px,{v[1]:.1f}px"
dots = "".join(
    f'<circle class="d{" z" if day[i] == DAYS - 1 else ""}" r="{R}" style="--n:{q1(name[i])};--s:{p(scatter[i])};--t:{p(drift[i])};--c:{q1(chart[i])};animation-delay:-{rng.uniform(0, .7):.2f}s"/>'
    for i in range(N))

# --- timing, in seconds -------------------------------------------------------------
pc = lambda t: f"{100 * t / T:.2f}%"
EASE = "animation-timing-function:cubic-bezier(.7,0,.2,1)"
NAME_END, SCAT, SCAT_END, CHART, STORY, STORY_END, NAME = 3.4, 5.2, 8.6, 10.4, 13.6, 19.4, 21.4


def show(cls, a, b, fade=.45):
    """Keyframes that show an element between two times."""
    stops = [(0, 0), (a, 0), (a + fade, 1), (b - fade, 1), (b, 0), (T, 0)] if a > 0 else [(0, 1), (b - fade, 1), (b, 0), (T, 0)]
    if b >= T:
        stops = [(0, 0), (a, 0), (a + fade, 1), (T - fade, 1), (T, 0)]
    return f'.{cls}{{animation:{cls} {T}s linear infinite}}@keyframes {cls}{{{"".join(f"{pc(t)}{{opacity:{v}}}" for t, v in stops)}}}'


THEMES = {
    "day": dict(bg="#ffffff", dot="#16203a", dim="#c3cbd8", hot="#c4691a", ink="#16203a", soft="#56657c", rule="#9aa6b6"),
    "night": dict(bg="#0d1117", dot="#f4f7fb", dim="#3a475a", hot="#ffb35c", ink="#f4f7fb", soft="#9fb0c6", rule="#56657c"),
}
CAPTIONS = [("k0", 0, 3.6, "Watch the dots."), ("k1", 4.6, 8.9, "This is data."), ("k2", 9.8, 13.7, "This is a chart."),
            ("k3", 14.3, 19.5, "This is a story."), ("k4", 21.2, T, "I work on the third one.")]
CAP_Y = 520
gap_x = X0 + DAYS * DX + 26

for theme, c in THEMES.items():
    css = (f".d{{fill:{c['dot']};transform:translate(var(--n));animation:m {T}s linear infinite}}"
           f".z{{animation-name:m,z;animation-duration:{T}s,{T}s;animation-iteration-count:infinite,infinite;animation-timing-function:linear,linear}}"
           f"@keyframes m{{0%,{pc(NAME_END)}{{transform:translate(var(--n));fill:{c['dot']};{EASE}}}{pc(SCAT)}{{transform:translate(var(--s));animation-timing-function:ease-in-out}}"
           f"{pc(SCAT_END)}{{transform:translate(var(--t));{EASE}}}{pc(CHART)}{{transform:translate(var(--c))}}{pc(STORY)}{{transform:translate(var(--c));fill:{c['dot']}}}"
           f"{pc(STORY + .9)}{{fill:{c['dim']}}}{pc(STORY_END - .2)}{{fill:{c['dim']}}}{pc(STORY_END)}{{transform:translate(var(--c));{EASE}}}{pc(NAME)},100%{{transform:translate(var(--n));fill:{c['dot']}}}}}"
           f"@keyframes z{{0%,{pc(STORY)}{{fill:{c['dot']}}}{pc(STORY + .9)},{pc(STORY_END - .2)}{{fill:{c['hot']}}}{pc(NAME)},100%{{fill:{c['dot']}}}}}"
           + show("ax", 9.9, 19.6) + show("s1", 14.4, 19.6) + show("s2", 15.3, 19.6)
           + "".join(show(k, a, b) for k, a, b, _ in CAPTIONS)
           + ".still{display:none}@media (prefers-reduced-motion:reduce){.d,.z{animation:none}.live{display:none}.still{display:inline}}")
    axis = (f'<path d="M{X0 - 10} {BASE}H{W - 40}" stroke="{c["rule"]}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="{text(label, "Trucks per day", 30, X0 - 8, top - 26)}{text(label, "Day 1", 30, X0 - 8, BASE + 40)}{text(label, "Day 18", 30, X0 + 17 * DX + 11, BASE + 40, "middle")}" fill="{c["soft"]}"/>')
    story = (f'<g class="s1"><path d="{text(bold, "On day 19,", 80, gap_x, BASE - 190)}" fill="{c["ink"]}"/></g>'
             f'<g class="s2"><path d="{text(bold, "the trucks", 80, gap_x, BASE - 110)}" fill="{c["ink"]}"/><path d="{text(bold, "stopped.", 80, gap_x, BASE - 30)}" fill="{c["hot"]}"/></g>')
    caps = "".join(f'<path class="{k}" d="{text(bold, s, 56, W / 2, CAP_Y, "middle")}" fill="{c["ink"]}"/>' for k, _, _, s in CAPTIONS)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">Bill Raymond</title>
<desc id="d">The name Bill Raymond, made of dots. The dots scatter: this is data. They line up as trucks per day for 18 days, then nothing: this is a chart. In the empty space it says "On day 19, the trucks stopped": this is a story. The dots become the name again: I work on the third one.</desc>
<style>{css}</style>
<rect width="{W}" height="{H}" fill="{c["bg"]}"/>
<g class="live"><g class="ax">{axis}</g></g>
<g>{dots}</g>
<g class="live">{story}{caps}</g>
<path class="still" d="{text(bold, "Data, chart, story. I work on the third one.", 50, W / 2, CAP_Y, "middle")}" fill="{c["ink"]}"/>
</svg>
'''
    with open(os.path.join(OUT, f"dots-{theme}.svg"), "w") as fh:
        fh.write(svg)
    print(theme, len(svg) // 1024, "KB,", N, "dots; busiest day", count.max(), "quietest", count.min())

"""Draws assets/chart-day.svg and assets/chart-night.svg.

The name is treated as an island. Every contour and sounding is computed from
the real distance to the nearest letter, so the depths are consistent.

Usage: python build/chart.py path/to/Archivo-variable.woff2
Needs: fonttools brotli numpy scipy contourpy pillow
"""
import io, os, sys
import numpy as np
from contourpy import contour_generator
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter

W, H = 1280, 540
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
rng = np.random.default_rng(18)


def static(wght, wdth):
    f = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": wght, "wdth": wdth})
    f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return f, b


bold, bold_bytes = static(800, 62)
num, _ = static(500, 85)


def text_path(font, s, size, x, y, track=0.0, skew=0.0, anchor="start"):
    """Text as outlines, because an SVG used as an image can't load web fonts."""
    gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    k = size / font["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    width = sum(hmtx[n][0] * k + track for n in names) - track
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for n in names:
        gs[n].draw(TransformPen(pen, (k, 0, skew * k, -k, x, y)))
        x += hmtx[n][0] * k + track
    return pen.getCommands(), width


# --- the island -------------------------------------------------------------
NAME, SIZE, BASE, TRACK = "BILL RAYMOND", 236, 352, -2.0
_, w = text_path(bold, NAME, SIZE, 0, 0, TRACK)
SIZE *= 1010 / w
name_d, name_w = text_path(bold, NAME, SIZE, W / 2, BASE, TRACK, anchor="middle")

PAD = 200                       # work on a larger sheet so no contour is cut off early
mask = Image.new("L", (W + 2 * PAD, H + 2 * PAD), 0)
dr = ImageDraw.Draw(mask)
bold_bytes.seek(0)
pil = ImageFont.truetype(bold_bytes, SIZE)
x = PAD + (W - name_w) / 2
upm, hmtx, cmap = bold["head"].unitsPerEm, bold["hmtx"], bold.getBestCmap()
for c in NAME:
    dr.text((x, PAD + BASE), c, font=pil, fill=255, anchor="ls")
    x += hmtx[cmap[ord(c)]][0] * SIZE / upm + TRACK
land = np.asarray(mask) > 127
dist = distance_transform_edt(~land)


def noise(sigma):
    n = gaussian_filter(rng.standard_normal(dist.shape), sigma)
    return n / np.abs(n).max()


# seabed: distance from shore, roughened more the further out you go
rough = 0.62 * noise(46) + 0.38 * noise(20)
depth = gaussian_filter(dist, 1.6) * (1 + 0.55 * rough * np.clip(dist / 60, 0, 1))
LEVELS = [7, 16, 28, 43, 61, 83, 110, 142]
gen = contour_generator(z=depth)


def smooth_path(pts, step):
    p = pts[::step]
    if len(p) < 6:
        return ""
    closed = np.allclose(pts[0], pts[-1])
    if closed and np.allclose(p[0], p[-1]):
        p = p[:-1]
    p = p - PAD
    f = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    mid = (p + np.roll(p, -1, 0)) / 2
    d = f"M{f(mid[-1][0])} {f(mid[-1][1])}"
    for a, m in zip(p, mid):
        d += f"Q{f(a[0])} {f(a[1])} {f(m[0])} {f(m[1])}"
    return d + "Z"


def contour(level):
    keep, longest = [], None
    for line in gen.lines(level):
        if len(line) < 60:
            continue
        if longest is None or len(line) > len(longest):
            longest = line
        keep.append(smooth_path(line, 9 if level > 20 else 5))
    return "".join(keep), longest


paths = {lv: contour(lv) for lv in LEVELS}

# --- the course: one clean lap around the island ------------------------------
wide = gaussian_filter(distance_transform_edt(~(gaussian_filter(land.astype(float), 26) > 0.12)), 14)
lap = max(contour_generator(z=wide).lines(34), key=len)[::14]
if (lap[:-1, 0] * lap[1:, 1] - lap[1:, 0] * lap[:-1, 1]).sum() < 0:
    lap = lap[::-1]             # clockwise on screen
lap = np.roll(lap[:-1], -int(np.argmin(lap[:-1, 0])), 0)
course = smooth_path(np.vstack([lap, lap[:1]]), 1)

# --- soundings ----------------------------------------------------------------
spots = []
for _ in range(9000):
    px, py = rng.uniform(26, W - 26), rng.uniform(26, H - 20)
    d = depth[int(py) + PAD, int(px) + PAD]
    if d < 30 or min(abs(d - lv) for lv in LEVELS) < 4:
        continue
    if wide[int(py) + PAD, int(px) + PAD] > 8 and wide[int(py) + PAD, int(px) + PAD] < 62:
        continue                # keep the boat's course clear
    if all((px - a) ** 2 + (py - b) ** 2 > 74 ** 2 for a, b, _ in spots):
        spots.append((px, py, d))
soundings = "".join(text_path(num, str(int(round(d / 3.2))), 15, a, b + 5, skew=0.2, anchor="middle")[0] for a, b, d in spots)

THEMES = {
    # deep water matches GitHub's own page colour, so the chart has no visible edge
    "day": dict(deep="#ffffff", tint="#2f7fb5", line="#2a6f9f", land="#16203a", shore="#c9762b",
                num="#51718a", hull="#95561c", deck="#f3dcc0", sail="#ffffff", edge="#16203a", wake="#c9762b", a=.085),
    "night": dict(deep="#0d1117", tint="#3f8fc4", line="#5fb0df", land="#f4f7fb", shore="#e39a4f",
                  num="#7f9bb3", hull="#d9914a", deck="#5b3514", sail="#ffffff", edge="#0d1117", wake="#e39a4f", a=.10),
}
LAP = 70

for theme, c in THEMES.items():
    fills = "".join(
        f'<path class="r" style="animation-delay:{.12 * i:.2f}s" d="{paths[lv][0]}" fill="{c["tint"]}" fill-opacity="{c["a"]}" fill-rule="evenodd"/>'
        for i, lv in enumerate(LEVELS))
    lines = "".join(
        f'<path class="r" style="animation-delay:{.12 * i + .1:.2f}s" d="{paths[lv][0]}" stroke-opacity="{max(.16, .8 - .09 * i):.2f}" stroke-width="{1.5 if i % 3 == 0 else .9}"/>'
        for i, lv in enumerate(LEVELS))
    boat = (f'<g stroke="{c["edge"]}" stroke-width="1.400" stroke-linejoin="round"><path d="M34 0C22-10 2-13-24-9V9C2 13 22 10 34 0Z" fill="{c["hull"]}"/>'
            f'<path d="M25 0C16-6 2-8-19-5.500V5.500C2 8 16 6 25 0Z" fill="{c["deck"]}" stroke="none"/>'
            f'<path d="M9 0L-26 11Q-5 23 9 0Z" fill="{c["sail"]}"/>'
            f'<path d="M34 0L12 7Q25 14 34 0Z" fill="{c["sail"]}"/></g>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">Bill Raymond</title>
<desc id="d">A nautical chart where the name Bill Raymond is the island. Depth contours ripple out from the letters and a small sailboat circles them.</desc>
<style>.r{{animation:r .9s ease-out both}}@keyframes r{{from{{opacity:0}}}}.still{{display:none}}@media (prefers-reduced-motion:reduce){{.r{{animation:none}}.sail{{display:none}}.still{{display:inline}}}}</style>
<defs><radialGradient id="g" cx=".5" cy=".5" r=".5"><stop offset=".72" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>
<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect x="-120" y="-70" width="{W + 240}" height="{H + 140}" fill="url(#g)"/></mask></defs>
<rect width="{W}" height="{H}" fill="{c["deep"]}"/>
<g mask="url(#m)">{fills}<g fill="none" stroke="{c["line"]}">{lines}</g><path class="r" style="animation-delay:1.1s" d="{soundings}" fill="{c["num"]}"/></g>
<path d="{name_d}" fill="{c["land"]}" stroke="{c["shore"]}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"/>
<g class="sail"><path d="{course}" pathLength="1000" fill="none" stroke="{c["wake"]}" stroke-width="2.600" stroke-linecap="round" stroke-dasharray="1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 879"><animate attributeName="stroke-dashoffset" from="128" to="-872" dur="{LAP}s" repeatCount="indefinite"/></path>
<g>{boat}<animateMotion dur="{LAP}s" repeatCount="indefinite" rotate="auto" path="{course}"/></g></g>
<g class="still" transform="translate({lap[0][0] - PAD:.0f} {lap[0][1] - PAD:.0f}) rotate(-90)">{boat}</g>
</svg>
'''
    with open(os.path.join(OUT, f"chart-{theme}.svg"), "w") as fh:
        fh.write(svg)
    print(theme, len(svg) // 1024, "KB", len(spots), "soundings")

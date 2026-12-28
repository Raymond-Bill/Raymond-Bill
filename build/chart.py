"""Draws assets/chart-day.svg and assets/chart-night.svg.

The name is treated as an island. Every contour and sounding is computed from
the distance to the nearest letter, plus some noise for the seabed.

The boat's lap around the island is a 44 second story told in six captions. To
change the words or the timing, edit STORY and VOYAGE.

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
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter

W, H = 1280, 540               # the chart itself
FULL = 640                      # the chart plus the caption under it
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
rng = np.random.default_rng(18)


def static(wght, wdth):
    f = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": wght, "wdth": wdth})
    f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return f, b


bold, bold_bytes = static(800, 62)
num, _ = static(500, 85)
cap, _ = static(750, 82)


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
    if (px < 100 and 215 < py < 400) or (px > 990 and py > 390) or (px > 1130 and py > 200):
        continue                # and the harbor, the lighthouse and the rocks
    if all((px - a) ** 2 + (py - b) ** 2 > 74 ** 2 for a, b, _ in spots):
        spots.append((px, py, d))
soundings = "".join(text_path(num, str(int(round(d / 3.2))), 15, a, b + 5, skew=0.2, anchor="middle")[0] for a, b, d in spots)

# --- the story ------------------------------------------------------------------
T = 44
STORY = [                       # start, end, words, words in amber
    (0, 7, "A skipper heads out.", ""),
    (7, 13, "The weather turns.", ""),
    (13, 20, "Night falls, and the rocks disappear.", ""),
    (20, 28, "Then someone lights the way.", ""),
    (28, 35, "Home safe.", ""),
    (35, 44, "The skipper is the hero.", "I run the light."),
]
VOYAGE = [(0, 0), (1, 0), (7, .20), (13, .375), (16.5, .43), (20, .465), (24, .53), (28, .64), (32, .84), (35.5, 1), (T, 1)]
LAMP = (1096, 456)

pos = PchipInterpolator(*zip(*VOYAGE))
ticks = np.linspace(0, T, 89)
frac = np.clip(pos(ticks), 0, 1)
seg = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([lap, lap[:1]]), axis=0).T))]
loop = np.vstack([lap, lap[:1]]) - PAD
at = lambda f: (np.interp(f, seg / seg[-1], loop[:, 0]), np.interp(f, seg / seg[-1], loop[:, 1]))
KT = ";".join(f"{t / T:.4f}" for t in ticks)


def track(attr, keys, tag="animate", extra=""):
    """One looping animation from (second, value) pairs."""
    if keys[0][0] > 0:
        keys = [(0, keys[0][1])] + keys
    if keys[-1][0] < T:
        keys = keys + [(T, keys[-1][1])]
    return (f'<{tag} attributeName="{attr}" {extra} dur="{T}s" repeatCount="indefinite" '
            f'keyTimes="{";".join(f"{t / T:.4f}" for t, _ in keys)}" values="{";".join(str(v) for _, v in keys)}"/>')


def fade(*keys):
    return track("opacity", list(keys))


bx, by = at(frac)
beam_angle = np.degrees(np.unwrap(np.arctan2(by - LAMP[1], bx - LAMP[0])))
aim = [(t, a) for t, a in zip(ticks, beam_angle) if t >= 22]
sweep = [(0, f"{aim[0][1] - 115:.1f}"), (20, f"{aim[0][1] - 115:.1f}")] + [(t, f"{a:.1f}") for t, a in aim if t <= 32]

ROCKS = [(1236, 262, 13), (1218, 330, 10), (1163, 318, 8), (1232, 372, 15), (1164, 362, 7)]


def rock(x, y, q):
    return (f"M{x - q} {y + q * .5:.1f}L{x - q * .7:.1f} {y - q * .5:.1f}L{x - q * .1:.1f} {y - q}L{x + q * .7:.1f} {y - q * .6:.1f}"
            f"L{x + q} {y + q * .3:.1f}L{x + q * .3:.1f} {y + q * .8:.1f}Z")


rocks = "".join(rock(*q) for q in ROCKS)
CLOUD = "M-150 34C-184 34-190-8-154-16C-152-52-100-64-78-40C-58-78 6-80 24-44C52-62 98-46 98-12C140-14 146 34 108 34Z"
rain = "".join(f"M{-140 + i * 21} {44 + (i * 37) % 26}l-9 26" for i in range(12))

THEMES = {
    # deep water matches GitHub's own page colour, so the chart has no visible edge
    "day": dict(deep="#ffffff", tint="#2f7fb5", line="#2a6f9f", land="#16203a", shore="#c9762b", num="#51718a",
                hull="#95561c", deck="#f3dcc0", sail="#ffffff", edge="#16203a", wake="#c9762b", a=.085,
                words="#16203a", amber="#b05c12", rock="#3f4c5c", cloud="#5d6f84", cloud2="#8596a8", dusk=.86),
    "night": dict(deep="#0d1117", tint="#3f8fc4", line="#5fb0df", land="#f4f7fb", shore="#e39a4f", num="#7f9bb3",
                  hull="#d9914a", deck="#5b3514", sail="#ffffff", edge="#0d1117", wake="#e39a4f", a=.10,
                  words="#f4f7fb", amber="#ffb35c", rock="#93a4b5", cloud="#48586b", cloud2="#6c7f93", dusk=.80),
}


def words(a, b, c):
    gap = 18 if b else 0
    wa, wb = text_path(cap, a, 56, 0, 0)[1], text_path(cap, b, 56, 0, 0)[1] if b else 0
    x0 = (W - wa - wb - gap) / 2
    out = f'<path d="{text_path(cap, a, 56, x0, 612)[0]}" fill="{c["words"]}"/>'
    return out + (f'<path d="{text_path(cap, b, 56, x0 + wa + gap, 612)[0]}" fill="{c["amber"]}"/>' if b else "")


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
    harbor = (f'<g transform="translate(34 300)"><path d="M12 14H44" stroke="{c["hull"]}" stroke-width="6"/><path d="M20 14v9M34 14v9" stroke="{c["hull"]}" stroke-width="3"/>'
              f'<path d="M-24 18V-8L-6-25L12-8V18Z" fill="{c["sail"]}" stroke="{c["edge"]}" stroke-width="2"/><path d="M-29-6L-6-29L17-6L12-2L-6-20L-24-2Z" fill="{c["hull"]}"/><rect x="-12" y="-4" width="12" height="11" fill="#ffb35c"/></g>')
    tower = (f'<g transform="translate(227 105.600) scale(.8)" stroke="{c["edge"]}" stroke-width="2" stroke-linejoin="round"><path d="M1040 528C1046 512 1064 506 1086 506S1128 512 1134 528Z" fill="{c["rock"]}"/>'
             f'<path d="M1072 510L1077 450H1095L1100 510Z" fill="#fff"/><path d="M1075.300 470L1074 486H1098L1096.700 470Z" fill="#c4392d"/>'
             f'<path d="M1071 450H1101V445H1071Z" fill="{c["hull"]}"/><path d="M1078 445V430H1094V445Z" fill="#fff3d6"/><path d="M1074 430L1086 418L1098 430Z" fill="#c4392d"/></g>')
    storm = (f'<g transform="translate(985 92)" opacity="0">{fade((0, 0), (5, 0), (6.5, 1), (25, 1), (29, 0))}<g><path d="{rain}" stroke="{c["cloud2"]}" stroke-width="3" stroke-linecap="round" fill="none"><animateTransform attributeName="transform" type="translate" values="8 -14;-9 34" dur=".7s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;0" dur=".7s" repeatCount="indefinite"/></path>'
             f'<path d="{CLOUD}" transform="translate(66 -14) scale(.86)" fill="{c["cloud2"]}"/><path d="{CLOUD}" fill="{c["cloud"]}"/>'
             f'<path d="M-24 30L-46 74H-28L-42 112L-2 62H-22L-6 30Z" fill="#ffcf6b" opacity="0">{fade((0, 0), (10, 0), (10.15, 1), (10.9, 0), (14.4, 0), (14.55, 1), (15.3, 0))}</path>'
             f'{track("transform", [(0, "330 0"), (5.5, "330 0"), (9, "0 0"), (16, "-40 0"), (21, "-60 0")], "animateTransform", 'type="translate"')}</g></g>')
    dusk = f'<rect width="{W}" height="{H}" fill="#081226" opacity="0">{fade((0, 0), (7, 0), (10, .28), (13, .4), (16, c["dusk"]), (27, c["dusk"]), (31, 0))}</rect>'
    beam = (f'<g opacity="0">{fade((0, 0), (20, 0), (20.8, 1), (28.5, 1), (31, 0))}<g transform="translate({LAMP[0]} {LAMP[1]})"><g>'
            f'<path d="M0-5L520-105V105L0 5Z" fill="url(#b)"/>{track("transform", sweep, "animateTransform", 'type="rotate"')}</g><circle r="46" fill="url(#l)"/></g></g>')
    captions = ""
    for a, b, one, two in STORY:
        keys = [(a, 0 if a else 1), (a + .7, 1), (b - .6, 1), (b, 0)] if a else [(0, 1), (b - .6, 1), (b, 0)]
        captions += f'<g opacity="{0 if a else 1}">{fade(*([(0, 0)] if a else []), *keys)}{words(one, two, c)}</g>'
    course_time = f'dur="{T}s" repeatCount="indefinite" calcMode="linear" keyTimes="{KT}"'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {FULL}" role="img" aria-labelledby="t d">
<title id="t">Bill Raymond</title>
<desc id="d">A nautical chart where the name Bill Raymond is the island. A small sailboat goes around it and tells a story: {" ".join((o + " " + w).strip() for _, _, o, w in STORY)}</desc>
<style>.r{{animation:r .9s ease-out both}}@keyframes r{{from{{opacity:0}}}}.still{{display:none}}@media (prefers-reduced-motion:reduce){{.r{{animation:none}}.live{{display:none}}.still{{display:inline}}}}</style>
<defs><radialGradient id="g" cx=".5" cy=".5" r=".5"><stop offset=".72" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>
<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect x="-120" y="-70" width="{W + 240}" height="{H + 140}" fill="url(#g)"/></mask>
<linearGradient id="gx"><stop stop-color="#000"/><stop offset=".09" stop-color="#fff"/><stop offset=".91" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
<linearGradient id="gy" x2="0" y2="1"><stop stop-color="#000"/><stop offset=".16" stop-color="#fff"/><stop offset=".84" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
<mask id="mx" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="url(#gx)"/></mask>
<mask id="my" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="url(#gy)"/></mask>
<linearGradient id="b" gradientUnits="userSpaceOnUse" x1="0" x2="520" y1="0" y2="0"><stop stop-color="#fff0c4" stop-opacity=".95"/><stop offset=".3" stop-color="#ffd98a" stop-opacity=".55"/><stop offset="1" stop-color="#ffd98a" stop-opacity="0"/></linearGradient>
<radialGradient id="l"><stop stop-color="#fff6dc"/><stop offset=".3" stop-color="#ffd98a" stop-opacity=".7"/><stop offset="1" stop-color="#ffd98a" stop-opacity="0"/></radialGradient></defs>
<rect width="{W}" height="{FULL}" fill="{c["deep"]}"/>
<g mask="url(#m)">{fills}<g fill="none" stroke="{c["line"]}">{lines}</g><path class="r" style="animation-delay:1.1s" d="{soundings}" fill="{c["num"]}"/></g>
<g class="live"><g mask="url(#mx)"><g mask="url(#my)">{dusk}</g></g><g mask="url(#m)">{beam}</g></g>
<path class="still" d="{rocks}" fill="{c["rock"]}"/>
<path class="live" d="{rocks}" fill="{c["rock"]}">{fade((0, 1), (12, 1), (16, .1), (21.5, .1), (22.5, 1))}{track("fill", [(0, c["rock"]), (16, c["rock"]), (21.5, "#ffd98a"), (27, "#ffd98a"), (31, c["rock"])])}</path>
{harbor}{tower}
<path d="{name_d}" fill="{c["land"]}" stroke="{c["shore"]}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"/>
<path class="live" d="{name_d}" fill="#f4f7fb" opacity="0">{fade((0, 0), (12, 0), (16, 1), (27, 1), (31, 0))}</path>
<g class="live"><path d="{course}" pathLength="1000" fill="none" stroke="{c["wake"]}" stroke-width="2.600" stroke-linecap="round" opacity="0" stroke-dasharray="1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 7 1 879"><animate attributeName="stroke-dashoffset" {course_time} values="{";".join(f"{128 - 1000 * f:.1f}" for f in frac)}"/>{fade((0, 0), (4, 0), (6, 1), (34, 1), (36.5, 0))}</path>
<g><g>{boat}<animateTransform attributeName="transform" type="rotate" dur="{T}s" repeatCount="indefinite" keyTimes="{";".join(f"{t / T:.4f}" for t in [0, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18.5, 20, 22, T])}" values="0;0;7;-8;9;-9;8;-8;7;-6;5;-4;3;0;0"/></g><animateMotion {course_time} keyPoints="{";".join(f"{f:.4f}" for f in frac)}" rotate="auto" path="{course}"/></g>{storm}{captions}</g>
<g class="still"><g transform="translate({loop[0][0]:.0f} {loop[0][1]:.0f}) rotate(-90)">{boat}</g>{words(STORY[-1][2], STORY[-1][3], c)}</g>
</svg>
'''
    with open(os.path.join(OUT, f"chart-{theme}.svg"), "w") as fh:
        fh.write(svg)
    print(theme, len(svg) // 1024, "KB", len(spots), "soundings")

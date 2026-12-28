"""Draws assets/harbor.svg (the puzzle) and assets/harbor-marked.svg (the answers).

Everything obeys the same few facts, so the image can really be read:
  scale 8 px = 1 m, north is up
  sun in the southwest, 45 degrees high, so a shadow is as long as the object is tall
  wind from the northwest

Usage: python build/harbor.py path/to/Archivo-variable.woff2
"""
import io, math, os, random, sys
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

W, H, M = 1280, 860, 8
SUN = (0.74, -0.67)             # direction shadows fall: up and to the right
R = random.Random(18)
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": 800, "wdth": 75})


def text(s, size, x, y, fill, anchor="middle"):
    gs, cmap, k = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    w = sum(font["hmtx"][n][0] for n in names) * k
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}")
    for n in names:
        gs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += font["hmtx"][n][0] * k
    return f'<path d="{pen.getCommands()}" fill="{fill}"/>'


def sh(h):
    return SUN[0] * h * M, SUN[1] * h * M


water, ground, shadow, top = [], [], [], []
SHADE = "#071726"


def mast_shadow(x, y, h=12):
    dx, dy = sh(h)
    shadow.append(f'<path d="M{x:.1f} {y:.1f}l{dx:.1f} {dy:.1f}" stroke="{SHADE}" stroke-width="3" stroke-linecap="round"/>')


def boat(x, y, heading, kind, length=78, hull="#f2f4f5"):
    """heading in degrees, 0 = east, counter-clockwise positive"""
    a = math.radians(heading)
    L, B = length / 2, length * (.17 if kind == "sail" else .185)
    outline = f"M{L} 0C{L*.55:.1f} {-B*1.02:.1f} {-L*.2:.1f} {-B*1.12:.1f} {-L} {-B*.72:.1f}V{B*.72:.1f}C{-L*.2:.1f} {B*1.12:.1f} {L*.55:.1f} {B*1.02:.1f} {L} 0Z"
    tf = f"rotate({-heading} 0 0)"
    dx, dy = sh(1.1)
    shadow.append(f'<path transform="translate({x+dx:.1f} {y+dy:.1f}) {tf}" d="{outline}" fill="{SHADE}"/>')
    g = f'<g transform="translate({x} {y}) {tf}"><path d="{outline}" fill="{hull}" stroke="#20384c" stroke-width="1.200"/>'
    if kind == "sail":
        g += (f'<path d="M{L*.72:.1f} 0C{L*.4:.1f} {-B*.62:.1f} {-L*.2:.1f} {-B*.72:.1f} {-L*.82:.1f} {-B*.45:.1f}V{B*.45:.1f}C{-L*.2:.1f} {B*.72:.1f} {L*.4:.1f} {B*.62:.1f} {L*.72:.1f} 0Z" fill="#c08a52"/>'
              f'<rect x="{-L*.78:.1f}" y="{-B*.3:.1f}" width="{L*.42:.1f}" height="{B*.6:.1f}" rx="3" fill="#6d4524"/>'
              f'<rect x="{-L*.26:.1f}" y="{-B*.36:.1f}" width="{L*.5:.1f}" height="{B*.72:.1f}" rx="5" fill="#f2f4f5"/>'
              f'<path d="M{L*.18:.1f} 0H{-L*.7:.1f}" stroke="#27496b" stroke-width="5" stroke-linecap="round"/><circle cx="{L*.18:.1f}" r="3.200" fill="#fff" stroke="#20384c"/>')
    else:
        g += (f'<path d="M{L*.74:.1f} 0C{L*.45:.1f} {-B*.6:.1f} {L*.3:.1f} {-B*.66:.1f} {L*.22:.1f} {-B*.66:.1f}V{B*.66:.1f}C{L*.3:.1f} {B*.66:.1f} {L*.45:.1f} {B*.6:.1f} {L*.74:.1f} 0Z" fill="#dfe5e8"/>'
              f'<path d="M{L*.22:.1f} {-B*.7:.1f}L{L*.02:.1f} {-B*.62:.1f}V{B*.62:.1f}L{L*.22:.1f} {B*.7:.1f}Z" fill="#2b475e"/>'
              f'<rect x="{-L*.36:.1f}" y="{-B*.62:.1f}" width="{L*.38:.1f}" height="{B*1.24:.1f}" rx="3" fill="#fff"/>'
              f'<rect x="{-L*.88:.1f}" y="{-B*.52:.1f}" width="{L*.46:.1f}" height="{B*1.04:.1f}" rx="3" fill="#b9a183"/>'
              f'<path d="M{-L-7} -5h9v3h-9zM{-L-7} 2h9v3h-9z" fill="#1d2b38"/>')
    top.append(g + "</g>")
    if kind == "sail":
        r = L * .18
        mast_shadow(x + r * math.cos(a), y - r * math.sin(a))


def box(x, y, w, h, tall, fill, extra="", rx=0):
    """A flat-topped block and the shadow it throws."""
    dx, dy = sh(tall)
    shadow.append(f'<path d="M{x} {y}L{x+dx:.1f} {y+dy:.1f}H{x+w+dx:.1f}V{y+h+dy:.1f}L{x+w} {y+h}H{x}Z" fill="{SHADE}"/>')
    top.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>{extra}')


def tree(x, y, r):
    dx, dy = sh(r / M * 1.5)
    shadow.append(f'<path d="M{x} {y}l{dx:.1f} {dy:.1f}" stroke="{SHADE}" stroke-width="{r*1.7:.0f}" stroke-linecap="round"/>')
    pts, n = [], 11
    for i in range(n):
        t = 2 * math.pi * i / n
        q = r * R.uniform(.86, 1.12)
        pts.append((x + q * math.cos(t), y + q * math.sin(t)))
    d = f"M{(pts[-1][0]+pts[0][0])/2:.1f} {(pts[-1][1]+pts[0][1])/2:.1f}"
    for i, p in enumerate(pts):
        n2 = pts[(i + 1) % n]
        d += f"Q{p[0]:.1f} {p[1]:.1f} {(p[0]+n2[0])/2:.1f} {(p[1]+n2[1])/2:.1f}"
    base, lit = R.choice([("#3d6242", "#5b8453"), ("#466b41", "#698f55"), ("#36583f", "#527b50")])
    top.append(f'<path d="{d}Z" fill="{base}"/><circle cx="{x-r*.24:.1f}" cy="{y+r*.22:.1f}" r="{r*.58:.1f}" fill="{lit}"/><circle cx="{x-r*.36:.1f}" cy="{y+r*.34:.1f}" r="{r*.26:.1f}" fill="#8fae69" fill-opacity=".7"/>')


# --- ground -------------------------------------------------------------------
COAST = "M-20-20H372C396 40 344 92 356 150C366 204 418 232 414 296C410 344 384 372 392 420C398 470 424 500 420 556C414 622 352 650 362 716C370 780 414 812 404 900H-20Z"
for wdt, op in ((190, .10), (130, .13), (78, .18), (40, .28)):
    water.append(f'<path d="{COAST}" fill="none" stroke="#7fc3c0" stroke-width="{wdt}" stroke-opacity="{op}"/>')
for _ in range(330):            # ripples lie across the wind
    x, y, l = R.uniform(400, W), R.uniform(0, H), R.uniform(7, 20)
    water.append(f'<path d="M{x:.0f} {y:.0f}q{l*.2:.1f} {-l*.75:.1f} {l*.72:.1f} {-l*.69:.1f}" fill="none" stroke="#b9dbe2" stroke-opacity="{R.uniform(.10,.34):.2f}" stroke-width="1.500"/>')
ground.append(f'<path d="{COAST}" fill="#d9c79e" stroke="#eee3c5" stroke-width="7"/>')
ground.append(f'<path d="{COAST}" transform="translate(-24 0)" fill="#8fa36b"/>')
ground.append('<path d="M150-20C140 120 60 200 58 330S70 520 74 600" fill="none" stroke="#b9b3a4" stroke-width="44"/>')
ground.append('<rect x="36" y="588" width="286" height="214" rx="8" fill="#84878a"/>')
for i in range(8):
    for y0 in (606, 726):
        ground.append(f'<path d="M{54 + i*36} {y0}v58" stroke="#e9ebea" stroke-width="2.500"/>')
ground.append('<path d="M210 492C270 470 330 440 400 432" fill="none" stroke="#d8ceb6" stroke-width="20"/>')

# --- boathouse, gable roof, 6 m ------------------------------------------------
roof = ('<path d="M176 318H336V378H176Z" fill="#7b4a3a"/><path d="M176 378H336V440H176Z" fill="#b06c50"/>'
        '<path d="M176 378H336" stroke="#d99b7c" stroke-width="3"/>'
        + "".join(f'<path d="M{176+i*16} 318V440" stroke="#5d3529" stroke-opacity=".28"/>' for i in range(1, 10))
        + '<rect x="286" y="392" width="20" height="20" fill="#e6ded2"/>')
box(176, 318, 160, 122, 6, "#7b4a3a", roof)

# --- cars -----------------------------------------------------------------------
for i, row, col in ((0, 0, "#c9d1d6"), (1, 0, "#a83f35"), (3, 0, "#2f4d69"), (4, 0, "#f1f1ee"), (6, 0, "#5a6063"),
                    (0, 1, "#e6e3da"), (2, 1, "#3e5a49"), (3, 1, "#d4d8da"), (5, 1, "#1f2a33")):
    x, y = 62 + i * 36, (616, 736)[row]
    box(x, y, 19, 38, 1.5, col, f'<rect x="{x+3}" y="{y+9}" width="13" height="7" rx="2" fill="#17242f"/><rect x="{x+3}" y="{y+27}" width="13" height="5" rx="2" fill="#17242f"/>', 5)

# --- trees -----------------------------------------------------------------------
for x, y, r in ((36, 40, 27), (84, 84, 22), (30, 112, 24), (222, 40, 26), (276, 74, 30), (232, 112, 22), (318, 28, 20), (290, 142, 24),
                (212, 196, 24), (262, 224, 20), (330, 214, 22), (18, 232, 22), (24, 420, 26), (20, 486, 20),
                (138, 536, 20), (338, 610, 18), (26, 838, 20), (118, 836, 22), (352, 826, 20)):
    tree(x, y, r)

# --- flagpole, 9 m: the flag streams away from the wind -----------------------------
FX, FY = 318, 510
dx, dy = sh(9)
shadow.append(f'<path d="M{FX} {FY}l{dx:.1f} {dy:.1f}" stroke="{SHADE}" stroke-width="3" stroke-linecap="round"/>')
flag = "l31 14q-7 4-6 12t-7 13l-30-24z"
shadow.append(f'<path d="M{FX+dx:.1f} {FY+dy:.1f}{flag}" fill="{SHADE}"/>')
top.append(f'<circle cx="{FX}" cy="{FY}" r="9" fill="#cfc6b2"/><path d="M{FX} {FY}{flag}" fill="#c4392d" stroke="#fff" stroke-width="1.500"/><circle cx="{FX}" cy="{FY}" r="4" fill="#fff" stroke="#333"/>')

# --- dock: six slips a side, one empty ------------------------------------------------
PY, X0, SLIP, N = 474, 470, 74, 6
planks = "".join(f'<path d="M{392+i*13} {PY-13}v26" stroke="#8a765b" stroke-opacity=".5"/>' for i in range(1, 41))
for i in range(N + 1):
    x = X0 + i * SLIP
    for y in (PY - 100, PY + 13):
        box(x - 4, y, 8, 87, .8, "#c3ae8c")
box(392, PY - 13, X0 + N * SLIP - 384, 26, .8, "#cdb994", planks)
north = ["sail", "power", "power", "sail", "power", "power"]
south = ["power", "sail", None, "power", "power", "sail"]
hulls = ["#f2f4f5", "#dfe8ee", "#27496b", "#f2f4f5", "#8c2f28", "#eef0ea"]
sails = []
for i in range(N):
    cx = X0 + SLIP * (i + .5)
    for y, h, row, k in ((PY - 60, 270, north, i), (PY + 60, 90, south, 5 - i)):
        if row[i]:
            boat(cx, y, h, row[i], 80 if row[i] == "sail" else 70, hulls[k])
            if row[i] == "sail":
                sails.append((cx, y))
EMPTY = (X0 + SLIP * 2.5, PY + 60)

# --- moorings: every bow points into the wind --------------------------------------------
moored = [(640, 120, "sail"), (800, 210, "power"), (880, 82, "sail"), (1030, 176, "sail"), (1120, 300, "power")]
for (x, y, k), h in zip(moored, (134, 137, 132, 136, 135)):
    L = 41
    bx, by = x + (L + 26) * math.cos(math.radians(h)), y - (L + 26) * math.sin(math.radians(h))
    water.append(f'<path d="M{x} {y}L{bx:.1f} {by:.1f}" stroke="#e7eef0" stroke-width="1.500" stroke-opacity=".8"/>')
    top.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="5.500" fill="#e8742c" stroke="#fff" stroke-width="1.500"/>')
    boat(x, y, h, k, 82, "#f2f4f5" if k == "sail" else "#dfe8ee")

# --- one boat under way: the wake opens behind it ---------------------------------------------
CX, CY, CH = 1040, 690, 8
wake = ('<path d="M-26 0L-330-74Q-318-40-326 0T-330 74Z" fill="#dff0f2" fill-opacity=".16"/>'
        '<path d="M-20-9C-110-30-220-52-332-76M-20 9C-110 30-220 52-332 76" fill="none" stroke="#f3fafb" stroke-width="5" stroke-opacity=".75" stroke-linecap="round"/>'
        '<path d="M-36-5C-120-16-200-22-290-26M-36 5C-120 16-200 22-290 26" fill="none" stroke="#f3fafb" stroke-width="2.500" stroke-opacity=".45" stroke-dasharray="26 9"/>'
        '<path d="M-34 0H-250" stroke="#fff" stroke-width="11" stroke-opacity=".55" stroke-dasharray="30 5 16 7 9 11" stroke-linecap="round"/>')
water.append('<defs><linearGradient id="k" gradientUnits="userSpaceOnUse" x1="-335" x2="-90" y1="0" y2="0"><stop stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient><mask id="f" maskUnits="userSpaceOnUse" x="-345" y="-95" width="345" height="190"><rect x="-345" y="-95" width="345" height="190" fill="url(#k)"/></mask></defs>'
             f'<g transform="translate({CX} {CY}) rotate({-CH})"><g mask="url(#f)">{wake}</g></g>')
boat(CX, CY, CH, "power", 74, "#f2f4f5")

# --- labels --------------------------------------------------------------------------------------
AMBER, NAVY = "#ffb35c", "#16203a"


def tag(s, x, y):
    return f'<circle cx="{x}" cy="{y}" r="27" fill="{AMBER}" stroke="{NAVY}" stroke-width="4"/>' + text(s, 38, x, y + 13.5, NAVY)


tags = tag("A", 420, 262) + tag("B", 940, 236) + tag("C", 1130, 742) + tag("D", EMPTY[0], EMPTY[1] + 6)
north_arrow = (f'<g transform="translate(1216 74)"><circle r="44" fill="{NAVY}" fill-opacity=".82"/><path d="M0-34L13 6L0-2L-13 6Z" fill="#fff"/></g>' + text("N", 27, 1216, 107, "#fff"))
scale = (f'<rect x="1006" y="790" width="250" height="50" rx="6" fill="{NAVY}" fill-opacity=".82"/><path d="M1026 806V822H1186V806M1106 814V822" fill="none" stroke="#fff" stroke-width="4"/>' + text("20 m", 24, 1218, 824, "#fff"))

arrowhead = f'<defs><marker id="h" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L10 5L0 10Z" fill="{AMBER}"/></marker></defs>'


def arrow(d):
    return (f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="15" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="{AMBER}" stroke-width="8" stroke-linecap="round" marker-end="url(#h)"/>')


def note(s, x, y, size=30, anchor="middle"):
    w = len(s) * size * .5 + 30
    x0 = {"middle": x - w / 2, "start": x - 15, "end": x - w + 15}[anchor]
    return f'<rect x="{x0:.0f}" y="{y-size:.0f}" width="{w:.0f}" height="{size*1.45:.0f}" rx="6" fill="{NAVY}"/>' + text(s, size, x0 + w / 2, y + 1, "#fff")


marks = arrowhead
marks += arrow("M150 520L236 442") + note("Sun is southwest", 148, 566)
marks += arrow("M500 30L586 116") + note("Wind from the northwest", 660, 292)
marks += arrow(f"M{CX+58} {CY-8}L{CX+172} {CY-24}") + note("Heading out", 1140, 622)
for i, (x, y) in enumerate(sorted(sails)):
    yy = y - 62 if y < PY else y + 66
    marks += f'<circle cx="{x}" cy="{yy}" r="20" fill="#fff" stroke="{NAVY}" stroke-width="4"/>' + text(str(i + 1), 28, x, yy + 10, NAVY)
marks += f'<rect x="{EMPTY[0]-31}" y="{PY+17}" width="62" height="84" fill="{AMBER}" fill-opacity=".25" stroke="{AMBER}" stroke-width="5" stroke-dasharray="11 8"/>' + text("?", 62, EMPTY[0], EMPTY[1] + 21, "#fff")
marks += note("Whose slip?", EMPTY[0], PY + 196)


def page(title, desc, over, veil=""):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">{title}</title>
<desc id="d">{desc}</desc>
<defs><linearGradient id="w" x1="0" x2="1" y2=".5"><stop stop-color="#3f8c98"/><stop offset=".5" stop-color="#256a80"/><stop offset="1" stop-color="#174b66"/></linearGradient><clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#w)"/>
{"".join(water)}{"".join(ground)}<g opacity=".46">{"".join(shadow)}</g>{"".join(top)}{veil}{over}</g>
</svg>
'''


DESC = ("Drawing of a small harbor seen from straight above, north up. A boathouse, trees and parked cars throw shadows up and to the right. "
        "A dock has twelve slips and one is empty. Five boats on moorings all point up and to the left. One motorboat is moving right with a V-shaped wake behind it.")
for name, svg in (("harbor", page("Read this image: a harbor from above", DESC, tags + north_arrow + scale)),
                  ("harbor-marked", page("The same harbor with the answers marked", DESC + " Marked: sun southwest, wind from the northwest, motorboat heading out, four sailboats at the dock, and a question mark on the empty slip.",
                                         marks + north_arrow + scale, f'<rect width="{W}" height="{H}" fill="{NAVY}" fill-opacity=".22"/>'))):
    with open(os.path.join(OUT, name + ".svg"), "w") as fh:
        fh.write(svg)
    print(name, len(svg) // 1024, "KB;", len(sails), "sailboats at the dock")

"""Draws the profile page's three sections to match billraymond.me.

  hero    the sailboat photo with the name between the sky and the head
  topics  the company logos on white, and the brown panel
  about   the car photo beside the bio

Each has a wide version and a tall one for phones. Text is drawn as outlines,
because an SVG used as an image can't load web fonts.

Usage: python build/site.py path/to/Archivo-variable.woff2 path/to/site/public
Needs: fonttools brotli numpy scipy pillow
"""
import base64, io, os, re, sys
import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

FONT, SITE = sys.argv[1:3]
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
NAVY, BROWN, BLACK = "#16203a", "#95561c", "#151515"


def face(wght, wdth):
    f = instantiateVariableFont(TTFont(FONT), {"wght": wght, "wdth": wdth})
    return f.getGlyphSet(), f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm


NAME, HEAD, BODY, STRONG, LEAD = face(800, 62), face(800, 66), face(420, 100), face(750, 100), face(700, 100)


def width(f, s, size, track=0):
    return sum(f[2][f[1][ord(c)]][0] for c in s) * size / f[3] + track * size * len(s)


def line(f, s, size, x, y, track=0):
    k, pen = size / f[3], SVGPathPen(f[0], ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for c in s:
        g = f[1][ord(c)]
        f[0][g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += f[2][g][0] * k + track * size
    return pen.getCommands()


def block(f, s, size, x, y, wide, lead, fill, track=0, balance=False):
    """Wrapped text. Returns the SVG and the baseline of the last line."""
    def wrap(limit):
        rows, row = [], ""
        for w in s.split():
            if row and width(f, f"{row} {w}", size, track) > limit:
                rows.append(row); row = w
            else:
                row = f"{row} {w}".strip()
        return rows + [row]

    rows = wrap(wide)
    if balance:                 # narrow the lines as far as they go without adding one
        while len(wrap(wide - 10)) == len(rows) and wide > 100:
            wide -= 10
        rows = wrap(wide)
    d = "".join(line(f, r, size, x, y + i * size * lead, track) for i, r in enumerate(rows))
    return f'<path d="{d}" fill="{fill}"/>', y + (len(rows) - 1) * size * lead


def data(img, fmt, **kw):
    b = io.BytesIO(); img.save(b, fmt, **kw)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(b.getvalue()).decode()


def write(name, w, h, body, title, css=""):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{title}">'
           f'<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{body}</svg>\n')
    with open(os.path.join(OUT, name + ".svg"), "w") as fh:
        fh.write(svg)
    print(name, f"{w}x{h}", len(svg) // 1024, "KB")


# --- hero: the photo is split so the name can sit behind the head ---------------------------
UNIT = 1500                     # the site's drawing is 1500 units across the photo
photo = Image.open(os.path.join(SITE, "..", "photos", "boat.jpg")).convert("RGB")
S = photo.width / UNIT
rgb = np.asarray(photo).astype(float) / 255
yy, xx = np.mgrid[0:photo.height, 0:photo.width] / S


def multiply(img, colour, alpha):
    c = np.array([int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return img * (1 - alpha[..., None] * (1 - c))


sky = np.interp(yy, [0, 245, 381, 545], [1, .86, .62, 0])
dusk = multiply(rgb, "#5580b8", sky)
HEAD_SHAPE = [(632, 432), (650, 397), (663, 371), (679, 348), (701, 333), (723, 323), (753, 316), (790, 312), (828, 319), (856, 336), (872, 354),
              (886, 370), (906, 391), (921, 411), (931, 434), (934, 470), (930, 540), (640, 540), (624, 480)]
m = Image.new("L", photo.size, 0)
ImageDraw.Draw(m).polygon([(a * S, b * S) for a, b in HEAD_SHAPE], fill=255)
solid = gaussian_filter(np.asarray(m) / 255., 5 * S)
# loose strands: the dark pixels just above the head, kept as see-through ink
near = gaussian_filter((((xx - 785) / 185) ** 2 + ((yy - 385) / 125) ** 2 < 1).astype(float), 14 * S)
ink = 1 - np.interp(rgb.mean(2), [0, .25, .5, .75, 1], [0, .26, .6, 1, 1])
strands = near * ink
alpha = np.maximum(solid, strands)
cut = np.dstack([np.where(solid[..., None] > strands[..., None], rgb, rgb * .5), alpha])


def hero(tag, x0, y0, w, h, name_x, name_y, size, px, shade):
    base = dusk
    if shade:                   # evening light behind the headline
        up = 1 - (yy - y0) / h
        a = np.interp(up, [.24, .36, .45, .55, .66], [1, .92, .66, .26, 0]) * np.interp((xx - x0) / w, [0, .29, .36, .41, .45], [1, 1, .7, .2, 0])
        base = multiply(dusk, "#1b3768", a)
    M = 26                      # spare photo around the frame, so rocking never shows an edge
    box = lambda a, b, c, d: tuple(int(round(v * S)) for v in (a, b, c, d))
    X0, X1 = max(0, x0 - M), min(UNIT, x0 + w + M)
    Y0, Y1 = max(0, y0 - M), y0 + h + M
    im = Image.fromarray((base * 255).round().astype("uint8")).crop(box(X0, Y0, X1, Y1))
    im = im.resize((px, round(px * im.height / im.width)), Image.LANCZOS)
    hx0, hy0, hx1, hy1 = 560, 236, 1010, 560
    hd = Image.fromarray((np.clip(cut, 0, 1) * 255).round().astype("uint8"), "RGBA").crop(box(hx0, hy0, hx1, hy1))
    k = px / (X1 - X0)
    hd = hd.resize((round((hx1 - hx0) * k), round((hy1 - hy0) * k)), Image.LANCZOS)
    TR = -.035
    x = name_x - (width(NAME, "BILL RAYMOND", size, TR) - TR * size) / 2
    letters = ""
    for i, c in enumerate("BILL RAYMOND"):
        if c != " ":
            letters += f'<path class="l" style="animation-delay:{.25 + i * .07:.2f}s" d="{line(NAME, c, size, x, name_y)}"/>'
        x += width(NAME, c, size) + TR * size
    body = (f'<svg width="{w}" height="{h}" viewBox="{x0} {y0} {w} {h}">'
            f'<g class="sea"><image x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" preserveAspectRatio="none" href="{data(im, "JPEG", quality=84, optimize=True, progressive=True)}"/></g>'
            f'<g fill="#fff">{letters}</g>'
            f'<g class="sea"><image x="{hx0}" y="{hy0}" width="{hx1 - hx0}" height="{hy1 - hy0}" preserveAspectRatio="none" href="{data(hd, "WEBP", quality=88, method=6)}"/></g></svg>')
    cx, cy = x0 + w / 2, y0 + h
    css = (f".sea{{transform-origin:{cx:.0f}px {cy:.0f}px;animation:sea 9s ease-in-out infinite}}"
           "@keyframes sea{0%,100%{transform:scale(1.03) rotate(-.45deg)}50%{transform:scale(1.03) rotate(.45deg)}}"
           f".l{{animation:l 1.1s cubic-bezier(.2,.8,.2,1) both}}@keyframes l{{from{{transform:translateY({size * .75:.0f}px);opacity:0}}}}"
           ".t{animation:t .9s ease-out 1.3s both}@keyframes t{from{opacity:0;transform:translateY(16px)}}")
    return body, css


LINES = ["Solving hard problems", "through innovative", "solutioning and", "storytelling"]
TITLE = "Bill Raymond. Solving hard problems through innovative solutioning and storytelling."

b, css = hero("wide", 0, 90, 1500, 880, 750, 372, 284, 1760, True)
t = "".join(line(NAME, q, 72, 60, 840 - 67 * (len(LINES) - 1 - i), -.025) for i, q in enumerate(LINES))
write("hero-wide", 1500, 880, b + f'<g class="t"><path d="{t}" fill="#fff"/></g>', TITLE, css)

b, css = hero("tall", 330, 200, 900, 1000, 780, 356, 173, 1080, False)
TALL = ["Solving hard", "problems through", "innovative", "solutioning and", "storytelling"]
t = "".join(line(NAME, q, 128, 46, 1140 + 119 * i, -.025) for i, q in enumerate(TALL))
end = 1140 + 119 * (len(TALL) - 1)
write("hero-tall", 900, round(end + 70), f'<rect width="900" height="{end + 70:.0f}" fill="{NAVY}"/>' + b + f'<g class="t"><path d="{t}" fill="#fff"/></g>', TITLE, css)

# --- topics: the logos on white, then "Making the case" on brown ---------------------------------
LOGOS = [("planet.svg", 1), ("boundless.png", 1.16), ("keyw.svg", .9), ("voyager.svg", .96), ("grt.svg", 1.02), ("esri.png", .9), ("mitre.svg", .84)]
CASE = [("Storytelling", "Explaining a finding so people remember it."), ("Presales", "Finding the real problem before showing a product."), ("Sales", "Earning the trust of people who’ve heard every pitch.")]
ALT = "Where I’ve worked: Planet, Boundless, KeyW, Voyager, GRT Mobile Solutions, Esri, MITRE. Making the case: storytelling, presales, sales."


def logo(name, cx, cy, w):
    """One of the site's logo files, centred on a point."""
    path = os.path.join(SITE, "logos", name)
    if name.endswith(".png"):
        im = Image.open(path)
        h = w * im.height / im.width
        return f'<image x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" href="data:image/png;base64,{base64.b64encode(open(path, "rb").read()).decode()}"/>'
    head, inner = re.match(r"(<svg[^>]*>)(.*)</svg>", open(path).read().strip(), re.S).groups()
    box = re.search(r'viewBox="([^"]+)"', head)[1]
    fill = " ".join(re.findall(r'fill(?:-rule)?="[^"]+"', head))
    bw, bh = map(float, box.split()[2:])
    h = w * bh / bw
    return f'<svg x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" viewBox="{box}"><g {fill}>{inner}</g></svg>'


def heading(rows, head, x, mid, fill):
    top = mid - head * .9 * (len(rows) - 1) / 2 + head * .35
    return "".join(f'<path d="{line(HEAD, r, head, x - head * .03, top + i * head * .9, -.025)}" fill="{fill}"/>' for i, r in enumerate(rows))


def topics(name, W, left, rows, title, base, drop, row, pad, head, cols, dt, dd):
    """A quiet title over staggered logos, then "Making the case" with its topics alongside or below."""
    words = "Where I’ve worked"
    y = pad + title * .74
    out = f'<path d="{line(LEAD, words, title, W / 2 - (width(LEAD, words, title, -.025) + title * .025) / 2, y, -.025)}" fill="{NAVY}"/>'
    names, y, step = list(LOGOS), y + drop, (W - 2 * left) / max(rows)
    for n in rows:
        for i in range(n):
            f, k = names.pop(0)
            out += logo(f, W / 2 + (i - (n - 1) / 2) * step, y, base * k)
        y += row
    white = round(y - row + base * .24 + pad)
    top = white + pad
    out += f'<rect y="{white}" width="{W}" height="4000" fill="{BROWN}"/>' + heading(["Making", "the case"], head, left, top + head * .9, "#fff")
    gutter = 44
    col = (W - 2 * left - gutter * (cols - 1)) / cols
    end = top + head * 1.75
    y0 = top + dt * .9 if cols > 1 else end + dt * 2.3
    for i, (term, text) in enumerate(CASE, 1):
        x = left + i * (col + gutter) if cols > 1 else left
        out += f'<path d="{line(STRONG, term, dt, x, y0, -.02)}" fill="#fff"/>'
        t, y = block(BODY, text, dd, x, y0 + dd * 1.45, col, 1.34, "#fff", balance=True)
        out += t; end = max(end, y)
        if cols == 1:
            y0 = y + dt * 1.9
    h = round(end + pad)
    write(name, W, h, f'<rect width="{W}" height="{h}" fill="#fff"/>' + out, ALT)


topics("topics-wide", 1500, 60, (4, 3), 48, 248, 112, 166, 52, 88, 4, 40, 28)
topics("topics-tall", 900, 46, (2, 2, 2, 1), 68, 318, 134, 204, 64, 106, 1, 64, 46)

# --- about ---------------------------------------------------------------------------------------
car = Image.open(os.path.join(SITE, "..", "photos", "car.jpg")).convert("RGB")


def about(w, h, px):
    r = w / h
    cw, ch = (car.width, car.width / r) if car.width / r <= car.height else (car.height * r, car.height)
    x, y = (car.width - cw) * .5, car.height - ch
    return data(car.crop((round(x), round(y), round(x + cw), round(y + ch))).resize((px, round(px / r)), Image.LANCZOS), "JPEG", quality=82, optimize=True, progressive=True)


ONE = "I’ve spent 18+ years turning satellite imagery and geospatial data into decisions for defense and intelligence."
OWNER, OPINION, NOTE = "© 2026 Bill Raymond", "Opinions are mine.", "This page may contain AI-generated content."
AWARDS = ("Planet Sales Leader of the Year", "2023"), ("Esri Special Achievement in GIS", "NH National Guard")
ALT = f"{ONE} Awards: {', '.join(f'{a} ({b})' for a, b in AWARDS)}. Connect on LinkedIn. {OWNER}. {OPINION} {NOTE}"


LINKEDIN = "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452z"


def bio(x, y, wide, size):
    a, y = block(LEAD, ONE, size, x, y, wide, 1.14, BLACK, -.025)
    t, m, top = size * .46, size * .6, y + size * .85
    ax, base = x + size * .6, top + t
    a += f'<rect x="{x}" y="{top - t * .1:.0f}" width="5" height="{t * 1.1 + m * 5.5:.0f}" fill="{BROWN}"/><path d="{line(LEAD, "Awards", t, ax, base)}" fill="{BROWN}"/>'
    for k, (q, sub) in enumerate(AWARDS):
        base += m * (1.45 + k * .3)
        a += f'<path d="{line(LEAD, q, m, ax, base)}" fill="{BLACK}"/>'
        base += m * 1.15
        a += f'<path d="{line(BODY, sub, m * .82, ax, base)}" fill="#4a4f5c"/>'
    s = size * .52; top, h, icon = base + size * 1.05, s * 2.9, s * 1.25
    w = width(LEAD, "Connect on LinkedIn", s) + icon + s * 3.3
    button = (f'<rect x="{x}" y="{top:.0f}" width="{w:.0f}" height="{h:.0f}" rx="{s * .32:.0f}" fill="{NAVY}"/>'
              f'<path transform="translate({x + s * 1.35:.1f} {top + (h - icon) / 2:.1f}) scale({icon / 24:.4f})" d="{LINKEDIN}" fill="#fff"/>'
              f'<path d="{line(LEAD, "Connect on LinkedIn", s, x + s * 1.95 + icon, top + h / 2 + s * .35)}" fill="#fff"/>')
    return a + button, top + h


def footer(w, y, h, size, stacked):
    """The navy bar across the bottom: owner left and note right, or one above the other."""
    mid = y + h / 2 + size * .34
    if stacked:
        d = "".join(line(BODY, q, size, (w - width(BODY, q, size)) / 2, mid + k * size * 1.5) for q, k in ((OWNER, -1), (OPINION, 0), (NOTE, 1)))
    else:
        q = f"{OPINION} {NOTE}"
        d = line(BODY, OWNER, size, 60, mid) + line(BODY, q, size, w - 60 - width(BODY, q, size), mid)
    return f'<rect y="{y}" width="{w}" height="{h}" fill="{NAVY}"/><path d="{d}" fill="#fff"/>'


s, end = bio(0, 0, 630, 47)
h = 880
write("about-wide", 1500, h + 84, f'<rect width="1500" height="{h}" fill="#fff"/><image width="750" height="{h}" href="{about(750, h, 900)}"/><g transform="translate(810 {(h - end) / 2 + 24:.0f})">{s}</g>' + footer(1500, h, 84, 25, False), ALT)
s, end = bio(46, 1100 + 120, 808, 70)
h = round(end + 90)
write("about-tall", 900, h + 216, f'<rect width="900" height="{h}" fill="#fff"/><image width="900" height="1100" href="{about(900, 1100, 1000)}"/>{s}' + footer(900, h, 216, 34, True), ALT)

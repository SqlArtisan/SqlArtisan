"""Builds the brand assets in assets/ from the values below.

docs/brand.md explains the mark, its colors and its proportions; this script is
where those values live. Run it from anywhere: python tools/brand/build.py
(setup in tools/brand/README.md). It overwrites every file in assets/.
"""

import io
import json
import math
import pathlib
import subprocess

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT / "assets"
FONTS = HERE / "node_modules" / "@fontsource" / "plus-jakarta-sans" / "files"
BOLD = FONTS / "plus-jakarta-sans-latin-800-normal.woff2"
SEMIBOLD = FONTS / "plus-jakarta-sans-latin-600-normal.woff2"

GOLD = "#E6B422"
GOFUN = "#FFFFFC"
INK = "#0E0E10"
MUTED = "#A1A1AA"

# The pencil, in its own drawing space: a barrel of N disks over a sharpened point.
RX, RY, TOP = 90, 24, 140
SEG, N, GROOVE = 68, 3, 13
LIGHT_R, LIGHT_K = 8, 0.55
BOTTOM = TOP + SEG * N
CONE, LEAD = 135, 50
CUT = 1
TIP_R = 14
LEAD_R = 1
TIP = BOTTOM + CONE
ANGLE = 35

FILL = 353  # the mark's rendered bounding box, in the 512 frame (69%)

BACKGROUND = (
    '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#26262B"/><stop offset="1" stop-color="#0B0B0D"/>'
    '</linearGradient></defs>'
)
FRAME = (
    BACKGROUND
    + '<rect width="512" height="512" rx="104" fill="url(#bg)"/>'
    '<rect x="5" y="5" width="502" height="502" rx="99" fill="none" '
    'stroke="#3A3A40" stroke-width="10"/>'
)
# GitHub rounds and outlines an avatar itself; a tile drawn with its own corners and
# edge would show a second, mismatched frame inside GitHub's, so this one fills the square.
SQUARE = BACKGROUND + '<rect width="512" height="512" fill="url(#bg)"/>'


def pencil():
    # Drawn as a cylinder on a cone, seen from the lid's side: every circle across the
    # pencil is an ellipse in the lid's proportion, and the point's sides are the lines
    # from the tip tangent to them all. So the barrel's end and the lead's edge curve
    # like the lid, and the outline follows the end ellipse from the barrel's side down
    # to where the point's side leaves it.
    def section(y):
        # The ellipse across the point at height y: its half-width and half-height.
        a = RX * (TIP - y) / CONE
        return a, RY * a / RX

    def tangent(y):
        # Where the point's side touches the section at height y (its left half).
        a, b = section(y)
        d = TIP - y
        return -a * math.sqrt(1 - (b / d) ** 2), y + b * b / d

    tx, ty = tangent(BOTTOM)
    run = TIP - ty

    def side(y):
        return -tx * (TIP - y) / run

    ux, uy = -tx, run
    ul = math.hypot(ux, uy)
    ux, uy = ux / ul, uy / ul

    def bisect(f, lo, hi):
        # The point in [lo, hi] where f turns from true to false.
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return lo

    def inward(x, y, k):
        # k units in from (x, y) on the left side, square to it.
        return x + k * uy, y - k * ux

    # Below the barrel's tangent point, the band of wood between the end ellipse and
    # the side thins to nothing, and small sizes render it as a white speck climbing
    # the outline. The paint runs on CUT down the side instead, and meets the curve
    # straight across the band.
    t = tangent(BOTTOM)
    p = (t[0] + CUT * ux, t[1] + CUT * uy)

    def below_end(k):
        x, y = inward(*p, k)
        return y > BOTTOM + RY * math.sqrt(max(0.0, 1 - (x / RX) ** 2))

    q = inward(*p, bisect(below_end, 0.0, 4 * CUT))

    def pt(x, y):
        return f"{256 + x:.2f} {y:.2f}"

    barrel = (
        f"M{256 - RX} {TOP} V{BOTTOM} A{RX} {RY} 0 0 0 {pt(*t)} L{pt(*p)} L{pt(*q)} "
        f"A{RX} {RY} 0 0 0 {pt(-q[0], q[1])} L{pt(-p[0], p[1])} L{pt(-t[0], t[1])} "
        f"A{RX} {RY} 0 0 0 {256 + RX} {BOTTOM} V{TOP} Z"
    )
    # The lead's edge would meet the side the same way, a gold wedge climbing the
    # outline. A LEAD_R arc tangent to both turns it there instead: its centre lies
    # LEAD_R in from the side, as far down as it must go to clear the ellipse by LEAD_R.
    lead_y = TIP - LEAD
    la, lb = section(lead_y)
    lt = tangent(lead_y)
    rim = [
        (la * math.cos(th), lead_y + lb * math.sin(th))
        for th in (math.pi / 2 + math.pi / 2 * i / 4000 for i in range(4001))
    ]

    def nearest(x, y):
        return min(rim, key=lambda e: math.hypot(x - e[0], y - e[1]))

    def centre(k):
        return inward(lt[0] + k * ux, lt[1] + k * uy, LEAD_R)

    def too_close(k):
        x, y = centre(k)
        e = nearest(x, y)
        within = (x / la) ** 2 + ((y - lead_y) / lb) ** 2 < 1
        return within or math.hypot(x - e[0], y - e[1]) < LEAD_R

    k = bisect(too_close, 0.0, LEAD)
    lp = (lt[0] + k * ux, lt[1] + k * uy)
    lq = nearest(*centre(k))
    # The point ends in an arc tangent to both sides, softened the way a used pencil
    # wears; a larger radius eats into the gold lead.
    theta = math.atan2(-tx, run)
    px = TIP_R * math.cos(theta)
    py = TIP - TIP_R * math.cos(theta) ** 2 / math.sin(theta)
    lead = (
        f"M{pt(*lp)} A{LEAD_R} {LEAD_R} 0 0 1 {pt(*lq)} A{la:.2f} {lb:.2f} 0 0 0 "
        f"{pt(-lq[0], lq[1])} A{LEAD_R} {LEAD_R} 0 0 1 {pt(-lp[0], lp[1])} "
        f"L{pt(px, py)} A{TIP_R} {TIP_R} 0 0 1 {pt(-px, py)} Z"
    )
    # Each lower shape runs on under the one drawn over it, never edge to edge: two
    # anti-aliased edges on one line let the background show through as a seam. The
    # wood takes the outline only between the paint and the lead, and turns inward
    # under the gold beyond them.
    deep = lead_y + lb + 3
    wood = (
        f"M{pt(*p)} L{256 - RX + 30} {BOTTOM - 6} H{256 + RX - 30} L{pt(-p[0], p[1])} "
        f"L{pt(-lp[0], lp[1])} L{pt(side(deep) - 8, deep)} L{pt(8 - side(deep), deep)} "
        f"L{pt(*lp)} Z"
    )

    def groove(y):
        # The band between two parallel arcs, run on flat past the cylinder's sides
        # and clipped there: a band ending on the outline leaves the gold's
        # anti-aliased edge showing at its ends, where the groove goes on round the back.
        return (
            f"M{256 - RX - 8} {y} H{256 - RX} A{RX} {RY} 0 0 0 {256 + RX} {y} H{256 + RX + 8} "
            f"V{y + GROOVE} H{256 + RX} A{RX} {RY} 0 0 1 {256 - RX} {y + GROOVE} "
            f"H{256 - RX - 8} Z"
        )

    cuts = "".join(f'<path d="{groove(TOP + SEG * i - GROOVE / 2)}"/>' for i in range(1, N))
    # The gold is cut where the grooves are, so no gold edge shows through
    # their anti-aliased rims.
    out = (
        f'<path d="{wood}" fill="{GOFUN}"/>'
        f'<path d="{lead}" fill="{GOLD}"/>'
        f'<defs><clipPath id="barrel"><path d="{barrel}"/></clipPath>'
        '<mask id="barrel-cuts" maskUnits="userSpaceOnUse" x="0" y="0" width="512" height="600">'
        f'<rect width="512" height="600" fill="#fff"/><g fill="#000">{cuts}</g></mask></defs>'
        f'<path d="{barrel}" fill="{GOLD}" mask="url(#barrel-cuts)"/>'
        f'<g clip-path="url(#barrel)" fill="{INK}">{cuts}</g>'
        f'<ellipse cx="256" cy="{TOP}" rx="{RX}" ry="{RY}" fill="{GOFUN}"/>'
    )
    x = 256 + RX * LIGHT_K
    sag = RY * math.sqrt(1 - LIGHT_K ** 2)
    for j in range(N):
        # Centered in the disk's visible face: below the lid or the groove
        # above, above the next groove or the barrel's end.
        top = (TOP if j == 0 else TOP + SEG * j + GROOVE / 2) + sag
        bottom = (BOTTOM if j == N - 1 else TOP + SEG * (j + 1) - GROOVE / 2) + sag
        out += f'<circle cx="{x:.1f}" cy="{(top + bottom) / 2:.1f}" r="{LIGHT_R}" fill="{GOFUN}"/>'
    return out


def raster(*args):
    result = subprocess.run(
        ["node", str(HERE / "raster.cjs"), *map(str, args)],
        check=True, capture_output=True, text=True)
    return result.stdout


def mark():
    art = (
        f'<g transform="translate(300 300) rotate({ANGLE}) scale(.8) '
        f'translate(-256 -{TIP})">{pencil()}</g>'
    )
    # Size by the rendered bounding box, then center on the area centroid: tilted,
    # the point fills the box's bottom-left corner while the round lid leaves
    # the top-right one empty, so the box's center sits off the mass.
    x, y, w, h = json.loads(raster("bbox", art))
    scale = min(FILL / w, FILL / h)
    sized = (
        f'<g transform="translate(256 256) scale({scale:.3f}) '
        f'translate({-(x + w / 2):.1f} {-(y + h / 2):.1f})">{art}</g>'
    )
    cx, cy = json.loads(raster("centroid", sized))
    return sized.replace(
        '<g transform="translate(256 256)',
        f'<g id="mark" transform="translate({256 - cx:.2f} {256 - cy:.2f})', 1)


_FONTS = {}


def font(path):
    if path not in _FONTS:
        tt = TTFont(path)
        tt.flavor = None
        data = io.BytesIO()
        tt.save(data)
        _FONTS[path] = (tt, hb.Font(hb.Face(data.getvalue())))
    return _FONTS[path]


def cap_height(path):
    tt, _ = font(path)
    return tt["OS/2"].sCapHeight / tt["head"].unitsPerEm


def outline(path, text, size, x0, baseline):
    """Kerned outlines of `text`, as one SVG path, and its advance width."""
    tt, face = font(path)
    scale = size / tt["head"].unitsPerEm
    glyphs = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(face, buf, {"kern": True, "liga": False})
    x = x0
    d = ""
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        pen = SVGPathPen(glyphs)
        transform = (scale, 0, 0, -scale, x + pos.x_offset * scale, baseline - pos.y_offset * scale)
        glyphs[order[info.codepoint]].draw(TransformPen(pen, transform))
        d += pen.getCommands()
        x += pos.x_advance * scale
    return d, x - x0


def lockup(icon_inner, fill, h=128, cap=0.52, gap=0.25):
    """The icon beside the wordmark: capitals at `cap` of the icon's height, `gap` of it apart."""
    size = h * cap / cap_height(BOLD)
    d, w = outline(BOLD, "SqlArtisan", size, h + h * gap, h / 2 + h * cap / 2)
    width = int(h + h * gap + w + 4)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}"><title>SqlArtisan</title>'
        f'<g transform="scale({h / 512})">{icon_inner}</g><path d="{d}" fill="{fill}"/></svg>\n'
    )


def tagline(size):
    d, w = outline(SEMIBOLD, "Write SQL, in C#", size, 0, 0)
    # The face spaces "#." loosely; close the full stop up to the hash.
    dot, wdot = outline(SEMIBOLD, ".", size, w - 0.05 * size, 0)
    return d + dot, w + wdot - 0.05 * size


def banner(art):
    """The README's header: the mark, the wordmark and the tagline on a panel of the frame's
    colors, edged like the icon so it holds on a dark page."""
    w, h = 1280, 320
    d1, w1 = outline(BOLD, "SqlArtisan", 64 / cap_height(BOLD), 0, 0)
    d2, w2 = tagline(26 / cap_height(SEMIBOLD))
    iw, gap = 250, 36
    x0 = (w - (iw + gap + max(w1, w2))) / 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
        '<title>SqlArtisan — Write SQL, in C#.</title>'
        '<defs><linearGradient id="bn" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#1C1C20"/><stop offset="1" stop-color="#0B0B0D"/>'
        f'</linearGradient></defs><rect width="{w}" height="{h}" rx="24" fill="url(#bn)"/>'
        f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="22" fill="none" '
        'stroke="#3A3A40" stroke-width="4"/>'
        f'<g transform="translate({x0:.1f} {h / 2 - iw / 2}) scale({iw / 512})">{art}</g>'
        f'<g transform="translate({x0 + iw + gap:.1f} {h / 2})">'
        f'<path d="{d1}" fill="{GOFUN}" transform="translate(0 -4)"/>'
        f'<path d="{d2}" fill="{MUTED}" transform="translate(2 60)"/></g></svg>\n'
    )


def social_preview(art):
    d1, w1 = outline(BOLD, "SqlArtisan", 84 / cap_height(BOLD), 0, 0)
    d2, w2 = tagline(34 / cap_height(SEMIBOLD))
    iw, gap = 330, 48
    x0 = (1280 - (iw + gap + max(w1, w2))) / 2
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640">'
        '<defs><linearGradient id="sp" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#1C1C20"/><stop offset="1" stop-color="#0B0B0D"/>'
        '</linearGradient></defs><rect width="1280" height="640" fill="url(#sp)"/>'
        f'<g transform="translate({x0:.1f} {320 - iw / 2}) scale({iw / 512})">{art}</g>'
        f'<g transform="translate({x0 + iw + gap:.1f} 320)">'
        f'<path d="{d1}" fill="{GOFUN}" transform="translate(0 -6)"/>'
        f'<path d="{d2}" fill="{MUTED}" transform="translate(2 84)"/></g></svg>\n'
    )


def main():
    art = mark()
    inner = FRAME + art
    files = {
        "icon.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            f"<title>SqlArtisan</title>{inner}</svg>\n"
        ),
        "avatar.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            f"<title>SqlArtisan</title>{SQUARE}{art}</svg>\n"
        ),
        "logo.svg": lockup(inner, INK),
        "logo-dark.svg": lockup(inner, GOFUN),
        "social-preview.svg": social_preview(art),
        "banner.svg": banner(art),
    }
    for name, text in files.items():
        (ASSETS / name).write_text(text, encoding="utf-8")
    raster("png", ASSETS / "icon.svg", 128, 128, ASSETS / "icon.png", "transparent")
    # Opaque and larger than GitHub draws it, which scales it down and rounds its corners.
    raster("png", ASSETS / "avatar.svg", 500, 500, ASSETS / "avatar.png", "opaque")
    raster("png", ASSETS / "social-preview.svg", 1280, 640, ASSETS / "social-preview.png", "opaque")
    # Twice its layout size, so it stays sharp on high-density screens at the README's width.
    raster("png", ASSETS / "banner.svg", 2560, 640, ASSETS / "banner.png", "transparent")


if __name__ == "__main__":
    main()

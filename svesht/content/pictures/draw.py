#!/usr/bin/env python3
"""Свещ's own step-by-step drawings: every picture is drawn here, from plain shapes, and written as <name>.svg beside this file.

    python3 svesht/content/pictures/draw.py                 # rewrite the .svg files
    python3 svesht/content/pictures/draw.py --sheet out.html  # also one page with every picture and its line, to look at

The drawings are original (nothing traced), hold no text and no colour of their own: a picture is shapes with short class
names, and svesht/pipeline/pictures.py gives the classes their colours, once for the screen (pine green) and once for a
black-and-white printout. So meaning never rests on colour: "do not" is a cross in a circle, "keep away" an arrow.
A picture shows only what its line in the guide says (pictures.json pairs them); it adds no advice.

Standard library only. Coordinates are in a 400 x 300 box.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PICS = {}          # name -> svg body, in drawing order


def n(v):
    """A coordinate as short text: 12, 12.5."""
    return f"{round(v, 1):g}"


def pts(points):
    return " ".join(f"{n(x)},{n(y)}" for x, y in points)


def seg(points, w, cls="f"):
    return f'<polyline class="{cls}" stroke-width="{n(w)}" points="{pts(points)}"/>'


def path(d, cls):
    return f'<path class="{cls}" d="{d}"/>'


def circle(x, y, r, cls):
    return f'<circle class="{cls}" cx="{n(x)}" cy="{n(y)}" r="{n(r)}"/>'


def rect(x, y, w, h, cls, rx=0):
    return f'<rect class="{cls}" x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"' + (f' rx="{n(rx)}"' if rx else "") + "/>"


# ---------------------------------------------------------------- people --
def limb(points, w, cut=True):
    """A leg or a whole arm; cut draws a gap around it where it passes in front of the body."""
    return (seg(points, w + 9, "c") if cut else "") + seg(points, w)


def head(x, y, r, cut=True):
    return (circle(x, y, r + 4.5, "cf") if cut else "") + circle(x, y, r, "ff")


def arm(sh, el, ha, w, front=True, fing=False, hr=0):
    """Shoulder, elbow, hand. The upper arm joins the body; the forearm may pass in front of it (front); fing draws
    finger lines on a large hand; hr is a small figure's hand, a dot a little wider than the arm."""
    o = (seg([el, ha], w + 9, "c") if front else "") + seg([el, ha], w) + seg([sh, el], w)
    if hr:
        o += circle(ha[0], ha[1], hr, "ff")
    if fing:
        d = math.hypot(ha[0] - el[0], ha[1] - el[1])
        u = ((ha[0] - el[0]) / d, (ha[1] - el[1]) / d)
        p = (-u[1], u[0])
        for k in (-1, 1):
            x, y = ha[0] + p[0] * k * w * .17, ha[1] + p[1] * k * w * .17
            o += path(f"M{n(x - u[0] * w * .45)},{n(y - u[1] * w * .45)} L{n(x + u[0] * w * .28)},{n(y + u[1] * w * .28)}", "fl")
    return o


def bust(y=0, eyes=False):
    """Head, neck and shoulders from the front (or the back), large, for close-ups. y moves it down."""
    o = path(f"M124,{304} V{266 + y} Q124,{218 + y} 170,{210 + y} H230 Q276,{218 + y} 276,{266 + y} V304z", "ff")
    o += seg([(200, 156 + y), (200, 216 + y)], 38) + head(200, 124 + y, 46)
    if eyes:
        o += circle(183, 107 + y, 5, "e") + circle(217, 107 + y, 5, "e")
    return o


def stand(x, gy, s=1, la=None, ra=None):
    """A small person standing, feet at (x, gy). la / ra: points of the left / right arm after the shoulder."""
    o = seg([(x - 8 * s, gy - 42 * s), (x - 8 * s, gy - 5 * s)], 11 * s) + seg([(x + 8 * s, gy - 42 * s), (x + 8 * s, gy - 5 * s)], 11 * s)
    o += seg([(x, gy - 74 * s), (x, gy - 44 * s)], 27 * s)
    o += circle(x, gy - 104 * s, 14 * s, "ff")
    o += seg([(x - 18 * s, gy - 78 * s)] + (la or [(x - 18 * s, gy - 42 * s)]), 9 * s)
    o += seg([(x + 18 * s, gy - 78 * s)] + (ra or [(x + 18 * s, gy - 42 * s)]), 9 * s)
    return o


def walk(x, gy, s=1, d=1):
    """A small person walking towards d (1 right, -1 left), feet around (x, gy)."""
    hip = (x - 2 * d * s, gy - 46 * s)
    o = seg([hip, (x - 16 * d * s, gy - 5 * s)], 11 * s) + seg([hip, (x + 16 * d * s, gy - 5 * s)], 11 * s)
    o += seg([(x + 2 * d * s, gy - 76 * s), hip], 25 * s)
    o += circle(x + 5 * d * s, gy - 105 * s, 14 * s, "ff")
    o += seg([(x + 2 * d * s, gy - 78 * s), (x + 20 * d * s, gy - 54 * s)], 9 * s) + seg([(x + 2 * d * s, gy - 78 * s), (x - 16 * d * s, gy - 52 * s)], 9 * s)
    return o


# --------------------------------------------------------------- symbols --
def shake(x, y, flip=1):
    return "".join(path(f"M{n(x + flip * i * 13)},{n(y + i * 4)} q{flip * 6},9 0,18 q{-flip * 6},9 0,18", "h") for i in range(3))


def no(x, y, r=24):
    """Do not: a cross in a circle."""
    k = r * .42
    return circle(x, y, r, "nb") + path(f"M{n(x - k)},{n(y - k)} L{n(x + k)},{n(y + k)} M{n(x + k)},{n(y - k)} L{n(x - k)},{n(y + k)}", "nx")


def arrow(x1, y1, x2, y2, both=False, cls="a"):
    """An arrow from 1 to 2 (keep away, go this way); both gives it a head at each end."""
    d = math.hypot(x2 - x1, y2 - y1)
    u = ((x2 - x1) / d, (y2 - y1) / d)
    p = (-u[1], u[0])

    def tip(x, y, k):
        bx, by = x - k * u[0] * 13, y - k * u[1] * 13
        return f"M{n(x)},{n(y)} L{n(bx + p[0] * 8)},{n(by + p[1] * 8)} L{n(bx - p[0] * 8)},{n(by - p[1] * 8)}z"
    a = (x1 + u[0] * 10, y1 + u[1] * 10) if both else (x1, y1)
    o = path(f"M{n(a[0])},{n(a[1])} L{n(x2 - u[0] * 10)},{n(y2 - u[1] * 10)}", cls)
    return o + path(tip(x2, y2, 1) + (" " + tip(x1, y1, -1) if both else ""), cls + "f")


def ground(y=256, x1=14, x2=386):
    return path(f"M{x1},{y} H{x2}", "l")


def flame(x, y, s):
    """A flame standing on (x, y), s high."""
    def f(k):
        return (f"M{n(x - .34 * s * k)},{n(y)} C{n(x - .62 * s * k)},{n(y - .42 * s * k)} {n(x - .2 * s * k)},{n(y - .55 * s * k)} {n(x - .06 * s * k)},{n(y - s * k)} "
                f"C{n(x + .12 * s * k)},{n(y - .7 * s * k)} {n(x + .56 * s * k)},{n(y - .5 * s * k)} {n(x + .34 * s * k)},{n(y)}z")
    return path(f(1), "fr") + path(f(.5), "fi")


def smoke(x, y, s=1):
    return "".join(circle(x + dx * s, y + dy * s, r * s, "sm") for dx, dy, r in ((0, 0, 16), (18, -12, 20), (40, -2, 15), (22, 8, 14)))


def drops(x, y):
    """Water drops: wet."""
    return "".join(path(f"M{n(x + dx)},{n(y + dy)} q-7,11 0,15 q7,-4 0,-15z", "wf") for dx, dy in ((0, 0), (16, 12), (-4, 26)))


def window(x, y, w=80, h=104, cracked=False):
    o = rect(x, y, w, h, "l", 4) + path(f"M{n(x + w / 2)},{y} V{y + h} M{x},{n(y + h / 2)} H{x + w}", "t")
    return o + (path(f"M{x + 10},{y + 12} l14,16 l-8,10 l16,12", "h") if cracked else "")


def digits112(x, y, s=1):
    """The number 112, drawn as strokes so that a picture never holds text."""
    one = lambda dx: f"M{n(x + dx * s)},{n(y + 5 * s)} l{n(6 * s)},{n(-5 * s)} v{n(22 * s)}"
    two = f"M{n(x + 30 * s)},{n(y + 5 * s)} q{n(8 * s)},{n(-8 * s)} {n(14 * s)},0 q{n(3 * s)},{n(6 * s)} {n(-14 * s)},{n(17 * s)} h{n(15 * s)}"
    return f'<path class="dg" stroke-width="{n(4.2 * s)}" d="{one(0)} {one(14)} {two}"/>'


def phone(x, y, s=1):
    """A phone showing 112, top-left corner at (x, y)."""
    return rect(x, y, 70 * s, 116 * s, "o", 10 * s) + rect(x + 8 * s, y + 14 * s, 54 * s, 44 * s, "sc", 4 * s) + digits112(x + 12 * s, y + 24 * s, s) + \
        "".join(circle(x + (19 + 16 * i) * s, y + (72 + 13 * j) * s, 3.4 * s, "of") for i in range(3) for j in range(3))


def pic(name, body):
    if name in PICS:
        sys.exit(f"two pictures are named {name}")
    PICS[name] = body


# ============================================================ earthquake ==
pic("cover-head-neck",        # seen from behind: one hand on the head, one on the neck
    shake(40, 96) + shake(360, 96, -1) + bust() +
    arm((258, 236), (312, 176), (196, 150), 30, fing=True) + arm((142, 236), (88, 146), (208, 98), 30, fing=True))

pic("under-table",
    ground() + window(28, 56, cracked=True) + arrow(120, 108, 176, 108, both=True) +
    path("M186,92 H380 V116 H186z", "o") + path("M206,116 V256 M360,116 V256", "l k") + shake(196, 30) + shake(372, 30, -1) +
    seg([(326, 244), (346, 244)], 13) + seg([(326, 208), (282, 240), (332, 244)], 17) +       # foot, thigh and shin
    seg([(326, 206), (300, 188), (272, 188)], 30) + seg([(272, 190), (252, 202)], 16) +       # back, neck
    circle(244, 208, 20, "ff") + arm((274, 192), (232, 244), (250, 186), 13, hr=10))

pic("not-stairs-lift",
    path("M26,246 H62 V212 H98 V178 H134 V144 H170 V110 H192", "l k") + path("M26,196 L170,60 H192", "t") + no(150, 196, 26) +
    rect(244, 92, 118, 154, "l k", 4) + path("M303,92 V246", "l") + path("M276,76 l12,-16 l12,16z M306,60 l12,16 l12,-16z", "of") +
    rect(216, 150, 14, 30, "l", 4) + circle(223, 159, 3, "of") + circle(223, 171, 3, "of") + no(303, 170, 26))


def block(x=22, y=58, w=70, h=194, rows=4):
    """A block of flats."""
    return rect(x, y, w, h, "l k") + "".join(rect(x + 12 + 30 * c, y + 16 + 42 * r, 16, 22, "of") for r in range(rows) for c in range(2))


def pole(x=296, top=44, gy=252):
    """A pole with power lines running off to the right."""
    return path(f"M{x},{gy} V{top} M{x - 24},{top + 18} H{x + 24}", "l k") + \
        path(f"M{x - 24},{top + 18} Q{x + 44},{top + 48} {x + 108},{top + 26} M{x + 24},{top + 18} Q{x + 66},{top + 40} {x + 108},{top + 34}", "t")


def tree(x=352, gy=252, s=1):
    """A tall tree (a fir)."""
    return path(f"M{x},{gy} V{n(gy - 62 * s)}", "l k") + \
        path(f"M{x},{n(gy - 140 * s)} l{n(28 * s)},{n(44 * s)} h{n(-14 * s)} l{n(22 * s)},{n(34 * s)} h{n(-72 * s)} l{n(22 * s)},{n(-34 * s)} h{n(-14 * s)}z", "o")


pic("outdoors-open-space",
    ground(252) + block() + pole() + tree() + stand(194, 250) + arrow(102, 190, 164, 190, both=True) + arrow(224, 190, 284, 190, both=True))


def rubble():
    return path("M-10,40 L150,-10 L170,14 L10,76z", "o") + path("M320,300 L344,246 L396,258 L410,300z", "o") + path("M-6,300 L16,264 L74,274 L86,300z", "o")


def dust():
    return "".join(circle(x, y, 3 + i % 3, "d") for i, (x, y) in enumerate(
        ((70, 120), (96, 160), (58, 196), (330, 70), (352, 120), (316, 150), (344, 188), (112, 92), (300, 104))))


def cloth_face(wet=False, mask=False):
    """A face from the front with a cloth held over nose and mouth (mask: a dust mask with straps, no hand)."""
    o = bust(eyes=True)
    if mask:
        return o + path("M154,118 L174,128 M246,118 L226,128", "cn") + path("M172,124 Q200,112 228,124 L226,164 Q200,182 174,164z", "cl") + \
            path("M182,140 H218 M184,152 H216", "cn")
    o += path("M150,124 Q200,114 250,124 L250,170 Q230,192 200,194 Q170,192 150,170z", "cl") + path("M166,142 Q200,134 222,140 M168,160 Q196,154 214,158", "cn")
    o += arm((252, 244), (300, 290), (228, 172), 30, fing=True)
    return o + (drops(120, 130) if wet else "")


pic("cloth-over-nose-mouth", rubble() + dust() + cloth_face())

pic("tap-on-pipe",
    ground() + path("M-10,60 L270,22 L276,52 L-10,104z", "o") + path("M40,256 L62,196 L128,188 L150,256z", "o") +
    path("M318,0 V256", "pp") + path("M304,60 H332 M304,196 H332", "l k") +
    path("M342,128 q12,14 0,28 M356,116 q22,26 0,52 M370,104 q32,38 0,76", "h") +
    seg([(170, 236), (232, 200), (262, 244), (282, 244)], 14) +                               # far leg and foot
    seg([(168, 236), (176, 200), (190, 170)], 30) + seg([(190, 172), (196, 150)], 16) + circle(198, 138, 18, "ff") +
    limb([(170, 236), (218, 186), (240, 244), (260, 244)], 15) +                              # near leg
    arm((190, 174), (240, 184), (286, 152), 13, hr=10) + path("M284,134 l16,-6 l10,12 l-6,16 l-16,2z", "of"))


# ================================================================= shared ==
def water(y, x1=-10, x2=410, deep=310):
    """Water with a wavy surface at y, filling down to deep."""
    d = f"M{x1},{y} q10,-9 20,0" + " t20,0" * int((x2 - x1) / 20) + f" V{deep} H{x1}z"
    return path(d, "wa")


def ripples(points):
    return "".join(path(f"M{x},{y} q8,-7 16,0 t16,0", "w") for x, y in points)


def car(x, gy, s=1, flip=False):
    """A car from the side, wheels on gy, nose to the right (flip: to the left). About 170 long at s=1."""
    body = (path("M4,-18 V-40 Q4,-50 16,-52 L40,-56 L58,-84 H112 L136,-56 L160,-50 Q168,-48 168,-38 V-18z", "o") +
            path("M64,-78 H84 V-58 H50z M92,-78 H108 L124,-58 H92z", "of") +
            circle(40, -16, 20, "cf") + circle(40, -16, 15, "o") + circle(132, -16, 20, "cf") + circle(132, -16, 15, "o"))
    t = f"translate({n(x + (170 * s if flip else 0))},{n(gy)}) scale({n(-s if flip else s)},{n(s)})"
    return f'<g transform="{t}">{body}</g>'


def door(x, y, w=120, h=226, knob=True):
    """A closed door from the front."""
    return rect(x - 8, y - 8, w + 16, h + 8, "l k") + rect(x, y, w, h, "o") + (circle(x + w - 18, y + h * .52, 6, "of") if knob else "")


def lift(x=244, y=92, w=118, h=154):
    return rect(x, y, w, h, "l k", 4) + path(f"M{n(x + w / 2)},{y} V{y + h}", "l") + \
        path(f"M{x + 32},{y - 16} l12,-16 l12,16z M{x + 62},{y - 32} l12,16 l12,-16z", "of") + \
        rect(x - 28, y + 58, 14, 30, "l", 4) + circle(x - 21, y + 67, 3, "of") + circle(x - 21, y + 79, 3, "of")


def stairs():
    return path("M26,246 H62 V212 H98 V178 H134 V144 H170 V110 H192", "l k")


def smoke_band(y=70, x1=-10, x2=410, r=34):
    """Smoke lying under a ceiling."""
    return "".join(circle(x, y + (9 if i % 2 else -6), r + (i % 3) * 5, "sm") for i, x in enumerate(range(x1, x2, 44)))


# ================================================================== flood ==
pic("flood-go-up-signal",        # the water rises and there is no way out: top floor or roof, and signal for help
    rect(110, 112, 180, 200, "o") + rect(134, 140, 40, 46, "l") + rect(226, 140, 40, 46, "l") + water(214) + ripples([(30, 250), (316, 246), (180, 268)]) +
    stand(200, 112, .82, ra=[(232, 30)]) + path("M226,18 l34,-8 l6,26 l-34,8z", "cl") + path("M276,10 q10,8 4,20 M290,2 q16,14 6,36", "h"))

pic("flood-higher-ground",       # near a river or gully: away at once, up to higher ground
    path("M-10,244 H130 L410,112 V310 H-10z", "o") + water(250, -10, 120) + ripples([(20, 276), (66, 290)]) +
    walk(262, 184, .9) + arrow(150, 196, 214, 166) + arrow(310, 120, 374, 90))

pic("flood-not-cross-water",     # never cross fast-flowing water on foot (or by car)
    path("M-10,206 H112 L128,300 H-10z", "o") + water(222, 112) + path("M176,250 h44 l-12,-9 m12,9 l-12,9 M256,270 h44 l-12,-9 m12,9 l-12,9 M300,244 h44 l-12,-9 m12,9 l-12,9", "h") +
    stand(62, 206) + no(236, 120, 34))

pic("flood-not-drive-through",   # do not drive through a flooded road
    path("M-10,214 H196 L214,300 H-10z", "o") + water(230, 186) + ripples([(250, 256), (320, 268), (286, 284)]) +
    car(14, 214, .98) + no(300, 120, 34))

# =============================================================== wildfire ==
def firs(xs, gy=256, s=.6):
    return "".join(tree(x, gy, s) for x in xs)


pic("fire-away-from-smoke",      # walk aside from where the smoke leans, against the wind if you can
    ground() + firs([330, 384]) + flame(300, 256, 96) + flame(352, 256, 70) +
    "".join(circle(x, y, r, "sm") for x, y, r in ((312, 150, 20), (336, 124, 24), (366, 98, 28), (398, 70, 32))) +
    path("M150,40 H250 l-13,-9 m13,9 l-13,9 M176,70 H276 l-13,-9 m13,9 l-13,9", "h") +
    walk(96, 254, 1, -1) + arrow(236, 206, 160, 206))

pic("fire-not-uphill",           # do not run up the slope to the ridge: fire climbs faster than you
    path("M-10,280 L330,84 Q360,68 410,96 V310 H-10z", "o") +
    f'<g transform="rotate(-30 70 236)">{flame(40, 246, 70)}{flame(92, 246, 92)}</g>' +
    path("M150,150 L206,118 l-15,-1 m15,1 l-6,14", "h") +
    walk(262, 128, .8) + no(330, 40, 28))

pic("wet-cloth-over-nose-mouth", smoke_band(20, r=30) + cloth_face(wet=True))

pic("clothes-on-fire-roll",      # lie down, cover the face with the hands, roll
    ground(236) +
    seg([(214, 212), (286, 204), (344, 216)], 17) + seg([(132, 208), (214, 212)], 32) + circle(104, 206, 19, "ff") +
    arm((136, 204), (158, 168), (112, 196), 13, hr=10) +
    flame(190, 198, 44) + flame(256, 194, 34) +
    path("M150,120 Q210,74 270,120", "a") + path("M278,128 l-18,-4 l12,-13z", "af") + path("M150,120 l18,-4 l-12,-13z", "af"))

pic("campfire-water-ready",      # before lighting a fire: a vessel with water or soil at hand
    ground() + path("M96,256 L188,226 M96,226 L188,256", "l k") + flame(142, 236, 104) +
    path("M246,176 L258,256 H322 L334,176z", "o") + path("M246,176 Q290,118 334,176", "l") + path("M254,196 q9,-8 18,0 t18,0 t18,0 t18,0", "w"))

# ============================================================== home fire ==
pic("close-door-behind",         # close doors behind you: the fire spreads more slowly
    ground() + path("M196,20 V84 M196,256 V84", "l k") + rect(188, 84, 16, 172, "o") + path("M204,170 h12 M188,170 h-12", "l") +
    flame(84, 256, 130) + smoke(40, 96, 1.3) +
    walk(258, 254) + seg([(260, 176), (220, 170)], 9) + arrow(300, 206, 364, 206))

pic("stairs-not-lift",           # not the lift: down the stairs
    stairs() + f'<g transform="translate(0,-2)">{walk(152, 146, .62, -1)}</g>' + arrow(112, 64, 34, 142) + lift() + no(303, 170, 26))

pic("extinguisher-pull-pin",
    rect(140, 118, 104, 166, "o", 22) + rect(176, 92, 32, 28, "o") + path("M150,84 H236 M176,70 H250", "l k") +
    path("M244,150 Q300,150 300,210 V262", "l k") + path("M288,262 h24 l6,22 h-36z", "of") + rect(160, 160, 64, 50, "l", 6) +
    path("M214,78 H262", "h") + circle(276, 78, 14, "h") + arrow(300, 78, 366, 78))

pic("extinguisher-aim-base",     # aim at the base of the flames and press the lever
    ground() + flame(310, 256, 150) + flame(362, 256, 96) +
    stand(84, 256, 1, ra=[(118, 196), (146, 206)]) + rect(108, 196, 22, 46, "o", 6) + path("M130,204 L150,208", "l k") +
    path("M160,212 L262,240 M160,218 L262,252 M160,206 L262,228", "w"))

pic("no-water-on-burning-oil",
    rect(86, 250, 228, 16, "o", 4) + path("M112,204 H250 L238,250 H124z", "o") + path("M250,210 H330", "l k") +
    flame(160, 204, 96) + flame(206, 204, 70) +
    path("M288,36 l52,16 l-24,56 l-42,-14z", "o") + drops(262, 112) + no(336, 108, 28))

pic("low-under-smoke",           # keep low, near the floor
    ground() + smoke_band(40) + smoke_band(84, x1=12) +
    seg([(156, 250), (104, 250)], 13) + seg([(150, 198), (156, 250)], 16) + seg([(150, 196), (222, 190)], 30) +
    seg([(222, 190), (240, 184)], 16) + circle(250, 180, 18, "ff") + seg([(222, 194), (230, 222), (234, 250)], 13) +
    arrow(280, 222, 350, 222))

pic("hot-door-do-not-open",      # the door or its handle is hot, or smoke comes from under it: do not open
    ground(262) + door(140, 36) + shake(286, 120) + smoke(96, 252, .9) + smoke(196, 258, .8) + smoke(250, 250, .9) + no(200, 120, 34))

pic("door-touch-first",          # from the side: the back of the hand on the door, fingers curled towards you
    ground(262) + path("M262,14 V262", "l k") + rect(254, 40, 16, 222, "o") + path("M254,156 h-10 M270,156 h12", "l") + shake(306, 110) +
    seg([(-20, 290), (120, 236), (224, 178)], 36) +                                   # arm and wrist
    seg([(224, 178), (232, 104)], 36) +                                               # the hand upright, its back to the door
    limb([(232, 100), (200, 88), (188, 112), (198, 132)], 20) +                       # fingers curled back
    limb([(214, 160), (188, 150)], 18))                                               # thumb on the palm side

pic("seal-door-wet-cloths",      # stop the gaps around the door with wet towels or clothes
    ground(262) + door(140, 36) + path("M124,250 Q160,232 200,248 T278,246", "tw") + drops(300, 196) + smoke(30, 110, 1.1))

pic("signal-at-window",          # at the window or balcony, show that you are there
    rect(40, -10, 320, 320, "o") + rect(70, 30, 90, 110, "l", 4) + rect(240, 30, 90, 110, "l", 4) + rect(70, 190, 90, 110, "l", 4) +
    rect(232, 182, 106, 126, "sc", 4) + path("M222,308 H348", "l k") +
    circle(276, 232, 17, "ff") + seg([(276, 262), (276, 300)], 34) + seg([(292, 262), (316, 228), (330, 180)], 11) +
    path("M320,150 l44,-12 l8,34 l-44,12z", "cl") + path("M378,128 q10,10 4,24 M392,118 q16,16 6,42", "h"))


# ================================================================== storm ==
def bolt(x, y, s=1):
    """A lightning bolt from (x, y) downwards, s * 100 long."""
    return path(f"M{n(x)},{n(y)} l{n(-26 * s)},{n(52 * s)} h{n(20 * s)} l{n(-18 * s)},{n(48 * s)} l{n(46 * s)},{n(-64 * s)} h{n(-20 * s)} l{n(16 * s)},{n(-36 * s)}z", "hf")


def cloud(x, y, s=1):
    return "".join(circle(x + dx * s, y + dy * s, r * s, "sm") for dx, dy, r in ((0, 0, 26), (34, -14, 32), (72, -2, 26), (36, 10, 24)))


def rain(points):
    return "".join(path(f"M{x},{y} l-8,18", "w") for x, y in points)


pic("storm-not-under-tree",      # never shelter under a tall or lone tree
    ground() + cloud(196, 30, 1.1) + path("M230,256 V180", "l k") +
    path("M230,96 l44,60 h-22 l32,44 h-108 l32,-44 h-22z", "o") + bolt(262, 44, .56) + stand(176, 254, .66) + no(86, 150, 32))

pic("storm-crouch",              # nowhere to shelter: crouch, feet together, head down, palms over the ears; do not lie down
    ground() + cloud(40, 46, 1.1) + bolt(96, 70, .7) + rain([(250, 40), (300, 70), (340, 34), (366, 96), (214, 84)]) +
    seg([(180, 250), (226, 250)], 15) + seg([(162, 214), (232, 198), (204, 250)], 18) +       # feet, thigh and shin
    seg([(162, 212), (196, 152)], 32) + seg([(198, 154), (218, 150)], 18) + circle(232, 156, 20, "ff") +
    arm((198, 156), (236, 196), (232, 156), 14, hr=12))

pic("storm-stay-in-car",         # in a car: stop somewhere safe and stay inside
    ground(250) + cloud(40, 44, 1.1) + cloud(250, 36, 1.1) + bolt(96, 70, .7) + rain([(180, 60), (214, 96), (330, 90), (366, 60), (150, 110)]) +
    car(110, 250, 1.25) + circle(222, 160, 14, "ff"))

# ============================================================== landslide ==
pic("landslide-keep-out",        # do not stay in the slide area and do not pass through it, on foot or by car
    path("M-10,96 H120 Q150,100 168,140 Q200,214 262,236 Q300,250 410,250 V310 H-10z", "o") +
    path("M128,96 l10,22 l-8,14 l14,20 M96,96 l6,16 l-10,12", "h") + path("M150,92 Q190,60 214,96 M176,150 Q214,124 240,166", "t") +
    f'<g transform="rotate(16 200 190)">{path("M176,206 V168 L204,146 L232,168 V206z", "o")}</g>' +
    circle(268, 228, 12, "o") + circle(300, 240, 8, "o") + circle(240, 212, 7, "o") +
    stand(352, 250, .7) + no(318, 96, 32))

# ============================================================== radiation ==
def house_front(blinds=False):
    """A house from the front with its door and window shut."""
    o = path("M56,130 L200,36 L344,130", "l k") + rect(78, 130, 244, 130, "o") + rect(104, 160, 58, 100, "l", 3) + circle(150, 212, 5, "of")
    o += rect(206, 158, 90, 66, "sc", 3) + path("M251,158 V224", "t")
    if blinds:
        o += "".join(path(f"M210,{y} H292", "l") for y in (168, 180, 192, 204, 216))
    return ground(260) + o


pic("close-windows-blinds", house_front(True) + dust())      # shut outside doors and windows, lower the blinds
pic("close-windows-doors", house_front())

pic("ventilation-off",           # switch off air conditioners and ventilation that bring in outside air
    rect(60, 60, 200, 70, "o", 14) + path("M84,112 H236 M84,100 H236", "l") + circle(236, 80, 5, "of") +
    path("M100,150 q-10,18 0,36 M160,150 q-10,18 0,36 M220,150 q-10,18 0,36", "t") +
    circle(310, 216, 44, "o") + path("M310,216 q-30,-34 0,-36 q20,10 0,36 q34,-30 36,0 q-10,20 -36,0 q30,34 0,36 q-20,-10 0,-36 q-34,30 -36,0 q10,-20 36,0", "of") +
    no(160, 96, 30) + no(310, 216, 30))

pic("seal-room-radio",           # seal the doors and windows of one room and stay in it; a radio or TV in the room
    ground(262) + rect(40, 44, 130, 150, "sc", 3) + path("M105,44 V194 M40,119 H170", "t") + rect(40, 44, 130, 150, "tp", 3) +
    path("M218,206 H372 M236,206 V262 M354,206 V262", "l k") + rect(250, 150, 90, 56, "o", 8) + circle(276, 178, 14, "l") + path("M304,168 H328 M304,180 H328", "l") +
    path("M330,150 L364,104", "l") + path("M240,116 q-12,-14 0,-28 M226,128 q-24,-26 0,-52", "h"))

pic("dust-mask", dust() + cloth_face(mask=True))

pic("shoes-coat-at-entrance",    # back home: shoes and outer clothes off at the entrance, kept apart from other clothes
    ground(262) + door(30, 36, 110) + path("M196,60 H356", "l k") + path("M276,60 v18", "l") +
    path("M276,78 l-44,22 l-14,84 l22,6 l8,-46 v104 h56 v-104 l8,46 l22,-6 l-14,-84z", "o") + path("M276,78 v170", "t") +
    path("M186,262 v-30 h22 v14 q22,2 26,16z M330,262 v-30 h22 v14 q22,2 26,16z", "o"))

# ======================================================= chemical accident ==
pic("walk-across-wind",          # seen from above: gas drifts with the wind; walk across it, not with it and not against it
    cloud(20, 150, 1.1) + path("M130,110 H190 l-13,-9 m13,9 l-13,9 M130,190 H190 l-13,-9 m13,9 l-13,9 M250,150 H330 l-13,-9 m13,9 l-13,9", "h") +
    rect(186, 138, 48, 24, "ff", 12) + circle(210, 150, 13, "cf") + circle(210, 150, 10, "ff") +
    arrow(210, 124, 210, 40) + arrow(210, 176, 210, 260) + no(364, 150, 22) + no(160, 150, 16))

pic("clothes-in-bag",            # clothes and shoes off, into a plastic bag, closed tight
    ground(262) + path("M236,100 Q200,150 204,220 Q208,262 262,262 Q330,262 330,220 Q334,150 298,100z", "o") + path("M236,100 H298 M250,100 l-14,-30 M284,100 l14,-30 M267,100 v-26", "l k") +
    path("M246,150 l-18,12 l8,18 l10,-6 v44 h44 v-44 l10,6 l8,-18 l-18,-12 q-22,12 -44,0z", "t") +
    path("M74,96 l-34,22 l14,30 l18,-10 v70 h64 v-70 l18,10 l14,-30 l-34,-22 q-30,18 -60,0z", "o") +
    path("M50,262 v-22 h20 v10 q20,2 24,12z M106,262 v-22 h20 v10 q20,2 24,12z", "o") + arrow(160, 160, 204, 160))

pic("wash-body-soap",            # wash the whole body with water and soap
    ground(262) + path("M310,262 V40 H230 V58", "l k") + path("M200,58 H260 L250,76 H210z", "o") +
    "".join(path(f"M{x},{y} l-3,20", "w") for x, y in ((214, 90), (230, 96), (246, 90), (206, 126), (222, 132), (238, 126), (254, 132))) +
    stand(230, 260, 1.25) + rect(70, 220, 64, 30, "cl", 10) + circle(88, 198, 9, "l") + circle(112, 190, 13, "l") + circle(132, 206, 7, "l"))


# =============================================================== gas leak ==
pic("no-flame",                  # no fire, no lighters, no matches
    path("M70,236 L150,116", "l k") + circle(152, 112, 11, "of") + flame(154, 104, 58) +
    rect(232, 150, 64, 106, "o", 8) + rect(240, 124, 40, 28, "o", 4) + flame(262, 124, 60) + no(200, 220, 34))

pic("no-light-switch",           # do not switch lights or appliances on or off
    rect(84, 60, 130, 180, "o", 16) + rect(122, 104, 54, 92, "l", 8) + path("M122,150 H176", "l") +
    arm((420, 320), (330, 262), (196, 164), 32, fing=True) + path("M60,40 l-14,-14 M40,84 h-20 M230,40 l14,-14", "h") + no(300, 96, 32))

pic("open-windows",              # open the windows and doors
    rect(130, 50, 140, 190, "l k", 3) + path("M130,50 L74,74 V264 L130,240z M270,50 L326,74 V264 L270,240z", "o") + path("M92,160 v18 M308,160 v18", "l") +
    arrow(176, 120, 40, 120) + arrow(224, 120, 360, 120) + path("M170,176 q14,-12 28,0 t28,0 M170,200 q14,-12 28,0 t28,0", "t"))

pic("close-gas-valve",           # the valve shut by hand: no gas goes on along the hose (no turning arrow: the guide names no direction)
    ground(266) + rect(92, 126, 136, 140, "o", 30) + path("M110,126 Q110,96 140,96 H180 Q210,96 210,126", "l k") + rect(148, 62, 24, 36, "o") +
    path("M172,84 H236 Q262,84 262,110 V150 Q262,176 288,176 H410", "l k") +
    path("M120,54 H200", "l k") + circle(160, 54, 9, "of") +
    arm((300, -30), (236, -6), (176, 40), 30, fing=True) + no(330, 176, 26))

pic("outside-call-112",          # once outside, call 112
    ground(258) + path("M22,138 L104,84 L186,138", "l k") + rect(40, 138, 128, 120, "o") + rect(84, 176, 44, 82, "sc", 3) +
    stand(236, 256, 1, ra=[(266, 196), (252, 160)]) + rect(244, 142, 12, 24, "of", 3) + phone(304, 72))

# ======================================================== apartment block ==
pic("lift-do-not-force-doors",
    rect(104, 30, 192, 236, "l k", 4) + rect(112, 38, 74, 228, "o") + rect(214, 38, 74, 228, "o") +
    arm((120, 330), (140, 250), (182, 160), 28, fing=True) + arm((280, 330), (260, 250), (218, 160), 28, fing=True) +
    path("M170,110 h-34 l11,-8 m-11,8 l11,8 M230,110 h34 l-11,-8 m11,8 l-11,8", "h") + no(200, 70, 28))

pic("lift-press-help-button",    # press the call-for-help button in the cabin
    rect(96, 24, 130, 252, "o", 12) + "".join(circle(132 + 58 * c, 62 + 46 * r, 14, "l") for r in range(3) for c in range(2)) +
    circle(161, 222, 30, "h") + path("M147,232 q0,-28 14,-28 q14,0 14,28z M161,198 v-5 M155,238 h12", "h") +
    arm((420, 330), (336, 286), (202, 232), 32, fing=True) + path("M96,190 l-22,-10 M90,226 h-26 M96,262 l-22,10", "h"))

pic("torch-by-front-door",       # keep a torch by the front door
    ground(262) + door(34, 36, 116) + path("M214,170 H366", "l k") + path("M232,170 v24 M348,170 v24", "l") +
    rect(232, 132, 70, 34, "o", 6) + path("M302,126 L330,112 V186 L302,172z", "o") + path("M344,120 l26,-16 M346,148 h30 M344,176 l26,16", "h"))

# ============================================================== evacuation ==
def backpack(x, y, s=1):
    """A rucksack, top-left corner near (x, y), about 120 wide and 150 high at s=1."""
    b = (path("M14,56 Q14,10 60,10 Q106,10 106,56 V136 Q106,150 92,150 H28 Q14,150 14,136z", "o") + path("M40,12 Q40,-8 60,-8 Q80,-8 80,12", "l k") +
         rect(30, 86, 60, 44, "l", 8) + path("M14,62 H106", "l") + path("M52,62 v16 h16 v-16", "l"))
    return f'<g transform="translate({n(x)},{n(y)}) scale({n(s)})">{b}</g>'


pic("take-backpack",
    ground(258) + door(256, 36, 110) + walk(120, 256, 1.25) + rect(72, 152, 36, 58, "o", 12) + arrow(180, 200, 236, 200))


def tile(x, y, body, off=True):
    return rect(x, y, 96, 96, "o", 16) + body + (no(x + 82, y + 90, 22) if off else "")


pic("utilities-off",             # electricity, gas and water switched off
    tile(28, 90, bolt(84, 106, .62)) + tile(152, 90, flame(200, 170, 62)) +
    tile(276, 90, path("M324,108 q-30,42 0,60 q30,-18 0,-60z", "wf")))

pic("lock-the-door",
    ground(262) + door(60, 36, 130) + circle(292, 130, 26, "h") + path("M292,156 V236 M292,206 h22 M292,226 h16", "h") +
    path("M196,154 H240 l-12,-9 m12,9 l-12,9", "t"))


def car_top(x, y):
    """A car seen from above, driving to the right."""
    return rect(x, y, 78, 40, "o", 10) + rect(x + 44, y + 7, 16, 26, "of", 4) + rect(x + 12, y + 7, 10, 26, "of", 3)


pic("stay-in-the-column",        # join the column and do not overtake it
    path("M-10,70 H410 M-10,230 H410", "l k") + path("M10,150 H50 M90,150 H130 M170,150 H210 M250,150 H290 M330,150 H370", "t") +
    car_top(18, 170) + car_top(130, 170) + car_top(242, 170) + path("M336,190 H384 l-12,-9 m12,9 l-12,9", "h") +
    car_top(130, 90) + path("M220,110 H262 l-12,-9 m12,9 l-12,9", "h") + no(304, 110, 26))

# ========================================================== emergency kit ==
def kit_items():
    o = path("M34,70 h18 v14 q14,6 14,22 v44 h-46 v-44 q0,-16 14,-22z", "o") + path("M22,118 h42", "w")                       # bottle of water
    o += rect(112, 84, 56, 66, "o", 6) + path("M112,100 H168 M112,134 H168", "l")                                           # tin of food
    o += rect(206, 96, 80, 54, "o", 8) + circle(228, 123, 13, "l") + path("M254,114 h22 M254,128 h22 M276,96 L292,72", "l")  # radio
    o += rect(322, 106, 40, 26, "o", 5) + path("M362,100 L384,90 V148 L362,138z", "o") + path("M318,84 l-10,-10 M340,78 v-14", "h")    # torch
    o += rect(30, 186, 40, 74, "o", 8) + path("M50,260 v14 q0,10 14,10 h18", "l") + rect(82, 276, 16, 12, "of", 3)                # phone and charger
    o += circle(140, 236, 22, "o") + rect(150, 206, 44, 18, "o", 4) + circle(140, 236, 6, "of")                                 # whistle
    o += rect(228, 214, 22, 62, "o", 3) + flame(239, 212, 34) + rect(264, 246, 40, 30, "o", 3) + path("M264,258 H304", "l")      # candle and matches
    o += rect(318, 204, 66, 60, "gk", 8) + path("M351,218 v32 M335,234 h32", "gx") + path("M336,204 v-10 h30 v10", "l")            # first-aid kit
    return o


pic("kit-what-goes-in", kit_items())

pic("documents-waterproof",      # the important papers in a waterproof pouch
    rect(96, 60, 220, 190, "o", 16) + path("M96,96 H316", "l k") + rect(284, 84, 26, 24, "of", 5) +
    rect(134, 126, 144, 96, "sc", 8) + circle(170, 162, 13, "l") + path("M150,204 q20,-30 40,0 M208,152 h52 M208,172 h52 M208,192 h34", "l") +
    drops(52, 110) + drops(352, 150))


def pin(x, y):
    """A place marker standing on (x, y)."""
    return path(f"M{x},{y} q-26,-34 -26,-52 a26,26 0 1,1 52,0 q0,18 -26,52z", "cl") + circle(x, y - 54, 9, "e")


pic("two-meeting-places",        # one meeting place near home, one farther away
    ground(262) + path("M22,170 L84,128 L146,170", "l k") + rect(36, 170, 96, 92, "o") + rect(70, 204, 30, 58, "sc", 3) +
    pin(196, 258) + pin(356, 150) + path("M214,244 Q300,236 344,166", "dl"))



def svg(name, label=""):
    aria = f' role="img" aria-label="{label}"' if label else ' aria-hidden="true"'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"{aria}>{PICS[name]}</svg>'


def main():
    for old in os.listdir(HERE):
        if old.endswith(".svg") and old[:-4] not in PICS:
            os.remove(os.path.join(HERE, old))
    for name in PICS:
        with open(os.path.join(HERE, name + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg(name) + "\n")
    print(f"{len(PICS)} pictures written to {HERE}")
    if "--sheet" in sys.argv:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "pipeline"))
        import pictures
        out = sys.argv[sys.argv.index("--sheet") + 1]
        with open(os.path.join(HERE, "pictures.json"), encoding="utf-8") as f:
            pairs = json.load(f)
        cards = "".join(f"<h2>{g}</h2><div class=g>" + "".join(
            f'<div><figure class="pic">{svg(p["picture"])}</figure><p><b>{p["picture"]}</b><br>{p["line"]}</p></div>' for p in ps) + "</div>"
            for g, ps in pairs.items())
        with open(out, "w", encoding="utf-8") as f:
            f.write('<!doctype html><meta charset="utf-8"><style>body{background:#062B30;color:#ECFAF7;font:15px/1.35 system-ui,sans-serif;margin:20px}'
                    ".g{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}h2{color:#FFD75E;margin:18px 0 8px}p{margin:6px 4px}"
                    "@media print{body{background:#fff;color:#000}h2{color:#000}}" + pictures.CSS + "</style>" + cards)
        print("sheet:", out)


if __name__ == "__main__":
    main()

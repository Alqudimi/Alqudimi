"""Builds every graphic in the Alqudimi GitHub profile README.

Design system follows the victor-studios profile README (ink #0b0c10, orange
#ff6a00, cream #f7f0dc, indigo #2a1b72 palette; Geist / Geist Mono / Oxanium
embedded fonts; rounded cards with light & dark variants), extended with extra
sections: about cards, journey timeline, principles, Arabic quote, highlights,
a second stack marquee, growth tracks, beyond-code facts, roadmap, mission
strip and a second highlights row.

Each SVG is self-contained: fonts are subset and embedded, images are inlined,
so nothing breaks when GitHub proxies the file. Run: python3 tools/build.py
Outputs go to assets/dark and assets/light (hero, CTA and quote are themed too).
"""
import base64
import io
import os
import re
from html import escape

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image
import logging
logging.getLogger('fontTools').setLevel(logging.ERROR)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
OUT = os.path.join(ROOT, "assets")
SRC = os.path.join(TOOLS, "source")

# palette (victorstudios.org design language)
ORANGE = "#ff6a00"
INK = "#0b0c10"
CREAM = "#f7f0dc"
INDIGO = "#2a1b72"
INDIGO_DEEP = "#1e1670"
PINK = "#f472b6"
VIOLET = "#a855f7"
CYAN = "#22d3ee"
GREEN = "#25d366"

THEMES = {
    "dark": dict(bg="#0e0f14", card="#13141b", card2="#181a23", line="rgba(255,255,255,0.09)",
                 text="#f7f0dc", muted="#9aa0ad", chip="#1d1f2a", chiptext="#d9dbe2", tile="#1b1d27"),
    "light": dict(bg="#fbf8f1", card="#ffffff", card2="#f6f1e4", line="rgba(11,12,16,0.10)",
                  text="#0b0c10", muted="#5d6270", chip="#f2ecdd", chiptext="#2a2d36", tile="#f4efe3"),
}

# ---------------------------------------------------------------- fonts

FONT_SRC = {
    "geist": os.path.join(TOOLS, "fonts", "Geist.ttf"),
    "mono": os.path.join(TOOLS, "fonts", "GeistMono.ttf"),
    "oxanium": os.path.join(TOOLS, "fonts", "Oxanium.ttf"),
    "plexr": os.path.join(TOOLS, "fonts", "IBMPlexSansArabic-Regular.ttf"),
    "plexb": os.path.join(TOOLS, "fonts", "IBMPlexSansArabic-Bold.ttf"),
}
VARIABLE = {"geist", "mono", "oxanium"}
_static = {}


def static_font(key, weight):
    k = (key, weight)
    if k not in _static:
        f = TTFont(FONT_SRC[key])
        if key in VARIABLE:
            _static[k] = instancer.instantiateVariableFont(f, {"wght": weight})
        else:
            _static[k] = f
    return _static[k]


def text_width(s, key, weight, size, spacing=0.0):
    f = static_font(key, weight)
    cmap = f.getBestCmap()
    hmtx = f["hmtx"]
    upm = f["head"].unitsPerEm
    w = 0
    for ch in s:
        g = cmap.get(ord(ch))
        w += hmtx[g][0] if g else upm * 0.5
    return w * size / upm + spacing * len(s)


ARABIC_FEATURES = ["kern", "liga", "rlig", "calt", "ccmp", "init", "medi", "fina", "isol", "mark", "mkmk"]


def font_face(key, weight, family, chars):
    f = static_font(key, weight)
    buf = io.BytesIO()
    f.save(buf)
    buf.seek(0)
    sub = TTFont(buf)
    opts = subset.Options()
    opts.flavor = "woff"
    opts.layout_features = ARABIC_FEATURES if key.startswith("plex") else ["kern", "liga"]
    s = subset.Subsetter(opts)
    s.populate(text="".join(sorted(set(chars))) + " ")
    s.subset(sub)
    out = io.BytesIO()
    sub.flavor = "woff"
    sub.save(out)
    b64 = base64.b64encode(out.getvalue()).decode()
    return f"@font-face{{font-family:'{family}';src:url(data:font/woff;base64,{b64}) format('woff');}}"


# family name -> (font key, weight)
FAMILIES = {
    "G4": ("geist", 400), "G5": ("geist", 500), "G6": ("geist", 600), "G8": ("geist", 800),
    "M5": ("mono", 500), "X7": ("oxanium", 700),
    "AR5": ("plexr", 400), "AR7": ("plexb", 700),
}


class Svg:
    """Collects text per font family so only the used glyphs get embedded."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.parts = []
        self.defs = []
        self.css = []
        self.used = {}

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, fam, size, fill, anchor="start", spacing=0, extra="", cls=""):
        self.used.setdefault(fam, set()).update(s)
        ls = f' letter-spacing="{spacing}"' if spacing else ""
        c = f' class="{cls}"' if cls else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" fill="{fill}" '
                 f'text-anchor="{anchor}"{ls}{c} {extra}>{escape(s)}</text>')

    def render(self):
        faces = "".join(font_face(*FAMILIES[f], f, chars) for f, chars in self.used.items())
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                f'<defs><style>{faces}{"".join(self.css)}</style>{"".join(self.defs)}</defs>'
                f'{"".join(self.parts)}</svg>')


def save(svg, *path):
    p = os.path.join(OUT, *path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    data = svg.render() if isinstance(svg, Svg) else svg
    with open(p, "w") as fh:
        fh.write(data)
    return len(data)


# ---------------------------------------------------------------- images & icons

def img_uri(path, w, h=None, crop=None, fmt="JPEG", q=82, cover=True):
    im = Image.open(path)
    im = im.convert("RGBA" if fmt in ("PNG", "WEBP") else "RGB")
    if crop:
        im = im.crop(crop)
    if h:
        if cover:
            sc = max(w / im.width, h / im.height)
            im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
            l, t = (im.width - w) // 2, 0
            im = im.crop((l, t, l + w, t + h))
        else:
            im.thumbnail((w, h), Image.LANCZOS)
    else:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, fmt, quality=q, method=6) if fmt == "WEBP" else im.save(buf, fmt, quality=q, optimize=True)
    mime = {"JPEG": "jpeg", "PNG": "png", "WEBP": "webp"}[fmt]
    return f"data:image/{mime};base64,{base64.b64encode(buf.getvalue()).decode()}", im.size


def icon_inner(name):
    src = open(os.path.join(TOOLS, "icons", f"{name}.svg")).read()
    inner = re.search(r"<svg[^>]*>(.*)</svg>", src, re.S).group(1)
    inner = re.sub(r"<title>.*?</title>", "", inner, flags=re.S)
    inner = re.sub(r'\s+fill="(?!none)[^"]*"', "", inner)
    return inner


def icon(name, x, y, size, fill):
    """Fill-based icon (simple-icons, 24x24)."""
    return f'<g transform="translate({x} {y}) scale({size / 24})" fill="{fill}">{icon_inner(name)}</g>'


def sicon(name, x, y, size, color):
    """Stroke-based lucide icon (24x24). Root-level stroke attrs are re-applied on the group."""
    inner = icon_inner(name).replace("currentColor", color)
    return (f'<g transform="translate({x} {y}) scale({size / 24})" fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{inner}</g>')


def draw_icon(name, x, y, size, fill):
    if name.startswith("luc-"):
        return sicon(name, x, y, size, fill)
    return icon(name, x, y, size, fill)


def arrow(x, y, color, scale=1.0):
    a, b = 12 * scale, 14 * scale
    return (f'<path d="M{x} {y} l{a} 0 m0 0 l0 {a} m0 {-a} l{-b} {b}" stroke="{color}" '
            f'stroke-width="{2.4 * scale}" fill="none" stroke-linecap="round"/>')


def wrap(s, key, weight, size, maxw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_width(t, key, weight, size) > maxw and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- shared: hero

def hero():
    W, H = 1280, 560
    s = Svg(W, H)
    s.defs.append(f'''
<clipPath id="frame"><rect width="{W}" height="{H}" rx="28"/></clipPath>
<radialGradient id="gIndigo" cx="0.22" cy="0.05" r="0.75"><stop offset="0" stop-color="#3b22b8" stop-opacity="0.95"/>
 <stop offset="0.45" stop-color="{INDIGO_DEEP}" stop-opacity="0.55"/><stop offset="1" stop-color="{INK}" stop-opacity="0"/></radialGradient>
<radialGradient id="gOrange" cx="0.62" cy="1.05" r="0.55"><stop offset="0" stop-color="{ORANGE}" stop-opacity="0.75"/>
 <stop offset="0.5" stop-color="#b8430a" stop-opacity="0.25"/><stop offset="1" stop-color="{INK}" stop-opacity="0"/></radialGradient>
<radialGradient id="gHalo" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{ORANGE}" stop-opacity="0.55"/>
 <stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></radialGradient>
<linearGradient id="gName" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset="0.55" stop-color="{PINK}"/><stop offset="1" stop-color="{VIOLET}"/></linearGradient>
<pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="#ffffff" stroke-opacity="0.045"/></pattern>
<linearGradient id="fadeBottom" x1="0" y1="0" x2="0" y2="1"><stop offset="0.72" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="photoMask"><rect width="{W}" height="{H}" fill="url(#fadeBottom)"/></mask>''')
    s.css.append('''
.up{opacity:0;animation:up .9s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
.float{animation:float 6s ease-in-out infinite}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
.pulse{animation:pulse 2s ease-out infinite;transform-origin:center;transform-box:fill-box}
@keyframes pulse{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(2.6)}}
''')
    s.add('<g clip-path="url(#frame)">')
    s.add(f'<rect width="{W}" height="{H}" fill="{INK}"/><rect width="{W}" height="{H}" fill="url(#grid)"/>')
    s.add(f'<rect width="{W}" height="{H}" fill="url(#gIndigo)"/><rect width="{W}" height="{H}" fill="url(#gOrange)"/>')
    # photo with halo
    s.add(f'<circle cx="1005" cy="330" r="250" fill="url(#gHalo)"/>')
    uri, (pw, ph) = img_uri(f"{SRC}/hero-portrait.webp", 470, fmt="WEBP", q=80)
    s.add(f'<image href="{uri}" x="{1240 - pw}" y="104" width="{pw}" height="{ph}" mask="url(#photoMask)"/>')
    # floating chips around the photo
    chips = [("Python", "python", 762, 196, 0), ("PyTorch", "pytorch", 1088, 148, 1.5),
             ("Transformers", "huggingface", 726, 392, 3), ("AI agents", "luc-brain-circuit", 1082, 448, 4.5)]
    for label, ic, x, y, d in chips:
        w = text_width(label, "geist", 600, 17) + 58
        if not ic.startswith("luc-") and x + w > 930:
            x = 930 - w
        s.add(f'<g class="float" style="animation-delay:-{d}s">'
              f'<rect x="{x}" y="{y}" width="{w}" height="44" rx="22" fill="#ffffff" fill-opacity="0.08" stroke="#ffffff" stroke-opacity="0.18"/>'
              + draw_icon(ic, x + 16, y + 12, 20, CREAM))
        s.text(x + 44, y + 28, label, "G6", 17, CREAM)
        s.add('</g>')
    # top bar
    s.add('<rect x="48" y="40" width="48" height="48" rx="14" fill="#ffffff"/>')
    s.text(72, 74, "A", "X7", 30, INK, anchor="middle", extra='font-style="italic"')
    s.text(112, 61, "ABDULAZIZ ALQUDIMI", "M5", 15, CREAM, spacing=3)
    s.text(112, 82, "github.com/Alqudimi", "M5", 13, "#b9b3c9")
    s.add(f'<g><rect x="936" y="44" width="296" height="40" rx="20" fill="#000" fill-opacity="0.35" stroke="#ffffff" stroke-opacity="0.15"/>'
          f'<circle cx="960" cy="64" r="5" fill="{GREEN}"/><circle class="pulse" cx="960" cy="64" r="5" fill="{GREEN}"/></g>')
    s.text(976, 69, "Open to remote work", "G5", 15, CREAM)
    # headline
    s.add('<g class="up" style="animation-delay:.1s">')
    s.text(56, 158, "AI/ML ENGINEER · ARABIC NLP", "M5", 15, ORANGE, spacing=3)
    s.add('</g><g class="up" style="animation-delay:.25s">')
    s.text(52, 248, "Meet", "G8", 86, CREAM, spacing=-2)
    mx = 52 + text_width("Meet ", "geist", 800, 86, -2)
    s.text(mx, 248, "Alqudimi", "G8", 86, "url(#gName)", spacing=-2)
    s.add('</g>')
    # typewriter line
    prefix = "I design & build "
    s.text(56, 322, prefix, "G5", 32, "#d6d2e4")
    px = 56 + text_width(prefix, "geist", 500, 32)
    phrases = ["Arabic NLP libraries", "secure AI-agent tooling", "deep learning pipelines", "developer tools that ship"]
    period, slot = 16, 4
    for i, ph in enumerate(phrases):
        widths = [text_width(ph[:k], "geist", 600, 32) for k in range(len(ph) + 1)]
        n = len(ph)
        t_type, t_hold, t_del = 1.6, 3.0, 3.6   # seconds inside the 4s slot
        vals, keys = [], []
        for k in range(n + 1):
            vals.append(widths[k]); keys.append(t_type * k / n)
        vals.append(widths[n]); keys.append(t_hold)
        for k in range(n, -1, -1):
            vals.append(widths[k]); keys.append(t_hold + (t_del - t_hold) * (n - k) / n)
        vals.append(0); keys.append(period)
        kt = ";".join(f"{k / period:.4f}" for k in keys)
        vv = ";".join(f"{v:.1f}" for v in vals)
        s.defs.append(f'<clipPath id="tw{i}"><rect x="{px}" y="290" height="44" width="0">'
                      f'<animate attributeName="width" values="{vv}" keyTimes="{kt}" calcMode="discrete" dur="{period}s" begin="{i * slot}s" repeatCount="indefinite"/></rect></clipPath>')
        s.add(f'<g clip-path="url(#tw{i})">')
        s.text(px, 322, ph, "G6", 32, ORANGE)
        s.add('</g>')
        cx = ";".join(f"{px + v + 3:.1f}" for v in vals)
        s.add(f'<rect x="-20" y="296" width="3" height="34" fill="{ORANGE}" opacity="0">'
              f'<animate attributeName="x" values="{cx}" keyTimes="{kt}" calcMode="discrete" dur="{period}s" begin="{i * slot}s" repeatCount="indefinite"/>'
              f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;{t_del / period:.4f};{t_del / period + 0.001:.4f};1" calcMode="discrete" dur="{period}s" begin="{i * slot}s" repeatCount="indefinite"/></rect>')
    # intro
    for j, ln in enumerate(["Fourth-year AI undergraduate in Sana'a, Yemen — building",
                            "Python-first ML tools, Arabic NLP libraries and safer agent workflows."]):
        s.text(56, 374 + j * 30, ln, "G4", 20, "#b9b3c9")
    # stats
    stats = [("9", "PUBLIC PROJECTS"), ("45+", "TEXT ANALYZERS"), ("16", "EMOTION CLASSES"), ("2028", "B.SC. AI EXPECTED")]
    for k, (n, lab) in enumerate(stats):
        x = 56 + k * 168
        s.add(f'<g class="up" style="animation-delay:{.5 + k * .12:.2f}s">')
        s.add(f'<rect x="{x}" y="446" width="152" height="80" rx="16" fill="#ffffff" fill-opacity="0.06" stroke="#ffffff" stroke-opacity="0.12"/>')
        s.text(x + 18, 488, n, "X7", 34, CREAM)
        s.text(x + 18, 512, lab, "M5", 11, "#b9b3c9", spacing=1.5)
        s.add('</g>')
    s.add('</g>')
    s.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="28" fill="none" stroke="#ffffff" stroke-opacity="0.10"/>')
    return s


# ---------------------------------------------------------------- section headers

def section(t, num, label, title, note):
    W, H = 1280, 116
    s = Svg(W, H)
    s.defs.append(f'<linearGradient id="ln" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset="0.35" stop-color="{ORANGE}" stop-opacity="0.25"/><stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></linearGradient>')
    s.text(4, 34, f"{num} / {label}", "M5", 15, ORANGE, spacing=3)
    s.text(0, 86, title, "G8", 44, t["text"], spacing=-1)
    s.text(W - 4, 86, note, "G4", 18, t["muted"], anchor="end")
    s.add(f'<rect x="0" y="108" width="{W}" height="2" fill="url(#ln)"/>')
    return s


# ---------------------------------------------------------------- card helpers

def card_frame(s, t, w, h, r=24):
    s.defs.append(f'<clipPath id="cf"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>')
    s.add(f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{r}" fill="{t["card"]}" stroke="{t["line"]}"/>')


def chip(s, t, x, y, it, size=13):
    w = text_width(it, "mono", 500, size) + 22
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="28" rx="14" fill="{t["chip"]}"/>')
    s.text(x + 11, y + 19, it, "M5", size, t["chiptext"])
    return w + 8


def chip_row_wrap(s, t, x, y, items, maxw, size=13):
    cx = x
    for it in items:
        w = text_width(it, "mono", 500, size) + 22
        if cx + w > x + maxw:
            cx = x
            y += 36
        s.add(f'<rect x="{cx}" y="{y}" width="{w}" height="28" rx="14" fill="{t["chip"]}"/>')
        s.text(cx + 11, y + 19, it, "M5", size, t["chiptext"])
        cx += w + 8
    return y


# ---------------------------------------------------------------- project cards

def project_card(t, key):
    name, tagline, chips, accent, ic, path_label, flavor = PROJECTS[key]
    W, H = 412, 560
    s = Svg(W, H)
    card_frame(s, t, W, H)
    # --- generated cover art (dark in both themes, like shipped app screens)
    s.defs.append(f'''<linearGradient id="cv" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#101219"/><stop offset="1" stop-color="{INDIGO_DEEP}"/></linearGradient>
<radialGradient id="cg" cx="0.72" cy="0.35" r="0.6"><stop offset="0" stop-color="{accent}" stop-opacity="0.5"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
<pattern id="kg" width="34" height="34" patternUnits="userSpaceOnUse"><path d="M34 0H0V34" fill="none" stroke="#ffffff" stroke-opacity="0.05"/></pattern>''')
    s.add('<g clip-path="url(#cf)">')
    s.add('<rect width="412" height="309" fill="url(#cv)"/>')
    s.add('<rect width="412" height="309" fill="url(#kg)"/>')
    s.add('<rect width="412" height="309" fill="url(#cg)"/>')
    s.add(draw_icon(ic, 218, 62, 150, accent))
    s.add(f'<rect x="24" y="26" width="8" height="8" fill="{ORANGE}"/>' +
          f'<rect x="38" y="26" width="8" height="8" fill="{accent}"/>' +
          f'<rect x="52" y="26" width="8" height="8" fill="#ffffff" fill-opacity="0.25"/>')
    s.text(24, 62, path_label, "M5", 13, "#c9c3d8")
    s.text(24, 286, flavor, "M5", 14, accent)
    s.add('</g>')
    s.add(f'<rect x="0" y="309" width="{W}" height="1" fill="{t["line"]}"/>')
    # --- card body
    s.add(f'<rect x="28" y="336" width="8" height="30" rx="4" fill="{accent}"/>')
    s.text(48, 362, name, "X7", 30, t["text"], spacing=1)
    for j, ln in enumerate(wrap(tagline, "geist", 400, 17, W - 56)[:3]):
        s.text(28, 398 + j * 25, ln, "G4", 17, t["muted"])
    chip_row_wrap(s, t, 28, 468, chips, W - 56)
    s.text(28, 532, "View on GitHub", "G6", 17, ORANGE)
    s.add(arrow(W - 50, 520, ORANGE))
    return s


# ---------------------------------------------------------------- service cards

def service_card(t, title, desc, icons, foot):
    W, H = 412, 236
    s = Svg(W, H)
    card_frame(s, t, W, H, 22)
    x = 26
    for ic in icons:
        s.add(f'<rect x="{x}" y="26" width="52" height="52" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
        s.add(draw_icon(ic, x + 14, 40, 24, ORANGE))
        x += 62
    s.text(26, 116, title, "G6", 22, t["text"])
    for j, ln in enumerate(wrap(desc, "geist", 400, 16, W - 52)[:2]):
        s.text(26, 146 + j * 23, ln, "G4", 16, t["muted"])
    s.add(f'<rect x="26" y="188" width="{W - 52}" height="1" fill="{t["line"]}"/>')
    s.text(26, 216, foot, "M5", 13, ORANGE, spacing=1)
    s.add(arrow(W - 42, 202, ORANGE, 0.85))
    return s


# ---------------------------------------------------------------- about cards

def about_id(t):
    W, H = 412, 560
    s = Svg(W, H)
    card_frame(s, t, W, H)
    s.defs.append(f'<clipPath id="av"><circle cx="206" cy="124" r="96"/></clipPath>')
    uri, _ = img_uri(f"{SRC}/avatar.webp", 192, 192, fmt="WEBP", q=86, cover=True)
    s.add(f'<g clip-path="url(#av)"><image href="{uri}" x="110" y="44" width="192" height="192" preserveAspectRatio="xMidYMid slice"/></g>')
    s.add(f'<circle cx="206" cy="124" r="99" fill="none" stroke="{ORANGE}" stroke-width="3"/>')
    s.text(206, 268, "Abdulaziz Alqudimi", "X7", 26, t["text"], anchor="middle")
    s.text(206, 296, "AI/ML ENGINEER · DEEP LEARNING", "M5", 12.5, ORANGE, anchor="middle", spacing=1.5)
    s.add(f'<rect x="28" y="318" width="{W - 56}" height="1" fill="{t["line"]}"/>')
    bio = ("I turn AI ideas into usable, well-documented tools — with a focus on "
           "Arabic language processing and dependable software engineering.")
    for j, ln in enumerate(wrap(bio, "geist", 400, 16, W - 56)[:4]):
        s.text(28, 352 + j * 24, ln, "G4", 16, t["muted"])
    chip_row_wrap(s, t, 28, 452, ["Sana'a · Yemen", "Open to remote", "Python-first", "Arabic NLP"], W - 56)
    s.text(28, 532, "eng7mi@gmail.com", "M5", 14, ORANGE)
    s.add(arrow(W - 50, 520, ORANGE))
    return s


def about_edu(t):
    W, H = 412, 560
    s = Svg(W, H)
    card_frame(s, t, W, H)
    s.add(f'<rect x="26" y="26" width="52" height="52" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
    s.add(sicon("luc-graduation-cap", 40, 40, 24, ORANGE))
    s.text(94, 60, "Education", "G6", 22, t["text"])
    s.text(28, 132, "Al-Razi University", "X7", 27, t["text"], spacing=0.5)
    s.text(28, 160, "B.Sc. in Artificial Intelligence", "G4", 17, t["muted"])
    chip_row_wrap(s, t, 28, 184, ["4th year", "Level 7", "Expected 2028"], W - 56)
    s.add(f'<rect x="28" y="244" width="{W - 56}" height="1" fill="{t["line"]}"/>')
    s.text(28, 274, "RELEVANT COURSEWORK", "M5", 13, ORANGE, spacing=2)
    courses = ["Deep Learning", "Machine Learning", "NLP", "Computer Vision", "Neural Networks",
               "Data Mining", "Probability & Stats", "Linear Algebra", "Algorithms", "Databases",
               "Operating Systems", "Robotics", "Software Engineering"]
    y = chip_row_wrap(s, t, 28, 296, courses, W - 56, 12)
    s.text(28, 532, "sana'a, yemen · alrazi.edu.ye", "M5", 13, t["muted"])
    return s


def about_lang(t):
    W, H = 412, 560
    s = Svg(W, H)
    card_frame(s, t, W, H)
    s.add(f'<rect x="26" y="26" width="52" height="52" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
    s.add(sicon("luc-languages", 40, 40, 24, ORANGE))
    s.text(94, 60, "Languages", "G6", 22, t["text"])
    s.text(28, 136, "العربية", "AR7", 26, t["text"])
    s.text(28, 164, "Arabic — native / mother tongue", "G4", 16, t["muted"])
    s.add(f'<rect x="28" y="182" width="{W - 56}" height="10" rx="5" fill="{t["chip"]}"/>')
    s.add(f'<rect x="28" y="182" width="{W - 56}" height="10" rx="5" fill="{ORANGE}"/>')
    s.text(28, 240, "English", "G6", 24, t["text"])
    s.text(28, 266, "Good / working proficiency", "G4", 16, t["muted"])
    s.add(f'<rect x="28" y="284" width="{W - 56}" height="10" rx="5" fill="{t["chip"]}"/>')
    s.add(f'<rect x="28" y="284" width="{round((W - 56) * 0.72)}" height="10" rx="5" fill="{ORANGE}"/>')
    s.add(f'<rect x="28" y="330" width="{W - 56}" height="1" fill="{t["line"]}"/>')
    s.text(28, 360, "CURRENT INTERESTS", "M5", 13, ORANGE, spacing=2)
    y = chip_row_wrap(s, t, 28, 382, ["Arabic NLP", "Machine learning", "AI-agent tooling",
                                      "Python libraries", "Open source", "Reproducible ML"], W - 56)
    s.text(28, 532, "exploring: rust runtimes · mcp", "M5", 13, t["muted"])
    return s


# ---------------------------------------------------------------- journey timeline

def timeline(t):
    W, H = 1280, 264
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    s.defs.append(f'<linearGradient id="tl" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}" stop-opacity="0"/><stop offset="0.12" stop-color="{ORANGE}"/><stop offset="0.88" stop-color="{ORANGE}"/><stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></linearGradient>')
    s.css.append('.pulse{animation:pulse 2s ease-out infinite;transform-origin:center;transform-box:fill-box}'
                 '@keyframes pulse{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(2.6)}}')
    s.add(f'<rect x="64" y="132" width="{W - 128}" height="2" fill="url(#tl)"/>')
    nodes = [
        ("2018 – 2024", "PRINT & PRODUCTION", "Al-Ezz Publications · GTO Press, Sana'a — six years of shipping real, physical work.", "luc-briefcase", 210, "past"),
        ("NOW", "AI UNDERGRADUATE", "Fourth year · Level 7 — B.Sc. in Artificial Intelligence at Al-Razi University.", "luc-graduation-cap", 640, "now"),
        ("2028", "B.SC. ARTIFICIAL INTELLIGENCE", "Expected graduation — and the open-source toolkit keeps growing.", "luc-rocket", 1070, "future"),
    ]
    for year, title, desc, ic, x, kind in nodes:
        cx = x
        s.add(f'<rect x="{cx - 24}" y="36" width="48" height="48" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
        s.add(sicon(ic, cx - 12, 48, 24, ORANGE))
        s.text(cx, 112, year, "M5", 15, ORANGE, anchor="middle", spacing=2)
        col = GREEN if kind == "now" else ORANGE
        s.add(f'<circle cx="{cx}" cy="133" r="6" fill="{col}"/>')
        if kind == "now":
            s.add(f'<circle class="pulse" cx="{cx}" cy="133" r="6" fill="{col}"/>')
        s.text(cx, 172, title, "G6", 19, t["text"], anchor="middle")
        for j, ln in enumerate(wrap(desc, "geist", 400, 15, 330)[:2]):
            s.text(cx, 200 + j * 22, ln, "G4", 15, t["muted"], anchor="middle")
    return s


# ---------------------------------------------------------------- principles

def principles(t):
    W, H = 190
    s = Svg(W, H)
    s.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="22" fill="{t["card"]}" stroke="{t["line"]}"/>')
    return s


def principles_row(t):
    W, H = 1280, 200
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    cols = [
        ("PRINCIPLE 01", "clear interfaces", "hidden complexity"),
        ("PRINCIPLE 02", "verifiable claims", "inflated metrics"),
        ("PRINCIPLE 03", "useful tools", "feature lists"),
    ]
    for i, (label, good, bad) in enumerate(cols):
        x = 56 + i * 404
        if i:
            s.add(f'<rect x="{x - 32}" y="40" width="1" height="120" fill="{t["line"]}"/>')
        s.text(x, 56, label, "M5", 13, ORANGE, spacing=2)
        s.text(x, 110, good, "G6", 27, t["text"])
        s.text(x, 152, bad, "G5", 19, t["muted"], extra='text-decoration="line-through"')
        s.text(x + text_width(good, "geist", 600, 27) + 16, 112, ">", "X7", 24, ORANGE)
    return s


# ---------------------------------------------------------------- quote (bilingual)

def quote_card(t):
    W, H = 1280, 210
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    s.add(f'<rect x="40" y="36" width="52" height="52" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
    s.add(sicon("luc-quote", 52, 48, 24, ORANGE))
    ar1 = "أعمل على تحويل أفكار الذكاء الاصطناعي إلى أدوات قابلة للاستخدام،"
    ar2 = "مع اهتمام خاص بمعالجة اللغة العربية وهندسة البرمجيات."
    en = "I turn AI ideas into usable tools — with a special focus on Arabic language processing and software engineering."
    s.text(690, 88, ar1, "AR7", 23, t["text"], anchor="middle", extra='direction="rtl"')
    s.text(690, 126, ar2, "AR7", 23, t["text"], anchor="middle", extra='direction="rtl"')
    s.text(690, 164, en, "G4", 18, t["muted"], anchor="middle", extra='font-style="italic"')
    s.text(690, 192, "— ABDULAZIZ ALQUDIMI", "M5", 13, ORANGE, anchor="middle", spacing=2)
    return s


# ---------------------------------------------------------------- highlights

def highlights(t):
    W, H = 1280, 190
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    stats = [
        ("9", "PUBLIC PROJECTS", "luc-code"),
        ("45+", "TEXT ANALYZERS", "luc-search"),
        ("16", "EMOTION CLASSES", "luc-brain-circuit"),
        ("0.88", "XGBOOST R2 · TEST SET", "luc-chart-column"),
    ]
    for k, (n, lab, ic) in enumerate(stats):
        x = 56 + k * 300
        s.add(f'<rect x="{x}" y="36" width="268" height="118" rx="18" fill="{t["card2"]}" stroke="{t["line"]}"/>')
        s.add(sicon(ic, x + 22, 52, 28, ORANGE))
        s.text(x + 24, 114, n, "X7", 38, t["text"])
        s.text(x + 24, 142, lab, "M5", 11.5, t["muted"], spacing=1.5)
    return s


# ---------------------------------------------------------------- stack marquees

def stack_row(t, names, reverse=False):
    W, H = 1280, 150
    step = 132
    span = step * len(names)
    s = Svg(W, H)
    s.defs.append(f'<clipPath id="sc"><rect width="{W}" height="{H}" rx="24"/></clipPath>'
                  f'<linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="{t["card"]}"/><stop offset="0.07" stop-color="{t["card"]}" stop-opacity="0"/>'
                  f'<stop offset="0.93" stop-color="{t["card"]}" stop-opacity="0"/><stop offset="1" stop-color="{t["card"]}"/></linearGradient>')
    dur = round(span / 66)
    if reverse:
        s.css.append(f'.mq{{animation:mq {dur}s linear infinite}}@keyframes mq{{from{{transform:translateX(-{span}px)}}to{{transform:translateX(0)}}}}')
    else:
        s.css.append(f'.mq{{animation:mq {dur}s linear infinite}}@keyframes mq{{from{{transform:translateX(0)}}to{{transform:translateX(-{span}px)}}}}')
    s.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="24" fill="{t["card"]}" stroke="{t["line"]}"/>')
    s.add('<g clip-path="url(#sc)"><g class="mq">')
    for rep in range(2):
        for k, (ic, lab) in enumerate(names):
            x = 30 + rep * span + k * step
            s.add(f'<rect x="{x}" y="26" width="64" height="64" rx="18" fill="{t["tile"]}" stroke="{t["line"]}"/>')
            s.add(draw_icon(ic, x + 18, 44, 28, t["text"]))
            s.text(x + 32, 120, lab, "M5", 13, t["muted"], anchor="middle")
    s.add('</g></g>')
    s.add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="24" fill="url(#edge)"/>')
    return s


def repos_card(t):
    W, H = 1280, 612
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    s.text(56, 62, "REPOSITORY INDEX", "M5", 14, ORANGE, spacing=2.5)
    s.text(W - 56, 62, "github.com/Alqudimi", "M5", 13, t["muted"], anchor="end")
    repos = [
        ("AraNorm", "Arabic text normalization · 45+ analyzers · PyPI", "Python", "#4ade80"),
        ("yemeni-sentiment-ai", "16-class Yemeni Arabic sentiment & emotion", "Python", PINK),
        ("ToolAtlas", "AI-agent capability analyzer & CI gate", "Python", CYAN),
        ("PermitWeave", "local-first policy gateway for AI tool calls", "Python", VIOLET),
        ("agent-kernel", "sandboxed Rust runtime for AI agents", "Rust", ORANGE),
        ("FastApiOrm", "async ORM · SQLAlchemy 2.x · Pydantic", "Python", "#3b82f6"),
        ("GitHydra", "bilingual ar/en Git automation CLI", "Python", "#a3e635"),
        ("Generative-Models-Toolkit", "VAE / VQ-VAE experiments · FID · IS", "Python", "#8b5cf6"),
        ("car-price-prediction", "XGBoost regression · 8,035 rows · R2 0.88", "Python", "#ef4444"),
    ]
    y0, rh = 96, 55
    for i, (name, desc, lang, accent) in enumerate(repos):
        y = y0 + i * rh
        if i:
            s.add(f'<rect x="56" y="{y - 14}" width="{W - 112}" height="1" fill="{t["line"]}"/>')
        s.add(f'<rect x="56" y="{y + 6}" width="6" height="26" rx="3" fill="{accent}"/>')
        s.text(76, y + 26, name, "M5", 16, t["text"])
        nx = 76 + text_width(name, "mono", 500, 16) + 18
        s.text(nx, y + 26, desc, "G4", 15, t["muted"])
        lw = text_width(lang, "mono", 500, 11.5) + 20
        s.add(f'<rect x="{W - 56 - lw}" y="{y + 10}" width="{lw}" height="22" rx="11" fill="{t["chip"]}"/>')
        s.text(W - 56 - lw / 2, y + 25.5, lang, "M5", 11.5, t["chiptext"], anchor="middle")
    return s


# ---------------------------------------------------------------- pills / now / cta / footer

def pill(t, label, ic):
    w = int(text_width(label, "geist", 600, 16) + 66)
    s = Svg(w, 46)
    s.add(f'<rect x="0.5" y="0.5" width="{w - 1}" height="45" rx="23" fill="{t["card"]}" stroke="{t["line"]}"/>')
    s.add(draw_icon(ic, 18, 13, 20, ORANGE))
    s.text(46, 29, label, "G6", 16, t["text"])
    return s


def now_strip(t):
    W, H = 1280, 76
    s = Svg(W, H)
    s.css.append('.pulse{animation:pulse 2s ease-out infinite;transform-origin:center;transform-box:fill-box}'
                 '@keyframes pulse{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(2.6)}}')
    s.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="38" fill="{t["card"]}" stroke="{t["line"]}"/>')
    s.add(f'<rect x="14" y="14" width="96" height="48" rx="24" fill="{ORANGE}"/>')
    s.text(62, 44, "NOW", "M5", 16, "#ffffff", anchor="middle", spacing=3)
    s.add(f'<circle cx="140" cy="38" r="5" fill="{GREEN}"/><circle class="pulse" cx="140" cy="38" r="5" fill="{GREEN}"/>')
    s.text(160, 44, "Open to remote, part-time and freelance AI/ML roles — shipping safer AI-agent tooling in the open.", "G5", 18, t["text"])
    return s


def cta():
    W, H = 1280, 300
    s = Svg(W, H)
    s.defs.append(f'''<clipPath id="cc"><rect width="{W}" height="{H}" rx="28"/></clipPath>
<radialGradient id="ca" cx="0.15" cy="0" r="0.8"><stop offset="0" stop-color="#3b22b8" stop-opacity="0.9"/><stop offset="1" stop-color="{INK}" stop-opacity="0"/></radialGradient>
<radialGradient id="cb" cx="0.85" cy="1.1" r="0.7"><stop offset="0" stop-color="{ORANGE}" stop-opacity="0.8"/><stop offset="1" stop-color="{INK}" stop-opacity="0"/></radialGradient>
<pattern id="cg" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="#fff" stroke-opacity="0.045"/></pattern>
<linearGradient id="cn" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset="0.55" stop-color="{PINK}"/><stop offset="1" stop-color="{VIOLET}"/></linearGradient>''')
    s.css.append('.sh{animation:sh 3.2s ease-in-out infinite}@keyframes sh{0%,100%{transform:translateX(0)}50%{transform:translateX(6px)}}')
    s.add(f'<g clip-path="url(#cc)"><rect width="{W}" height="{H}" fill="{INK}"/><rect width="{W}" height="{H}" fill="url(#cg)"/>'
          f'<rect width="{W}" height="{H}" fill="url(#ca)"/><rect width="{W}" height="{H}" fill="url(#cb)"/></g>')
    s.text(64, 92, "HAVE AN AI PROBLEM TO SOLVE?", "M5", 16, ORANGE, spacing=3)
    s.text(60, 168, "Let's build it", "G8", 72, CREAM, spacing=-2)
    s.text(60 + text_width("Let's build it ", "geist", 800, 72, -2), 168, "together.", "G8", 72, "url(#cn)", spacing=-2)
    s.text(64, 222, "Arabic NLP, deep learning and secure agent tooling — remote, part-time or freelance.", "G4", 20, "#c9c3d8")
    bx, by = 960, 196
    s.add(f'<g class="sh"><rect x="{bx}" y="{by}" width="256" height="60" rx="30" fill="{ORANGE}"/>')
    s.text(bx + 34, by + 38, "Say hello", "G6", 21, "#ffffff")
    s.add(f'<path d="M{bx + 206} {by + 24} l12 0 m0 0 l0 12 m0 -12 l-14 14" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round"/></g>')
    s.text(1216, 92, "eng7mi@gmail.com", "M5", 15, "#c9c3d8", anchor="end")
    s.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="28" fill="none" stroke="#fff" stroke-opacity="0.1"/>')
    return s


def footer_strip(t):
    W, H = 1280, 142
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    s.add(f'<rect x="40" y="34" width="52" height="52" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
    s.add(sicon("luc-code", 52, 46, 24, ORANGE))
    s.text(112, 58, "BUILT IN THE OPEN", "M5", 14, ORANGE, spacing=2.5)
    s.text(112, 88, "Every graphic on this page is generated by code — edit tools/build.py, never the images.", "G4", 16, t["muted"])
    s.text(W - 40, 56, "Alqudimi · Sana'a", "M5", 14, t["text"], anchor="end")
    s.text(W - 40, 84, "github.com/Alqudimi", "M5", 13, t["muted"], anchor="end")
    s.text(W - 40, 114, "صُنِع في صنعاء، اليمن", "AR5", 15, t["muted"], anchor="end")
    return s


# ---------------------------------------------------------------- new: learning / beyond / roadmap

LEARNING_TRACKS = [
    ("modelcontextprotocol", "MCP agent ecosystem", "SHIPPING", 0.78, GREEN, "toolatlas · permitweave in daily use"),
    ("luc-languages", "Arabic dialect modeling", "SHIPPING", 0.72, GREEN, "aranorm · yemeni-sentiment-ai"),
    ("luc-brain-circuit", "LLM fine-tuning & evaluation", "BUILDING", 0.55, ORANGE, "transformers · fid · ssim harnesses"),
    ("rust", "Rust & Wasm runtimes", "EXPLORING", 0.35, VIOLET, "agent-kernel sandbox experiments"),
]

DEEP_DIVES = [
    ("luc-book-open", "MCP spec & capability catalogs", "least-privilege · drift · lockfiles"),
    ("luc-shield", "Wasm sandboxing for tool calls", "isolated runtimes in rust"),
    ("luc-flask-conical", "Evaluation harnesses", "fid · inception score · ssim"),
    ("luc-map-pin", "Yemeni Arabic datasets", "collection · cleaning · labeling"),
]

BEYOND = [
    ("luc-layers", "From press to pixels",
     "Six years in professional print production taught me deadlines, precision and quality control — habits I now apply to releases, CI and code review.",
     "2018 – 2024 · PRINT & PRODUCTION", "01"),
    ("luc-languages", "Bilingual by design",
     "I build tools that speak Arabic and English natively — from GitHydra's dual-language CLI to AraNorm's MSA, dialect and Arabizi support.",
     "AR · EN · ARABIZI", "02"),
    ("luc-map-pin", "Yemen's dialect, documented",
     "Yemeni Arabic deserves real tooling — so I am building the normalization, datasets and sentiment pipelines that make it possible.",
     "16 CLASSES · YEMENI ARABIC", "03"),
]

ROADMAP = [
    ("SHIPPED", GREEN, "luc-circle-check", "Ship open source",
     "Nine public tools — libraries, CLIs and analyzers — published on GitHub and PyPI.", "9 REPOS · LIVE NOW"),
    ("IN PROGRESS", ORANGE, "luc-target", "Deepen the stack",
     "AraNorm v2 dialect packs, published benchmarks and stronger CAMeL integrations.", "ARANORM V2 · BENCHMARKS"),
    ("2028", VIOLET, "luc-graduation-cap", "Graduate B.Sc. AI",
     "Finish Artificial Intelligence at Al-Razi University while shipping research-grade tools.", "AL-RAZI UNIVERSITY"),
    ("HORIZON", CYAN, "luc-heart", "Lift Yemen's AI scene",
     "Share datasets, write in Arabic and help the next generation of Yemeni builders.", "COMMUNITY · OPEN DATA"),
]

HIGHLIGHTS2 = [
    ("6", "YEARS IN PRINT PRODUCTION", "luc-briefcase"),
    ("18", "COURSEWORK SUBJECTS", "luc-book-open"),
    ("13", "FEATURES ENGINEERED", "luc-puzzle"),
    ("3", "TEXT FAMILIES SUPPORTED", "luc-languages"),
]

STACK3 = [("luc-terminal", "CLI Tooling"), ("python", "Packaging"), ("luc-zap", "Async Python"),
          ("luc-puzzle", "OOP"), ("luc-git-branch", "REST APIs"), ("luc-circle-check", "Pytest"),
          ("githubactions", "CI/CD"), ("docker", "Docker Compose"), ("luc-database", "DB Migrations"),
          ("pandas", "Data Cleaning"), ("luc-chart-column", "EDA"), ("luc-wand-sparkles", "Feature Eng."),
          ("luc-brain-circuit", "Fine-Tuning"), ("luc-search", "Debugging"),
          ("luc-flask-conical", "Model Eval"), ("luc-shield", "Fail-Closed")]

STACK_LABELS = ["LANGUAGES & PLATFORMS", "AI · DATA · BACKEND", "PRACTICES & DISCIPLINES"]


def stack_label(t, text):
    W, H = 1280, 26
    s = Svg(W, H)
    s.text(2, 19, text, "M5", 13, t["muted"], spacing=2.5)
    return s


def learning_card(t):
    W, H = 1280, 404
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    s.text(56, 64, "GROWTH TRACKS", "M5", 14, ORANGE, spacing=2.5)
    s.text(W - 56, 64, "STAGE-BASED · SELF-ASSESSED · 2026", "M5", 12.5, t["muted"], anchor="end", spacing=1)
    y0, step = 104, 74
    for i, (ic, name, stage, pct, col, sub) in enumerate(LEARNING_TRACKS):
        y = y0 + i * step
        s.add(f'<rect x="56" y="{y}" width="44" height="44" rx="12" fill="{t["tile"]}" stroke="{t["line"]}"/>')
        s.add(draw_icon(ic, 66, y + 10, 24, col))
        s.text(114, y + 26, name, "G6", 18, t["text"])
        cw = text_width(stage, "mono", 500, 12) + 22
        s.add(f'<rect x="{620 - cw}" y="{y + 8}" width="{cw}" height="24" rx="12" fill="{t["chip"]}"/>')
        s.text(620 - cw / 2, y + 24, stage, "M5", 12, col, anchor="middle", spacing=1)
        s.add(f'<rect x="114" y="{y + 38}" width="506" height="8" rx="4" fill="{t["chip"]}"/>')
        s.add(f'<rect x="114" y="{y + 38}" width="{round(506 * pct)}" height="8" rx="4" fill="{col}"/>')
        s.text(114, y + 64, sub, "M5", 12.5, t["muted"], spacing=0.5)
    px, py, pw, ph = 668, 88, 556, 296
    s.add(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="20" fill="{t["card2"]}" stroke="{t["line"]}"/>')
    s.text(px + 26, py + 38, "DEEP DIVES", "M5", 13.5, ORANGE, spacing=2.5)
    s.add(f'<rect x="{px + 26}" y="{py + 52}" width="{pw - 52}" height="1" fill="{t["line"]}"/>')
    for j, (ic, title, desc) in enumerate(DEEP_DIVES):
        ry = py + 84 + j * 54
        s.add(f'<rect x="{px + 26}" y="{ry - 22}" width="34" height="34" rx="10" fill="{t["tile"]}" stroke="{t["line"]}"/>')
        s.add(draw_icon(ic, px + 34, ry - 14, 18, ORANGE))
        s.text(px + 74, ry, title, "G6", 16.5, t["text"])
        s.text(px + 74, ry + 22, desc, "M5", 12.5, t["muted"], spacing=0.5)
    return s


def beyond_card(t, ic, title, desc, foot, num):
    W, H = 412, 310
    s = Svg(W, H)
    card_frame(s, t, W, H, 22)
    s.add(f'<rect x="26" y="26" width="52" height="52" rx="14" fill="{t["tile"]}" stroke="{t["line"]}"/>')
    s.add(draw_icon(ic, 39, 39, 26, ORANGE))
    s.text(W - 26, 60, num, "X7", 26, t["chip"], anchor="end")
    s.text(26, 122, title, "G6", 23, t["text"])
    for j, ln in enumerate(wrap(desc, "geist", 400, 16, W - 52)[:4]):
        s.text(26, 152 + j * 24, ln, "G4", 16, t["muted"])
    s.add(f'<rect x="26" y="258" width="{W - 52}" height="1" fill="{t["line"]}"/>')
    s.text(26, 286, foot, "M5", 13, ORANGE, spacing=1)
    return s


def roadmap_card(t):
    W, H = 1280, 330
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    s.css.append('.pulse{animation:pulse 2s ease-out infinite;transform-origin:center;transform-box:fill-box}'
                 '@keyframes pulse{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(2.6)}}')
    for k, (stage, col, ic, title, desc, foot) in enumerate(ROADMAP):
        x = 56 + k * 306
        s.add(f'<rect x="{x}" y="48" width="282" height="234" rx="20" fill="{t["card2"]}" stroke="{t["line"]}"/>')
        cw = text_width(stage, "mono", 500, 11.5) + 24
        s.add(f'<rect x="{x + 22}" y="70" width="{cw}" height="26" rx="13" fill="{col}"/>')
        s.text(x + 22 + cw / 2, 87, stage, "M5", 11.5, "#ffffff", anchor="middle", spacing=1)
        if stage == "IN PROGRESS":
            s.add(f'<circle cx="{x + 22 + cw + 16}" cy="83" r="5" fill="{GREEN}"/>'
                  f'<circle class="pulse" cx="{x + 22 + cw + 16}" cy="83" r="5" fill="{GREEN}"/>')
        s.text(x + 260, 92, f"0{k + 1}", "X7", 28, t["chip"], anchor="end")
        s.add(f'<rect x="{x + 22}" y="114" width="44" height="44" rx="12" fill="{t["tile"]}" stroke="{t["line"]}"/>')
        s.add(draw_icon(ic, x + 32, 124, 24, col))
        s.text(x + 22, 190, title, "G6", 21, t["text"])
        for j, ln in enumerate(wrap(desc, "geist", 400, 14.5, 238)[:3]):
            s.text(x + 22, 214 + j * 19, ln, "G4", 14.5, t["muted"])
        s.text(x + 22, 272, foot, "M5", 12, col, spacing=1)
    return s


def highlights2(t):
    W, H = 1280, 190
    s = Svg(W, H)
    card_frame(s, t, W, H, 24)
    for k, (n, lab, ic) in enumerate(HIGHLIGHTS2):
        x = 56 + k * 300
        s.add(f'<rect x="{x}" y="36" width="268" height="118" rx="18" fill="{t["card2"]}" stroke="{t["line"]}"/>')
        s.add(sicon(ic, x + 22, 52, 28, ORANGE))
        s.text(x + 24, 114, n, "X7", 38, t["text"])
        s.text(x + 24, 142, lab, "M5", 11.5, t["muted"], spacing=1.5)
    return s


def mission_strip(t):
    W, H = 1280, 108
    s = Svg(W, H)
    s.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="38" fill="{t["card"]}" stroke="{t["line"]}"/>')
    s.add(f'<rect x="14" y="30" width="110" height="48" rx="24" fill="{ORANGE}"/>')
    s.text(69, 60, "MISSION", "M5", 14, "#ffffff", anchor="middle", spacing=2.5)
    ar = "\u0623\u0646 \u0623\u062c\u0639\u0644 \u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0645\u0648\u0627\u0637\u0646\u0629 \u0645\u0646 \u0627\u0644\u062f\u0631\u062c\u0629 \u0627\u0644\u0623\u0648\u0644\u0649 \u0641\u064a \u0623\u062f\u0648\u0627\u062a \u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a"
    s.text(713, 52, ar, "AR7", 21, t["text"], anchor="middle", extra='direction="rtl"')
    s.text(713, 86, "Making Arabic a first-class citizen in AI tooling — in code, data and documentation.",
           "G4", 16, t["muted"], anchor="middle", extra='font-style="italic"')
    return s


# ---------------------------------------------------------------- content

PROJECTS = {
    "aranorm": ("AraNorm",
                "Arabic text normalization for MSA, dialects and Arabizi, with 45+ documented analyzers. Published on PyPI.",
                ["Python", "Arabic NLP", "PyPI"], "#4ade80", "luc-languages", "Alqudimi/AraNorm", "pip install aranorm"),
    "sentiment": ("Yemeni Sentiment",
                  "Reproducible research pipeline for 16-class sentiment and emotion classification in Yemeni Arabic.",
                  ["Python", "PyTorch", "Transformers"], PINK, "luc-heart", "Alqudimi/yemeni-sentiment-ai", "16-class · yemeni-arabic"),
    "toolatlas": ("ToolAtlas",
                  "Static analyzer and capability lockfile for AI-agent and MCP projects, with CI gates and SARIF reporting.",
                  ["Python", "MCP", "CI"], CYAN, "luc-compass", "Alqudimi/ToolAtlas", "lockfile · sarif · ci gate"),
    "permitweave": ("PermitWeave",
                    "Local-first policy gateway for AI tool calls: allow, deny or require-approval, with redacted audit receipts.",
                    ["Python", "FastAPI", "Security"], VIOLET, "luc-shield-check", "Alqudimi/PermitWeave", "allow · deny · review"),
    "agentkernel": ("AgentKernel",
                    "Rust runtime exploring isolated tool execution for AI agents with WebAssembly sandboxing.",
                    ["Rust", "Wasm", "MCP"], ORANGE, "luc-cpu", "Alqudimi/agent-kernel", "cargo run --sandbox"),
    "fastapiorm": ("FastApiOrm",
                   "Async ORM library on SQLAlchemy 2.x with Pydantic integration and a FastAPI-first developer experience.",
                   ["Python", "SQLAlchemy", "Async"], "#3b82f6", "luc-database", "Alqudimi/FastApiOrm", "async · typed · paginated"),
    "githydra": ("GitHydra",
                 "Bilingual Arabic/English Git automation CLI with interactive workflows and a local dashboard.",
                 ["Python", "Git", "CLI"], "#a3e635", "luc-git-branch", "Alqudimi/GitHydra", "ar/en · git automation"),
    "genmodels": ("Generative Toolkit",
                   "PyTorch toolkit for VAE / VQ-VAE experiments: training utils, checkpoints, metrics and latent views.",
                   ["Python", "PyTorch", "Deep Learning"], "#8b5cf6", "luc-sparkles", "Alqudimi/Generative-Models-Toolkit", "vae · vq-vae · fid/is"),
    "carprice": ("Car Price ML",
                 "Applied ML on 8,035 used-car records; XGBoost regression reaching R2 0.88 on the project test set.",
                 ["Python", "XGBoost", "scikit-learn"], "#ef4444", "luc-chart-column", "Alqudimi/car-price-prediction", "8,035 rows · r2 0.88"),
}

SERVICES = [
    ("aranorm", "Arabic NLP pipelines", "Normalization, cleaning and dialect-aware preprocessing for MSA, dialect and Arabizi text.", ["luc-languages"]),
    ("sentiment", "Deep learning models", "Training, fine-tuning and evaluation of Arabic transformer models in PyTorch.", ["pytorch", "tensorflow"]),
    ("permitweave", "AI-agent security", "Policy gates, capability lockfiles and reproducible manifests for safer agent tooling.", ["luc-shield-check"]),
    ("fastapiorm", "Backend & APIs", "Typed FastAPI services with async SQLAlchemy, Pydantic models and clean REST design.", ["fastapi"]),
    ("carprice", "Data engineering", "Cleaning, ETL-style pipelines, feature engineering and EDA on real-world datasets.", ["pandas", "postgresql"]),
    ("portfolio", "Computer vision", "OpenCV and YOLO workflows for detection and image-processing experiments.", ["opencv"]),
    ("githydra", "CLI & packaging", "Developer CLIs, PyPI packaging, docs and examples that are actually usable.", ["luc-terminal", "python"]),
    ("toolatlas", "Testing & CI", "Pytest suites, contract tests, GitHub Actions and stable exit codes for pipelines.", ["githubactions", "luc-circle-check"]),
    ("genmodels", "Generative models", "VAE / VQ-VAE experiments with checkpoints, metrics and latent-space visualizations.", ["luc-sparkles"]),
]

STACK1 = [("python", "Python"), ("rust", "Rust"), ("typescript", "TypeScript"), ("javascript", "JavaScript"),
          ("gnubash", "Bash"), ("git", "Git"), ("githubactions", "Actions"), ("docker", "Docker"), ("linux", "Linux")]

STACK2 = [("pytorch", "PyTorch"), ("tensorflow", "TensorFlow"), ("huggingface", "Hugging Face"), ("scikitlearn", "scikit-learn"),
          ("opencv", "OpenCV"), ("pandas", "pandas"), ("numpy", "NumPy"), ("langchain", "LangChain"),
          ("modelcontextprotocol", "MCP"), ("openai", "OpenAI"), ("claude", "Claude"), ("fastapi", "FastAPI"),
          ("flask", "Flask"), ("django", "Django"), ("sqlalchemy", "SQLAlchemy"), ("pydantic", "Pydantic"),
          ("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("sqlite", "SQLite"), ("mongodb", "MongoDB"),
          ("redis", "Redis"), ("firebase", "Firebase")]

PILLS = [("github", "GitHub", "github"), ("email", "Email", "gmail"), ("linkedin", "LinkedIn", "linkedin"),
         ("portfolio", "Portfolio", "googlechrome"), ("cv", "Résumé", "luc-file-text"),
         ("phone", "Phone", "luc-message-square")]

SECTIONS = [
    ("01", "ABOUT", "Who I am", "Engineer, student, open-source builder"),
    ("02", "PROJECTS", "Open source I build", "Every card opens the repository"),
    ("03", "SERVICES", "What I can do for you", "Backed by shipped, tested code"),
    ("04", "STACK", "Tools I ship with", "Python-first, research to production"),
    ("05", "LEARNING", "Where I'm growing", "Depth over breadth, one track at a time"),
    ("06", "BEYOND", "The person behind the commits", "Craft, language and place"),
    ("07", "JOURNEY", "The road so far", "From print production to AI engineering"),
    ("08", "ROADMAP", "What's next", "Milestones I'm working toward"),
    ("09", "VALUES", "How I build", "Principles over hype"),
    ("10", "STATS", "The numbers", "Real numbers from shipped work"),
    ("11", "ACTIVITY", "Building in public", "Updated daily by GitHub Actions"),
    ("12", "CONTACT", "Let's build something", "Remote · part-time · freelance"),
]


def main():
    sizes = {}
    sizes["hero.svg"] = save(hero(), "hero.svg")
    sizes["cta.svg"] = save(cta(), "cta.svg")
    for name, t in THEMES.items():
        n = f"{name}/"
        sizes[n + "now"] = save(now_strip(t), name, "now.svg")
        for key, label, title, note in SECTIONS:
            sizes[n + f"s{key}"] = save(section(t, key, label, title, note), name, f"s{key}.svg")
        for key in PROJECTS:
            sizes[n + f"p-{key}"] = save(project_card(t, key), name, f"p-{key}.svg")
        for slug, title, desc, icons in SERVICES:
            sizes[n + f"sv-{slug}"] = save(service_card(t, title, desc, icons, "SHIPPED AS OPEN SOURCE"), name, f"sv-{slug}.svg")
        sizes[n + "about-id"] = save(about_id(t), name, "about-id.svg")
        sizes[n + "about-edu"] = save(about_edu(t), name, "about-edu.svg")
        sizes[n + "about-lang"] = save(about_lang(t), name, "about-lang.svg")
        sizes[n + "timeline"] = save(timeline(t), name, "timeline.svg")
        sizes[n + "principles"] = save(principles_row(t), name, "principles.svg")
        sizes[n + "quote"] = save(quote_card(t), name, "quote.svg")
        sizes[n + "highlights"] = save(highlights(t), name, "highlights.svg")
        sizes[n + "repos"] = save(repos_card(t), name, "repos.svg")
        sizes[n + "stack"] = save(stack_row(t, STACK1), name, "stack.svg")
        sizes[n + "stack2"] = save(stack_row(t, STACK2, reverse=True), name, "stack2.svg")
        sizes[n + "stack3"] = save(stack_row(t, STACK3), name, "stack3.svg")
        for i, txt in enumerate(STACK_LABELS, 1):
            sizes[n + f"lab{i}"] = save(stack_label(t, txt), name, f"lab{i}.svg")
        sizes[n + "learn"] = save(learning_card(t), name, "learn.svg")
        for i, (ic, title, desc, foot, num) in enumerate(BEYOND, 1):
            sizes[n + f"beyond-{i}"] = save(beyond_card(t, ic, title, desc, foot, num), name, f"beyond-{i}.svg")
        sizes[n + "roadmap"] = save(roadmap_card(t), name, "roadmap.svg")
        sizes[n + "highlights2"] = save(highlights2(t), name, "highlights2.svg")
        sizes[n + "mission"] = save(mission_strip(t), name, "mission.svg")
        for slug, label, ic in PILLS:
            sizes[n + f"l-{slug}"] = save(pill(t, label, ic), name, f"l-{slug}.svg")
        sizes[n + "footer"] = save(footer_strip(t), name, "footer.svg")
    total = sum(sizes.values())
    big = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
    print(f"{len(sizes)} files, {total / 1e6:.2f} MB total; largest: " + ", ".join(f"{k} {v // 1024}KB" for k, v in big))


if __name__ == "__main__":
    main()

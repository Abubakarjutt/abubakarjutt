#!/usr/bin/env python3
"""Generate the profile's SVG plates (light + dark) in the portfolio's design language.

Usage: python3 -I tools/build_assets.py <portfolio-dir>
Needs fonttools + brotli. Fonts and the portrait are read from the portfolio repo and
embedded (subset, base64) so each SVG renders on GitHub without any external request.
"""
import base64, io, sys
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset

SRC = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent.parent / "assets"
OUT.mkdir(exist_ok=True)

THEMES = {
    "light": dict(bg="#f8f6ef", surface="#f3f1e8", ink="#2a302b", soft="#4a4a4a", mute="#636360",
                  rule="rgba(42,48,43,0.15)", grid="rgba(85,112,90,0.14)", accent="#55705a",
                  signal="#a2543a", on_signal="#fafaf5", pine="#405c49", on_pine="#fafaf5",
                  marigold="#edcb85", headline="#405c49", shadow="#405c49", wash="#e6ede0"),
    "dark": dict(bg="#10130f", surface="#191e18", ink="#e8e6dc", soft="#b4b2ab", mute="#8f8d88",
                 rule="rgba(232,230,220,0.18)", grid="rgba(157,184,159,0.14)", accent="#9db89f",
                 signal="#e08a5c", on_signal="#10130f", pine="#24382b", on_pine="#e8e6dc",
                 marigold="#edcb85", headline="#cfe0cb", shadow="#9db89f", wash="#1b231b"),
}

# ── fonts ────────────────────────────────────────────────────────────
def load(name, pins):
    f = TTFont(SRC / "assets/fonts" / name)
    return instancer.instantiateVariableFont(f, pins)

FONTS = {
    "display": load("bricolage-grotesque.woff2", {"wght": 600, "opsz": 48}),
    "mono": load("jetbrains-mono.woff2", {"wght": 500}),
    "serif": load("source-serif-4.woff2", {"wght": 400, "opsz": 20}),
}
FAMILY = {"display": "Bricolage Grotesque", "mono": "JetBrains Mono", "serif": "Source Serif 4"}
STACK = {"display": "'Bricolage Grotesque','Avenir Next',system-ui,sans-serif",
         "mono": "'JetBrains Mono',ui-monospace,Menlo,monospace",
         "serif": "'Source Serif 4',Georgia,serif"}

def width(role, text, size, spacing=0.0):
    f = FONTS[role]; cmap = f.getBestCmap(); hm = f["hmtx"]; upm = f["head"].unitsPerEm
    w = sum(hm[cmap[ord(c)]][0] for c in text if ord(c) in cmap) * size / upm
    return w + spacing * len(text)

def font_face(role, chars):
    raw = io.BytesIO(); FONTS[role].save(raw); raw.seek(0)
    f = TTFont(raw)  # subset a copy: the shared font is still needed for measuring
    opts = subset.Options(); opts.flavor = "woff2"; opts.layout_features = ["kern", "liga", "tnum"]
    s = subset.Subsetter(opts); s.populate(text="".join(sorted(set(chars)))); s.subset(f)
    buf = io.BytesIO(); f.flavor = "woff2"; f.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:'{FAMILY[role]}';src:url(data:font/woff2;base64,{b64}) format('woff2');}}"

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

# ── svg assembly ─────────────────────────────────────────────────────
class Plate:
    def __init__(self, name, w, h, title, desc):
        self.name, self.w, self.h, self.title, self.desc = name, w, h, title, desc
        self.body, self.used = [], {"display": set(), "mono": set(), "serif": set()}

    def add(self, s): self.body.append(s)

    def text(self, x, y, s, role, size, fill, anchor="start", spacing=0.0, upper=False, extra=""):
        if upper: s = s.upper()
        self.used[role].update(s)
        ls = f' letter-spacing="{spacing}"' if spacing else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{STACK[role]}" font-size="{size}"{ls} '
                 f'fill="{fill}" text-anchor="{anchor}" {extra}>{esc(s)}</text>')

    def render(self, t):
        faces = "".join(font_face(r, c) for r, c in self.used.items() if c)
        defs = (f'<defs><style>{faces}</style>'
                f'<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">'
                f'<circle cx="1" cy="1" r="1" fill="{t["grid"]}"/></pattern>'
                f'<pattern id="lines" width="20" height="20" patternUnits="userSpaceOnUse">'
                f'<path d="M20 0H0V20" fill="none" stroke="{t["grid"]}" stroke-width="1"/></pattern></defs>')
        body = "".join(self.body)
        for k, v in t.items(): body = body.replace("@" + k + "@", v)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-labelledby="t d">'
                f'<title id="t">{esc(self.title)}</title><desc id="d">{esc(self.desc)}</desc>{defs}{body}</svg>')

    def write(self):
        for mode, t in THEMES.items():
            (OUT / f"{self.name}-{mode}.svg").write_text(self.render(t))

def C(k): return "@" + k + "@"

def sheet(p, x, y, w, h, shadow=5, grid="dots", fill="bg", stroke="ink"):
    """A sheet of paper: hard offset shadow, 1px ink border, dot or line grid."""
    p.add(f'<rect x="{x+shadow}" y="{y+shadow}" width="{w}" height="{h}" fill="{C("shadow")}"/>')
    p.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" fill="{C(fill)}" stroke="{C(stroke)}"/>')
    if grid:
        p.add(f'<rect x="{x+1}" y="{y+1}" width="{w-2}" height="{h-2}" fill="url(#{grid})"/>')

def bar(p, x, y, w, left, right, h=34):
    p.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{C("pine")}"/>')
    ty = y + h / 2 + 4
    p.text(x + 18, ty, left, "mono", 11, C("on_pine"), spacing=1.2, upper=True)
    if right: p.text(x + w - 18, ty, right, "mono", 11, C("on_pine"), anchor="end", spacing=1.2, upper=True)

def wrap(role, s, size, maxw):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if width(role, t, size) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = word
    return lines + [cur]

# ── plates ───────────────────────────────────────────────────────────
def masthead():
    p = Plate("masthead", 880, 372, "Muhammad Abubakar, Senior Data Scientist, AI/ML",
              "I take generative AI from pilot to production. Senior Data Scientist at Addo AI, Islamabad.")
    W, H = 874, 366
    sheet(p, 0, 0, W, H)
    bar(p, 1, 1, W - 2, "Senior Data Scientist, AI/ML · 6 years in ML", "Islamabad · UTC+5")
    size, lead = 66, 64
    lines = ["I take generative AI", "from pilot to", "production."]
    y = 142
    for ln in lines:
        p.text(40, y, ln, "display", size, C("headline"), spacing=-0.7); y += lead
    endx = 40 + width("display", lines[-1], size, -0.7) + 12
    p.add(f'<rect x="{endx:.1f}" y="{y-lead-40}" width="25" height="40" fill="{C("signal")}"/>')
    # portrait
    px, py, ps = 676, 82, 166
    p.add(f'<rect x="{px+4}" y="{py+4}" width="{ps}" height="{ps}" fill="{C("shadow")}"/>')
    img = base64.b64encode((SRC / "Linkedin_Profile.jpeg").read_bytes()).decode()
    p.add(f'<defs><clipPath id="pc"><rect x="{px}" y="{py}" width="{ps}" height="{ps}"/></clipPath>'
          f'<filter id="pf"><feColorMatrix type="saturate" values="0.85"/></filter></defs>')
    p.add(f'<image x="{px}" y="{py}" width="{ps}" height="{ps}" clip-path="url(#pc)" filter="url(#pf)" '
          f'preserveAspectRatio="xMidYMin slice" href="data:image/jpeg;base64,{img}"/>')
    p.add(f'<rect x="{px+.5}" y="{py+.5}" width="{ps-1}" height="{ps-1}" fill="none" stroke="{C("ink")}"/>')
    # footer row
    p.add(f'<line x1="40" y1="316" x2="{W-40}" y2="316" stroke="{C("rule")}"/>')
    p.text(40, 344, "Senior Data Scientist at Addo AI, Islamabad", "mono", 13, C("soft"))
    p.text(W - 40, 344, "abubakarjutt.github.io", "mono", 13, C("signal"), anchor="end")
    p.write()

def results():
    p = Plate("results", 880, 150, "Measured results in production",
              "BI analyst requests down 68%. HR queries down 89%. Annotation time down 82 to 96%. Chatbot accuracy up 20%.")
    W, H = 874, 144
    p.add(f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" fill="{C("pine")}" stroke="{C("pine")}"/>')
    p.text(24, 32, "In production · measured results", "mono", 11, C("on_pine"), spacing=1.2, upper=True, extra='opacity="0.85"')
    p.add(f'<line x1="0" y1="48" x2="{W}" y2="48" stroke="rgba(250,250,245,0.22)"/>')
    stats = [("−68%", "BI analyst requests"), ("−89%", "HR queries"), ("−82–96%", "Annotation time"), ("+20%", "Chatbot accuracy")]
    cw = W / 4
    for i, (n, l) in enumerate(stats):
        x = i * cw + 24
        if i: p.add(f'<line x1="{i*cw}" y1="48" x2="{i*cw}" y2="{H}" stroke="rgba(250,250,245,0.22)"/>')
        p.text(x, 100, n, "display", 40, C("marigold"), spacing=-0.4, extra='style="font-variant-numeric:tabular-nums"')
        p.text(x, 128, l, "mono", 10.5, C("on_pine"), spacing=0.9, upper=True)
    p.write()

def heading(slug, num, title):
    p = Plate(slug, 880, 56, f"{num} {title}", f"Section {num}: {title}")
    p.text(2, 40, num, "mono", 13, C("accent"), spacing=1.2, extra='font-weight="500"')
    p.text(2 + width("mono", num, 13, 1.2) + 18, 40, title, "display", 36, C("headline"), spacing=-0.4)
    p.write()

def film():
    p = Plate("in-practice", 880, 502, "A plain-English question becomes an answer from the data warehouse",
              "Sales data example. Question: which regions missed their sales target last quarter? "
              "The assistant understands the question, writes SQL, runs the query and explains the result: "
              "North reached 88% of target and Central 94%. Sample questions and data, for illustration.")
    W, H = 874, 496
    sheet(p, 0, 0, W, H, grid="lines", fill="wash")
    bar(p, 1, 1, W - 2, "FIG_01 · Data and HR assistant", "Sample data")
    # question
    p.text(28, 74, "Question", "mono", 10.5, C("accent"), spacing=1.1, upper=True)
    q = "Which regions missed their sales target last quarter?"
    p.text(28, 106, q, "serif", 23, C("ink"))
    qx = 28 + width("serif", q, 23) + 6
    p.add(f'<rect x="{qx:.1f}" y="88" width="3" height="24" fill="{C("signal")}"/>')
    # steps
    ty = 150
    p.add(f'<line x1="28" y1="{ty}" x2="{W-28}" y2="{ty}" stroke="{C("rule")}" stroke-width="2"/>')
    p.add(f'<line x1="28" y1="{ty}" x2="{W-28}" y2="{ty}" stroke="{C("signal")}" stroke-width="2"/>')
    nodes = ["Understand", "Write SQL", "Run query", "Explain"]
    for i, n in enumerate(nodes):
        x = 28 + i * (W - 56 - 100) / 3
        p.add(f'<rect x="{x}" y="{ty-5}" width="10" height="10" fill="{C("signal")}"/>')
        p.text(x, ty + 26, n, "mono", 11, C("ink"), spacing=0.9, upper=True)
    # panels
    top, ph = 196, 262
    lw = 360
    p.add(f'<rect x="28.5" y="{top+.5}" width="{lw-1}" height="{ph}" fill="{C("bg")}" stroke="{C("ink")}"/>')
    p.text(44, top + 26, "SQL", "mono", 10.5, C("accent"), spacing=1.1, upper=True)
    sql = [("SELECT", " region,"), ("  ROUND", "(100.0 * SUM(revenue)"), ("    / SUM", "(target)) AS pct"),
           ("FROM", " sales.quarterly"), ("WHERE", " quarter = '2026-Q3'"), ("GROUP BY", " region"), ("ORDER BY", " pct;")]
    y = top + 56
    for kw, rest in sql:
        lead = len(kw) - len(kw.lstrip()); kws = kw.strip()
        x0 = 44 + lead * 7.8
        p.used["mono"].update(kws + rest)
        p.add(f'<text x="{x0}" y="{y}" font-family="{STACK["mono"]}" font-size="13" xml:space="preserve">'
              f'<tspan fill="{C("signal")}">{esc(kws)}</tspan><tspan fill="{C("ink")}">{esc(rest)}</tspan></text>')
        y += 24
    rx = 28 + lw + 16; rw = W - 28 - rx
    p.add(f'<rect x="{rx+.5}" y="{top+.5}" width="{rw-1}" height="{ph}" fill="{C("bg")}" stroke="{C("ink")}"/>')
    p.text(rx + 16, top + 26, "Result · % of target", "mono", 10.5, C("accent"), spacing=1.1, upper=True)
    bars = [("North", 88, True), ("Central", 94, True), ("South", 103, False), ("East", 109, False)]
    tx0, tw = rx + 84, rw - 84 - 66          # track
    scale = tw / 120                        # 0–120%
    y = top + 62
    for name, v, miss in bars:
        p.text(rx + 16, y + 5, name, "mono", 12, C("ink"))
        p.add(f'<rect x="{tx0}" y="{y-7}" width="{tw}" height="14" fill="{C("surface")}" stroke="{C("rule")}"/>')
        p.add(f'<rect x="{tx0}" y="{y-7}" width="{v*scale:.1f}" height="14" fill="{C("signal") if miss else C("pine")}"/>')
        p.add(f'<rect x="{tx0+100*scale-1:.1f}" y="{y-11}" width="2" height="22" fill="{C("ink")}"/>')
        p.text(tx0 + tw + 10, y + 5, f"{v}%", "mono", 12, C("ink"))
        y += 30
    p.text(tx0 + 100 * scale, top + 62 + 4 * 30 - 8, "target", "mono", 10, C("mute"), anchor="middle", spacing=0.8, upper=True)
    p.add(f'<line x1="{rx+16}" y1="{top+196}" x2="{rx+rw-16}" y2="{top+196}" stroke="{C("rule")}"/>')
    for i, ln in enumerate(wrap("serif", "Two regions missed target: North reached 88% and Central 94%.", 16, rw - 32)):
        p.text(rx + 16, top + 224 + i * 20, ln, "serif", 16, C("ink"))
    p.text(28, H - 12, "Sample questions and data, for illustration. The same shape cut BI requests by 68% and HR queries by 89%.", "mono", 10.5, C("mute"))
    p.write()

# project art (static frames of the portfolio's SVG figures)
def art_ledger(p, ox, oy):
    L = lambda **k: f'<line stroke="{C("ink")}" stroke-width="1.5" stroke-linecap="square" {" ".join(f"{a}={chr(34)}{b}{chr(34)}" for a,b in k.items())}/>'
    R = lambda x, y, w, h, f: f'<rect x="{ox+x}" y="{oy+y}" width="{w}" height="{h}" fill="{C(f)}"/>'
    p.add(f'<g stroke="{C("ink")}" stroke-width="1.5" stroke-linecap="square" fill="none">'
          f'<line x1="{ox+70}" y1="{oy+88}" x2="{ox+250}" y2="{oy+88}"/><path d="M{ox+160} {oy+88} L{ox+148} {oy+112} H{ox+172} Z"/></g>')
    p.add(f'<line x1="{ox+70}" y1="{oy+128}" x2="{ox+250}" y2="{oy+128}" stroke="{C("ink")}" stroke-opacity="0.3" stroke-width="1.5"/>')
    p.add(f'<line x1="{ox+160}" y1="{oy+120}" x2="{ox+160}" y2="{oy+180}" stroke="{C("ink")}" stroke-opacity="0.3" stroke-width="1.5"/>')
    for x in (78, 198):
        p.add(R(x, 74, 44, 11, "ink") + R(x, 60, 44, 11, "ink") + R(x, 46, 44, 11, "signal"))
    for (x1, x2, y, c) in [(78,138,142,"ink"),(78,124,156,"ink"),(78,148,170,"signal"),(172,226,142,"ink"),(172,238,156,"ink"),(172,242,170,"signal")]:
        p.add(f'<line x1="{ox+x1}" y1="{oy+y}" x2="{ox+x2}" y2="{oy+y}" stroke="{C(c)}" stroke-width="1.5" stroke-linecap="square"/>')

def art_graph(p, ox, oy):
    edges = [(70,70,170,56),(70,70,112,148),(170,56,214,118),(112,148,214,118),(214,118,266,64),(170,56,266,64),(214,118,262,162)]
    for a, b, c, d in edges:
        p.add(f'<line x1="{ox+a}" y1="{oy+b}" x2="{ox+c}" y2="{oy+d}" stroke="{C("ink")}" stroke-width="1.5" stroke-linecap="square"/>')
    for x, y in [(63,63),(163,49),(105,141),(259,57),(255,155)]:
        p.add(f'<rect x="{ox+x}" y="{oy+y}" width="14" height="14" fill="{C("bg")}" stroke="{C("ink")}" stroke-width="1.5"/>')
    p.add(f'<rect x="{ox+205}" y="{oy+109}" width="18" height="18" fill="{C("signal")}"/>')

def art_wave(p, ox, oy):
    hs = [10,18,30,22,40,28,48,36,24,44,52,38,30,46,26,34,20,28,16,12,8]
    for i, h in enumerate(hs):
        x = 58 + i * 10
        p.add(f'<rect x="{ox+x}" y="{oy+80-h/2:.1f}" width="4" height="{h}" fill="{C("signal") if i == 10 else C("ink")}"/>')
    p.add(f'<rect x="{ox+62}" y="{oy+130}" width="72" height="26" fill="{C("signal")}"/>')
    p.text(ox + 98, oy + 147, "Squats", "mono", 11, C("on_signal"), anchor="middle")
    for x, w, s in [(142, 56, "3 × 8"), (206, 56, "60 kg")]:
        p.add(f'<rect x="{ox+x+.5}" y="{oy+130.5}" width="{w}" height="26" fill="{C("bg")}" stroke="{C("ink")}"/>')
        p.text(ox + x + w / 2, oy + 147, s, "mono", 11, C("ink"), anchor="middle")

def art_mri(p, ox, oy):
    polys = [("56,52 112,40 112,128 56,140", (84, 90, 13, 26)), ("208,40 264,52 264,140 208,128", (236, 90, 13, 26)),
             ("108,152 212,152 232,180 88,180", (160, 166, 30, 7))]
    for pts, (cx, cy, rx, ry) in polys:
        pp = " ".join(f"{ox+float(a)},{oy+float(b)}" for a, b in (q.split(",") for q in pts.split()))
        p.add(f'<polygon points="{pp}" fill="{C("bg")}" stroke="{C("ink")}" stroke-width="1.5"/>')
        p.add(f'<ellipse cx="{ox+cx}" cy="{oy+cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{C("ink")}" stroke-width="1.5"/>')
    p.add(f'<circle cx="{ox+160}" cy="{oy+92}" r="22" fill="none" stroke="{C("signal")}" stroke-width="1.5"/>')
    p.add(f'<circle cx="{ox+160}" cy="{oy+92}" r="6" fill="{C("signal")}"/>')

PROJECTS = [
    ("trivio", "FIG_03.1", "Open source accounting platform", "Trivio", art_ledger,
     "Accounting platform with AI receipt and bank-statement extraction."),
    ("graphbrain", "FIG_03.2", "Open source second brain", "Graphbrain", art_graph,
     "Private, queryable knowledge graph from notes, files and database rows."),
    ("trackit", "FIG_03.3", "iOS app", "TrackIt", art_wave,
     "Voice-first workout logger that runs fully on the device."),
    ("mrnet", "FIG_03.4", "Open source medical imaging research", "MRNet", art_mri,
     "Autoresearch pipeline fusing three knee-MRI planes into one model."),
]

def project(slug, fig, kind, name, art, alt):
    W, H = 432, 292
    p = Plate(f"work-{slug}", W + 6, H + 6, f"{name}: {kind}", alt)
    sheet(p, 0, 0, W, H, shadow=5, grid=None)
    p.text(18, 31, fig, "mono", 10.5, C("accent"), spacing=1.1, upper=True)
    p.add(f'<rect x="18.5" y="44.5" width="{W-37}" height="150" fill="{C("surface")}" stroke="{C("rule")}"/>')
    p.add(f'<rect x="19" y="45" width="{W-38}" height="149" fill="url(#lines)"/>')
    p.add(f'<svg x="{18+(W-36-320*0.75)/2}" y="46" width="{320*0.75}" height="{200*0.75}" viewBox="0 0 320 200">')
    art(p, 0, 0)
    p.add('</svg>')
    p.text(18, 228, kind, "mono", 10.5, C("soft"), spacing=1.0, upper=True)
    p.text(18, 262, name, "display", 28, C("ink"), spacing=-0.3)
    p.text(W - 18, 262, "Source on GitHub", "mono", 11, C("signal"), anchor="end", spacing=0.8, upper=True)
    p.write()

def stack():
    groups = [("Languages & runtime", ["Python", "TypeScript", "JavaScript", "SQL", "Swift"]),
              ("Models & generative AI", ["PyTorch", "TensorFlow", "LangGraph", "RAG", "Text-to-SQL", "Voice AI", "OpenAI", "Gemini"]),
              ("MLOps & cloud", ["AWS Bedrock", "Amazon Redshift", "FastAPI", "TensorRT", "OpenCV", "spaCy"]),
              ("Frontend & product", ["Next.js", "React", "Knowledge graphs", "On-device ML"])]
    rows = []
    for label, chips in groups:
        x, line, lines = 0, [], []
        for c in chips:
            w = width("mono", c, 12.5) + 24
            if x + w > 540 and line: lines.append(line); line, x = [], 0
            line.append((c, w)); x += w + 8
        lines.append(line); rows.append((label, lines))
    H = 34 + sum(len(l) * 38 + 22 for _, l in rows) + 4
    alt = "; ".join(f"{g}: {', '.join(c)}" for g, c in groups)
    p = Plate("stack", 880, int(H) + 6, "Stack", alt)
    W = 874
    sheet(p, 0, 0, W, H, grid="dots")
    bar(p, 1, 1, W - 2, "FIG_04 · Tools in regular use", None)
    y = 34 + 22
    for i, (label, lines) in enumerate(rows):
        p.text(28, y + 21, f"0{i+1}", "mono", 11, C("accent"), spacing=1.1)
        p.text(66, y + 21, label, "display", 17, C("headline"), spacing=-0.1)
        cy = y
        for line in lines:
            x = 300
            for c, w in line:
                p.add(f'<rect x="{x+.5}" y="{cy+.5}" width="{w-1:.1f}" height="29" fill="{C("bg")}" stroke="{C("ink")}"/>')
                p.text(x + w / 2, cy + 19, c, "mono", 12.5, C("ink"), anchor="middle")
                x += w + 8
            cy += 38
        y += len(lines) * 38 + 22
        if i < len(rows) - 1: p.add(f'<line x1="28" y1="{y-11}" x2="{W-28}" y2="{y-11}" stroke="{C("rule")}"/>')
    p.write()

def button(slug, label, primary):
    w = int(width("mono", label, 12.5, 1.5)) + 48; h = 44
    p = Plate(f"btn-{slug}", w + 6, h + 6, label, label)
    if primary:
        p.add(f'<rect x="4" y="4" width="{w}" height="{h}" fill="{C("shadow")}"/>')
        p.add(f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" fill="{C("signal")}" stroke="{C("signal")}"/>')
        p.text(w / 2 + .75, 27, label, "mono", 12.5, C("on_signal"), anchor="middle", spacing=1.5, upper=True)
    else:
        p.add(f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" fill="{C("bg")}" stroke="{C("ink")}"/>')
        p.text(w / 2 + .75, 27, label, "mono", 12.5, C("ink"), anchor="middle", spacing=1.5, upper=True)
    p.write()

if __name__ == "__main__":
    masthead(); results()
    heading("h-practice", "§01", "In practice"); heading("h-experience", "§02", "Experience")
    heading("h-work", "§03", "Selected work"); heading("h-stack", "§04", "Stack"); heading("h-github", "§05", "On GitHub"); heading("h-contact", "§06", "Contact")
    film()
    for pr in PROJECTS: project(*pr)
    stack()
    button("call", "Book a call", True); button("email", "Email me", False)
    button("linkedin", "LinkedIn", False); button("portfolio", "Portfolio", False)
    print(sorted(f.name for f in OUT.glob("*.svg")))

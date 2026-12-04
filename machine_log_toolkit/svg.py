"""Write a two-panel control chart as plain SVG text (no scripts, no external fonts)."""
from xml.sax.saxutils import escape

from .charts import TYPE_LABEL
from .rules import RANGE_RULES

WIDTH, HEIGHT = 800, 500
LEFT, RIGHT = 40, 95
PANELS = ((40, 270), (310, 470))  # (top, bottom) of the X panel and the R panel


def _panel(out, top, bottom, points, limits, hits, name):
    vals = [p for p in points if p is not None] + [limits["ucl"], limits["lcl"], limits["cl"]]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad
    count = max(len(points) - 1, 1)

    def px(i):
        return LEFT + (WIDTH - LEFT - RIGHT) * i / count

    def py(v):
        return bottom - (bottom - top) * (v - lo) / (hi - lo)

    out.append(f'<rect x="{LEFT}" y="{top}" width="{WIDTH - LEFT - RIGHT}" height="{bottom - top}" '
               'fill="none" stroke="#999"/>')
    out.append(f'<text x="{LEFT}" y="{top - 6}" font-size="12">{escape(name)}</text>')
    for key, dash in (("ucl", ""), ("cl", ' stroke-dasharray="6,4"'), ("lcl", "")):
        y = py(limits[key])
        out.append(f'<line x1="{LEFT}" y1="{y:.1f}" x2="{WIDTH - RIGHT}" y2="{y:.1f}" stroke="#444"{dash}/>')
        out.append(f'<text x="{WIDTH - RIGHT + 4}" y="{y + 4:.1f}" font-size="11">{key.upper()} {limits[key]:.5g}</text>')
    coords = " ".join(f"{px(i):.1f},{py(p):.1f}" for i, p in enumerate(points) if p is not None)
    out.append(f'<polyline points="{coords}" fill="none" stroke="#1f5fa8" stroke-width="1.5"/>')
    stacked = {}
    for h in hits:
        i = h["index"] - 1 if "index" in h else h["first_index"] - 2 + h["run_length"]
        if i >= len(points) or points[i] is None:
            continue
        k = stacked.get(i, 0)
        stacked[i] = k + 1
        x, y = px(i), py(points[i])
        if k == 0:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="none" stroke="red" stroke-width="2"/>')
        out.append(f'<text x="{x + 6:.1f}" y="{y - 8 - 12 * k:.1f}" font-size="11" fill="red">{h["rule"]}</text>')


def render(chart, hits, title):
    """Return the SVG document as a string."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
           f'viewBox="0 0 {WIDTH} {HEIGHT}" font-family="sans-serif">',
           f'<rect width="{WIDTH}" height="{HEIGHT}" fill="white"/>',
           f'<text x="{LEFT}" y="18" font-size="14">{escape(title)}</text>']
    xname, rname = {"imr": ("I", "MR"), "xbar-r": ("X-bar", "R"), "xbar-s": ("X-bar", "S")}[chart.type]
    label = TYPE_LABEL[chart.type]
    _panel(out, *PANELS[0], chart.points, chart.limits["x"],
           [h for h in hits if h["rule"] not in RANGE_RULES], f"{xname} ({label})")
    _panel(out, *PANELS[1], chart.rpoints, chart.limits[chart.range_key],
           [h for h in hits if h["rule"] in RANGE_RULES], rname)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_attr(chart, title):
    """Return a one-panel p or u chart as an SVG string. Limits step with the period size."""
    pts = chart["points"]
    top, bottom = PANELS[0][0], PANELS[1][1]
    vals = [p["value"] for p in pts] + [p["ucl"] for p in pts] + [p["lcl"] for p in pts] + [chart["center"]]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad
    count = max(len(pts) - 1, 1)

    def px(i):
        return LEFT + (WIDTH - LEFT - RIGHT) * i / count

    def py(v):
        return bottom - (bottom - top) * (v - lo) / (hi - lo)

    def line(key, color, dash=""):
        coords = " ".join(f"{px(i):.1f},{py(p[key]):.1f}" for i, p in enumerate(pts))
        return f'<polyline points="{coords}" fill="none" stroke="{color}"{dash}/>'

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
           f'viewBox="0 0 {WIDTH} {HEIGHT}" font-family="sans-serif">',
           f'<rect width="{WIDTH}" height="{HEIGHT}" fill="white"/>',
           f'<text x="{LEFT}" y="18" font-size="14">{escape(title)}</text>',
           f'<rect x="{LEFT}" y="{top}" width="{WIDTH - LEFT - RIGHT}" height="{bottom - top}" fill="none" stroke="#999"/>',
           line("ucl", "#444"), line("lcl", "#444"),
           f'<line x1="{LEFT}" y1="{py(chart["center"]):.1f}" x2="{WIDTH - RIGHT}" y2="{py(chart["center"]):.1f}" '
           'stroke="#444" stroke-dasharray="6,4"/>',
           f'<text x="{WIDTH - RIGHT + 4}" y="{py(chart["center"]) + 4:.1f}" font-size="11">CL {chart["center"]:.5g}</text>',
           '<polyline points="' + " ".join(f"{px(i):.1f},{py(p['value']):.1f}" for i, p in enumerate(pts))
           + '" fill="none" stroke="#1f5fa8" stroke-width="1.5"/>']
    for f in chart["findings"]:
        i = f["index"] - 1
        x, y = px(i), py(pts[i]["value"])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="none" stroke="red" stroke-width="2"/>')
        out.append(f'<text x="{x + 6:.1f}" y="{y - 8:.1f}" font-size="11" fill="red">{f["rule"]}</text>')
    out.append("</svg>")
    return chr(10).join(out) + chr(10)

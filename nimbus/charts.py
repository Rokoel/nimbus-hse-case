"""Inline SVG charts (no JavaScript, no libraries).

Palette: categorical slots 1-2 of the reference palette (blue = store reviews, orange = support chats),
validated light-mode with the dataviz validator; orange is below 3:1 on white, so every line carries
a direct label and every chart has a table view on its page. Release markers are neutral dashed lines.
"""
from __future__ import annotations

import datetime as dt
import html

SERIES_COLOR = {"review": "var(--series-1)", "chat": "var(--series-2)"}
SHORT = {"review": "Reviews", "chat": "Chats"}


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def sparkline(points: list, source: str, width: int = 120, height: int = 28) -> str:
    """points: [(week, n, denom)] oldest first."""
    vals = [(w, (n / d * 100) if d else None, n, d) for w, n, d in points]
    vals = [v for v in vals if v[1] is not None]
    if len(vals) < 2:
        return '<span class="muted">-</span>'
    top = max(max(v[1] for v in vals), 1.0)
    step = (width - 8) / (len(vals) - 1)

    def y(v):
        return height - 4 - (v / top) * (height - 8)

    pts = " ".join(f"{4 + i * step:.1f},{y(v[1]):.1f}" for i, v in enumerate(vals))
    last = vals[-1]
    tip = "; ".join(f"{w}: {v:.1f}% ({n}/{d})" for w, v, n, d in vals[-6:])
    return (f'<svg class="spark" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{_esc(f"last {len(vals)} weeks, latest {last[1]:.1f}%")}"><title>{_esc(tip)}</title>'
            f'<polyline points="{pts}" fill="none" stroke="{SERIES_COLOR[source]}" stroke-width="1.5" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{4 + (len(vals) - 1) * step:.1f}" cy="{y(last[1]):.1f}" r="2.5" '
            f'fill="{SERIES_COLOR[source]}" stroke="var(--surface-1)" stroke-width="1"/></svg>')


def line_chart(series: list, markers: list, title: str, width: int = 620, height: int = 210,
               highlight_week: str | None = None) -> str:
    """series: [(source, label, [(week, n, denom)])]; markers: [(week_iso, label)]."""
    weeks = sorted({w for _s, _l, pts in series for w, _n, _d in pts})
    if not weeks:
        return '<p class="muted">No published weeks yet.</p>'
    left, right, top, bottom = 40, 104, 40, 26
    pw, ph = width - left - right, height - top - bottom
    xi = {w: i for i, w in enumerate(weeks)}
    step = pw / max(1, len(weeks) - 1)
    vmax = max([n / d * 100 for _s, _l, pts in series for _w, n, d in pts if d] + [1.0])
    # A share cannot exceed 100%, so the axis ceiling is capped there (a 1-of-1 week is a valid 100%).
    nice = next((v for v in (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60, 80) if v >= vmax * 1.1), 100)

    def X(w):
        return left + xi[w] * step

    def Y(v):
        return top + ph - (v / nice) * ph

    out = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">']
    for frac in (0, 0.5, 1):
        v = nice * frac
        out.append(f'<line x1="{left}" x2="{left + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
                   f'<text x="{left - 6}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{v:g}%</text>')
    seen_month = None
    for w in weeks:
        d = dt.date.fromisoformat(w)
        if d.month != seen_month and d.month % 2 == 1:
            out.append(f'<text x="{X(w):.1f}" y="{height - 8}" class="axis" text-anchor="middle">'
                       f'{d.strftime("%b %y")}</text>')
        seen_month = d.month
    for mi, (mw, label) in enumerate(sorted(markers)):
        cand = [w for w in weeks if w <= mw]
        if not cand or mw > weeks[-1]:
            continue
        x = X(cand[-1]) + step * ((dt.date.fromisoformat(mw) - dt.date.fromisoformat(cand[-1])).days / 7)
        out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top}" y2="{top + ph}" class="marker"/>'
                   f'<text x="{x + 3:.1f}" y="{top - 8 - (mi % 2) * 14}" class="marker-label">{_esc(label)}</text>')
    if highlight_week in xi:
        x = X(highlight_week)
        out.append(f'<rect x="{x - step / 2:.1f}" y="{top}" width="{max(step, 2):.1f}" height="{ph}" class="hl"/>')
    ends = []
    for src, label, pts in series:
        pts = [(w, n / d * 100, n, d) for w, n, d in pts if d]
        if not pts:
            continue
        path = " ".join(f"{X(w):.1f},{Y(v):.1f}" for w, v, _n, _d in pts)
        out.append(f'<polyline points="{path}" fill="none" stroke="{SERIES_COLOR[src]}" stroke-width="2" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>')
        w, v, _n, _d = pts[-1]
        out.append(f'<circle cx="{X(w):.1f}" cy="{Y(v):.1f}" r="4" fill="{SERIES_COLOR[src]}" '
                   f'stroke="var(--surface-1)" stroke-width="2"/>')
        ends.append([Y(v), X(w), f"{SHORT.get(src, label)} {v:.1f}%"])
    ends.sort()
    for i in range(1, len(ends)):              # keep direct labels at least 14 px apart
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 14)
    overflow = ends[-1][0] - (top + ph) if ends else 0
    for lab in ends:
        if overflow > 0:
            lab[0] -= overflow
        out.append(f'<text x="{lab[1] + 9:.1f}" y="{lab[0] + 4:.1f}" class="direct">{_esc(lab[2])}</text>')
    # hover layer: one hit column per week with a native tooltip listing every series
    by_week = {w: [] for w in weeks}
    for src, label, pts in series:
        for w, n, d in pts:
            by_week[w].append(f"{label}: {n / d * 100:.1f}% ({n}/{d})" if d else f"{label}: no sample")
    for w in weeks:
        out.append(f'<rect x="{X(w) - step / 2:.1f}" y="{top}" width="{max(step, 2):.1f}" height="{ph}" '
                   f'class="hit"><title>Week of {w}\n' + _esc("\n".join(by_week[w])) + '</title></rect>')
    out.append("</svg>")
    return "".join(out)

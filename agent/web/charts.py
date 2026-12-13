"""Small server-rendered SVG charts (no JavaScript, no external assets)."""

from __future__ import annotations

from markupsafe import Markup, escape

from .fmt import num

W, H, PAD = 320, 70, 4


def sparkline(points: list[dict], highlight_url: str | None = None) -> Markup:
    """Values as a line, the band each run was checked against as a shaded area.

    Each point is a decision document: value, lower_boundary, upper_boundary, result.
    FAIL runs are red dots; the run being viewed gets a ring.
    One-sided checks (check_by_gte_min => lower only, check_by_lte_max => upper only)
    shade from the boundary to the chart edge instead of requiring both bounds.
    """
    pts = [p for p in points if isinstance(p.get("value"), (int, float))]
    if len(pts) < 2:
        return Markup('<span class="muted">not enough history</span>')
    ys = [p["value"] for p in pts]
    ys += [p[k] for p in pts for k in ("lower_boundary", "upper_boundary") if isinstance(p.get(k), (int, float))]
    lo, hi = min(ys), max(ys)
    span = (hi - lo) or abs(hi) or 1.0
    lo, hi = lo - 0.05 * span, hi + 0.05 * span

    def x(i):
        return PAD + i * (W - 2 * PAD) / (len(pts) - 1)

    def y(v):
        return H - PAD - (v - lo) * (H - 2 * PAD) / (hi - lo)

    segments: list[tuple[list[str], list[str]]] = []
    cur_top: list[str] = []
    cur_bot: list[str] = []
    for i, p in enumerate(pts):
        lb = p.get("lower_boundary")
        ub = p.get("upper_boundary")
        lb_f = lb if isinstance(lb, (int, float)) and not isinstance(lb, bool) else None
        ub_f = ub if isinstance(ub, (int, float)) and not isinstance(ub, bool) else None
        if lb_f is not None and ub_f is not None:
            top, bot = ub_f, lb_f
        elif lb_f is not None:
            top, bot = hi, lb_f  # gte_min: pass region [lower, +inf) -> shade to chart edge
        elif ub_f is not None:
            top, bot = ub_f, lo  # lte_max: pass region (-inf, upper] -> shade to chart edge
        else:
            if cur_top:
                segments.append((cur_top, cur_bot))
                cur_top, cur_bot = [], []
            continue
        cur_top.append(f"{x(i):.1f},{y(top):.1f}")
        cur_bot.append(f"{x(i):.1f},{y(bot):.1f}")
    if cur_top:
        segments.append((cur_top, cur_bot))
    parts = [f'<svg class="spark" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">']
    for seg_top, seg_bot in segments:
        parts.append(f'<polygon class="band" points="{" ".join(seg_top + seg_bot[::-1])}"/>')
    line = " ".join(f"{x(i):.1f},{y(p['value']):.1f}" for i, p in enumerate(pts))
    parts.append(f'<polyline class="line" points="{line}"/>')
    for i, p in enumerate(pts):
        cls = "fail" if p.get("result") == "FAIL" else "pass"
        if highlight_url and p.get("build_url") == highlight_url:
            cls += " current"
        title = escape(f"{(p.get('uploaded') or '')[:16]}  value {num(p['value'])}  "
                       f"band {num(p.get('lower_boundary'))} – {num(p.get('upper_boundary'))}  {p.get('result')}")
        parts.append(f'<circle class="{cls}" cx="{x(i):.1f}" cy="{y(p["value"]):.1f}" r="2.5"><title>{title}</title></circle>')
    parts.append("</svg>")
    return Markup("".join(parts))

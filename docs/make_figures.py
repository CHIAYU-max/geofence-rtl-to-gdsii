"""Regenerate the README figures in docs/figures from the summary CSVs in this repository.

Run from the repository root: python docs/make_figures.py
Inputs: apr/sweep_summary.csv (post-layout) and sweep/N_gon/ngon_summary.csv (synthesis level).
"""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"

STYLE = """<style>
.bg{fill:#fcfcfb}.t{fill:#0b0b0b}.s{fill:#52514e}.grid{stroke:#e1e0d9}.axis{stroke:#c3c2b7}.edge{stroke:#8a8983}
.a{--c:#2a78d6}.b{--c:#eb6834}.c{--c:#6e6d68}
.fill{fill:var(--c)}.line{stroke:var(--c)}.ring{stroke:#fcfcfb}.tint{fill:var(--c);fill-opacity:.12}.card{fill:#fcfcfb}
.frame{fill:none;stroke:#c3c2b7}
text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;font-size:13px}
.title{font-size:16px;font-weight:600}.small{font-size:12px}.bold{font-weight:600}
@media (prefers-color-scheme:dark){
.bg,.card{fill:#1a1a19}.frame{stroke:#383835}.t{fill:#f0efec}.s{fill:#c3c2b7}.grid{stroke:#2c2c2a}.axis{stroke:#383835}.edge{stroke:#8a8983}
.a{--c:#3987e5}.b{--c:#d95926}.c{--c:#a9a89f}.ring{stroke:#1a1a19}}
</style>"""


def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self, width, height, title, subtitle, label):
        self.width, self.height, self.label = width, height, label
        self.parts = [f'<rect class="bg" width="{width}" height="{height}" rx="8"/>']
        self.text(24, 30, title, "t title")
        if subtitle:
            self.text(24, 50, subtitle, "s small")

    def text(self, x, y, value, cls="t", anchor="start"):
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}">{esc(value)}</text>')

    def line(self, x1, y1, x2, y2, cls="grid", width=1, extra=""):
        self.parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{cls}" stroke-width="{width}" {extra}/>')

    def path(self, d, cls, width=2, extra=""):
        self.parts.append(f'<path d="{d}" class="{cls}" fill="none" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round" {extra}/>')

    def dot(self, x, y, group, r=5, hollow=False):
        if hollow:
            self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{group} line" fill="none" stroke-width="2.5"/>')
        else:
            self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{group} fill ring" stroke-width="2"/>')

    def legend(self, x, y, items):
        for name, group in items:
            self.parts.append(f'<rect x="{x}" y="{y - 10}" width="11" height="11" rx="2" class="{group} fill"/>')
            self.text(x + 16, y, name, "s small")
            x += 24 + len(name) * 7

    def box(self, x, y, w, h, lines, group=None, bold_first=True):
        cls = f"{group} tint line" if group else "card edge"
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="{cls}" stroke-width="{2 if group else 1.25}"/>')
        y0 = y + h / 2 - (len(lines) - 1) * 8 + 4
        for i, line in enumerate(lines):
            self.text(x + w / 2, y0 + i * 16, line, "t bold" if i == 0 and bold_first else "s small", "middle")

    def mux(self, cx, top, w, h, group=None):
        """Trapezoid, wide side on top (inputs), narrow side at the bottom (output)."""
        cls = f"{group} tint line" if group else "card edge"
        d = f"M{cx - w / 2},{top}H{cx + w / 2}L{cx + w / 4},{top + h}H{cx - w / 4}Z"
        self.parts.append(f'<path d="{d}" class="{cls}" stroke-width="{2 if group else 1.25}"/>')

    def arrow(self, d, dashed=False):
        extra = 'marker-end="url(#arrow)"' + (' stroke-dasharray="4 4"' if dashed else "")
        self.path(d, "edge", 1.4, extra)

    def frame(self, x, y, w, h, title):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" class="frame" stroke-width="1" stroke-dasharray="3 3"/>')
        self.text(x + 12, y + 18, title, "s small bold")

    def save(self, name):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" role="img" '
                f'aria-label="{esc(self.label)}">{STYLE}<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
                'markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#8a8983"/></marker></defs>')
        (OUT / f"{name}.svg").write_text(head + "\n".join(self.parts) + "</svg>\n", encoding="utf-8", newline="\n")


def read(path):
    with open(ROOT / path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ppa_tradeoff():
    rows = {r["name"]: r for r in read("apr/sweep_summary.csv")}
    # 30-ns variants at 60% utilization: (run, label, group, filled, label dx, label dy, anchor)
    pts = [("comb_30", "One multiplier", "a", True, 10, -8, "start"),
           ("comb_cg_30", "One multiplier + clock gating", "a", False, -10, 18, "end"),
           ("serial_30", "Serial multiplier", "c", True, 10, 4, "start"),
           ("serial_cg_30", "Serial + clock gating", "c", False, 10, 4, "start"),
           ("dual_30", "Two multipliers", "b", True, -10, -10, "end"),
           ("dual_cg_30", "Two multipliers + clock gating", "b", False, -10, 18, "end")]
    s = Svg(860, 400, "A smaller cell area does not mean less energy per decision",
            "Post-layout, 30-ns clock, 60% utilization, slow corner. Energy per decision in nJ (log scale). Hollow markers: with clock gating",
            "Cell area against energy per decision for six variants")
    s.legend(24, 74, [("One combinational multiplier", "a"), ("Two multipliers", "b"), ("Serial shift-add multiplier", "c")])
    x0, y0, w, h = 80, 100, 740, 230
    xs = (9000, 16000)
    x = lambda v: x0 + (v - xs[0]) / (xs[1] - xs[0]) * w
    y = lambda v: y0 + h - (math.log2(v) + 2) / 4 * h  # 0.25 to 4 nJ
    for t in (0.25, 0.5, 1, 2, 4):
        s.line(x0, y(t), x0 + w, y(t))
        s.text(x0 - 8, y(t) + 4, f"{t:g}", "s small", "end")
    for t in range(9000, 16001, 1000):
        s.text(x(t), y0 + h + 19, f"{t:,}", "s small", "middle")
    s.line(x0, y0 + h, x0 + w, y0 + h, "axis")
    for run, label, group, filled, dx, dy, anchor in pts:
        r = rows[run]
        a, e = float(r["cell_area_um2"]), float(r["energy_per_obj_nJ"])
        s.dot(x(a), y(e), group, 6, hollow=not filled)
        s.text(x(a) + dx, y(e) + dy, f"{label}: {e:.2f} nJ", "t small", anchor)
    s.text(x0 + w / 2, y0 + h + 42, "Cell area (µm²); the contest ranks by this axis, smaller is better", "s small", "middle")
    s.save("ppa_tradeoff")


def ngon_scaling():
    rows = read("sweep/N_gon/ngon_summary.csv")
    n = [int(r["receivers"]) for r in rows]
    series = [("Energy / decision", "b", [float(r["energy_per_obj_nJ"]) for r in rows]),
              ("Cycles / decision", "c", [float(r["cycles_per_decision"]) for r in rows]),
              ("Cell area", "a", [float(r["area_um2"]) for r in rows])]
    s = Svg(860, 372, "Bubble sort makes energy grow as N², area only linearly",
            "Baseline shift-sort design generalized to N receivers, synthesis level, 30-ns clock, relative to N = 6",
            "Area, cycles and energy relative to six receivers")
    s.legend(24, 74, [(name, g) for name, g, _ in series])
    x0, y0, w, h = 80, 100, 680, 214
    x = lambda v: x0 + (v - 4) / (26 - 4) * w
    y = lambda v: y0 + h - math.log2(v) / 6 * h
    for t in (1, 2, 4, 8, 16, 32, 64):
        s.line(x0, y(t), x0 + w, y(t))
        s.text(x0 - 8, y(t) + 4, f"{t}×", "s small", "end")
    for t in n:
        s.text(x(t), y0 + h + 19, f"{t}", "s small", "middle")
    s.line(x0, y0 + h, x0 + w, y0 + h, "axis")
    for name, g, vals in series:
        rel = [v / vals[0] for v in vals]
        s.path("M" + "L".join(f"{x(a):.1f},{y(b):.1f}" for a, b in zip(n, rel)), f"{g} line")
        for a, b in zip(n, rel):
            s.dot(x(a), y(b), g)
        s.text(x(n[-1]) + 12, y(rel[-1]) + 4, f"{rel[-1]:.1f}×", "t small")
    s.text(x0 + w / 2, y0 + h + 42, "Receivers N (log scale on the vertical axis)", "s small", "middle")
    s.save("ngon_scaling")


def block_diagram():
    """Hardware view of sort_new.v + geofence_ctrl.v (drawn by hand, not from data)."""
    s = Svg(920, 560, "Datapath: a shift ring feeding one shared cross-product unit",
            "Blue: the compared pair, always P1 and P2 (vector ends). Orange: the vector origin. One cross product takes two cycles",
            "Block diagram of the geofence engine")
    s.frame(24, 66, 872, 306, "u_sort (sort_new.v)")
    # Coordinate registers; data moves to the left
    regs = [("obj", "object", "b"), ("P0", "sort origin", "b"), ("P1", "compared", "a"), ("P2", "compared", "a"),
            ("P3", "", None), ("P4", "", None), ("P5", "tail", None)]
    xs = [50 + i * 96 for i in range(len(regs))]
    for x, (name, note, g) in zip(xs, regs):
        s.box(x, 118, 80, 48, [name, note] if note else [name], g)
    for k in range(1, len(xs)):
        s.arrow(f"M{xs[k]},142H{xs[k - 1] + 80}")
    # Tail mux in front of P5: new coordinate (load), P0 (check) or P1 / P2 (sort)
    s.parts.append('<path d="M760,108V176L728,160V124Z" class="card edge" stroke-width="1.25"/>')
    s.arrow("M728,142H706")
    s.box(800, 118, 80, 48, ["X, Y", "input"])
    s.arrow("M800,142H760")
    s.path("M282,118V92M378,118V92", "edge", 1.4)
    s.arrow("M186,118V92H744V114")
    s.text(465, 86, "Ring back to the tail: P0 while checking; P1 or P2 while sorting", "s small", "middle")
    # Cross-product unit
    s.mux(138, 232, 120, 44, "b")
    s.text(138, 251, "base", "t bold", "middle")
    s.text(138, 267, "base_sel", "s small", "middle")
    s.mux(330, 232, 120, 44, "a")
    s.text(330, 251, "end", "t bold", "middle")
    s.text(330, 267, "phase", "s small", "middle")
    for x in (90, 186):
        s.arrow(f"M{x},166V232")
    for x in (282, 378):
        s.arrow(f"M{x},166V232")
    s.box(70, 300, 330, 48, ["Subtract (11-bit signed)", "diff = end − base, for x and y"])
    s.arrow("M138,276V300")
    s.arrow("M330,276V300")
    s.box(450, 300, 130, 48, ["11 × 11 multiplier", "21-bit product"])
    s.arrow("M400,324H450")
    s.box(630, 246, 90, 44, ["prod_q", "phase 0: Ax·By"])
    s.box(770, 300, 110, 48, ["prod_q > prod", "phase 1: Bx·Ay"])
    s.path("M580,324H610", "edge", 1.4)
    s.arrow("M610,324V268H630")
    s.arrow("M610,324H770")
    s.text(690, 340, "prod", "s small", "middle")
    s.arrow("M720,268H825V300")
    # ccw: picks the point sent to the tail, and drives the FSM
    s.arrow("M880,316H888V204H744V170")
    s.text(816, 218, "ccw picks P1 or P2", "s small", "middle")
    s.arrow("M825,348V448H640")
    s.text(834, 400, "ccw", "t small")
    # Controller
    s.box(50, 420, 590, 56, ["u_ctrl (geofence_ctrl.v): FSM", "LOAD 7 → SORT 40 → CHECK 12 → DONE 1 = 60 cycles per decision"])
    s.arrow("M150,420V372", dashed=True)
    s.text(160, 400, "load_en, sort_en, sort_rot, check_en, base_sel, phase", "s small")
    s.box(680, 496, 180, 44, ["valid, is_inside"])
    s.arrow("M560,476V518H680")
    s.save("block_diagram")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    block_diagram()
    ppa_tradeoff()
    ngon_scaling()
    print(sorted(p.name for p in OUT.glob("*.svg")))

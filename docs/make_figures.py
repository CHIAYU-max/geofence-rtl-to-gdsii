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
.fill{fill:var(--c)}.line{stroke:var(--c)}.ring{stroke:#fcfcfb}
text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;font-size:13px}
.title{font-size:16px;font-weight:600}.small{font-size:12px}.bold{font-weight:600}
@media (prefers-color-scheme:dark){
.bg{fill:#1a1a19}.t{fill:#f0efec}.s{fill:#c3c2b7}.grid{stroke:#2c2c2a}.axis{stroke:#383835}.edge{stroke:#8a8983}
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

    def save(self, name):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" role="img" '
                f'aria-label="{esc(self.label)}">{STYLE}')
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


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    ppa_tradeoff()
    ngon_scaling()
    print(sorted(p.name for p in OUT.glob("*.svg")))

#!/usr/bin/env python3
"""Generate timings.svg from runs.csv with no third-party packages."""
# SPDX-License-Identifier: GPL-3.0-or-later
import csv
from pathlib import Path

root = Path(__file__).resolve().parent
with (root / "runs.csv").open(encoding="utf-8") as f:
    runs = {r["id"]: r for r in csv.DictReader(f)}
svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 516" role="img" aria-labelledby="heading detail">',
       '<title id="heading">Cold starts on 64 MPI ranks, IrTe2, 366 atoms, no SOC</title>',
       '<desc id="detail">Stock takes 65 iterations, stage E takes 31. In the separate screening test, a uniform response needs 97 iterations.</desc>',
       '<rect width="1000" height="516" fill="#f7f9fc" rx="14"/>',
       '<g font-family="Arial, Helvetica, sans-serif" fill="#182e49" style="font-variant-numeric:tabular-nums">']


def label(x, y, value, size=17, weight=400, anchor="start", color="#182e49"):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{value}</text>')


def section(y, title, rows):
    label(26, y, title, 21, 700)
    label(840, y, "WALL (s)", 14, 700, "end")
    label(965, y, "SCF STEPS", 14, 700, "end")
    for i, (key, name, color) in enumerate(rows, 1):
        r = runs[key]
        assert r["mpi"] == "64" and r["case"] == "366" and r["accepted"] == "True"
        line = y + 43 * i
        t = float(r["wall_s"])
        label(26, line, name)
        svg.append(f'<rect x="222" y="{line-16}" width="502" height="19" rx="4" fill="#e7edf3"/>')
        svg.append(f'<rect x="222" y="{line-16}" width="{t*502/850:.2f}" height="19" rx="4" fill="{color}"/>')
        label(840, line, f"{t:.2f}", 18, 700, "end")
        label(965, line, r["steps"], 18, 500, "end")


blue, green, amber = "#496a91", "#007968", "#b25a17"
section(37, "A   |   Same node, alternating stock and stage E", [
    ("paired-A1", "A1   Stock", blue), ("paired-B1", "B1   Optimized", green),
    ("paired-B2", "B2   Optimized", green), ("paired-A2", "A2   Stock", blue)])
svg.append('<path d="M26 238 H974" stroke="#c7d4e2"/>')
section(275, "B   |   Same binary, varying the screening model", [
    ("ablation-Off", "Off", blue), ("ablation-Control", "Layer response", green),
    ("ablation-Half", "Half strength", green), ("ablation-Bulk", "Uniform bulk", amber)])
label(26, 493, "Two separate jobs  /  366 atoms  /  no SOC  /  64 MPI ranks  /  common wall-time scale from 0 to 850 s", 16, color="#465f77")
svg.append("</g></svg>")
(root / "timings.svg").write_bytes(("\n".join(svg) + "\n").encode("utf-8"))

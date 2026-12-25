#!/usr/bin/env python3
"""Recompute the round-one claims from reduced public data. Python 3.8+."""
# SPDX-License-Identifier: GPL-3.0-or-later
from collections import defaultdict
import csv
from decimal import Decimal as D
from itertools import product
from pathlib import Path
from statistics import mean

from prepare import check, PATCHES, SERIES

HERE = Path(__file__).resolve().parent
ENERGY, FORCE = D("1e-7"), D("1e-8")


def table(name):
    with (HERE / (name + ".csv")).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def passes(row):
    return (0 <= D(row["abs_dE_Ha"]) <= ENERGY and
            0 <= D(row["max_dF_Ha_bohr"]) <= FORCE)


def audit():
    for entry in SERIES:
        check(PATCHES / entry["file"], entry["sha256"])
    runs = {r["id"]: r for r in table("runs")}
    trace = defaultdict(list)
    for step in table("convergence"):
        trace[step["id"]].append(step)
    assert len(runs) == len(table("runs")) == 37 and runs.keys() == trace.keys()
    assert sum(map(len, trace.values())) == 1565
    rejected = set()
    for key, r in runs.items():
        ref = runs[r["ref"]]
        assert ref["stage"] == "stock" and r["case"] == ref["case"]
        assert r["atoms"] == ref["atoms"] and D(r["wall_s"]) > 0
        series = trace[key]
        assert len(series) == int(r["steps"]) >= 2
        assert r["stop_source"] == ("reconstructed" if r["stage"] == "stock" else "internal")
        for i, s in enumerate(series, 1):
            assert i == int(s["step"])
            delta = D(s["dUele_Ha"])
            assert delta.is_finite() and delta >= 0
            if i == 1:
                assert not s["pre_NormRD"]
                continue
            prev = D(s["pre_NormRD"])
            printed = D(series[i-2]["printed_sqrt_NormRD"])
            assert prev >= 0 and abs(prev.sqrt() - printed) < D("2e-11")
            stop = delta < ENERGY and prev < 10 * ENERGY
            assert stop == (i == len(series)), (key, i)
        assert delta == D(r["abs_last_step_dUele_Ha"])
        assert prev == D(r["prev_NormRD_internal"])
        assert D(s["printed_sqrt_NormRD"]) == D(r["terminal_sqrt_NormRD"])
        assert str(passes(r)) == r["accepted"]
        if not passes(r):
            rejected.add(key)
    assert rejected == {"transfer-L", "largeGeo-Geom"}
    print("37 CPU runs, 1565 steps. Failed endpoint gates:", ", ".join(sorted(rejected)))

    def seconds(key):
        assert passes(runs[key])
        return D(runs[key]["wall_s"])

    def compare(label, a, b):
        print(f"{label:29} {a:9.3f} -> {b:9.3f} s   {a/b:.5f}x")

    stock = ["paired-A1", "paired-A2"]
    fast = ["paired-B1", "paired-B2"]
    pairs = table("paired")
    assert len(pairs) == 4 and all(map(passes, pairs))
    assert {(p["stock"], p["optimized"]) for p in pairs} == set(product(stock, fast))
    assert all(int(runs[k]["mpi"]) == 64 for k in stock + fast)
    assert [int(runs[k]["steps"]) for k in stock + fast] == [65, 65, 31, 31]
    compare("ABBA mean, 64 ranks", mean(map(seconds, stock)), mean(map(seconds, fast)))
    for field in ("abs_dE_Ha", "max_dF_Ha_bohr"):
        print("  ABBA max", field, max(D(p[field]) for p in pairs))
    base, fixed = map(seconds, ["gammaA-R", "scale-X64"])
    best = mean(map(seconds, ["scale-X48", "retest-X48"]))
    compare("Tuned, 64 ranks", base, fixed)
    compare("Tuned, 64 to 48 ranks", base, best)
    for k in ["spinB-S", "faithful-Core", "bandP-P42", "bandP-P114"]:
        compare(k, seconds(runs[k]["ref"]), seconds(k))
    held = ["bandGeo-P39", "bandHold-P40", "bandHold-P41"]
    compare("3 more 42-atom inputs, sum", sum(seconds(runs[k]["ref"]) for k in held),
            sum(map(seconds, held)))
    for k in ["Control", "Half", "Bulk"]:
        compare("Screen off -> " + k, seconds("ablation-Off"), seconds("ablation-" + k))

    timers = {}
    for t in table("timers"):
        key, event = t["id"], t["timer"]
        count = int(runs[key]["steps"]) + (event in {"Mixing_DM", "Set_Density_Grid"})
        assert count == int(t["calls"])
        timers[key, event] = (D(count), D(t["seconds"]))
    phases = ["Set_Hamiltonian", "diagonalization", "Set_Density_Grid", "Mixing_DM"]
    heavy = sum(timers["scalar-stock", event][1] for event in phases[:3])
    print(f"Historical top three timers / wall: {heavy / seconds('scalar-stock'):.2%}")
    count_effect = unit_effect = D(0)
    for event in phases:
        n, t = timers["gammaA-R", event]
        m, w = timers["scale-X64", event]
        u, v = t / n, w / m
        count_effect += (n-m) * (u+v) / 2
        unit_effect += (u-v) * (n+m) / 2
    effects = {"fewer calls": count_effect, "time per call": unit_effect,
               "other at 64": base-fixed-count_effect-unit_effect, "layout": fixed-best}
    assert abs(sum(effects.values()) - (base-best)) < D("1e-20")
    for label, value in effects.items():
        print(f"  {label:15} {value:8.3f} s   {value / (base-best):.2%}")
    cost = table("costs")
    assert sum(int(r["jobs"]) for r in cost) == 62
    assert sum(int(r["charged_s"]) for r in cost) == 41184
    assert sum(D(r["CNY"]) for r in cost) == D("46.49")
    print("Round 1 cloud compute: CNY 46.49, 62 jobs. All checks passed.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable the consistency checks.")
    audit()

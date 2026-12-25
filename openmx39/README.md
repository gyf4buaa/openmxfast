# OpenMX 3.9 · Faster self-consistent DFT for metallic slabs

[中文报告](README.zh-CN.md) · [Project overview](../README.md) · [Build guide](BUILD.md) · [Source patches](patches/) · [Measurements](runs.csv) · [SCF traces](convergence.csv)

**The best controlled result is a 3.01× speedup.** In four cold starts of a 366-atom IrTe₂ slab on one node, the reference averaged 821.95 s and the optimized code averaged 273.07 s. Both ran with 64 MPI ranks. The speedup includes the full self-consistent field (SCF) calculation, total energy, forces and output.

The work combined faster CPU kernels with a layer-resolved preconditioner. The preconditioner changes how the next density is proposed. The Kohn–Sham problem, basis, pseudopotentials, temperature, grid cutoff and both stopping tests stayed fixed within each comparison.

![Two same-node tests. A–B–B–A shows both reference runs above 817 s and both candidates near 273 s. In a separate test a uniform response takes 97 steps and a layer response takes 31.](timings.svg)

## What the comparisons establish

| IrTe₂ case | MPI ranks | SCF steps | Full wall time (s) | Speedup | Evidence |
|---|---:|---:|---:|---:|---|
| 366, standard, no SOC | 64 | 65 → 31 | 821.95 → 273.07 | **3.01×** | Same job, A–B–B–A means |
| 366, tuned | 64 | 65 → 26 | 825.45 → 224.43 | 3.68× | Separate jobs |
| 366, tuned | 64 → 48 | 65 → 26 | 825.45 → 189.03 | **4.37×** | One reference, mean of two candidates |
| 366, spin–orbit coupling (SOC) | 64 | 69 → 25 | 7,993.83 → 1,741.96 | **4.59×** | Historical CPU reference, one candidate |
| 366, extended basis | 64 | 55 → 55 | 1,713.48 → 910.07 | 1.88× | Historical reference, original mixing |
| 42, 4×4×1 | 32 | 53 → 32 | 108.49 → 51.22 | 2.12× | Same job |
| 114, 4×4×1 | 64 | 36 → 29 | 256.25 → 165.25 | 1.55× | Same job |
| Three more 42-atom structures | 32 | 183 → 95 total | 343.55 → 139.31 | 2.47× | Paired runs, ratio of sums |

The primary test used two starts per arm, in the order A1, B1, B2, A2. This balances a linear drift in runtime. It gives little information about variation across nodes. The 48-rank trials took 188.884 and 189.168 s. We lack a matched stock 48-rank control. The SOC result is a **CPU** measurement. Its absolute whole-cell energy difference was 4.9411 × 10⁻⁸ Ha and its largest force-component difference was 2.016 × 10⁻⁹ Ha/bohr.

## Where the time went

An earlier [813.705 s reference](timers.csv) explains the roughly 816 s starting point. Hamiltonian construction took 306.56 s, the electronic solver entry 285.89 s, and density construction 107.00 s. Together those timers accounted for **85.96%** of wall time. The solver entry includes more than eigendecomposition. These timers include waiting and communication.

1. **Integration and density.** Pack common grid points for atom pairs. Evaluate orbital products as blocked matrix multiplies and row dot products. Consume the same orbital tables and accumulate in double precision.
2. **Electronic structure.** Limit back-transforms to the columns needed downstream, share coefficients on one node, and reuse work on projector integrals. Keep the physical basis intact.
3. **SCF convergence.** Use first-step states to estimate the response of the conducting layer separately from the vacuum. In the scalar case, project occupation derivatives 2βf(1−f) onto atoms with the overlap matrix. Clip negative weights, renormalize and smooth along the slab normal with a periodic Gaussian of width 1.7 bohr. For in-plane wavevectors up to 1.6 bohr⁻¹, couple 29 normal Fourier modes (−14…14) with a fixed-charge correction at zero in-plane wavevector. Retain the original update outside the window. In the spinor path, apply the charge correction equally to both diagonal channels.

**What isolates the algorithm?** With the same stage H binary and 64 ranks, turning on the layer correction reduced 458.60 s to 261.41 s (1.75×). Halving the response took 238.02 s (26 iterations). A uniform bulk response took **673.05 s** and 97 iterations. This is evidence for a geometry-sensitive preconditioner on these slabs. Transfer to other materials remains open.

### Accounting for the 4.37× result

| Contribution | Seconds saved | Share of 636.43 s |
|---|---:|---:|
| Fewer calls as SCF converged earlier | 343.47 | 53.97% |
| Less time per call | 216.56 | 34.03% |
| Other work at 64 ranks, including variation | 40.99 | 6.44% |
| 64 → 48 ranks with the tuned code | 35.41 | 5.56% |

For each of the four [timers](timers.csv), let n and m be the reference and optimized call counts and u and v the respective times per call. Split nu − mv symmetrically into (n−m)(u+v)/2 and (u−v)(n+m)/2. Density and mixing each have one extra call. The remaining 64-rank wall-time change is the third row. The last row uses the optimized 64-rank run and the two 48-rank runs. These are accounting estimates. Scheduling, communication and the SCF trajectory can affect time per call.

A separate OpenMX 3.9 hybrid prototype with four V100s took 224.11 s for the scalar case. About 145.30 s fell outside the device iteration loop, and the calculation took 31 steps versus 26 on the tuned CPU path. The hardware and software paths differ. This historical observation is outside the 37 CPU rows and the public CPU patch series. [Round 2](../README.md) tested a different GPU implementation on OpenMX 4.0.

## Accuracy and failure cases

All cases use PBE, 300 K, 300 Ry, RMM-DIISK and cold starts. The 366-atom inputs use Γ, the smaller cases use 4×4×1. Ir and Te use 7.0-bohr s3p2d2 bases (s3p3d2f1 in the extended tests) and PBE19 potentials. For every pair we checked the input and four PAO/VPS files locally. The [build guide](BUILD.md) gives the provenance of the restored 3.9 reference.

- **Stopping rule.** At step i ≥ 2, the absolute band-energy change must be below 10⁻⁷ Ha and the previous internal NormRD below 10⁻⁶. Stock values are reconstructed by squaring the previous printed residual. Instrumented runs record the internal value. The residual printed on the final line is a different quantity.
- **Independent endpoint checks.** Require absolute whole-cell total energy difference ≤ 10⁻⁷ Ha and maximum absolute Cartesian force difference ≤ 10⁻⁸ Ha/bohr. These project tolerances test agreement with a converged reference, with no claim of bitwise identity. Across all [four A/B pairings](paired.csv), the maxima were 4.4529 × 10⁻⁸ Ha and 2.009 × 10⁻⁹ Ha/bohr over 1,098 force components.
- **Two rejected runs.** On the extended basis, `transfer-L` and `largeGeo-Geom` stopped after 30 and 29 iterations. Their energy differences were 1.31026 × 10⁻⁷ and 1.28632 × 10⁻⁷ Ha, and both force errors exceeded 1.53 × 10⁻⁸ Ha/bohr. Both fail. Only the original-mixing 55-step variant enters the extended-basis result.

## Check the public records

~~~bash
python3 openmx39/verify.py
python3 openmx39/plot.py
~~~

Python 3.8+ and the standard library suffice. The first command checks patch hashes, all 1,565 recorded SCF steps, the endpoint gates, timings and costs. The second regenerates the figure. The CSVs contain reduced results, including reported differences. They support arithmetic checks without disclosing the original coordinates, absolute energies, full force arrays, private logs or job identifiers. Independent physical replication needs the underlying inputs.

[Round 1 cloud compute](costs.csv) cost **CNY 46.49 for 62 jobs**, including development, failures, diagnostics and the early GPU tests. The 37 runs are a selected CPU subset. Several calculations can share one job. The bill excludes model usage, labor and local compute. It measures this experiment's cloud spend and cannot establish the cost of AI versus human development.

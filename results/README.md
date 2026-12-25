# Audit the AI-assisted OpenMX experiment

[English overview](../README.md) · [中文报告](../README.zh-CN.md) · [Run a small example](../tools/README.md)

## Recompute the numbers

Run these from the repository root with Python 3.10+ and no external packages. The last command writes a new file in a location of your choice.

```bash
python3 check.py
python3 results/verify.py
python3 results/campaign.py
python3 results/campaign.py --svg timeline-rebuilt.svg
```

[verify.py](verify.py) checks the four principal comparisons and single-card controls. [campaign.py](campaign.py) checks time intervals, pairs the other runs with their official references, reconciles the focused tables, and sums the reported cloud charges. It rebuilds [the figure](timeline.svg) from the relative MPI timestamps. The checks establish internal consistency of reduced records. They cannot audit a provider invoice or reconstruct forces from unpublished raw outputs.

## How to read the campaign

- [campaign.csv](campaign.csv) lists 47 completed single points in order of MPI launch. Seconds are relative to the start of the 366-atom SOC CPU reference. Each start and end is rounded to a millisecond from its host clock. The wall column uses the original elapsed time. The comparison assumes the node clocks agree. The time window excludes work before that reference started and analysis afterwards.
- All 46 other calculations started and finished inside this window. The remaining CPU reference time after the GPU SOC run finished was 31.17 minutes. GPU execution itself took 39.32 minutes. The direct CPU minus GPU wall-time difference was 114.95 minutes. These two differences answer different questions because the jobs started at different times.
- The 11 official runs include three reference-only cases labeled other-1 through other-3. The remaining 36 runs across eight cases comprise 32 requests for the GPU path, three fork CPU controls and one completed small distributed test. A requested path can contain CPU fallback. The incomplete 366-atom distributed trial has no row here. The word “run” includes replicates and diagnostic builds.
- Columns for energy and forces report absolute differences relative to the matching official case. Empty cells identify the reference. The original comparisons checked normal exit, convergence, atom identity, printed geometry and all force components. The script tests the reported differences against 10⁻⁷ Ha per cell and 10⁻⁸ Ha/bohr per force component. The reported SCF counts match within each pair.
- [paired.csv](paired.csv) gives per-stage times, residuals and errors for the four main CPU/GPU pairs. [controls.csv](controls.csv) records the one-V100 dispatch, grid-copy and byte-verification tests. [soc_gpu.csv](soc_gpu.csv) gives busy fractions and peak memory from samples during the completed SOC run. See [measurement details](../tools/README.md#interpreting-the-measurements).

## What the agent tested

| Minutes after CPU start | Observed milestone | Interpretation |
|---:|---|---|
| 50.83 | Last execution of the A/B/B/A grid-copy test finished | Same patched binary and input. The legacy path retains timing and error checks. |
| 55.03 | 42-atom GPU override run finished after the default run | An existing threshold sent a 798-dimensional problem to the CPU. The electronic solve accounted for about 99.8% of the time saved. |
| 62.89 | GEL finished the second GPU override run | The same crossover problem occurred on a public V/O/H input. |
| 123.10 | Four-V100 SOC calculation finished | Its CPU partner was still running. The energy and force comparison required the final reference output. |
| 154.27 | The official CPU calculation finished | All 47 complete executions now had recorded wall times. |

The milestones indicate program exits, not the instant a hypothesis was conceived or validated. Several resources ran simultaneously. Reducing the number of SCF iterations was never used to obtain these speedups. The CPU comparison uses a different machine and software stack. In the 366-atom SOC case, the completed run used a single GPU for the dense eigensolve and shared grid work across cards. A separate attempt to distribute the dense solve was slower in early iterations and was stopped. A negative result of this kind is included in the cloud cost.

## What the bill includes

[costs.csv](costs.csv) groups the recorded Bohrium job charges by purpose and terminal status. The CNY figure on each row is already the **group total**. Do not multiply it by count. Jobs can contain several single points. One failed batch contributed two separately completed runs before a later input failed. Setup jobs can contribute no calculations. Probes, failures and stopped trials are retained, including a zero-charge cancellation. The separate build sandbox is included once.

The metric is the incremental cost of cloud compute for this OpenMX 4 campaign. Upstream development, earlier experiments, model service charges, local machines and labor are unpriced here. There is no matched human-only experiment, so the data cannot estimate a human productivity multiplier or an AI cost advantage against such a control. Exact job identifiers, private coordinates, billing identifiers, and provider logs are omitted.

## How to challenge the result

On a new GPU, start with [the public GEL example](../tools/README.md#test-small-systems-first). Alternate default and forced dispatch in both orders on the same node, hold the MPI layout and input fixed, and check energy and forces before interpreting timings. Report the median and spread across repeats plus any CPU fallback. A different crossover on another GPU would help identify when the current threshold works.

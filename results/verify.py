"""Audit reduced paired timings, stopping checks, A/B controls and GPU samples."""
import csv
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def read(file):
    with (HERE / file).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def check_errors(r, suffix=''):
    de = float(r['abs_dE'+suffix+'_Ha'])
    df = float(r['max_abs_dF'+suffix+'_Ha_per_bohr'])
    check(0 <= de <= 1e-7 and 0 <= df <= 1e-8, 'energy/force mismatch')


def main():
    key = lambda x: (x['atoms'], x['soc'])
    top = {key(r): r for r in read('../benchmarks.csv')}
    detailed = read('paired.csv')
    check(len(detailed) == len(set(map(key, detailed))) == len(top) == 4, 'cases')
    for r in detailed:
        c = top[key(r)]
        check_errors(r)
        check(0 < int(r['cpu_steps']) == int(r['gpu_steps']) <= 200, 'steps')
        for side, col in [('cpu', 'cpu_64mpi_s'), ('gpu', 'gpu_4v100_s')]:
            seconds = float(r[side+'_s'])
            check(seconds > 0 and abs(seconds-float(c[col])) < .005, col)
            check(r[side+'_steps'] == c[side+'_scf_steps'], 'SCF history length')
            check(abs(float(r[side+'_deltaUele'])) < 1e-7, 'energy stop')
            check(float(r[side+'_pre_norm'])**2 < 1e-6, 'density stop')
            check(math.isfinite(float(r[side+'_post_norm'])), 'printed residual')
        speed = float(r['cpu_s']) / float(r['gpu_s'])
        print(f"{r['atoms']} atoms, SOC={r['soc']}: {speed:.3f}x")
        if r['soc'] == 'true':
            solve = float(r['cpu_Diagonalization_s']) - float(r['gpu_Diagonalization_s'])
            saved = float(r['cpu_s']) - float(r['gpu_s'])
            print(f'  Electronic solve: {solve:.2f} s saved ({solve/saved:.1%} of net savings)')

    controls = read('controls.csv')
    for r in controls:
        check_errors(r, '_vs_official')
    for case, order in [('42', ['baseline','bandgpu']),
                        ('GEL', ['fastband','block','fastband']),
                        ('miniSOC', ['legacy','block','block','legacy'])]:
        group = [r for r in controls if r['case'] == case and r['variant'] != 'verify']
        check([r['variant'] for r in group] == order, 'control labels')
        check(len({(r['ranks'], r['threads'], r['steps']) for r in group}) == 1, 'control layout')
        check(all(float(r['wall_s']) > 0 for r in group), 'control times')
        if case == 'miniSOC':
            for col in ['wall_s', 'merge_s']:
                avg = {m: mean(float(r[col]) for r in group if r['variant']==m)
                       for m in ('block', 'legacy')}
                print(f"  A/B/B/A {col}: {avg['legacy']:.4f} -> {avg['block']:.4f} s, "
                      f"{avg['legacy']/avg['block']:.3f}x")
        else:
            t = [float(r['wall_s']) for r in group]
            values = [t[0]/t[1]] if case == '42' else [t[1]/t[0], t[1]/t[2]]
            print(case, 'dispatch:', ', '.join(f'{v:.3f}x' for v in values))
    proof = [r for r in controls if r['variant']=='verify']
    check(len(proof) == 3 and all(int(r['checked_bytes']) == int(r['merge_bytes']) > 0
                                  for r in proof), 'fragment counts')
    print('Reported verified bytes:', sum(int(r['checked_bytes']) for r in proof))
    cards = read('soc_gpu.csv')
    check(sorted(int(r['gpu']) for r in cards) == [0,1,2,3], 'SOC GPU ids')
    check(all(0 <= float(r['gpu_busy_pct_mean']) <= 100 and int(r['samples']) > 0
              for r in cards), 'GPU samples')
    print('SOC GPU busy:', ', '.join(f"{float(r['gpu_busy_pct_mean']):.1f}%" for r in cards))


if __name__ == '__main__':
    main()

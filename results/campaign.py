"""Check the public OpenMX campaign tables and reproduce the timeline with Python 3."""
import argparse
import csv
from collections import Counter
from decimal import Decimal as D
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / (name + '.csv')).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(rows, costs):
    marks = {r['milestone']: r for r in rows if r['milestone']}
    ref, gpu = marks['SOC-CPU'], marks['SOC-GPU']
    require(len(rows) == len({r['run'] for r in rows}) == 47, 'run count')
    require(len(marks) == sum(bool(r['milestone']) for r in rows), 'milestone ids')
    official = {r['case']: r for r in rows if r['requested_path'] == 'official'}
    tests = [r for r in rows if r['requested_path'] != 'official']
    require(len(official) == 11 and len(tests) == 36, 'reference and test counts')
    require(D(ref['start_s']) == 0 and ref['requested_path'] == 'official', 'origin')
    for r in rows:
        duration = D(r['end_s']) - D(r['start_s'])
        require(duration > 0 and abs(duration - D(r['wall_s'])) <= D('0.001'), 'clock')
        if r is not ref:
            require(0 < D(r['start_s']) < D(r['end_s']) < D(ref['end_s']), 'overlap')
    for r in tests:
        require(r['steps'] == official[r['case']]['steps'], 'SCF counts')
        require(0 <= D(r['abs_dE_Ha']) <= D('1e-7'), 'energy')
        require(0 <= D(r['max_abs_dF_Ha_per_bohr']) <= D('1e-8'), 'force')
    for p in read('paired'):
        key = p['atoms'] + ('-SOC' if p['soc'] == 'true' else '')
        candidate = marks['SOC-GPU' if key == '366-SOC' else key + '-GPU']
        require(official[key]['wall_s'] == p['cpu_s'] and candidate['wall_s'] == p['gpu_s'], 'main timings')
        for k in ('abs_dE_Ha', 'max_abs_dF_Ha_per_bohr'):
            require(D(candidate[k]) == D(p[k]), 'main errors')
    for p in read('controls'):
        match = [r for r in tests if r['wall_s'] == p['wall_s']]
        require(len(match) == 1 and match[0]['steps'] == p['steps'], 'control timing')
        require(D(match[0]['abs_dE_Ha']) == D(p['abs_dE_vs_official_Ha']), 'control energy')
        require(D(match[0]['max_abs_dF_Ha_per_bohr']) == D(p['max_abs_dF_vs_official_Ha_per_bohr']), 'control forces')
    jobs = [r for r in costs if r['resource'] == 'job']
    states = Counter()
    for r in jobs:
        states[r['status']] += int(r['count'])
    require(states == {'Finished': 17, 'Failed': 4, 'Stopped': 3}, 'job counts')
    total = sum(D(r['CNY']) for r in costs)
    billed = sum(D(r['CNY']) for r in jobs)
    require(total == D('53.07') and billed == D('51.22'), 'campaign charges')
    print(f"{len(rows)-1} other runs inside {D(ref['wall_s'])/60:.2f} minutes.")
    print(f"{len(tests)} comparisons across {len({r['case'] for r in tests})} cases passed.")
    print(f"{sum(states.values())} jobs: CNY {billed}. Build sandbox: CNY {total-billed}. Total: CNY {total}.")
    print(f"SOC wall time ratio: {D(ref['wall_s'])/D(gpu['wall_s']):.3f}x.")
    for k in ('copy-A2', '42-on', 'GEL-on-2', 'SOC-GPU'):
        print(f"  {k} ended at +{D(marks[k]['end_s'])/60:.2f} min.")
    return marks


def timeline(rows, marks):
    """Draw the two SOC runs at true start offsets and count all other exits."""
    navy, teal, muted = '#102f41', '#007063', '#485f6e'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="432" viewBox="0 0 1120 432" role="img">',
           '<title>OpenMX DFT optimization during one CPU reference run</title>',
           '<desc>Overlapping runs. CPU 154.27 minutes. GPU 39.32 minutes, ending after 123.10 minutes. '
           'The staircase counts all 46 other completed calculations, including the GPU run.</desc>',
           '<rect width="1120" height="432" fill="#f6f9fa" rx="12"/>',
           '<g font-family="DejaVu Sans, Arial, sans-serif">']

    def text(x, y, s, size=16, color=navy, weight=400, anchor='start'):
        out.append(f'<text x="{x:.2f}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def rect(x, y, w, h, color):
        out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{color}"/>')

    ref, gpu = marks['SOC-CPU'], marks['SOC-GPU']
    end = float(ref['end_s'])
    x = lambda sec: 202 + 878 * float(sec) / end
    y = lambda n: 336 - 2.14 * n
    text(30, 40, 'What finished during one CPU reference run?', 26, navy, 700)
    text(1080, 39, 'OpenMX   /   366 atoms + SOC', 16, muted, 600, 'end')
    for m in [0, 30, 60, 90, 120, end / 60]:
        xp = x(m * 60)
        rect(xp, 78, 1, 261, '#d4dfe3')
        text(xp, 70, f'{m:g}' if m < 150 else f'{m:.1f}', 15, muted, 400, 'middle')
    text(30, 70, 'Elapsed minutes', 15, muted)
    for r, name, cy, color in [(ref, 'CPU / 64 MPI', 91, navy), (gpu, 'GPU / 4 V100s', 146, teal)]:
        left, right = x(r['start_s']), x(r['end_s'])
        rect(left, cy, right - left, 38, color)
        text(30, cy+25, name, 18, color, 700)
        text((left + right) / 2, cy+25, f"{float(r['wall_s'])/60:.2f} min", 18, 'white', 700, 'middle')
    text(x(gpu['start_s'])-10, 171, 'Start +83.8', 15, muted, 400, 'end')
    text(x(gpu['end_s'])+10, 171, 'End +123.1', 15, muted)
    text(30, 252, 'Other runs', 17, navy, 700)
    text(30, 275, 'completed', 17, navy, 700)
    text(30, 299, 'Cumulative', 15, muted)
    others = sorted((r for r in rows if r is not ref), key=lambda r: float(r['end_s']))
    steps = f'M202 {y(0)}'
    for i, r in enumerate(others, 1):
        steps += f" H{x(r['end_s']):.2f} V{y(i):.2f}"
    steps += ' H1080'
    out.append(f'<path d="{steps} V336 H202 Z" fill="#cbe9e4"/>')
    out.append(f'<path d="{steps}" fill="none" stroke="{teal}" stroke-width="3"/>')
    for count in [0, 20, 40]:
        text(190, y(count)+5, count, 14, muted, 400, 'end')
    text(1080, 224, f'{len(others)} completed', 18, teal, 700, 'end')
    rect(30, 355, 1050, 1, '#c2d3d9')
    for j, (label, caption) in enumerate([('copy-A2', 'I/O patch A/B/B/A'), ('42-on', '42-atom solver test'),
                                           ('GEL-on-2', 'Second material'), ('SOC-GPU', 'Full GPU SOC run')]):
        text(30 + 266*j, 384, f"+{float(marks[label]['end_s'])/60:.1f} min", 18, teal, 700)
        text(30 + 266*j, 411, caption, 16)
    return '\n'.join(out + ['</g>', '</svg>', ''])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--svg', type=Path, help='Write a fresh SVG to this path')
    options = parser.parse_args()
    runs = read('campaign')
    markers = audit(runs, read('costs'))
    if options.svg:
        with options.svg.open('x', encoding='utf-8', newline='\n') as f:
            f.write(timeline(runs, markers))

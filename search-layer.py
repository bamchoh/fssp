"""Try every combination of alternative rules in a layer-rule template and score each by full sweeps.

Usage:
  python search-layer.py TEMPLATE.lay.txt [--rule balzer.rul.txt] [--sweeps 1:20,2:16] [--top 10]
                                          [--write BEST.lay.txt] [--jobs 8]

Template syntax: an ordinary layer-rule file in which some lines start with "?GROUP.OPTION ".
For every GROUP exactly one OPTION is chosen; the lines of the chosen option are kept (without
the prefix) and the lines of the other options are dropped. An option may consist of several
lines (same GROUP.OPTION prefix) or of the single line "?GROUP.OPTION -" (choose nothing).

Score of a combination: for each sweep "p:nmax" the simulator runs every layout with p faulty
segments (--layer-a2p) and a layout counts as a success when all intact cells fire together at
exactly 2n-2+p (--target a3, default) or 2n-2 (--target opt). Combinations the parser rejects
(for example a rule breaking neighbourhood radius 1) score -1.
"""
import argparse, itertools, os, re, subprocess, sys, tempfile, csv, collections
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument('template')
ap.add_argument('--rule', default='balzer.rul.txt')
ap.add_argument('--sweeps', default='1:20,2:16')
ap.add_argument('--target', choices=['a3', 'opt'], default='a3')
ap.add_argument('--top', type=int, default=10)
ap.add_argument('--write')
ap.add_argument('--jobs', type=int, default=4)
ap.add_argument('--exe', default=os.path.join('rust', 'target', 'release', 'fssp.exe'))
a = ap.parse_args()

lines = open(a.template, encoding='utf-8').read().splitlines()
groups = collections.OrderedDict()          # group -> ordered list of options
for ln in lines:
    m = re.match(r'\?([\w-]+)\.([\w-]+)\s', ln)
    if m:
        groups.setdefault(m.group(1), [])
        if m.group(2) not in groups[m.group(1)]:
            groups[m.group(1)].append(m.group(2))

def render(choice):
    out = []
    for ln in lines:
        m = re.match(r'\?([\w-]+)\.([\w-]+)\s(.*)', ln)
        if not m:
            out.append(ln)
        elif choice[m.group(1)] == m.group(2) and m.group(3).strip() != '-':
            out.append(m.group(3))
    return '\n'.join(out) + '\n'

sweeps = [tuple(map(int, s.split(':'))) for s in a.sweeps.split(',')]
tmp = tempfile.mkdtemp(prefix='laysearch-')

def score(idx_choice):
    idx, choice = idx_choice
    path = os.path.join(tmp, f'c{idx}.lay.txt')
    open(path, 'w', encoding='utf-8').write(render(choice))
    total, ok_all, detail = 0, 0, []
    for p, nmax in sweeps:
        out = os.path.join(tmp, f'c{idx}-p{p}.csv')
        r = subprocess.run([a.exe, '-r', a.rule, '--layer', '--lrule', path, '--layer-a2p', f'{p},{nmax},{out}'],
                           capture_output=True, text=True)
        if not os.path.exists(out):
            return (-1, choice, (r.stdout + r.stderr).strip().splitlines()[-1:] )
        ok = n_lay = 0
        for row in csv.DictReader(open(out)):
            n = int(row['n']); n_lay += 1
            want = 2 * n - 2 + (p if a.target == 'a3' else 0)
            mm = re.search(r't=(\d+)', row['result'])
            if row['result'].startswith('ok') and a.target == 'opt':
                ok += 1
            elif mm and int(mm.group(1)) == want and not row['result'].startswith(('partial', 'NOT', 'none')) \
                    and 'partial' not in row['result']:
                ok += 1
        os.remove(out)
        total += n_lay; ok_all += ok; detail.append(f'p={p}:{ok}/{n_lay}')
    os.remove(path)
    return (ok_all, choice, detail)

names = list(groups)
combos = [dict(zip(names, opts)) for opts in itertools.product(*(groups[g] for g in names))]
print(f'{len(names)} groups, {len(combos)} combinations', file=sys.stderr)
with ThreadPoolExecutor(a.jobs) as ex:
    results = list(ex.map(score, enumerate(combos)))
results.sort(key=lambda r: -r[0])
for s, choice, detail in results[:a.top]:
    print(s, ' '.join(f'{g}={o}' for g, o in choice.items()), ' '.join(map(str, detail)))
if a.write and results and results[0][0] >= 0:
    open(a.write, 'w', encoding='utf-8').write(render(results[0][1]))
    print('best written to', a.write, file=sys.stderr)

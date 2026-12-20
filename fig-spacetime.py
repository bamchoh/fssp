"""Draw a space-time diagram (SVG) for the paper from the simulator's --json output.

Usage: python fig-spacetime.py run.json out.svg [--cell 12] [--title TEXT]

Time runs downward, cells run to the right.
Cell shading: quiescent white, active light gray, frozen pale yellow, firing black, faulty hatched gray.
Layer signals are drawn as trajectories by lane:
  R lane (right-moving 1/1) blue, L lane (left-moving 1/1) orange, T lane (1/3) aqua.
"""
import json, sys, argparse

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--cell', type=float, default=12)
ap.add_argument('--title', default='')
a = ap.parse_args()

d = json.load(open(a.src, encoding='utf-8'))
rows, mask, frozen, layer = d['rows'], d['mask'], d['frozen'], d['layer']
kinds = [s['k'] for s in d['states']]
n, T = len(mask), len(rows)
fire_t = d['meta'].get('t')
if d['meta'].get('synced') and fire_t is not None:
    T = min(T, fire_t + 1)

C = a.cell
LM, TM = 34, 30 + (18 if a.title else 0)          # left margin for time labels, top margin
LEG = 26
W, H = LM + n * C + 10, TM + T * C + LEG + 14
BLUE, ORANGE, AQUA = '#257de0', '#f47230', '#00b894'

o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
     f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Helvetica, Arial, sans-serif" font-size="10">',
     '<defs><pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
     '<rect width="4" height="4" fill="#b5b5b5"/><line x1="0" y1="0" x2="0" y2="4" stroke="#7d7d7d" stroke-width="1.6"/></pattern></defs>',
     f'<rect width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>']
if a.title:
    o.append(f'<text x="{LM}" y="14" font-size="12" fill="#191919">{a.title}</text>')

X = lambda x: LM + x * C
Y = lambda t: TM + t * C

for t in range(T):
    for x in range(n):
        if mask[x]:
            fill = 'url(#hatch)'
        else:
            k = kinds[rows[t][x]]
            if k == 'firing':
                fill = '#191919'
            elif frozen[t][x]:
                fill = '#f6df8c'
            elif k == 'soldier':
                fill = '#ffffff'
            else:
                fill = '#e3e3e3'
        o.append(f'<rect x="{X(x):.1f}" y="{Y(t):.1f}" width="{C:.1f}" height="{C:.1f}" fill="{fill}"/>')

# thin cell grid
o.append(f'<g stroke="#ffffff" stroke-width="0.5">')
for x in range(n + 1):
    o.append(f'<line x1="{X(x):.1f}" y1="{Y(0):.1f}" x2="{X(x):.1f}" y2="{Y(T):.1f}"/>')
o.append('</g>')

# signal trajectories
def toks(t, x):
    if 0 <= t < len(layer) and 0 <= x < n:
        return set(s for s in layer[t][x].split(',') if s)
    return set()

segs = {BLUE: [], ORANGE: [], AQUA: []}
for t in range(T - 1):
    for x in range(n):
        here, nxt_r, nxt_l = toks(t, x), toks(t + 1, x + 1), toks(t + 1, x - 1)
        # R and L lanes: connect to any signal of the same lane one cell on (names may change
        # at a reflection or a meeting); a signal held in place connects straight down.
        for s in here:
            if s.endswith('>'):
                if any(u.endswith('>') for u in nxt_r): segs[BLUE].append((t, x, t + 1, x + 1))
                elif s in toks(t + 1, x): segs[BLUE].append((t, x, t + 1, x))
            elif s.startswith('<'):
                if any(u.startswith('<') for u in nxt_l): segs[ORANGE].append((t, x, t + 1, x - 1))
                elif s in toks(t + 1, x): segs[ORANGE].append((t, x, t + 1, x))
            elif s.startswith('~'):
                nxt = f'~{(int(s[1:]) + 1) % 3}'
                if nxt in toks(t + 1, x): segs[AQUA].append((t, x, t + 1, x))
                elif nxt in nxt_r: segs[AQUA].append((t, x, t + 1, x + 1))
segs = {k: sorted(set(v)) for k, v in segs.items()}
c = lambda v: v + 0.5
for col, ss in segs.items():
    o.append(f'<g stroke="{col}" stroke-width="2" stroke-linecap="round">')
    for t0, x0, t1, x1 in ss:
        o.append(f'<line x1="{X(c(x0)):.1f}" y1="{Y(c(t0)):.1f}" x2="{X(c(x1)):.1f}" y2="{Y(c(t1)):.1f}"/>')
    o.append('</g>')

# axes labels
o.append(f'<text x="{LM - 6}" y="{TM - 6}" text-anchor="end" fill="#666666">t</text>')
for t in range(0, T, 5):
    o.append(f'<text x="{LM - 6}" y="{Y(t) + C * 0.8:.1f}" text-anchor="end" fill="#666666">{t}</text>')
for x in range(0, n, 5):
    o.append(f'<text x="{X(x) + C / 2:.1f}" y="{TM - 6}" text-anchor="middle" fill="#666666">{x + 1}</text>')

# legend
ly = TM + T * C + 18
items = [('line', BLUE, '右行き 1/1'), ('line', ORANGE, '左行き 1/1'), ('line', AQUA, '1/3'),
         ('box', '#f6df8c', '凍結'), ('box', '#191919', '発火'), ('box', 'url(#hatch)', '故障')]
lx = LM
for kind, col, label in items:
    if kind == 'line':
        o.append(f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 16}" y2="{ly - 4}" stroke="{col}" stroke-width="2"/>')
    else:
        o.append(f'<rect x="{lx + 2}" y="{ly - 10}" width="12" height="12" fill="{col}" stroke="#999" stroke-width="0.5"/>')
    o.append(f'<text x="{lx + 20}" y="{ly}" fill="#191919">{label}</text>')
    lx += 30 + 11 * len(label)

o.append('</svg>')
open(a.dst, 'w', encoding='utf-8').write('\n'.join(o))
print(f'{a.dst}: n={n} steps={T}')

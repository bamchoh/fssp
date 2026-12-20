"""Draw a schematic signal diagram (SVG), in the style of Umeo's time-space figures,
from the simulator's --json output.

Usage: python fig-signals.py run.json out.svg [--cx 16] [--ct 9] [--hide a,b] [--title TEXT]

No cell grid is drawn. Time runs downward, cells run to the right.
Each layer signal is followed from step to step and drawn as one continuous line,
labelled with its name. Frozen cells are shaded, the freezing and thawing waves are
drawn as the edges of the shading, faulty segments are hatched bands, and the firing
time is a thick black line across the intact cells.
"""
import json, argparse

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--cx', type=float, default=16, help='width of one cell')
ap.add_argument('--ct', type=float, default=9, help='height of one step')
ap.add_argument('--hide', default='', help='comma-separated signal names not to draw')
ap.add_argument('--title', default='')
ap.add_argument('--win', default='', help='x0,x1,t0,t1: draw only cells x0..x1 (1-based) and steps t0..t1')
a = ap.parse_args()
hide = set(s for s in a.hide.split(',') if s)

d = json.load(open(a.src, encoding='utf-8'))
rows, mask, frozen, layer = d['rows'], d['mask'], d['frozen'], d['layer']
kinds = [s['k'] for s in d['states']]
XO = TO = 0
if a.win:
    x0, x1, t0, t1 = map(int, a.win.split(','))
    XO, TO = x0 - 1, t0
    rows = [r[x0 - 1:x1] for r in rows[t0:t1 + 1]]
    frozen = [r[x0 - 1:x1] for r in frozen[t0:t1 + 1]]
    layer = [r[x0 - 1:x1] for r in layer[t0:t1 + 1]]
    mask = mask[x0 - 1:x1]
n, T = len(mask), len(rows)
fire_t = d['meta'].get('t')

BLUE, ORANGE, AQUA, PURPLE, PINK = '#257de0', '#f47230', '#00a383', '#8a5cc2', '#d6336c'

# Names shown in the figure. Reflected and returning copies keep the name of the signal
# they come from, as in the paper's figures.
SHOW = {'aR': 'a', 'bR': 'b', 'rhoR': 'rho', 'Qx': 'Q'}
# Signals that only carry bookkeeping and would clutter the figure.
SKIP = {'frz'}

def family(tok):
    """(name, kind) of a layer token, or None. kind: R, L, T (1/3 right), Y (1/5 left), V (1/3 left)."""
    if tok.endswith('>'):
        return tok[:-1], 'R'
    if tok.startswith('<'):
        return tok[1:], 'L'
    if tok.startswith('~'):
        return 'T', 'T'
    if tok.startswith('!y') and tok[2:].isdigit():
        return 'y', 'Y'
    if tok.startswith('!v') and tok[2:].isdigit():
        return 'V', 'V'
    if tok.startswith('!w') and tok[2:].isdigit():
        return 'w', 'W'
    return None

pts = {}   # (name, kind) -> {t: set(x)}
for t in range(T):
    for x in range(n):
        for tok in layer[t][x].split(','):
            f = family(tok) if tok else None
            if not f or f[0] in SKIP:
                continue
            pts.setdefault(f, {}).setdefault(t, set()).add(x)

STEPS = {'R': (1, 0), 'L': (-1, 0), 'T': (0, 1), 'Y': (0, -1), 'V': (0, -1), 'W': (0, 1)}

# Follow each signal: a point links to the same signal one step later, one cell on in its
# direction, or held in place.
tracks = []
for (name, kind), byt in pts.items():
    used = set()
    for t0 in sorted(byt):
        for x0 in sorted(byt[t0]):
            if (t0, x0) in used:
                continue
            line = [(t0, x0)]; used.add((t0, x0))
            t, x = t0, x0
            while True:
                nxt = None
                for dx in STEPS[kind]:
                    if x + dx in byt.get(t + 1, ()) and (t + 1, x + dx) not in used:
                        nxt = (t + 1, x + dx); break
                if not nxt:
                    break
                line.append(nxt); used.add(nxt); t, x = nxt
            tracks.append((name, kind, line))

def simplify(line):
    out = [line[0]]
    for i in range(1, len(line) - 1):
        (t0, x0), (t1, x1), (t2, x2) = out[-1], line[i], line[i + 1]
        if (x1 - x0) * (t2 - t1) != (x2 - x1) * (t1 - t0):
            out.append(line[i])
    if len(line) > 1:
        out.append(line[-1])
    return out

CX, CT = a.cx, a.ct
LM, TM = 40, 34 + (18 if a.title else 0)
LEG = 56
W, H = max(LM + n * CX + 20, 470), TM + T * CT + LEG + 16
X = lambda x: LM + x * CX
Y = lambda t: TM + t * CT

o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
     f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Helvetica, Arial, sans-serif" font-size="11">',
     '<defs><pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
     '<rect width="5" height="5" fill="#e4e4e4"/><line x1="0" y1="0" x2="0" y2="5" stroke="#a8a8a8" stroke-width="1.4"/></pattern></defs>',
     f'<rect width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>']
if a.title:
    o.append(f'<text x="{LM}" y="16" font-size="13" fill="#191919">{a.title}</text>')

# faulty segments as bands
x = 0
while x < n:
    if mask[x]:
        x1 = x
        while x1 < n and mask[x1]:
            x1 += 1
        o.append(f'<rect x="{X(x):.1f}" y="{Y(0):.1f}" width="{(x1 - x) * CX:.1f}" height="{T * CT:.1f}" fill="url(#hatch)"/>')
        x = x1
    else:
        x += 1

# frozen periods: shading, plus the freezing and thawing waves as its upper and lower edges
fz_top, fz_bot = [], []
for x in range(n):
    if mask[x]:
        continue
    t = 0
    while t < T:
        if frozen[t][x]:
            t1 = t
            while t1 < T and frozen[t1][x]:
                t1 += 1
            o.append(f'<rect x="{X(x):.1f}" y="{Y(t):.1f}" width="{CX:.1f}" height="{(t1 - t) * CT:.1f}" fill="#f8e7a6"/>')
            fz_top.append((x, t)); fz_bot.append((x, t1))
            t = t1
        else:
            t += 1

def wave(points, col, dash=''):
    # join the per-cell edges of neighbouring cells into lines
    pset = sorted(points)
    for i, (x0, t0) in enumerate(pset):
        for x1, t1 in pset[i + 1:]:
            if x1 == x0 + 1 and abs(t1 - t0) <= 1:
                o.append(f'<line x1="{X(x0 + .5):.1f}" y1="{Y(t0):.1f}" x2="{X(x1 + .5):.1f}" y2="{Y(t1):.1f}" '
                         f'stroke="{col}" stroke-width="1.6"{dash}/>')
            if x1 > x0 + 1:
                break
wave(fz_top, '#c99a00')
wave(fz_bot, '#c99a00', ' stroke-dasharray="4 2"')

# array outline and the firing line
o.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(n):.1f}" y2="{Y(0):.1f}" stroke="#191919" stroke-width="1"/>')
for xx in (0, n):
    o.append(f'<line x1="{X(xx):.1f}" y1="{Y(0):.1f}" x2="{X(xx):.1f}" y2="{Y(T):.1f}" stroke="#191919" stroke-width="1"/>')
fired = [x for x in range(n) if not mask[x] and kinds[rows[T - 1][x]] == 'firing']
for x in fired:
    o.append(f'<line x1="{X(x):.1f}" y1="{Y(T - .5):.1f}" x2="{X(x + 1):.1f}" y2="{Y(T - .5):.1f}" stroke="#191919" stroke-width="4"/>')

# signals
COL = {'R': BLUE, 'L': ORANGE, 'T': AQUA, 'Y': PURPLE, 'V': AQUA, 'W': PINK}
labels = []
for name, kind, line in tracks:
    shown = SHOW.get(name, name)
    if shown in hide or name in hide:
        continue
    if len(line) < 2:
        continue
    pl = simplify(line)
    ptxt = ' '.join(f'{X(x + .5):.1f},{Y(t + .5):.1f}' for t, x in pl)
    dash = ' stroke-dasharray="5 3"' if kind in ('T', 'Y', 'V', 'W') else ''
    o.append(f'<polyline points="{ptxt}" fill="none" stroke="{COL[kind]}" stroke-width="1.8" '
             f'stroke-linejoin="round" stroke-linecap="round"{dash}/>')
    if len(line) >= (2 if a.win else 3):
        t, x = line[min(len(line) - 1, max(1, len(line) // 3))]
        labels.append((X(x + .5), Y(t + .5), shown, COL[kind], kind))

# delay marks (mk1, mk3): a diamond where each first appears
seen = set()
for t in range(T):
    for x in range(n):
        for tok in layer[t][x].split(','):
            if tok in ('!mk1', '!mk3') and x not in seen:
                seen.add(x)
                cx, cy = X(x + .5), Y(t + .5)
                o.append(f'<path d="M{cx:.1f},{cy - 6:.1f} L{cx + 6:.1f},{cy:.1f} L{cx:.1f},{cy + 6:.1f} L{cx - 6:.1f},{cy:.1f} Z" fill="#191919"/>')
                labels.append((cx - 3, cy, '印', '#191919', 'L'))

# labels last, with a white halo so they stay readable over lines
for lx, ly, s, col, kind in labels:
    dx = 5 if kind in ('R', 'T', 'W') else -5
    anchor = 'start' if dx > 0 else 'end'
    o.append(f'<text x="{lx + dx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}" fill="{col}" font-style="italic" '
             f'stroke="#ffffff" stroke-width="3" paint-order="stroke">{s}</text>')

# axes
o.append(f'<text x="{LM - 8}" y="{TM - 8}" text-anchor="end" fill="#666666">t</text>')
for t in range(0, T, 5 if not a.win else 2):
    o.append(f'<text x="{LM - 8}" y="{Y(t + .5) + 4:.1f}" text-anchor="end" fill="#666666">{t + TO}</text>')
for x in range(0, n, 5 if not a.win else 1):
    o.append(f'<text x="{X(x + .5):.1f}" y="{TM - 8}" text-anchor="middle" fill="#666666">{x + 1 + XO}</text>')

# legend
ly = TM + T * CT + 24
items = [('line', BLUE, '', '右行き 1/1'), ('line', ORANGE, '', '左行き 1/1'),
         ('line', AQUA, ' stroke-dasharray="5 3"', '1/3'), ('line', PURPLE, ' stroke-dasharray="5 3"', '1/5'), ('line', PINK, ' stroke-dasharray="5 3"', '右行き 1/3 (w)'),
         ('box', '#f8e7a6', '', '凍結'), ('line', '#c99a00', '', '凍結の波'),
         ('line', '#c99a00', ' stroke-dasharray="4 2"', '解凍の波'), ('box', 'url(#hatch)', '', '故障'),
         ('fire', '#191919', '', '発火')]
lx = LM
for kind, col, dash, label in items:
    if lx + 34 + 11 * len(label) > W - 10:
        lx, ly = LM, ly + 20
    if kind == 'line':
        o.append(f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 18}" y2="{ly - 4}" stroke="{col}" stroke-width="2"{dash}/>')
    elif kind == 'fire':
        o.append(f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 18}" y2="{ly - 4}" stroke="{col}" stroke-width="4"/>')
    else:
        o.append(f'<rect x="{lx + 3}" y="{ly - 10}" width="12" height="12" fill="{col}" stroke="#999" stroke-width="0.5"/>')
    o.append(f'<text x="{lx + 22}" y="{ly}" fill="#191919">{label}</text>')
    lx += 34 + 11 * len(label)

o.append('</svg>')
open(a.dst, 'w', encoding='utf-8').write('\n'.join(o))
print(f'{a.dst}: n={n} steps={T} tracks={len(tracks)}')

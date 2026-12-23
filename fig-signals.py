"""Draw a schematic signal diagram (SVG), in the style of Umeo's time-space figures,
from the simulator's --json output.

Usage: python fig-signals.py run.json out.svg [--cx 16] [--ct 9] [--hide a,b] [--title TEXT] [--colours] [--win x0,x1,t0,t1] [--cells]

No cell grid is drawn. Time runs downward, cells run to the right.
Each layer signal is followed from step to step and drawn as one line, labelled with its
name. The signals slower than 1/1 move by holding and stepping; they are drawn as the
straight line between their ends, which stays within one cell of the actual movement
(--cells draws the actual movement, over a faint grid). A line starts where the signal
that caused it ended; an open circle marks such a reflection or meeting, and a dot marks
a 1/1 signal held in place on its way. Frozen cells are shaded, the freezing and thawing
waves are the edges of the shading, faulty segments are hatched bands, and the firing
time is a thick black line across the intact cells.
"""
import json, argparse, re

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--cx', type=float, default=16, help='width of one cell')
ap.add_argument('--ct', type=float, default=9, help='height of one step')
ap.add_argument('--hide', default='', help='comma-separated signal names not to draw')
ap.add_argument('--title', default='')
ap.add_argument('--colours', action='store_true', help='keep the colour digit of the round-trip pairs (a1, bR2, ...)')
ap.add_argument('--win', default='', help='x0,x1,t0,t1: draw only cells x0..x1 (1-based) and steps t0..t1')
ap.add_argument('--cells', action='store_true', help='draw the actual cell-by-cell movement over a faint grid (for enlargements)')
a = ap.parse_args()
hide = set(s for s in a.hide.split(',') if s)

d = json.load(open(a.src, encoding='utf-8'))
rows, mask, frozen, layer = d['rows'], d['mask'], d['frozen'], d['layer']
kinds = [s['k'] for s in d['states']]
all_mask, all_frozen = mask, frozen      # the frozen shading is found on the whole run, then clipped to --win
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

# Names shown in the figure are the names in the rule file (aR is the returning a, and so on).
SHOW = {}
# Signals that only carry bookkeeping and would clutter the figure.
SKIP = {'frz', 'bb', 'q'}

def family(tok):
    """(name, kind) of a layer token, or None. kind: R, L, T (1/3 right), Y (1/5 left), V (1/3 left)."""
    if tok.endswith('>'):
        nm = tok[:-1]
        if re.fullmatch(r'z\d', nm):      # the folded 1/5 signal: held 4 steps, then one cell right
            return 'z', 'Z'
        if re.fullmatch(r'bb\d?', nm):
            return 'bb', 'R'
        if re.fullmatch(r'[ab]\d', nm) and not a.colours:
            nm = nm[0]
        return nm, 'R'
    if tok.startswith('<'):
        nm = tok[1:]
        if re.fullmatch(r'q\d', nm):
            return 'q', 'L'
        if re.fullmatch(r'[ab]R\d', nm) and not a.colours:
            nm = nm[:2]
        return nm, 'L'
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

STEPS = {'R': (1, 0), 'L': (-1, 0), 'T': (0, 1), 'Y': (0, -1), 'V': (0, -1), 'W': (0, 1), 'Z': (0, 1)}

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

def corners(line):
    """the points where a path changes direction, with its two ends"""
    out = [line[0]]
    for i in range(1, len(line) - 1):
        (t0, x0), (t1, x1), (t2, x2) = line[i - 1], line[i], line[i + 1]
        if x1 - x0 != x2 - x1:
            out.append(line[i])
    return out + line[-1:] if len(line) > 1 else out

def chord(line):
    """Straight segments for a signal slower than 1/1. A periodic signal stays within one cell of the
    straight line between its ends, so only a real change of speed or a longer hold adds a corner."""
    (t0, x0), (t1, x1) = line[0], line[-1]
    if len(line) < 3:
        return list(line)
    dev = [abs(x - (x0 + (x1 - x0) * (t - t0) / (t1 - t0))) for t, x in line]
    k = max(range(len(line)), key=dev.__getitem__)
    if dev[k] < 1:
        return [line[0], line[-1]]
    return chord(line[:k + 1])[:-1] + chord(line[k:])

SLOW = ('T', 'Y', 'V', 'W', 'Z')
def path(kind, line):
    return chord(line) if kind in SLOW and not a.cells else corners(line)

tracks = [k for k in tracks if k[0] not in hide and SHOW.get(k[0], k[0]) not in hide]

# A signal that is born where another one ended (a reflection or a meeting) starts one step later, up to
# one cell away. Start its line at that end, so that the lines join.
def cut(p):
    """is this point on a side of --win where the run goes on? A line that starts or ends there is only cut off"""
    t, x = p
    return (x == 0 and XO > 0 or x == n - 1 and XO + n < len(all_mask)
            or t == 0 and TO > 0 or t == T - 1 and TO + T < len(all_frozen))

ends = {}          # end point -> kinds of the signals that end there
for _, kind, line in tracks:
    if len(line) > 1 and not cut(line[-1]):
        ends.setdefault(line[-1], []).append(kind)
turns = set()      # the reflections and meetings; a signal that only changes its name is not one
if not a.cells:
    for i, (name, kind, line) in enumerate(tracks):
        t, x = line[0]
        back = {'R': -1, 'L': 1}.get(kind, 0)
        for p in ((t, x), (t - 1, x + back), (t - 1, x)):
            if p in ends and len(line) > 1 and not cut(line[0]):
                tracks[i] = (name, kind, line if p == line[0] else [p] + line)
                if len(ends[p]) > 1 or ends[p] != [kind]:
                    turns.add(p)
                break

CX, CT = a.cx, a.ct
LM, TM = 46, 40 + (18 if a.title else 0)
LEG = 56
W, H = max(LM + n * CX + 40, 360), TM + T * CT + LEG + 16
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

# frozen periods: one polygon per interval, whose upper and lower edges are the freezing and thawing waves
fz_top = []
waves = []
o.append(f'<clipPath id="plot"><rect x="{X(0):.1f}" y="{Y(0):.1f}" width="{n * CX:.1f}" height="{T * CT:.1f}"/></clipPath>')
o.append('<g clip-path="url(#plot)">')
runs = {}          # cell -> [(first frozen step, first step after)]
for x in range(len(all_mask)):
    t = 0
    while t < len(all_frozen) and not all_mask[x]:
        if all_frozen[t][x]:
            t1 = t
            while t1 < len(all_frozen) and all_frozen[t1][x]:
                t1 += 1
            runs.setdefault(x, []).append((t, t1)); t = t1
        else:
            t += 1
def edge(pts):
    """corner points of an edge through the cell centres, carried on to the outer sides of the end cells"""
    slope = lambda p, q: (q[1] - p[1]) if abs(q[0] - p[0]) == 1 else 0
    c = [(x + .5, t + .5) for x, t in pts]
    sl = slope(pts[0], pts[1]) if len(pts) > 1 else 0
    sr = slope(pts[-2], pts[-1]) if len(pts) > 1 else 0
    c = [(c[0][0] - .5, c[0][1] - sl / 2)] + c + [(c[-1][0] + .5, c[-1][1] + sr / 2)]
    return [p for i, p in enumerate(c) if i in (0, len(c) - 1)
            or abs((p[0] - c[i-1][0]) * (c[i+1][1] - p[1]) - (c[i+1][0] - p[0]) * (p[1] - c[i-1][1])) > 1e-9]
left = {x: list(r) for x, r in runs.items()}
for x0 in range(len(all_mask)):
    while left.get(x0):
        cur = left[x0].pop(0); group = [(x0, *cur)]
        x = x0 + 1
        while True:
            nx = next((r for r in left.get(x, ()) if abs(r[0] - cur[0]) <= 1 and abs(r[1] - cur[1]) <= 1), None)
            if not nx:
                break
            left[x].remove(nx); group.append((x, *nx)); cur = nx; x += 1
        top, bot = edge([(x, t) for x, t, _ in group]), edge([(x, t) for x, _, t in group])
        fz_top.append(group)
        fmt = lambda ps: ' '.join(f'{X(x - XO):.1f},{TM + (min(t, len(all_frozen) - .5) - TO) * CT:.1f}' for x, t in ps)
        o.append(f'<polygon points="{fmt(top + bot[::-1])}" fill="#fbf0c4"/>')
        waves.append((fmt(top), ''))
        if min(t for _, _, t in group) < len(all_frozen):      # not for cells still frozen when the run ends
            waves.append((fmt(bot), ' stroke-dasharray="4 2"'))
for ps, dash in waves:
    o.append(f'<polyline points="{ps}" fill="none" stroke="#c99a00" stroke-width="1.4"{dash}/>')
o.append('</g>')

if a.cells:
    for x in range(n + 1):
        o.append(f'<line x1="{X(x):.1f}" y1="{Y(0):.1f}" x2="{X(x):.1f}" y2="{Y(T):.1f}" stroke="#dddddd" stroke-width="0.6"/>')
    for t in range(T + 1):
        o.append(f'<line x1="{X(0):.1f}" y1="{Y(t):.1f}" x2="{X(n):.1f}" y2="{Y(t):.1f}" stroke="#dddddd" stroke-width="0.6"/>')

# array outline and the firing line
o.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(n):.1f}" y2="{Y(0):.1f}" stroke="#191919" stroke-width="1"/>')
for xx in (0, n):
    o.append(f'<line x1="{X(xx):.1f}" y1="{Y(0):.1f}" x2="{X(xx):.1f}" y2="{Y(T):.1f}" stroke="#191919" stroke-width="1"/>')
fired = [x for x in range(n) if not mask[x] and kinds[rows[T - 1][x]] == 'firing']
for x in fired:
    o.append(f'<line x1="{X(x):.1f}" y1="{Y(T - .5):.1f}" x2="{X(x + 1):.1f}" y2="{Y(T - .5):.1f}" stroke="#191919" stroke-width="4"/>')

# signals
COL = {'R': BLUE, 'L': ORANGE, 'T': AQUA, 'Y': PURPLE, 'V': AQUA, 'W': PINK, 'Z': PURPLE}
labels = []
drawn = []         # every signal segment, for keeping the labels clear of them
holds = set()
used_kinds = set()
for name, kind, line in tracks:
    shown = SHOW.get(name, name)
    if shown in hide or name in hide:
        continue
    if len(line) < 2:
        continue
    pl = path(kind, line)
    if kind in ('R', 'L'):
        holds.update(((t0 + t1) / 2, x0) for (t0, x0), (t1, x1) in zip(pl[1:-1], pl[2:-1]) if x0 == x1)
    ptxt = ' '.join(f'{X(x + .5):.1f},{Y(t + .5):.1f}' for t, x in pl)
    used_kinds.add(kind)
    drawn += [(X(p[1] + .5), Y(p[0] + .5), X(q[1] + .5), Y(q[0] + .5)) for p, q in zip(pl, pl[1:])]
    o.append(f'<polyline points="{ptxt}" fill="none" stroke="{COL[kind]}" stroke-width="1.8" '
             f'stroke-linejoin="round" stroke-linecap="round"/>')
    if len(line) >= (2 if a.win else 3):
        # candidate label points along the line; the first one clear of the labels placed so far is used
        cands = [line[min(len(line) - 1, max(1, int(len(line) * f)))] for f in (1 / 3, 1 / 2, 2 / 3, .42, .58, 1 / 4, 3 / 4, 1 / 6, 5 / 6, 1 / 10, 9 / 10)]
        def on(t):                      # the point of the drawn line at step t
            for (t0, x0), (t1, x1) in zip(pl, pl[1:]):
                if t0 <= t <= t1:
                    return X(x0 + (x1 - x0) * (t - t0) / (t1 - t0) + .5), Y(t + .5)
        labels.append(([on(t) for t, _ in cands], shown, COL[kind], kind))

# a 1/1 signal held in place on its way: a small dot. A meeting or reflection: a small open circle.
for t, x in sorted(holds):
    o.append(f'<circle cx="{X(x + .5):.1f}" cy="{Y(t + .5):.1f}" r="2.2" fill="#191919"/>')
for t, x in sorted(turns):
    o.append(f'<circle cx="{X(x + .5):.1f}" cy="{Y(t + .5):.1f}" r="2.6" fill="#ffffff" stroke="#191919" stroke-width="1"/>')

# delay marks (mk1, mk3, and the folded mkr1, mkr3): a diamond where each first appears
seen = set()
has_mark = False
placed_marks = []
for t in range(T):
    for x in range(n):
        for tok in layer[t][x].split(','):
            if tok in ('!mk1', '!mk3', '!mkr1', '!mkr3') and x not in seen:
                seen.add(x)
                cx, cy = X(x + .5), Y(t + .5)
                o.append(f'<path d="M{cx:.1f},{cy - 6:.1f} L{cx + 6:.1f},{cy:.1f} L{cx:.1f},{cy + 6:.1f} L{cx - 6:.1f},{cy:.1f} Z" fill="#191919"/>')
                placed_marks.append((cx - 6, cy - 6, 12, 12)); labels.insert(0, ([(cx - 3, cy)], '印', '#191919', 'L'))
                has_mark = True

# labels last, with a white halo. Each goes to the place, on either side of its line, that is clear of the
# other labels and the marks and crosses the fewest lines.
placed = [(X(x + .5) - 4, Y(t + .5) - 4, 8, 8) for t, x in holds | turns] + placed_marks
def crosses(b, seg):
    x0, y0, x1, y1 = seg
    lo, hi = 0.0, 1.0
    for p, d_, m, M in ((x0, x1 - x0, b[0], b[0] + b[2]), (y0, y1 - y0, b[1], b[1] + b[3])):
        if abs(d_) < 1e-9:
            if not m < p < M:
                return False
        else:
            u, v = sorted(((m - p) / d_, (M - p) / d_))
            lo, hi = max(lo, u), min(hi, v)
    return lo < hi
for cands, s, col, kind in labels:
    wd = 6.5 * len(s) + 2
    # the clear sides of a line falling to the right are upper right and lower left; of one falling to the left, the others
    sides = ((3, -4), (-3, 13)) if kind in ('R', 'T', 'W', 'Z') else ((-3, -4), (3, 13))
    if s == '印':
        wd, sides = 13, ((-6, 4), (9, 4))
    else:
        sides += ((9, 4), (-9, 4))
    best = None
    for i, (cx_, cy_) in enumerate(cands):
        for dx, dy in sides:
            b = (cx_ + dx - (wd if dx < 0 else 0), cy_ + dy - 9, wd, 11)
            bad = 100 * any(b[0] < q[0] + q[2] and q[0] < b[0] + b[2] and b[1] < q[1] + q[3] and q[1] < b[1] + b[3] for q in placed)
            bad += 100 * (b[0] < X(0) or b[0] + wd > X(n) + 20) + 3 * sum(crosses(b, g) for g in drawn) + .1 * i
            if best is None or bad < best[0]:
                best = (bad, b, cx_ + dx, cy_ + dy, 'start' if dx > 0 else 'end')
    _, b, lx, ly, anchor = best
    placed.append(b)
    o.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" fill="{col}" font-style="italic" '
             f'stroke="#ffffff" stroke-width="3" paint-order="stroke">{s}</text>')

# axes
o.append(f'<text x="{LM - 8}" y="{TM - 8}" text-anchor="end" fill="#666666">時刻</text>')
o.append(f'<text x="{X(n) + 4:.1f}" y="{TM - 8}" fill="#666666">セル</text>')
for t in range(0, T, 5 if not a.win else 2):
    o.append(f'<text x="{LM - 8}" y="{Y(t + .5) + 4:.1f}" text-anchor="end" fill="#666666">{t + TO}</text>')
for x in range(0, n, 5 if not a.win else 1):
    o.append(f'<text x="{X(x + .5):.1f}" y="{TM - 8}" text-anchor="middle" fill="#666666">{x + 1 + XO}</text>')

# legend
ly = TM + T * CT + 24
items = [('line', BLUE, '', '右行き 1/1')] * ('R' in used_kinds) + [('line', ORANGE, '', '左行き 1/1')] * ('L' in used_kinds)
items += [('line', AQUA, '', '1/3')] * bool(used_kinds & {'T', 'V'})
items += [('line', PURPLE, '', '1/5')] * bool(used_kinds & {'Y', 'Z'})
items += [('line', PINK, '', '右行き 1/3 (w)')] * ('W' in used_kinds)
if fz_top:
    items += [('box', '#fbf0c4', '', '凍結'), ('line', '#c99a00', '', '凍結の波'), ('line', '#c99a00', ' stroke-dasharray="4 2"', '解凍の波')]
if holds:
    items.append(('dot', '#191919', '', '停留'))
if turns:
    items.append(('dot', '#ffffff', '', '反射・出会い'))
if any(mask):
    items.append(('box', 'url(#hatch)', '', '故障'))
if fired:
    items.append(('fire', '#191919', '', '発火'))
lx = LM
for kind, col, dash, label in items:
    if lx + 34 + 11 * len(label) > W - 10:
        lx, ly = LM, ly + 20
    if kind == 'line':
        o.append(f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 18}" y2="{ly - 4}" stroke="{col}" stroke-width="2"{dash}/>')
    elif kind == 'dot':
        o.append(f'<circle cx="{lx + 9}" cy="{ly - 4}" r="2.6" fill="{col}" stroke="#191919"/>')
    elif kind == 'fire':
        o.append(f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 18}" y2="{ly - 4}" stroke="{col}" stroke-width="4"/>')
    else:
        o.append(f'<rect x="{lx + 3}" y="{ly - 10}" width="12" height="12" fill="{col}" stroke="#999" stroke-width="0.5"/>')
    o.append(f'<text x="{lx + 22}" y="{ly}" fill="#191919">{label}</text>')
    lx += 34 + 11 * len(label)

o.append('</svg>')
open(a.dst, 'w', encoding='utf-8').write('\n'.join(o))
print(f'{a.dst}: n={n} steps={T} tracks={len(tracks)}')

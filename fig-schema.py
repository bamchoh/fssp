"""Draw the schematic figures of the paper (SVG): the layout and its symbols, the symmetry of an
early-born interval, the mirror at the left end of a short interval, and the pair colours.

Usage: python fig-schema.py figs
"""
import sys

out = sys.argv[1] if len(sys.argv) > 1 else 'figs'
BLUE, ORANGE, AQUA, PURPLE, INK, GREY = '#257de0', '#f47230', '#00a383', '#8a5cc2', '#191919', '#666666'
HATCH = ('<defs><pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         '<rect width="5" height="5" fill="#e4e4e4"/><line x1="0" y1="0" x2="0" y2="5" stroke="#a8a8a8" stroke-width="1.4"/></pattern>'
         '<marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         '<path d="M0,0 L8,4 L0,8 Z" fill="#666666"/></marker></defs>')


def svg(name, w, h, body):
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="12">{HATCH}<rect width="{w}" height="{h}" fill="#ffffff"/>')
    open(f'{out}/{name}.svg', 'w', encoding='utf-8').write(head + '\n'.join(body) + '</svg>')
    print(f'{out}/{name}.svg')


def text(x, y, s, col=INK, anchor='middle', size=12, italic=False):
    st = ' font-style="italic"' if italic else ''
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{col}" font-size="{size}"{st} '
            f'stroke="#ffffff" stroke-width="3" paint-order="stroke">{s}</text>')


def line(x1, y1, x2, y2, col=INK, w=1.8, dash=''):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{w}"{d} stroke-linecap="round"/>'


def span(x1, x2, y, label, col=GREY):
    """a dimension line with arrows and a label under it"""
    return [f'<line x1="{x1 + 2:.1f}" y1="{y}" x2="{x2 - 2:.1f}" y2="{y}" stroke="{col}" stroke-width="1" marker-start="url(#arr)" marker-end="url(#arr)"/>',
            text((x1 + x2) / 2, y + 18, label, col, size=14)]


# ── 1. the layout and its symbols ──────────────────────────────────────────
def layout():
    C = 30                                  # cell width
    segs = [('I', 4), ('D', 2), ('I', 5), ('D', 3), ('I', 4)]
    X0, Y0, H = 34, 56, 30
    b = []
    x = X0; pos = []
    for kind, k in segs:
        pos.append((x, x + k * C))
        for j in range(k):
            fill = 'url(#hatch)' if kind == 'D' else '#ffffff'
            b.append(f'<rect x="{x + j * C}" y="{Y0}" width="{C}" height="{H}" fill="{fill}" stroke="#999999" stroke-width="1"/>')
        x += k * C
    XE = x
    names = ['I₁', 'D₁', 'I₂', 'D₂', 'I₃']
    lens = ['n₁', 'm₁', 'n₂', 'm₂', 'n₃']
    for (x1, x2), nm, ln in zip(pos, names, lens):
        b.append(text((x1 + x2) / 2, Y0 - 30, nm, size=16))
        b += span(x1, x2, Y0 - 8, '')
        b.append(text((x1 + x2) / 2, Y0 - 12, ln, GREY, size=14))
    # the general, and the ends of I_2
    b.append(text(X0 + C / 2, Y0 + 20, 'G', size=13))
    l2, r2 = pos[2][0], pos[2][1]
    b.append(text(l2 + C / 2, Y0 + 20, 'l₂', BLUE, size=15, italic=True))
    b.append(text(r2 - C / 2, Y0 + 20, 'r₂', BLUE, size=15, italic=True))
    b += span(X0, l2, Y0 + H + 14, 'x₂ = n₁ + m₁')
    b += span(r2, XE, Y0 + H + 14, 'R₂ = m₂ + n₃')
    b += span(X0, XE, Y0 + H + 50, 'n')
    b.append(text(X0 - 14, Y0 + 17, '壁', GREY, size=11))
    b.append(text(XE + 14, Y0 + 17, '壁', GREY, size=11))
    svg('layout', XE + 38, Y0 + H + 82, b)


# ── 2. the symmetry of an early-born interval (5.3) ────────────────────────
def symmetry():
    W, H = 400, 250
    XL, XM, XR = 60, 170, 360            # left edge, left end of I_k, right edge
    Y = lambda t: 40 + t * 9             # t = 0..20, Umeo time at t = 10
    b = [f'<rect x="{XL}" y="{Y(0)}" width="{XM - XL}" height="{Y(21) - Y(0)}" fill="url(#hatch)"/>',
         line(XM, Y(0), XM, Y(21), '#999999', 1)]
    e = 6
    tu, tb, tU = 10, 10 - e, 10 + e
    for t, lab in ((tb, '2x_k − e_k'), (tu, '2x_k'), (tU, '2x_k + e_k + 1')):
        b.append(line(XL - 6, Y(t), XR, Y(t), '#bbbbbb', 1, '3 3'))
        b.append(text(XR + 6, Y(t) + 4, lab.replace('_k', 'ₖ'), GREY, 'start', 13))
    sl = (XM - XL) / 10.0                # x per step for 1/1
    # E comes in from the left and makes the general; Sx leaves to the right
    b.append(line(XM - 4 * sl, Y(tb - 4), XM, Y(tb), BLUE)); b.append(text(XM - 2.4 * sl, Y(tb - 2.4) - 5, 'E', BLUE, italic=True))
    b.append(line(XM, Y(tb), XM + (20 - tb) * sl * 0.9, Y(tb) + (20 - tb) * 9 * 0.9, BLUE)); b.append(text(XM + 5 * sl, Y(tb + 5) - 6, 'Sx', BLUE, italic=True))
    # U comes in from the left, becomes Ua
    b.append(line(XM - 9 * sl, Y(tU - 9), XM, Y(tU), BLUE)); b.append(text(XM - 5 * sl, Y(tU - 5) - 6, 'U', BLUE, italic=True))
    b.append(line(XM, Y(tU), XM + 4 * sl, Y(tU + 4), BLUE)); b.append(text(XM + 2.6 * sl, Y(tU + 2.6) - 6, 'Ua', BLUE, italic=True))
    b.append(f'<circle cx="{XM}" cy="{Y(tb)}" r="4" fill="{INK}"/>')
    b.append(text(XM + 8, Y(tb) - 8, '将軍が生まれる', INK, 'start', 11))
    b.append(text(XR - 4, Y(tu) - 5, 'Umeo の時刻', GREY, 'end', 11))
    b.append(text((XL + XM) / 2, 28, 'Dₖ₋₁', size=12)); b.append(text((XM + XR) / 2, 28, 'Iₖ', size=12))
    b.append(text(XL - 10, Y(0) + 4, '時刻', GREY, 'end', 11))
    svg('symmetry', W + 70, H, b)


# ── 3. the mirror at the left end (folded mark path) ───────────────────────
def mirror():
    C, S = 34, 6.5                        # cell width, height of one step
    NC, GH = 4, 4                         # cells of the interval, ghost cells beyond the left end
    X0, Y0, T = 40, 44, 44
    XL = X0 + GH * C                      # left end of the interval
    XR = XL + NC * C
    X = lambda p: XR - (p + .5) * C       # p: distance from the right end (0 = right end cell)
    Y = lambda t: Y0 + t * S
    b = [f'<rect x="{X0}" y="{Y0}" width="{GH * C}" height="{T * S}" fill="url(#hatch)"/>',
         f'<rect x="{XR}" y="{Y0}" width="{C}" height="{T * S}" fill="url(#hatch)"/>']
    for k in range(NC + 1):
        b.append(line(XL + k * C, Y0, XL + k * C, Y0 + T * S, '#dddddd', 1))
    b.append(line(XL, Y0, XL, Y0 + T * S, INK, 1.6, '6 3'))
    b.append(text(XL - 4, Y0 - 24, '鏡', INK, 'end', 12))

    def stair(p0, t0, nsteps, col, real):
        """the 1/5 signal: 5 steps per cell, leftwards (increasing p); folded at the mirror when real"""
        pts = []
        for k in range(nsteps + 1):
            p = p0 + k // 5
            t = t0 + k
            q = p if (not real or p <= NC - 1) else 2 * (NC - 1) + 1 - p
            pts.append((X(q), Y(t)))
        return pts
    L = NC - 1
    e_t0, tg = 2, 29                      # y leaves at 2; gm leaves at 29 and meets y at p = 6, beyond the left end
    # ghost (unfolded) lines, dotted
    yp = stair(0, e_t0, 34, PURPLE, False)
    b.append('<polyline points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in yp) + f'" fill="none" stroke="{PURPLE}" stroke-width="1.2" stroke-dasharray="2 3" opacity="0.6"/>')
    b.append(line(X(0), Y(tg), X(6), Y(tg + 6), ORANGE, 1.2, '2 3'))
    # folded (real) lines
    zp = stair(0, e_t0, 34, PURPLE, True)
    b.append('<polyline points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in zp) + f'" fill="none" stroke="{PURPLE}" stroke-width="1.8" stroke-dasharray="5 3"/>')
    b.append(line(X(0), Y(tg), X(L), Y(tg + L), ORANGE)); b.append(line(X(L), Y(tg + L), X(L), Y(tg + L + 1), ORANGE))
    b.append(line(X(L), Y(tg + L + 1), X(2 * L + 1 - 6), Y(tg + 6 + 1), BLUE))
    mx, my = X(2 * L + 1 - 6), Y(tg + 6 + 1)
    gx, gy = X(6), Y(tg + 6)
    for cx, cy, fill in ((mx, my, INK), (gx, gy, '#ffffff')):
        b.append(f'<path d="M{cx:.1f},{cy - 6:.1f} L{cx + 6:.1f},{cy:.1f} L{cx:.1f},{cy + 6:.1f} L{cx - 6:.1f},{cy:.1f} Z" fill="{fill}" stroke="{INK}" stroke-width="1"/>')
    b.append(text(mx + 10, my + 4, '印', INK, 'start'))
    b.append(text(X0 + 6, gy + 24, '鏡がなければ印ができる位置', GREY, 'start', 11))
    b.append(text(X(1) + 16, Y(9), 'y', PURPLE, italic=True)); b.append(text(X(2) + 16, Y(27), 'z', PURPLE, italic=True))
    b.append(text(X(1) + 2, Y(tg + 1) - 6, 'gm', ORANGE, italic=True)); b.append(text(X(2) - 4, Y(tg + 5.6) + 14, 'gmr', BLUE, italic=True))
    for p in range(NC):
        b.append(text(X(p), Y0 - 8, str(p), GREY, size=11))
    for p in range(NC, NC + GH):
        b.append(text(X(p), Y0 - 8, str(p), '#aaaaaa', size=11))
    b.append(text(XR + C / 2, Y0 - 8, 'Dₖ', GREY, size=11))
    b.append(text(X0 - 6, Y0 + 4, '時刻', GREY, 'end', 11))
    b.append(text((XL + XR) / 2 + 10, Y0 - 24, 'Iₖ（数字は右端からの距離）', GREY, size=11))
    svg('mirror', XR + C + 30, Y0 + T * S + 16, b)


# ── 4. the pair colours ────────────────────────────────────────────────────
def colours():
    COL = {0: '#00a383', 1: '#257de0', 2: '#f47230'}
    C = 17
    segs = [(4, 2), (3, 2), (1, 2), (4, 1), (3, 2), (2, 2), (3, 0)]
    X0, Y0, H = 24, 46, 24
    b = []; x = X0
    for i, (nn, mm) in enumerate(segs):
        c = (i + 1) % 3
        last = i == len(segs) - 1
        b.append(f'<rect x="{x}" y="{Y0}" width="{nn * C}" height="{H}" fill="{"#ffffff" if last else COL[c]}" fill-opacity="{1 if last else 0.25}" stroke="{"#999999" if last else COL[c]}" stroke-width="1.4"/>')
        b.append(text(x + nn * C / 2, Y0 - 8, f'I{"₁₂₃₄₅₆₇"[i]}', size=12))
        if not last:
            b.append(text(x + nn * C / 2, Y0 + 17, str(c), COL[c], size=12))
            b.append(text(x + nn * C / 2, Y0 + H + 16, f'a{c}, b{c}', COL[c], size=11, italic=True))
        x += nn * C
        if mm:
            b.append(f'<rect x="{x}" y="{Y0}" width="{mm * C}" height="{H}" fill="url(#hatch)"/>')
            x += mm * C
    b.append(text(X0, Y0 + H + 40, '区間の対の色は、右端を最後に通った a の色の次（1 → 2 → 0 → 1 …）。同じ色になるのは 3 つ離れた区間。', GREY, 'start', 11))
    svg('colours', x + 60, Y0 + H + 54, b)


layout(); symmetry(); mirror(); colours()

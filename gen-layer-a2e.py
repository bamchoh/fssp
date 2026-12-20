"""Generate layer-a2e.lay.txt: layer-a2c plus a second path for early-born middle intervals
whose pair comes back before the delay mark exists.

In layer-a2c the round trip rho (1/1) reflects at the mark made where gm (1/1, from Ua) meets
the 1/5 signal y (from Sx). If the pair comes back before Ua passes, rho overtakes y before the
mark exists and the interval stays frozen. Here rho takes y with it instead: from that point a
1/3 signal w goes back to the right, gm meets it, and a 1/1 rhoR returns to the right end.
With s = Sx at the right end, f = pair back - s and u = Ua - s = 2e+1, the return time is
s + f + (u-1)/2 + const, the same as the mark path, as long as gm meets w before w is back at
the right end (roughly f >= e+1, which is the most that the arrival of Ua allows).

Two small additions make both paths meet at radius 1: if gm meets y1 while rho is in the next
cell, that cell reflects rho at once (no mark is made); if w is waiting at the right end when
Ua arrives, the right end decides there without sending gm.

Usage: python gen-layer-a2e.py [--hold C.K.X:H,...] [--phase P] [-o layer-a2e.lay.txt]
  C: how rho took y (0-3: from the next cell, y phase C; 5-9: in the same cell, y phase C-5).
  K: phase of w. X: s (gm and w in one cell), c (they cross) or u (w waits at the right end
  when Ua arrives). H: steps to wait before rhoR leaves; -1: rhoR leaves (or the right end
  thaws) at once. The values used for layer-a2e.lay.txt were measured on p=2 layouts:
    --hold 1.0.s:1,1.2.s:0,3.2.s:1,3.0.s:2,9.0.s:-1,1.2.u:-1,3.1.u:-1,9.0.u:-1,9.1.u:-1,3.0.u:1,1.1.u:1
"""
import argparse
import re

ap = argparse.ArgumentParser()
ap.add_argument('--hold', default='')
ap.add_argument('--default', type=int, default=0)
ap.add_argument('--phase', type=int, default=2, help='phase of w when it starts after a catch from the right')
ap.add_argument('-o', default='layer-a2e.lay.txt')
ap.add_argument('--no-colour', action='store_true', help='do not colour the round-trip pairs')
ap.add_argument('--no-frozen-gate', action='store_true', help='recognise the own pair also at a right end that is not frozen (as in layer-a2c)')
ap.add_argument('--src', default='layer-a2c.lay.txt')
a = ap.parse_args()

YP, WP = 5, 3
# w{c}{k}: c = 0..3 caught from the right (rho one cell right of y_c), c = 5..9 caught in the same cell (y_{c-5})
CATS = list(range(YP - 1)) + [YP + j for j in range(YP)]
H = {}
for item in filter(None, a.hold.split(',')):
    k, v = item.split(':')
    H[k] = int(v)
hold = lambda c, k, x: H.get(f'{c}.{k}.{x}', a.default)
ZMAX = max([0] + [hold(c, k, x) for c in CATS for k in range(WP) for x in 'scu'])

src = open(a.src, encoding='utf-8').read()
head, tail = src.split('# ════ 最後の区間', 1)
if not a.no_frozen_gate:
    # recognise the own pair only at an interval that is frozen and waiting (a passing pair of
    # other intervals can look the same at a right end that is not frozen yet)
    head = head.replace('rule c.L:aR, rf, !c.M:ha, r.L:bR', 'rule c.L:aR, rf, frozen, !c.M:ha, r.L:bR')
decl = [f'signal M w{c}{k}' for c in CATS for k in range(WP)] + [f'signal M h{i}' for i in range(ZMAX + 1)]
head = head.replace('signal M st2', '\n'.join(decl) + '\nsignal M st2', 1)

def meet(c, k, x):
    h = hold(c, k, x)
    return 'L-gm ' + ('R+rhoR' if h < 0 else f'M+h{h}')

g = ['# ════ 対が印より先に戻ったとき(生成: gen-layer-a2e.py) ════',
     '# rho が y に追いついたら、y を連れて 1/3 の w で右へ戻る。gm と会ったら rhoR を右端へ返す。',
     '# w の名前の 1 桁目は追いつき方(0〜3: 右隣から y の位相、5〜9: 同じセルで y の位相+5)、2 桁目は w の位相。']
for j in range(YP - 1):
    g.append(f'rule c.L:rho, l.M:y{j}, !l.L:gm, !c.L:gm -> L-rho M+w{j}{a.phase}')
    g.append(f'rule c.M:y{j}, r.L:rho, !c.L:gm, !r.L:gm -> M-y{j} M-y{j + 1}')
for j in range(YP):
    nxt = f' M-y{j + 1}' if j < YP - 1 else ''
    g.append(f'rule c.L:rho, c.M:y{j}, !c.L:gm, !l.M:y0, !l.M:y1, !l.M:y2, !l.M:y3 -> L-rho M-y{j}{nxt} M+w{YP + j}0')
g.append(f'rule r.M:y{YP - 1}, r.L:rho -> M-y0')
g.append('# rho が右隣にいるステップに gm が y1 と会うとき: 印を作らず、印を読んだときと同じ時刻に折り返す')
g.append('rule c.L:rho, l.L:gm, l.M:y1 -> L-rho R+rhoR R=rhoR')
g.append('rule c.L:gm, c.M:y1, r.L:rho -> M-mk1')
g.append('# rho と gm が同じセルを並んで進むとき: gm が y と会う所で、印を作らずにその場で折り返す')
g.append('rule c.L:rho, c.L:gm, c.M:y3 -> L-rho R+rhoR')
g.append('rule c.L:gm, c.M:y3, c.L:rho -> M-mk3')
g.append('rule c.L:rho, c.L:gm, l.M:y1 -> L-rho R+rhoR R=rhoR')
for c in CATS:
    g.append(f'rule c.M:w{c}0 -> M-w{c}0 M+w{c}1')
    g.append(f'rule c.M:w{c}1 -> M-w{c}1 M+w{c}2')
    g.append(f'rule c.M:w{c}2 -> M-w{c}2')
    g.append(f'rule c.M:w{c}2, rf -> M+w{c}0')
    g.append(f'rule l.M:w{c}2, !l.L:gm, !c.L:gm -> M+w{c}0')
def meet_rules(cond, dels, c, k, x):
    h = hold(c, k, x)
    if h < 0:  # at once: rhoR leaves now, or the right end thaws now
        return [f'rule {cond}, !rf -> {dels} L-gm R+rhoR', f'rule {cond}, rf -> {dels} L-gm thaw M+thw']
    return [f'rule {cond} -> {dels} L-gm M+h{h}']
for c in CATS:
    for k in range(WP):
        nxt = f' M-w{c}{k + 1}' if k < WP - 1 else ''
        g += meet_rules(f'c.L:gm, c.M:w{c}{k}', f'M-w{c}{k}{nxt}', c, k, 's')
    g += meet_rules(f'c.L:gm, l.M:w{c}2, !c.M:w{c}0, !c.M:w{c}1, !c.M:w{c}2', '', c, 2, 'c')
    g.append(f'rule c.M:w{c}2, r.L:gm -> M-w{c}2')
g.append('# w が右端で待っているうちに Ua が着いたら、gm を出さずにそこで決める(位相は待った時間)')
for c in CATS:
    for k in range(WP):
        h = hold(c, k, 'u')
        nxt = f' M-w{c}{(k + 1) % WP}'
        g.append(f'rule c.R:Ua, rf, c.M:w{c}{k} -> L-gm M-w{c}{k}{nxt} ' + ('thaw M+thw' if h < 0 else f'M+h{h}'))
for i in range(ZMAX, 0, -1):
    g.append(f'rule c.M:h{i} -> M-h{i} M+h{i - 1}')
g.append('rule c.M:h0, rf -> M-h0 thaw M+thw')
g.append('rule c.M:h0, !rf -> M-h0 R+rhoR')

head = head.replace('# 層の規則(A_2c:', '# 層の規則(A_2e: A_2c に、対が印より先に戻ったときの道(w)を足し、自分の対を凍結中の区間でだけ認めるようにしたもの。gen-layer-a2e.py で生成。元の説明は A_2c:', 1)
out = head + '\n'.join(g) + '\n\n# ════ 最後の区間' + tail
# last interval: when Ua (or U) reaches the left neighbour of the freeze origin while v is at the
# origin in phase 1, the thaw is due right now (the causal limit; the meeting of Ua and v would fall
# left of the origin and W could not come back to it)
out += '''
# 最後の区間: Ua(または U)が凍結の起点の左隣に着いたとき、v が起点で位相 1 なら、解凍はちょうど今。
# Ua と v の会合が起点より左になり、W が起点に戻れない場合(因果の限界ちょうど)。
rule c.M:st2, c.M:v1, l.R:Ua -> thaw M+twl M+twr M-st2
rule c.M:st2, c.M:v1, l.R:U -> thaw M+twl M+twr M-st2
'''
if not a.no_colour:
    # colour the round-trip pairs (0/1) so that adjacent intervals differ: a pair takes the opposite
    # colour of the last `a` that passed its right end (always the left neighbour's, which passes before
    # the birth). A frozen right end then never takes the left neighbour's bR for its own pair's.
    PAIR = re.compile(r'(?<=[:+=!-])(aR|bR|bb|kb|a|b)\b')
    lines = []
    for ln in out.split('\n'):
        m = re.match(r'signal ([RLM]) (aR|bR|bb|kb|a|b)\b(.*)$', ln)
        if m:
            lines += [f'signal {m.group(1)} {m.group(2)}{c}{m.group(3) if c == 0 else ""}' for c in (0, 1)]
            if m.group(2) == 'kb':
                lines.append('signal M pc     # 右端を最後に通った a の色が 1')
            continue
        if ln.startswith('rule ') and PAIR.search(ln):
            creates = ' R+a ' in ln + ' '
            for c in (0, 1):
                x = PAIR.sub(lambda mm: mm.group(1) + str(c), ln)
                if creates:
                    x = x.replace(' -> ', (', c.M:pc' if c == 0 else ', !c.M:pc') + ' -> ', 1)
                lines.append(x)
            continue
        lines.append(ln)
    out = '\n'.join(lines) + """
# 対の色: 右端(rf)を通る a の色を覚える
rule c.R:a1, rf -> M+pc
rule c.R:a0, rf -> M-pc
"""
open(a.o, 'w', encoding='utf-8').write(out)
print(f'{a.o}: holds={H} default={a.default} zmax={ZMAX}')

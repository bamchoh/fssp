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

If w is already waiting at the right end when Ua comes, the right end counts the steps w waited
(q in the L lane) and decides when Ua is in its left neighbour, one step before it arrives.

Usage: python gen-layer-a2e.py [--hold C.K.X:H,...] [--wait C.K.W:D,...] [--phase P] [-o layer-a2e.lay.txt]
  C: how rho took y (0-3: from the next cell, y phase C; 5-9: in the same cell, y phase C-5).
  K: phase of w. X: s (gm and w in one cell), c (they cross) or u (w waits at the right end
  when Ua arrives). H: steps to wait before rhoR leaves; -1: rhoR leaves (or the right end
  thaws) at once. The values used for layer-a2e.lay.txt were measured on p=2 layouts, and the
  first six on p=3 layouts (with p - k odd, catch kinds and phases occur that p=2 never makes):
    --hold 0.2.c:1,2.2.c:2,0.0.u:1,2.0.u:2,2.2.u:1,0.1.u:-1,1.0.s:1,1.2.s:0,3.2.s:1,3.0.s:2,9.0.s:-1,1.2.u:-1,3.1.u:-1,9.0.u:-1,9.1.u:-1,3.0.u:1,1.1.u:1
  --wait C.K.W:D: w of kind C waited W steps and has phase K when Ua arrives; the thaw is due D
  steps after Ua arrives (D = 0: in that very step). The values used, measured on p=2 layouts:
    --wait 1.0.1:2,1.0.3:2,1.1.1:3,1.1.5:0,1.1.7:0,1.2.3:1,1.2.5:1,3.0.1:3,3.0.3:3,3.0.7:0,3.0.9:0,3.1.1:4,3.1.5:1,3.1.7:1,3.2.3:2,3.2.5:2,9.0.3:0,9.1.1:1

Normal intervals of length 1 before the last (--no-single to leave them out) are born frozen, and the
pairs take one of three colours (--colours), so that intervals two apart also differ.
"""
import argparse
import re

ap = argparse.ArgumentParser()
ap.add_argument('--hold', default='')
ap.add_argument('--default', type=int, default=0)
ap.add_argument('--phase', type=int, default=2, help='phase of w when it starts after a catch from the right')
ap.add_argument('-o', default='layer-a2e.lay.txt')
ap.add_argument('--wait', default='', help='C.K.W:D,... steps D from Ua at the right end to the thaw, when w of kind C waited W steps and has phase K when Ua arrives')
ap.add_argument('--no-count', action='store_true', help='do not count the wait of w at the right end (decide by its phase when Ua arrives)')
ap.add_argument('--no-fold', action='store_true', help='do not fold the mark path at the left end of the interval')
ap.add_argument('--no-colour', action='store_true', help='do not colour the round-trip pairs')
ap.add_argument('--no-frozen-gate', action='store_true', help='recognise the own pair also at a right end that is not frozen (as in layer-a2c)')
ap.add_argument('--no-single', action='store_true', help='do not handle normal intervals of length 1 before the last (E1)')
ap.add_argument('--no-same-step', action='store_true', help='leave out the two rules for rho reaching a mark in the step it is made (6.10)')
ap.add_argument('--colours', type=int, default=3, help='number of pair colours (2: neighbours differ; 3: also intervals two apart)')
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
WAIT = {}
for item in filter(None, a.wait.split(',')):
    k, v = item.split(':')
    WAIT[tuple(map(int, k.split('.')))] = int(v)
if a.no_count:
    WAIT = {}
ZMAX = max([0] + [hold(c, k, x) for c in CATS for k in range(WP) for x in 'scu'] + [D - 1 for D in WAIT.values()])

src = open(a.src, encoding='utf-8').read()
head, tail = src.split('# ════ 最後の区間', 1)
if not a.no_frozen_gate:
    # recognise the own pair only at an interval that is frozen and waiting (a passing pair of
    # other intervals can look the same at a right end that is not frozen yet)
    head = head.replace('rule c.L:aR, rf, !c.M:ha, r.L:bR', 'rule c.L:aR, rf, frozen, !c.M:ha, r.L:bR')
decl = [f'signal M w{c}{k}' for c in CATS for k in range(WP)] + [f'signal M h{i}' for i in range(ZMAX + 1)]
head = head.replace('signal M st2', '\n'.join(decl) + '\nsignal M st2', 1)
if not a.no_count:
    head = head.replace('signal L rho ', '\n'.join(f'signal L q{j}' + ('     # w が右端で待った歩数' if j == 0 else '') for j in range(9)) + '\nsignal L rho ', 1)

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
# rho and gm side by side one cell right of y0: gm will meet y1 there next step, so the mark (k=1) would be
# made one cell left of rho just after rho should have read it; turn round now and drop that mark
if not a.no_same_step:
    g.append('rule c.L:rho, c.L:gm, l.M:y0 -> L-rho R+rhoR R=rhoR')
    g.append('rule c.L:gm, c.M:y1, r.R:rhoR -> M-mk1')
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
if not a.no_count:
    # count the steps w waits at the right end (q in the L lane, held there) and decide one step
    # before Ua arrives, when Ua is in the left neighbour: the phase alone cannot tell waits that
    # differ by 3 or more, and a thaw due in the very step Ua arrives must be decided before it
    QN = 9  # q_j: w has waited j+2 steps at the time it is read; q8 also stands for longer waits
    qs = [f'q{j}' for j in range(QN)]
    noq = ', '.join(f'!c.L:{q}' for q in qs)
    g.append('# w が右端で待った歩数を L レーンの q で数え、Ua が左隣に来たステップに解凍の時刻を決める')
    g.append('# (位相だけでは 3 歩以上違う待ち方を区別できず、Ua が着くステップの解凍は 1 歩前に決める必要がある)')
    for c in CATS:
        for k in range(WP):
            g.append(f'rule c.M:w{c}{k}, rf, !l.R:Ua, {noq} -> L+q0 L=q0')
    for j in range(QN):
        nj = min(j + 1, QN - 1)
        g.append(f'rule c.L:q{j}, rf, !l.R:Ua -> L-q{j} L+q{nj} L=q{nj}')
    for (c, k, W), D in sorted(WAIT.items()):
        k2 = (k - 1) % WP  # the phase one step before Ua arrives
        cond = f'l.R:Ua, rf, c.M:w{c}{k2}, ' + (f'c.L:q{W - 2}' if W >= 2 else noq)
        act = f'M-w{c}{k2} M-w{c}{(k2 + 1) % WP}' + (f' L-q{W - 2}' if W >= 2 else '')
        g.append(f'rule {cond} -> {act} ' + ('thaw M+thw' if D == 0 else f'M+h{D - 1}'))
    for j in range(QN):
        g.append(f'rule c.L:q{j}, rf, l.R:Ua -> L-q{j}')
    g.append('rule c.R:Ua, rf, c.M:thw -> L-gm')
    for i in range(ZMAX + 1):
        g.append(f'rule c.R:Ua, rf, c.M:h{i} -> L-gm')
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
if not a.no_fold:
    # fold the mark path at the left end of the interval: when the mark would lie beyond the left end
    # (a = floor(e/2) > n-1), y, gm and rho reflect at a mirror between the left end cell and the
    # faulty cell beyond it (each waits one step at the left end), so the mark lands at 2(n-1)+1-a
    out += '''
# ════ 印が区間の左端より先になるとき: 左端で折り返す(生成: gen-layer-a2e.py) ════
# 左端のセルと左の故障セルの間に鏡を置いたのと同じになるよう、y、gm、rho は左端で 1 歩とどまって向きを変える。
# 折り返した 1/5 信号 z は R レーンに載せ、4 歩とどめて 1 歩進む(位相は y と同じ)。
rule c.M:y4, lb -> R+z0 R=z0
rule c.R:z0 -> R-z0 R+z1 R=z1
rule c.R:z1, !c.R:gmr -> R-z1 R+z2 R=z2
rule c.R:z2 -> R-z2 R+z3 R=z3
rule c.R:z3, !c.R:gmr -> R-z3 R+z4 R=z4
rule c.R:z4 -> R-z4 R+z0
rule c.L:gm, lb, !c.M:y1, !c.M:y3 -> R+gmr R=gmr
rule c.R:gmr, c.R:z1 -> R-gmr R-z1 M+mkr1
rule c.R:gmr, c.R:z3 -> R-gmr R-z3 M+mkr3
rule c.L:rho, lb, !c.L:gm, !c.M:y0, !c.M:y1, !c.M:y2, !c.M:y3, !c.M:y4, !c.M:mk3, !c.M:mkr1 -> R+rhor R=rhor
#   印が左端のセルにあるとき(折り返す前の位置で左端の 1 つ先): 左端で向きを変える
rule c.L:rho, lb, c.M:mkr1 -> L-rho M-mkr1 R+rhoR R=rhoR
rule c.R:rhor, c.M:mkr3, lb -> R-rhor M-mkr3 R+rhoR R=rhoR
rule c.R:rhor, c.M:mkr3, !lb -> R-rhor L+rhoRr M-mkr3
rule c.R:rhor, r.M:mkr1 -> R-rhor L+rhoRr L=rhoRr
rule c.M:mkr1, l.R:rhor -> M-mkr1
rule c.L:rhoRr, lb -> L-rhoRr R+rhoR R=rhoR
#   右端に着いた折り返しの信号は、故障区間へ出ないように消す
rule c.R:z0, rf -> R-z0
rule c.R:z4, rf -> R-z0
rule c.R:gmr, rf -> R-gmr
rule c.R:rhor, rf -> R-rhor
'''
    out = out.replace('signal M st2', 'signal M mkr1   # 折り返した遅れの印\nsignal M mkr3\nsignal M st2', 1)
    out = out.replace('signal L rho ', 'signal R z0     # 左端で折り返した 1/5 信号(位相 0〜4)\nsignal R z1\nsignal R z2\nsignal R z3\nsignal R z4\n'
                      'signal R gmr    # 左端で折り返した gm\nsignal R rhor   # 左端で折り返した rho\nsignal L rhoRr  # 折り返した印で向きを変えた rho\nsignal L rho ', 1)
if not a.no_fold and not a.no_same_step:
    out += '''#   rho が左端に着くステップに、そこで折り返した gm が z1 と会って印 mkr1 ができるとき:
#   印を読んだときと同じに向きを変え、印は作らない
rule c.L:rho, lb, c.R:gmr, c.R:z1 -> R-rhor M-mkr1 R+rhoR R=rhoR
'''
if not a.no_single:
    # a normal interval of length 1 (both ends at once) before the last: it is born frozen (as if the
    # freeze came one step before the birth, g = t - 1), so the pair leaves at the same times as in a
    # longer interval and the cell function fires it the step after the thaw
    out += '''
# ════ 長さ 1 の正常区間(最後を除く): 生まれると同時に凍結する(生成: gen-layer-a2e.py) ════
# 将軍になる 1 ステップ前に凍結したとみなす(g = t − 1)。対は長い区間と同じ時刻に右隣へ出て、
# 解凍の次のステップにセル機能が発火させる。
rule c.R:NG, lf, rf -> freeze R+a R=a M+bb
rule c.R:E, lf, rf -> freeze R+a R=a M+bb
#   この区間の右端で生まれた U は、同じセル(左端でもある)で Ua に変えない(次の区間の左端で変える)
rule c.M:se, r.L:R2, lf -> M+uo
rule c.M:uo -> M-uo
'''
if not a.no_colour:
    # colour the round-trip pairs (K colours) so that nearby intervals differ: a pair takes the colour after
    # that of the last `a` that passed its right end (always the left neighbour's, which passes before the
    # birth), so intervals i-1, i-2, ..., i-K+1 all have colours other than that of interval i. A frozen
    # right end then never takes their bR for its own pair's. With K = 2 only neighbours differ; with
    # 1-cell intervals the pairs of I_i and I_{i-2} also meet (6.5), which K = 3 rules out.
    K = a.colours
    # bb (send b next step) moves to the R lane (held one step) to keep the M lane within 64 signals
    if K > 2:
        out = out.replace('signal M bb', 'signal R bb').replace('M+bb', 'R+bb R=bb').replace('rule c.M:bb -> M-bb R+b', 'rule c.R:bb -> R-bb R+b')
    pcs = ['pc'] if K == 2 else [f'pc{x}' for x in range(1, K)]
    def last_is(x):  # condition: the last a that passed had colour x
        if K == 2:
            return 'c.M:pc' if x == 1 else '!c.M:pc'
        return f'c.M:pc{x}' if x else ', '.join(f'!c.M:{q}' for q in pcs)
    def set_last(x):
        if K == 2:
            return 'M+pc' if x == 1 else 'M-pc'
        return ' '.join(('M+' if q == f'pc{x}' else 'M-') + q for q in pcs)
    PAIR = re.compile(r'(?<=[:+=!-])(aR|bR|bb|kb|a|b)\b')
    lines = []
    for ln in out.split('\n'):
        m = re.match(r'signal ([RLM]) (aR|bR|bb|kb|a|b)\b(.*)$', ln)
        if m:
            lines += [f'signal {m.group(1)} {m.group(2)}{c}{m.group(3) if c == 0 else ""}' for c in range(K)]
            if m.group(2) == 'kb':
                lines += [f'signal M {q}' + (('     # 右端を最後に通った a の色' + ('が 1' if K == 2 else '')) if j == 0 else '') for j, q in enumerate(pcs)]
            continue
        if ln.startswith('rule ') and PAIR.search(ln):
            creates = ' R+a ' in ln + ' '
            for c in range(K):
                x = PAIR.sub(lambda mm: mm.group(1) + str(c), ln)
                if creates:
                    x = x.replace(' -> ', ', ' + last_is((c - 1) % K) + ' -> ', 1)
                lines.append(x)
            continue
        lines.append(ln)
    out = '\n'.join(lines) + '\n# 対の色: 右端(rf)を通る a の色を覚える\n' + ''.join(f'rule c.R:a{x}, rf -> {set_last(x)}\n' for x in (range(K) if K > 2 else (1, 0)))
if not a.no_single:
    # I_1 of length 1: it starts frozen with the pair already out (the colour of a pair with no `a` before it)
    # in a 1-cell interval, U turns into Ua on entering it, so `Ua at the right end` is `U at the cell`
    # and `Ua in the left neighbour` is `U in the left neighbour`; the Ua that does reach the cell is the
    # one of the interval two before (it ends there), so the right-end rules must not take it
    lines = []
    for ln in out.split('\n'):
        m = re.match(r'rule (.*) -> (.*)$', ln)
        if m:
            conds = [x.strip() for x in m.group(1).split(',')]
            if 'rf' in conds and any(x in ('c.R:S', 'c.R:Sx') for x in conds) and 'lf' not in conds:
                # the S (Sx) that reaches a 1-cell interval from the left is the previous interval's,
                # which ends there; only the cell's own (marked g at its birth) starts the right-end path
                lines.append(f"rule {', '.join(conds + ['!lf'])} -> {m.group(2)}")
                lines.append(f"rule {', '.join(conds + ['lf', 'c.M:g'])} -> {m.group(2)}")
                continue
            if 'rf' in conds and any(x in ('c.R:Ua', 'l.R:Ua', '!l.R:Ua') for x in conds) and 'lf' not in conds:
                lines.append(f"rule {', '.join(conds + ['!lf'])} -> {m.group(2)}")
                sub = {'c.R:Ua': 'c.R:U, !c.M:uo', 'l.R:Ua': 'l.R:U', '!l.R:Ua': '!l.R:U'}
                lines.append(f"rule {', '.join([sub.get(x, x) for x in conds] + ['lf'])} -> {m.group(2)}")
                continue
        lines.append(ln)
    out = '\n'.join(lines)
    out = out.replace('rule c.R:U, lf -> R-U R+Ua', 'rule c.R:U, lf, !c.M:uo -> R-U R+Ua', 1)
    out = out.replace('signal M se\n', 'signal M se\nsignal M uo     # 長さ 1 の区間で生まれたばかりの U\n', 1)
    out += 'init1 ' + ('R+a1 R+b1' if not a.no_colour else 'R+a R+b') + '\n'
open(a.o, 'w', encoding='utf-8').write(out)
print(f'{a.o}: holds={H} default={a.default} zmax={ZMAX}')

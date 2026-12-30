"""skeleton.py の UNSAT コア版：長さ 2..L−1 の G 配置は固い条件、長さ L のラインの各セルの G 配置を仮定にして解き、矛盾の最小のセルの組を出す。
使い方: python skelcore.py --src ../docs/ccvf/json/sol_668.json --L 11
"""
import argparse, json, sys, time
import sat_search as ss
sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser(); ap.add_argument('--src', required=True); ap.add_argument('--L', type=int, required=True)
a = ap.parse_args()
r = json.load(open(a.src, encoding='utf-8'))['rules']
ss.set_states(5); e = ss.Enc('cadical195')
def rows_of(n):
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, 2 * n - 2):
        p = ['#'] + rows[-1] + ['#']; rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    return rows
sel = {}
for n in range(2, a.L + 1):
    e.add_line(n); rows = rows_of(n)
    for t in range(1, 2 * n - 2):
        for i in range(1, n + 1):
            c = e.line_cell(n, t, i); want = rows[t][i - 1] == 'G'
            if c[0] == 'const':
                if (c[1] == ss.G) != want:
                    if n < a.L: e.add([])
                    else: print('定数で矛盾', t, i)
                continue
            lit = c[1][ss.G] if want else -c[1][ss.G]
            if n < a.L: e.add([lit])
            else:
                e.nv += 1; x = e.nv; sel[x] = (t, i, rows[t][i - 1], t + i > 2 * n - 2); e.add([-x, lit])
ok = e.s.solve(assumptions=list(sel))
print(f'長さ 2..{a.L-1} を固定、長さ {a.L} の {len(sel)} セルを仮定に: {"両立する" if ok else "両立しない"}')
if not ok:
    core = list(e.s.get_core()); i = 0
    while i < len(core):
        tr = core[:i] + core[i + 1:]
        if not e.s.solve(assumptions=tr): core = list(e.s.get_core())
        else: i += 1
    print(f'縮めたコア {len(core)} セル（時刻, セル, 元の状態, 反射後か）:')
    for x in sorted(core, key=lambda x: sel[x]): print('  ', sel[x])
    rows = rows_of(a.L)
    print('長さ', a.L, 'の元の同期図（* はコアのセル）:')
    cs = {(sel[x][0], sel[x][1]) for x in core}
    for t in range(2 * a.L - 2):
        print(f't={t:2d} ' + ' '.join((rows[t][i - 1] + ('*' if (t, i) in cs else ' ')) for i in range(1, a.L + 1)))

"""Duprat の Coq 形式化（autom.v）から Mazoyer の6状態解の遷移表を取り出し、JSON にする。

autom.v の約束: Transition (c0 c1 c2) は（左, 自分, 右）。左端のセル0の左隣は L、右の壁は G。
私たちの書き方（境界 '#'）に直すため、左の境界 '#' は L、右の境界 '#' は G として遷移表を引く。
状態名: L→Q（静止）、G→G、A,B,C はそのまま、F→F。

使い方: python extract.py   → mazoyer6.json を書き出し、長さ 2..200 の同期を確かめる
"""
import json, re, sys

src = open('autom.v', encoding='utf-8').read()
src = re.sub(r'\(\*.*?\*\)', ' ', src, flags=re.S)  # コメントを除く
COLORS = ['A', 'B', 'C', 'L', 'G', 'F']

defs = {}
for m in re.finditer(r'Definition\s+(\w+)\s*\(([^:]*):\s*Couleur\)\s*:=\s*match\s+(\w+)\s+return\s+Couleur\s+with(.*?)end\.', src, flags=re.S):
    name, params, var, body = m.group(1), m.group(2).split(), m.group(3), m.group(4)
    cases = {}
    for cm in re.finditer(r'\|\s*(\w+)\s*=>\s*([^|]+)', body):
        key, val = cm.group(1), cm.group(2).split()
        cases[key] = val
    defs[name] = (params, var, cases)


def ev(name, env):
    params, var, cases = defs[name]
    val = cases[env[var]]
    if len(val) == 1 and val[0] in COLORS:
        return val[0]
    fname, args = val[0], val[1:]
    p2 = defs[fname][0]
    return ev(fname, {p2[k]: env[a] for k, a in enumerate(args)})


def T(l, c, r):
    return ev('Transition', {'c0': l, 'c1': c, 'c2': r})


ren = {'L': 'Q', 'G': 'G', 'A': 'A', 'B': 'B', 'C': 'C', 'F': 'F'}
rules = {}
W = ['L', 'G', 'A', 'B', 'C']
for c in W:
    for l in W + ['#']:
        for r in W + ['#']:
            if l == '#' and r == '#':
                continue
            v = T('L' if l == '#' else l, c, 'G' if r == '#' else r)
            key = ('#' if l == '#' else ren[l]) + ren[c] + ('#' if r == '#' else ren[r])
            rules[key] = ren[v]
json.dump({'states': ['Q', 'G', 'A', 'B', 'C', 'F'], 'source': 'Mazoyer 6-state solution, from Duprat coq-contribs/firing-squad autom.v',
           'rules': dict(sorted(rules.items()))}, open('mazoyer6.json', 'w', encoding='utf-8'), indent=1)


def simulate(rule, n):
    c = ['G'] + ['Q'] * (n - 1)
    for t in range(1, 4 * n + 10):
        p = ['#'] + c + ['#']
        c = [rule[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)]
        if 'F' in c:
            return t if all(x == 'F' for x in c) else -t
    return 0


sys.stdout.reconfigure(encoding='utf-8')
print('QQQ ->', rules['QQQ'], ' QQ# ->', rules['QQ#'], ' 遷移の数', len(rules))
res = {n: simulate(rules, n) for n in range(2, 201)}
ok = [n for n, t in res.items() if t == 2 * n - 2]
bad = [(n, t) for n, t in res.items() if t != 2 * n - 2]
print(f'長さ 2..200 のうち時刻 2n-2 で同期: {len(ok)} 個、失敗: {bad[:10]}')

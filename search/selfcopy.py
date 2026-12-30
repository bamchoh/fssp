"""自己コピー構造（反射後の左側が、短いラインの図の写しになっている）を、同期の計算だけで調べる。

写しの条件（長さ n が長さ p の写し、幅 g）:
    C_n(t + 2(n-p), i) = C_p(t, i)   （t + i >= 2p-1、1 <= i <= p-g）
使い方:
    python selfcopy.py stats            既知の6状態解（ccvf/cvf_all.json が必要）と Mazoyer で成り立つかを数える
    python selfcopy.py score FILE...    5状態ルール（{"rules": {...}} の JSON）の同期長と、使っていない長さでの一致率
"""
import json, os, sys
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, '..', 'docs')
CODE = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'C': 4, 'F': 5, '#': 6}
PFUN = {'half': lambda n: n // 2 + 1, 'twothirds': lambda n: 2 * n // 3}


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def table(rules):
    T = np.full((7, 7, 7), -1, np.int8)
    for k, v in rules.items():
        T[CODE[k[0]], CODE[k[1]], CODE[k[2]]] = CODE[v]
    return T


def sim(T, n):
    """時刻 0..2n-2 の図。途中で F か未定義が出たら、その先は -1。"""
    x = np.zeros(n + 2, np.int8)
    x[0] = x[-1] = 6
    x[1] = 1
    H = np.full((2 * n - 1, n + 2), -1, np.int8)
    H[0] = x
    for t in range(1, 2 * n - 1):
        y = x.copy()
        y[1:-1] = T[x[:-2], x[1:-1], x[2:]]
        x = y
        if (x[1:-1] < 0).any():
            break
        H[t] = x
        if (x[1:-1] == 5).any():
            break
    return H


def synced(T, N=45):
    """長さ 2..m をすべて同期する最大の m（N-1 まで）。"""
    for n in range(2, N):
        H = sim(T, n)
        if not (H[-1][1:-1] == 5).all() or (H[:-1, 1:-1] == 5).any():
            return n - 1
    return N - 1


def match(H, Hp, n, p, g=3):
    """写しの領域（発火の行は除く）で一致するセルの割合。"""
    t, i = np.mgrid[0:2 * p - 2, 1:p - g + 1]
    m = t + i >= 2 * p - 1
    a, b = H[t[m] + 2 * (n - p), i[m]], Hp[t[m], i[m]]
    return float(((a == b) & (a >= 0)).mean())


def holds(T, pf, g, lo, hi):
    return all(match(sim(T, n), sim(T, pf(n)), n, pf(n), g) == 1 for n in range(lo, hi + 1))


def _job(a):
    name, rules, g = a
    T = table(rules)
    return name, holds(T, PFUN['half'], g, 12, 24), holds(T, PFUN['half'], g, 12, 60), holds(T, PFUN['twothirds'], g, 12, 60)


def stats():
    maz = load(os.path.join(DOCS, 'mazoyer_coq', 'mazoyer6.json'))['rules']
    print('Mazoyer: 2/3 型 幅0 長さ5..60:', holds(table(maz), PFUN['twothirds'], 0, 5, 60))
    cvf = load(os.path.join(DOCS, 'ccvf', 'cvf_all.json'))
    with Pool(10) as P:
        R = P.map(_job, [(k, v, 3) for k, v in cvf.items()], chunksize=8)
    print(f'CVF {len(R)}個、幅3: 1/2 型 長さ12..24: {sum(r[1] for r in R)}個、長さ12..60: {sum(r[2] for r in R)}個、2/3 型 長さ12..60: {sum(r[3] for r in R)}個')
    print('1/2 型（長さ12..24）でないもの:', [r[0] for r in R if not r[1]])


def score(files):
    for f in files:
        T = table(load(f)['rules'])
        out = []
        for n in (38, 44, 50, 56, 63):
            H = sim(T, n)
            M = {p: match(H, sim(T, p), n, p) for p in range(n // 2 - 2, 2 * n // 3 + 4)}
            x = max((n // 2 + 1, 2 * n // 3), key=lambda q: M[q] - max(M[p] for p in M if abs(p - q) > 1))
            out.append(f'{n}: p={x} 一致{M[x]:.2f} 差{M[x] - max(M[p] for p in M if abs(p - x) > 1):+.2f}')
        print(f'{os.path.basename(f)}: 2..{synced(T)} を同期 |', '、'.join(out))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 1 and sys.argv[1] == 'stats':
        stats()
    elif len(sys.argv) > 2 and sys.argv[1] == 'score':
        score(sys.argv[2:])
    else:
        print(__doc__)

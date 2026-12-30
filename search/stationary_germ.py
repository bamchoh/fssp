"""半直線が germ だけで決まるとき、自己コピー構造を持つ解がないことを、実際の半直線の遠方の値を使って SAT で調べる。

stationary.py の u（反射後の左側）を未知、Z を実際の半直線の値とする。長さ q から写しで作られる長さ n（途中も含めて k 段以内）は、
すべてセル 1..I（I <= q-g）で同じ u を持つ。q を複数与えると、それぞれの u を同時に課す。
矛盾すれば、写しが min(q) 以下のどの長さから始まる解もない（幅 g <= min(q)-I）。
使い方: python stationary_germ.py IDX|FILE:行 half|twothirds|half+twothirds q[,q...] nmax I N [SOLVER | OUT.cnf]     （hstrip をカレントディレクトリに置く）
"""
import os, subprocess, sys, time
import numpy as np
from pysat.solvers import Solver
from selfcopy_free import Enc, WALL, PFUN, germ


def load(a):
    """logs/surv_c16_cl.txt の番号か、「ファイル:行番号（0 始まり）」"""
    if ':' not in a:
        return germ(int(a))
    f, j = a.rsplit(':', 1)
    with open(f, encoding='utf-8') as h:
        return {x[:3]: x[4] for x in h.read().split('\n')[int(j)].split(',')}


def strip(rules, D, W, tag):
    f = f'strip_{tag}_{D}_{W}.bin'
    if not os.path.exists(f):
        subprocess.run(['./hstrip', ' '.join(k + v for k, v in rules.items()), str(D), str(W), f + f'.{os.getpid()}'], check=True)
        os.replace(f + f'.{os.getpid()}', f)
    return np.memmap(f, np.uint8, 'r').reshape(-1, W + 1)


def members(pf, q, nmax):
    """写しをたどって長さ q に着く長さ n < = nmax（q 自身を含む）。"""
    S, last = {q}, {q}
    lo = hi = q
    while True:
        n = [m for m in range(lo, 3 * hi + 6) if m <= nmax and lo <= pf(m) <= hi and m > pf(m)]
        n = [m for m in n if m not in S]
        if not n:
            return sorted(S)
        S |= set(n); lo, hi = min(n), max(n)


def selectors(H, ns, I):
    """長さ ns のラインの反射後が共通の u を持つときの条件（u を決める入力の組）の集合。"""
    out = set()
    for i in range(1, I):
        b = H[2 * ns - 2, i]
        a = H[2 * ns - 3, i - 1] if i > 1 else np.full(len(ns), 4)
        out |= {(1, i, int(x), int(y)) for x, y in zip(a, b)}
        if i > 1:
            out |= {(2, i, int(x)) for x in H[2 * ns - 2, i - 1]}
    for i in range(2, I + 1):
        out |= {(3, i, int(x)) for x in H[2 * ns[:-1] - 1, i]}
    return out


def cnf(rules, pfs, qs, nmax, I, N, tag, W=40):
    """pfs が複数なら、どの型でも共通に現れる条件だけを課す（UNSAT なら全部の型が否定される）。"""
    H = strip(rules, 2 * nmax, W, tag)
    e = Enc(4, None, 0, 0, N, N, sym=False, copy=False)
    e.fix(rules)
    size = 0
    for q in qs:
        M = [np.array(members(pf, q, nmax)) for pf in pfs]
        size += sum(map(len, M))
        U = lambda s, i: WALL if i == 0 else 'F' if s == i else ('u', q, s, i)
        for k in sorted(set.intersection(*(selectors(H, ns, I) for ns in M))):
            i, a = k[1], WALL if k[2] == 4 else ('c', k[2])
            if k[0] == 1:
                e.quad(a, ('c', k[3]), U(1, i + 1), U(1, i))
            elif k[0] == 2:
                e.quad(a, U(1, i), U(2, i + 1), U(2, i))
            else:
                e.differ(U(1, i), a)
        for i in range(3, I):
            for s in range(3, i + 1):
                e.quad(U(s - 2, i - 1), U(s - 1, i), U(s, i + 1), U(s, i))
    return e, size


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    idx, ty, qs = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(',')]
    nmax, I, N = map(int, sys.argv[4:7])
    t = time.time()
    e, m = cnf(load(idx), [PFUN[x] for x in ty.split('+')], qs, nmax, I, N, 'g' + os.path.basename(idx).replace(':', '_'), max(I, 20))
    if len(sys.argv) > 7 and sys.argv[7].endswith('.cnf'):
        e.write(sys.argv[7])
        sys.exit()
    s = Solver(sys.argv[7] if len(sys.argv) > 7 else 'cadical153', bootstrap_with=e.cl)
    r = s.solve()
    print(idx, ty, f'q={sys.argv[3]} n<={nmax}（{m}本） I={I} N={N}', 'SAT' if r else 'UNSAT', f'{time.time() - t:.1f}s', flush=True)

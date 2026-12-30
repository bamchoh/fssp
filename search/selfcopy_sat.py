"""germ を固定した5状態ルールが、自己コピー構造を持てるかを SAT で調べる（写しの条件は selfcopy.py を参照）。

条件: 長さ 2..L をすべて最小時間で同期し、長さ n0..L のすべてのラインが長さ p(n) の写し（幅 g）になる。
写しで等しくなるセルは同じ変数にまとめ、半直線（germ だけで決まる部分）は定数にする。
使い方（python-sat が必要）:
    python selfcopy_sat.py one IDX half|twothirds G N0 L [SOLVER]   logs/surv_c16_cl.txt の IDX 番（0 始まり）
    python selfcopy_sat.py all [WORKERS] [LIMIT秒]                  残っている15個に全条件・2ソルバーを当てる
    python selfcopy_sat.py check [WORKERS]                          6状態解で SAT の判定と直接計算を比べる（ccvf/cvf_all.json が必要）
"""
import itertools, os, subprocess, sys, time
from multiprocessing import Pool
from multiprocessing.pool import ThreadPool
from pysat.solvers import Solver
import selfcopy as sc

ST = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'C': 4}
OPEN = [5, 41, 48, 54, 55, 56, 57, 59, 60, 61, 62, 74, 87, 90, 111]
CONDS = [('half', 3, 12, 24), ('half', 3, 20, 32), ('twothirds', 3, 12, 24), ('twothirds', 3, 20, 32),
         ('half', 6, 12, 28), ('twothirds', 5, 12, 28)]


def germ(idx):
    with open(os.path.join(sc.HERE, 'logs', 'surv_c16_cl.txt'), encoding='utf-8') as f:
        line = f.read().split('\n')[idx]
    return {tuple(4 if c == '#' else ST[c] for c in x[:3]): ST[x[4]] for x in line.split(',')}


def half_line(tab, K, D):
    """半直線の t+i <= D の部分。遷移表にない近傍が出たら止める。"""
    tab = dict(tab)
    tab[0, 0, 0] = 0
    H, x = {(0, 1): 1}, [1] + [0] * (D + 3)
    for t in range(1, D):
        y = [0] * len(x)
        for j in range(min(t + 1, D - t)):
            k = (x[j - 1] if j else K, x[j], x[j + 1])
            if k not in tab:
                raise SystemExit(f'半直線が germ で決まらない: t={t} i={j + 1} {k}')
            y[j] = H[t, j + 1] = tab[k]
        x = y
    return H


class Enc:
    """K = 発火しない状態の数。状態番号 K は、遷移の値としては F、近傍では境界 # を表す。"""

    def __init__(self, K, fix, pf, g, n0, L, solver, first=2):
        self.K, self.pf, self.g, self.n0 = K, pf, g, n0
        self.s = Solver(solver)
        self.nv = itertools.count(1)
        self.H = half_line(fix, K, 2 * L)
        self.V, self.done = {}, set()
        self.T = {(a, b, c): self.one(K + 1) for a in range(K + 1) for b in range(K) for c in range(K + 1) if not a == c == K}
        for k, v in {(0, 0, 0): 0, (0, 0, K): 0, **fix}.items():
            if k in self.T:
                self.s.add_clause([self.T[k][v]])
        for n in range(first, L + 1):
            self.line(n)

    def one(self, k):
        v = [next(self.nv) for _ in range(k)]
        self.s.add_clause(v)
        for a, b in itertools.combinations(v, 2):
            self.s.add_clause([-a, -b])
        return v

    def key(self, n, t, i):
        while True:
            if t == 2 * n - 2:
                return 'F'
            if i > t + 1:
                return ('c', 0)
            if t == 0 or t + i <= 2 * n - 2:
                return ('c', self.H[t, i])
            if n < self.n0:
                return (n, t, i)
            p = self.pf(n)
            d = 2 * (n - p)
            if i <= p - self.g and t - d + i >= 2 * p - 1:
                n, t = p, t - d
            else:
                return (n, t, i)

    def lits(self, k):
        if k[0] == 'c':
            return [(k[1], None)]
        if k not in self.V:
            self.V[k] = self.one(self.K)
        return list(enumerate(self.V[k]))

    def line(self, n):
        K, add, wall = self.K, self.s.add_clause, ('c', self.K)
        for t in range(1, 2 * n - 1):
            for i in range(1, min(n, t + 1) + 1):
                if t + i <= 2 * n - 2 and i < n:
                    continue
                q = (self.key(n, t - 1, i - 1) if i > 1 else wall, self.key(n, t - 1, i),
                     self.key(n, t - 1, i + 1) if i < n else wall, self.key(n, t, i))
                if q in self.done:
                    continue
                self.done.add(q)
                Y = None if q[3] == 'F' else dict(self.lits(q[3]))
                for (a, la), (b, lb), (c, lc) in itertools.product(*map(self.lits, q[:3])):
                    pre = [-x for x in (la, lb, lc) if x]
                    if (a, b, c) not in self.T:
                        add(pre)
                        continue
                    W = self.T[a, b, c]
                    if Y is None:
                        add(pre + [W[K]])
                        continue
                    add(pre + [-W[K]])
                    for v in range(K):
                        if v not in Y:
                            add(pre + [-W[v]])
                        elif Y[v] is not None:
                            add(pre + [-W[v], Y[v]])


def one(idx, f, g, n0, L, solver='cadical153'):
    t0 = time.time()
    r = Enc(4, germ(idx), sc.PFUN[f], g, n0, L, solver).s.solve()
    print(idx, f, g, n0, L, solver, 'SAT' if r else 'UNSAT', f'{time.time() - t0:.1f}s', flush=True)


def run_all(workers, limit):
    def go(a):
        cmd = [sys.executable, os.path.abspath(__file__), 'one', *map(str, a)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=limit)
        except subprocess.TimeoutExpired:
            return a, f'TIMEOUT {limit}s'
        last = (r.stdout.strip().split('\n') or [''])[-1].split()
        return a, ' '.join(last[-2:]) if r.returncode == 0 and last and last[-2] in ('SAT', 'UNSAT') else 'ERROR ' + r.stderr[-200:]
    jobs = [(i, *c, s) for s in ('cadical153', 'glucose42') for c in CONDS for i in OPEN]
    print('番号 型 幅 開始 上限 ソルバー 結果 時間', flush=True)
    for a, r in ThreadPool(workers).imap(go, jobs):
        print(*a, r, flush=True)


def six(rules):
    return {tuple(5 if c == '#' else ST[c] for c in k): 5 if v == 'F' else ST[v] for k, v in rules.items()}


def _check(a):
    rules, f, g = a
    fix = six(rules)
    return bool(Enc(5, fix, sc.PFUN[f], g, 12, 24, 'cadical153').s.solve()), sc.holds(sc.table(rules), sc.PFUN[f], g, 12, 24)


def check(workers):
    cvf = list(sc.load(os.path.join(sc.DOCS, 'ccvf', 'cvf_all.json')).values())
    jobs = [(r, 'half', 3) for r in cvf[::6]] + [(r, 'half', 2) for r in cvf[::40]] + [(r, 'twothirds', 3) for r in cvf[::24]]
    with Pool(workers) as P:
        R = P.map(_check, jobs, chunksize=1)
    print(f'{len(R)}件中 {sum(a == b for a, b in R)}件で一致（成り立つ {sum(b for _, b in R)}件、成り立たない {sum(not b for _, b in R)}件）')
    maz = six(sc.load(os.path.join(sc.DOCS, 'mazoyer_coq', 'mazoyer6.json'))['rules'])  # 長さ3から有効な表
    for f, g in (('twothirds', 0), ('twothirds', 3), ('half', 3)):
        print(f'Mazoyer {f} 幅{g} 長さ3..32:', 'SAT' if Enc(5, maz, sc.PFUN[f], g, 12, 32, 'cadical153', 3).s.solve() else 'UNSAT')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[:1] == ['one']:
        one(int(a[1]), a[2], *map(int, a[3:6]), *a[6:7])
    elif a[:1] == ['all']:
        run_all(int(a[1]) if len(a) > 1 else 10, int(a[2]) if len(a) > 2 else 60)
    elif a[:1] == ['check']:
        check(int(a[1]) if len(a) > 1 else 10)
    else:
        print(__doc__)

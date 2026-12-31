"""germ を固定せずに、自己コピー構造（selfcopy.py の条件）を持つ最小時間解が無いことを SAT で調べる CNF を作る。

変数は 5状態の全遷移・半直線の全セル・写しで決まらないライン上の全セル。解（全長さを同期し、長さ n0 以上がすべて写し）
があれば必ず満たされる条件だけを課すので、UNSAT ならその型の解は存在しない。課す条件:
  (1) 長さ 2..L を同期し、長さ n0..L が p(n) の写し（幅 g）
  (2) 長さ L+1..M は、写しで決まる左側（p(n) <= L のもの）だけを課す
  (3) 半直線は反斜線 2M まで F なし
  (4) 反射の鎖（Giam Lemma 2.4）: 反斜線 t+i = 2n-1 で C_n と半直線は異なる（--nochain で外す）
  (6) PUMP（Giam Lemma 3.3）: n < n' <= M の右端が、発火までに同じ入力を受け取ることはない（--nopump で外す）
  (5) A/B の入れ替え対称性（--nosym で外す）
使い方: python selfcopy_free.py OUT.cnf half|twothirds G N0 L M [--k 非発火状態数] [--fix rule.json] [--germ IDX] [--fan 634|3|464 セル 状態] [--nochain] [--nosym] [--nopump] [--first n]
"""
import argparse, itertools, json, os

ST = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'C': 4}
PFUN = {'half': lambda n: n // 2 + 1, 'twothirds': lambda n: 2 * n // 3}
WALL = ('c', 'W')


class Enc:
    def __init__(self, K, pf, g, n0, L, M, chain=True, sym=True, first=2, copy=True, pump=True):
        self.K, self.pf, self.g, self.n0, self.L, self.M = K, pf, g, n0 if copy else 10 ** 9, L, M
        self.nv, self.cl, self.V, self.done, self.pair = 0, [], {}, set(), {}
        # 状態番号 K は、遷移の値では F、近傍では境界 # を表す
        self.T = {(a, b, c): self.one(K + 1) for a in range(K + 1) for b in range(K) for c in range(K + 1) if not a == c == K}
        self.cl += [[self.T[0, 0, 0][0]], [self.T[0, 0, K][0]]]
        if sym:
            self.symbreak()
        for d in range(2, 2 * M + 1):          # 半直線
            for i in range(1, d + 1):
                t = d - i
                if t >= 1 and i <= t + 1:
                    self.quad(self.half(t - 1, i - 1), self.half(t - 1, i), self.half(t - 1, i + 1), self.half(t, i))
        for n in range(first, L + 1):
            self.line(n)
            if chain:
                for i in range(1, n + 1):
                    self.differ(self.key(n, 2 * n - 1 - i, i), self.half(2 * n - 1 - i, i))
        for n in range(max(L + 1, self.n0), M + 1) if copy else ():
            p = pf(n)
            if p > L:
                continue
            for i in range(1, p - g + 1):
                for d in range(2 * n - 1, 2 * n - 2 + i + 1):
                    t = d - i
                    if i < p - g and t <= 2 * n - 2:
                        self.quad(*(self.key(n, t - 1, j) for j in (i - 1, i, i + 1)), self.key(n, t, i))
                if chain and i <= p - g:
                    self.differ(self.key(n, 2 * n - 1 - i, i), self.half(2 * n - 1 - i, i))

        if pump:
            for m in range(first + 1, M + 1):
                for n in range(first, m):
                    self.pump(n, m)

    def pump(self, n, m):
        """長さ n の右端のセルの発火は、反斜線 2n-2 と 2n-3 の右から (n+1)//2 個以内のセルだけで決まる。
        長さ m > n で同じ並びなら、長さ m の右端が早く発火してしまう。"""
        ds = []
        for s in (2, 3):
            for r in range((n + 1) // 2 + 1):
                if n - r < 1:
                    continue
                x, y = (self.half(k - s + r, k - r) if k - s + r >= 0 else ('c', 0) for k in (n, m))
                if x == y:
                    continue
                if x[0] == y[0] == 'c':
                    return
                d = self.pair.get((x, y))
                if d is None:
                    self.nv += 1
                    d = self.pair[x, y] = self.nv
                    for (a, la), (b, lb) in itertools.product(self.lits(x), self.lits(y)):
                        if a == b:
                            self.cl.append([-d] + [-z for z in (la, lb) if z])
                ds.append(d)
        self.cl.append(ds)

    def symbreak(self):
        K = self.K
        inv = [k for k in self.T if all(x in (0, 1, K) for x in k)]
        inv.sort(key=lambda k: (k != (K, 1, 0), k != (1, 0, 0), k))
        for j, k in enumerate(inv):
            for a in range(3, K):
                self.cl.append([-self.T[k][a]] + [self.T[p][a - 1] for p in inv[:j]])

    def one(self, k):
        v = list(range(self.nv + 1, self.nv + k + 1))
        self.nv += k
        self.cl.append(v)
        self.cl += [[-a, -b] for a, b in itertools.combinations(v, 2)]
        return v

    def half(self, t, i):
        if i == 0:
            return WALL
        if i > t + 1:
            return ('c', 0)
        return ('c', 1) if t == 0 else ('h', t, i)

    def key(self, n, t, i):
        if i == 0 or i == n + 1:
            return WALL
        while True:
            if t == 2 * n - 2:
                return 'F'
            if t + i <= 2 * n - 2:
                return self.half(t, i)
            if n < self.n0:
                return (n, t, i)
            p = self.pf(n)
            if i > p - self.g:
                return (n, t, i)
            n, t = p, t - 2 * (n - p)          # t+i >= 2n-1 なので、写し先でも反射後

    def lits(self, k):
        if k == WALL:
            return [(self.K, None)]
        if k[0] == 'c':
            return [(k[1], None)]
        if k not in self.V:
            self.V[k] = self.one(self.K)
        return list(enumerate(self.V[k]))

    def differ(self, x, y):
        if x == 'F' or y == 'F':
            return
        for (a, la), (b, lb) in itertools.product(self.lits(x), self.lits(y)):
            if a == b:
                self.cl.append([-z for z in (la, lb) if z])

    def line(self, n):
        for t in range(1, 2 * n - 1):
            for i in range(1, min(n, t + 1) + 1):
                if t + i > 2 * n - 2:
                    self.quad(*(self.key(n, t - 1, j) for j in (i - 1, i, i + 1)), self.key(n, t, i))

    def quad(self, *q):
        if q in self.done:
            return
        self.done.add(q)
        add, K = self.cl.append, self.K
        if 'F' in q[:3]:
            raise RuntimeError(q)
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
                elif Y[v] is None:
                    add(pre + [W[v]])
                else:
                    add(pre + [-W[v], Y[v]])
                    add(pre + [W[v], -Y[v]])

    def fix(self, rules):
        """rules: {'QQG': 'A', ...}"""
        c = lambda x: self.K if x in '#F' else ST[x]
        for k, v in rules.items():
            if tuple(map(c, k)) in self.T:
                self.cl.append([self.T[tuple(map(c, k))][c(v)]])

    def fan(self, name, w, marks):
        """半直線のセル w 以降で、既知の扇（logs/fan_masks.json）の G の位置にちょうど marks の状態が来る（反斜線 2M まで）。
        marks が「G-B」の形なら、さらにセル w 以降に B は現れない。"""
        marks, _, no = marks.partition('-')
        no = {ST[c] for c in no}
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, 'logs', 'fan_masks.json'), encoding='utf-8') as f:
            G = json.load(f)[name]['G']
        S = {ST[c] for c in marks}
        for d in range(2, 2 * self.M + 1):
            for i in range(w, d):
                t = d - i
                if i > t + 1:
                    continue
                for v, x in self.lits(self.half(t, i)):
                    if v in no or (v in S) != (G[t][i - 1] == '1'):
                        self.cl.append([-x] if x else [])

    def write(self, path):
        with open(path, 'w') as f:
            f.write(f'p cnf {self.nv} {len(self.cl)}\n')
            f.write('\n'.join(' '.join(map(str, c)) + ' 0' for c in self.cl) + '\n')

    def rule(self, model):
        m = {x for x in model if x > 0}
        nm = 'QGABC'[:self.K]
        return {''.join((nm + '#')[x] for x in k): (nm + 'F')[v] for k, w in self.T.items() for v in range(self.K + 1) if w[v] in m}


def germ(idx):
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, 'logs', 'surv_c16_cl.txt'), encoding='utf-8') as f:
        return {x[:3]: x[4] for x in f.read().split('\n')[idx].split(',')}


def build(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('type', choices=[*PFUN, 'none'])
    for x in ('g', 'n0', 'L', 'M'):
        ap.add_argument(x, type=int)
    ap.add_argument('--k', type=int, default=4)
    ap.add_argument('--first', type=int, default=2)
    ap.add_argument('--fan', nargs=3, metavar=('扇', 'セル', '状態'), help='例: --fan 634 3 G');
    ap.add_argument('--fix'); ap.add_argument('--cube', help='遷移の列 "#GQQ GQQG ..." を固定（対称性の節は残す）'); ap.add_argument('--germ', type=int)
    ap.add_argument('--nochain', action='store_true'); ap.add_argument('--nosym', action='store_true')
    ap.add_argument('--nopump', action='store_true')
    a = ap.parse_args(argv)
    e = Enc(a.k, PFUN.get(a.type), a.g, a.n0, a.L, a.M, not a.nochain, not a.nosym and not a.fix and a.germ is None, a.first, a.type != 'none', not a.nopump)
    if a.fix:
        with open(a.fix, encoding='utf-8') as f:
            e.fix(json.load(f)['rules'])
    if a.fan:
        e.fan(a.fan[0], int(a.fan[1]), a.fan[2])
    if a.cube:
        e.fix({x[:3]: x[3] for x in a.cube.split()})
    if a.germ is not None:
        e.fix(germ(a.germ))
    return a, e


if __name__ == '__main__':
    a, e = build()
    e.write(a.out)
    print(f'{a.out}: 変数 {e.nv} 節 {len(e.cl)}')

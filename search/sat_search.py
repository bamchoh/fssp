"""5状態 最小時間FSSP: 長さ 2..N を時刻 2n-2 で同時発火させるルールが存在するかを SAT で判定する。

使い方: python sat_search.py --from 2 --to 20 [--timeout 600] [--out found.json]

符号化:
  d[k][v]  : 近傍 k の遷移先が v（96近傍 x 5値, 各近傍でちょうど1つ）
  セル変数 : 長さ n, 時刻 t, セル i の状態（Q,G,A,B のちょうど1つ）
  - 光円錐 t < i-1 のセルは定数 Q（変数を作らない）
  - t+i <= 2n-2 のセルは半直線（右端なし）と一致するので共有（論文 Lemma 2.2）
  - t < 2n-2 では F 禁止、t = 2n-2 では全セル F
N を増やすと節は追加されるだけなので、1つのソルバーにインクリメンタルに追加する。
"""
import argparse, itertools, json, sys, time
from pysat.solvers import Solver

Q, G = 0, 1
BORDER = "#"
# 状態数 K は main() で設定: 作業状態 W = Q,G,A,B,... と発火状態 F
K = 5
W = []
F = None
NAME = ""

def set_states(k):
    global K, W, F, NAME
    K = k
    W = list(range(k - 1))
    F = k - 1
    NAME = "QGABCDE"[:k - 1] + "F"

class Enc:
    def __init__(self, solver_name, symbreak=False, chain=False, extra=0, ahead=0, rows=0):
        self.chain, self.extra, self.ahead, self.rows = chain, extra, ahead, rows
        self.nv = 0
        self.s = Solver(name=solver_name)
        self.ncl = 0
        self.d = {}  # (l,c,r) -> [var per value]
        for l in W + [BORDER]:
            for c in W:
                for r in W + [BORDER]:
                    if l == BORDER and r == BORDER:
                        continue
                    vs = [self.new() for _ in range(K)]
                    self.d[(l, c, r)] = vs
                    self.exactly_one(vs)
        self.add([self.d[(Q, Q, Q)][Q]])
        self.add([self.d[(Q, Q, BORDER)][Q]])
        self.half = {}      # (t,i) -> cell
        self.line = {}      # (n,t,i) -> cell
        self.done_half = set()
        if symbreak:
            self.add_symbreak()

    def add_symbreak(self):
        """補助状態の入れ替え対称性を破る（value precedence）。
        Q,G,# だけからなる近傍は補助状態の置換で動かないので、それらを固定順に並べ、
        補助状態 a (>A) を出力するなら、それより前の近傍で a-1 が出力されていなければならない。"""
        aux = W[2:]
        if len(aux) < 2:
            return
        inv = [k for k in self.d if all(x in (Q, G, BORDER) for x in k)]
        inv.sort(key=lambda k: (k != (BORDER, G, Q), k != (G, Q, Q), str(k)))  # 早く現れる近傍を先頭に
        for j, k in enumerate(inv):
            for a in aux[1:]:
                self.add([-self.d[k][a]] + [self.d[p][a - 1] for p in inv[:j]])

    def new(self):
        self.nv += 1
        return self.nv

    def add(self, cl):
        self.s.add_clause(cl)
        self.ncl += 1

    def exactly_one(self, vs):
        self.add(list(vs))
        for a, b in itertools.combinations(vs, 2):
            self.add([-a, -b])

    # セル表現: ('const', state) または ('var', {state: var})
    def new_cell(self):
        vs = {s: self.new() for s in W}
        self.exactly_one(list(vs.values()))
        return ('var', vs)

    def options(self, cell):
        """(state, literal or None) の列。None は常に真。"""
        if cell[0] == 'const':
            return [(cell[1], None)]
        return list(cell[1].items())

    def half_cell(self, t, i):
        if t == 0:
            return ('const', G if i == 1 else Q)
        if t < i - 1:
            return ('const', Q)
        key = (t, i)
        if key not in self.half:
            self.half[key] = self.new_cell()
            self.emit(self.half[key], self.half_cell(t - 1, i - 1) if i > 1 else ('const', BORDER),
                      self.half_cell(t - 1, i), self.half_cell(t - 1, i + 1), final=False)
        return self.half[key]

    def line_cell(self, n, t, i):
        if i == 0 or i == n + 1:
            return ('const', BORDER)
        if t + i <= 2 * n - 2:
            return self.half_cell(t, i)
        key = (n, t, i)
        if key not in self.line:
            T = 2 * n - 2
            if t == T:
                cell = ('const', F)  # 発火時刻: 全セル F
            else:
                cell = self.new_cell()
            self.line[key] = cell
            self.emit(cell, self.line_cell(n, t - 1, i - 1), self.line_cell(n, t - 1, i),
                      self.line_cell(n, t - 1, i + 1), final=(t == T))
        return self.line[key]

    def emit(self, X, Lc, Cc, Rc, final):
        for (l, ll), (c, cl), (r, rl) in itertools.product(self.options(Lc), self.options(Cc), self.options(Rc)):
            pre = [-x for x in (ll, cl, rl) if x is not None]
            dv = self.d[(l, c, r)]
            if final:
                self.add(pre + [dv[F]])
                continue
            self.add(pre + [-dv[F]])  # 発火前に F は禁止
            if X[0] == 'const':
                self.add(pre + [dv[X[1]]])
            else:
                for v in W:
                    self.add(pre + [-dv[v], X[1][v]])

    def add_line(self, n):
        for i in range(1, n + 1):
            self.line_cell(n, 2 * n - 2, i)
        if self.chain and n >= 3:
            self.add_chain(n - 1)
        # 先読み: 長さ n+1..n+ahead のラインは反射後 rows 行まで作り、F 禁止だけ課す（完全解なら必ず成り立つ）
        for m in range(n + 1, n + 1 + self.ahead):
            tmax = min(2 * m - 3, m - 1 + self.rows)
            for i in range(1, m + 1):
                if tmax + i > 2 * m - 2:
                    self.line_cell(m, tmax, i)
        for s in range(2 * n - 1, 2 * n - 1 + self.extra):  # 半直線を先まで延ばす（F禁止）
            for i in range(1, s + 1):
                if s - i >= i - 1:
                    self.half_cell(s - i, i)

    def add_chain(self, m):
        """Lemma 2.4: 長さ m, m+1 が同期するなら C_m(2m-1-i,i) != C_inf(2m-1-i,i) (1<=i<=m)。"""
        for i in range(1, m + 1):
            t = 2 * m - 1 - i
            Lc, Hc = self.line_cell(m, t, i), self.half_cell(t, i)
            for (a, al), (b, bl) in itertools.product(self.options(Lc), self.options(Hc)):
                if a == b:
                    cl = [-x for x in (al, bl) if x is not None]
                    if not cl:
                        raise RuntimeError("chain conflict on constants")
                    self.add(cl)

    def model_rule(self):
        m = set(x for x in self.s.get_model() if x > 0)
        rule = {}
        for (l, c, r), vs in self.d.items():
            for v in range(K):
                if vs[v] in m:
                    rule[(NAME[l] if l != BORDER else '#') + NAME[c] + (NAME[r] if r != BORDER else '#')] = NAME[v]
        return rule


def simulate(rule, n):
    c = ['G'] + ['Q'] * (n - 1)
    for t in range(1, 4 * n + 10):
        p = ['#'] + c + ['#']
        c = [rule.get(p[i - 1] + p[i] + p[i + 1], '?') for i in range(1, n + 1)]
        if '?' in c:
            return None
        if 'F' in c:
            return t if all(x == 'F' for x in c) else -t
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='lo', type=int, default=2)
    ap.add_argument('--to', dest='hi', type=int, default=20)
    ap.add_argument('--solver', default='cadical195')
    ap.add_argument('--out', default=None)
    ap.add_argument('--states', type=int, default=5)
    ap.add_argument('--symbreak', action='store_true')
    ap.add_argument('--chain', action='store_true')
    ap.add_argument('--extra', type=int, default=0)
    ap.add_argument('--ahead', type=int, default=0, help='先読みするラインの本数')
    ap.add_argument('--rows', type=int, default=0, help='先読みラインで反射後に作る行数')
    ap.add_argument('--fix', default=None, help='ルールJSONの遷移を固定する（制約の健全性チェック用）')
    a = ap.parse_args()
    set_states(a.states)
    e = Enc(a.solver, symbreak=a.symbreak, chain=a.chain, extra=a.extra, ahead=a.ahead, rows=a.rows)
    if a.fix:
        idx = {('#' if x == BORDER else NAME[x]): x for x in W + [BORDER]}
        for k, v in json.load(open(a.fix, encoding='utf-8'))['rules'].items():
            e.add([e.d[(idx[k[0]], idx[k[1]], idx[k[2]])][NAME.index(v)]])
    for n in range(2, a.lo):
        e.add_line(n)
    for N in range(a.lo, a.hi + 1):
        e.add_line(N)
        st = time.time()
        ok = e.s.solve()
        dt = time.time() - st
        print(f"N={N:3d} vars={e.nv:8d} clauses={e.ncl:9d} -> {'SAT' if ok else 'UNSAT'}  {dt:8.2f}s", flush=True)
        if not ok:
            extra = a.chain or a.extra or a.ahead
            what = "かつ完全解の必要条件（chain/extra/ahead）を満たす" if extra else ""
            print(f"  => 2..{N} を最小時間で同期し{what}{a.states}状態ルールは存在しない"
                  f" → {a.states}状態の完全な最小時間解は存在しない")
            return
        rule = e.model_rule()
        times = [simulate(rule, n) for n in range(2, N + 1)]
        assert all(t == 2 * n - 2 for n, t in zip(range(2, N + 1), times)), times
        if a.out:
            with open(a.out, 'w') as f:
                json.dump({"states": list(NAME), "N": N, "rules": dict(sorted(rule.items()))}, f, indent=1)


if __name__ == '__main__':
    main()

"""germ を固定した問題専用の軽い SAT 符号化。

旧方式（refute.py）との違い:
  - 長さ L のラインが使う半直線（反斜線 2L-2 まで）は germ（反斜線 78 まで）だけで決まるので、Python で計算して定数にする。
  - germ の遷移だけで値が決まるセルは定数に畳み込む（変数を作らない）。
  - 前のセル3つ（の表現）が同じセルは、ラインが違っても同じ変数を共有する（hash-consing。Giam 2026 の付録 A と同じ工夫）。
  - 変数を持つのは germ にない近傍の遷移と、反射後の三角形のうち値が決まらないセルだけ。
論理式の意味は refute.py（--chain、半直線の F 禁止は germ 列挙で保証済み）と同じ。

使い方: python germsat.py --germs logs/surv_c15_cl.txt --L 15 --select 5 [--solver cadical195] [--workers 1] [--out logs/x]
"""
import argparse, itertools, json, multiprocessing as mp, sys, time
from pysat.solvers import Solver

Q, G, A, B, F = 0, 1, 2, 3, 4
X = '#'
W = (Q, G, A, B)
NAME = 'QGABF'
IDX = {'Q': Q, 'G': G, 'A': A, 'B': B, 'F': F, '#': X}


def parse_germ(line):
    g = {}
    for item in line.strip().split(','):
        k, v = item.split('=')
        g[(IDX[k[0]], IDX[k[1]], IDX[k[2]])] = IDX[v]
    g[(Q, Q, Q)] = Q
    g[(Q, Q, X)] = Q
    return g


def kname(k):
    return ''.join('#' if x == X else NAME[x] for x in k)


class GermSat:
    def __init__(self, germ, L, chain=True, solver='cadical195', start=None, early=None):
        self.germ = germ
        self.L = L
        self.keep = [] if solver == 'dimacs' else None
        self.s = Solver(name='cadical195' if solver == 'dimacs' else solver)
        self.nv = 0
        self.ncl = 0
        self.unsat = False
        self.d = {}  # germ にない近傍 -> [var per value]
        for l in W + (X,):
            for c in W:
                for r in W + (X,):
                    if l == X and r == X:
                        continue
                    k = (l, c, r)
                    if k in germ:
                        continue
                    vs = [self.new() for _ in range(5)]
                    self.d[k] = vs
                    self.exactly_one(vs)
        self.half = self.simulate_half(2 * max(L, early[0] if early else 0))
        # ノード: ('c', 値) または ('v', {値: 変数})
        self.nodes = {}     # (lid, cid, rid) -> node id
        self.node = []      # id -> node
        self.cid = {}       # 定数値 -> node id
        self.memo = {}      # (n, t, i) -> node id
        self.chain = chain
        self.top = 1
        for n in range(2, (start or L) + 1):
            self.extend(n)
        if early:
            for m in range(L + 1, early[0] + 1):
                self.add_early(m, early[1])

    def add_early(self, m, T):
        """長さ m のラインの反射後 T 行（相対時刻 0..T）だけを作る。完全解の必要条件（Giam の G2, G3）:
        その範囲で F が出ない（cell の構築時に課される）、return chain が半直線と異なる。"""
        tmax = min(2 * m - 3, m - 1 + T)
        for i in range(1, m + 1):
            if tmax + i > 2 * m - 2:
                self.cell(m, tmax, i)
        for i in range(1, m + 1):
            t = 2 * m - 1 - i
            if t > tmax or t >= 2 * m - 2:
                continue
            h = self.hget(t, i)
            for v, lit in self.opts(self.cell(m, t, i)):
                if v == h:
                    self.add([] if lit is None else [-lit])

    def extend(self, n):
        """長さ n のラインを加える（n は順に増やす）。学習した節は引き継がれる。"""
        self.add_line(n)
        if self.chain and n - 1 >= 2:
            self.add_chain(n - 1)
        self.top = n

    def new(self):
        self.nv += 1
        return self.nv

    def add(self, cl):
        if not cl:
            self.unsat = True
        self.s.add_clause(cl)
        self.ncl += 1
        if getattr(self, 'keep', None) is not None:
            self.keep.append(list(cl))

    def write_dimacs(self, path):
        with open(path, 'w') as f:
            print(f"p cnf {self.nv} {len(self.keep)}", file=f)
            for cl in self.keep:
                print(' '.join(map(str, cl)), 0, file=f)

    def exactly_one(self, vs):
        self.add(list(vs))
        for a, b in itertools.combinations(vs, 2):
            self.add([-a, -b])

    def simulate_half(self, smax):
        """半直線を反斜線 smax まで germ だけで計算する"""
        h = {}
        def get(t, i):
            if i == 0:
                return X
            if t + 1 < i:
                return Q
            return h[(t, i)]
        h[(0, 1)] = G
        for s in range(2, smax + 1):
            for t in range(1, s):
                i = s - t
                if t + 1 < i:
                    continue
                k = (get(t - 1, i - 1), get(t - 1, i), get(t - 1, i + 1))
                if k not in self.germ:
                    raise RuntimeError(f"半直線 ({t},{i}) で germ にない近傍 {kname(k)}")
                h[(t, i)] = self.germ[k]
        self.hget = get
        return h

    def const(self, v):
        if v not in self.cid:
            self.cid[v] = len(self.node)
            self.node.append(('c', v))
        return self.cid[v]

    def opts(self, nid):
        nd = self.node[nid]
        return [(nd[1], None)] if nd[0] == 'c' else list(nd[1].items())

    def make(self, lid, cid_, rid):
        """前のセル3つから非発火セルのノードを作る（共有・定数畳み込みつき）"""
        key = (lid, cid_, rid)
        if key in self.nodes:
            return self.nodes[key]
        combos = list(itertools.product(self.opts(lid), self.opts(cid_), self.opts(rid)))
        dom = set()
        for (l, _), (c, _), (r, _) in combos:
            k = (l, c, r)
            if k in self.germ:
                dom.add(self.germ[k])
            else:
                dom.update(W)
        if len(dom) == 1:
            v = next(iter(dom))
            # 非 germ 近傍は F を出してはいけない
            for (l, ll), (c, cl), (r, rl) in combos:
                k = (l, c, r)
                pre = [-x for x in (ll, cl, rl) if x is not None]
                if k not in self.germ:
                    self.add(pre + [-self.d[k][F]])
                    self.add(pre + [self.d[k][v]])
            nid = self.const(v)
            self.nodes[key] = nid
            return nid
        vs = {v: self.new() for v in sorted(dom)}
        self.exactly_one(list(vs.values()))
        nid = len(self.node)
        self.node.append(('v', vs))
        self.nodes[key] = nid
        for (l, ll), (c, cl), (r, rl) in combos:
            k = (l, c, r)
            pre = [-x for x in (ll, cl, rl) if x is not None]
            if k in self.germ:
                self.add(pre + [vs[self.germ[k]]])
            else:
                self.add(pre + [-self.d[k][F]])
                for v in vs:
                    self.add(pre + [-self.d[k][v], vs[v]])
        return nid

    def cell(self, n, t, i):
        if i == 0 or i == n + 1:
            return self.const(X)
        if t + i <= 2 * n - 2:
            return self.const(self.hget(t, i))
        key = (n, t, i)
        if key not in self.memo:
            self.memo[key] = self.make(self.cell(n, t - 1, i - 1), self.cell(n, t - 1, i), self.cell(n, t - 1, i + 1))
        return self.memo[key]

    def add_line(self, n):
        T = 2 * n - 2
        for i in range(1, n + 1):
            preds = [self.cell(n, T - 1, i - 1), self.cell(n, T - 1, i), self.cell(n, T - 1, i + 1)]
            for (l, ll), (c, cl), (r, rl) in itertools.product(*(self.opts(p) for p in preds)):
                k = (l, c, r)
                pre = [-x for x in (ll, cl, rl) if x is not None]
                if k in self.germ:
                    if self.germ[k] != F:
                        self.add(pre)  # この組み合わせは起こりえない
                else:
                    self.add(pre + [self.d[k][F]])

    def add_chain(self, n):
        """Lemma 2.4: C_n(2n-1-i, i) != C_inf(2n-1-i, i)"""
        for i in range(1, n + 1):
            t = 2 * n - 1 - i
            if t >= 2 * n - 2:
                continue  # 発火行のセルは F なので半直線と必ず異なる
            h = self.hget(t, i)
            for v, lit in self.opts(self.cell(n, t, i)):
                if v == h:
                    self.add([] if lit is None else [-lit])

    def add_lemmas(self, path):
        """自作ソルバーが学習した nogood（近傍=値 の組は同時に成り立たない）を節として加える"""
        n = 0
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            cl = []
            for item in line.split(','):
                k, v = item.split('=')
                key = (IDX[k[0]], IDX[k[1]], IDX[k[2]])
                if key in self.germ:
                    if self.germ[key] == IDX[v]:
                        continue  # 常に成り立つ要素
                    cl = None
                    break         # 決して成り立たない要素を含む: この nogood は自明
                cl.append(-self.d[key][IDX[v]])
            if cl is None:
                continue
            self.add(cl)
            n += 1
        return n

    def model_rule(self):
        m = set(x for x in self.s.get_model() if x > 0)
        rule = {kname(k): NAME[v] for k, v in self.germ.items()}
        for k, vs in self.d.items():
            for v in range(5):
                if vs[v] in m:
                    rule[kname(k)] = NAME[v]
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


def solve_one(job):
    j, line, L, chain, solver = job[:5]
    lemmas = job[5] if len(job) > 5 else None
    st = time.time()
    g = GermSat(parse_germ(line), L, chain, solver)
    if lemmas:
        nl = g.add_lemmas(lemmas)
        print(f"  germ {j}: 補題 {nl} 個を追加", flush=True)
    build = time.time() - st
    r = False if g.unsat else g.s.solve()
    model = None
    if r:
        model = g.model_rule()
        bad = [n for n in range(2, L + 1) if simulate(model, n) != 2 * n - 2]
        assert not bad, f"モデルが長さ {bad} を同期しない（符号化の誤り）"
    return j, r, time.time() - st, build, g.nv, g.ncl, model


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germs', required=True)
    ap.add_argument('--L', type=int, default=10)
    ap.add_argument('--select', default=None, help='germ の番号（カンマ区切り、0始まり）。番号は元のファイルの行番号')
    ap.add_argument('--solver', default='cadical195')
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--no-chain', action='store_true')
    ap.add_argument('--out', default=None, help='結果の接頭辞（.jsonl に1行ずつ、SAT のルールは .satN.json）')
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--lemmas', default=None, help='自作ソルバーの nogood ファイル（{g} は germ 番号に置換）')
    a = ap.parse_args()
    lines = [l for l in open(a.germs, encoding='utf-8') if l.strip()]
    idx = [int(x) for x in a.select.split(',')] if a.select else list(range(len(lines)))
    jobs = [(j, lines[j], a.L, not a.no_chain, a.solver, (a.lemmas.replace('{g}', str(j)) if a.lemmas else None)) for j in idx]
    st = time.time()
    res = {}
    outf = open(a.out + '.jsonl', 'a', encoding='utf-8') if a.out else None
    with mp.Pool(min(a.workers, len(jobs))) as pool:
        for j, r, dt, build, nv, ncl, model in pool.imap_unordered(solve_one, jobs):
            res[j] = r
            tag = 'UNSAT' if r is False else 'SAT'
            if a.verbose or len(jobs) <= 50:
                print(f"  germ {j}: {tag} {dt:.1f}s（構築 {build:.1f}s、変数 {nv}、節 {ncl}）", flush=True)
            if outf:
                outf.write(json.dumps({'germ': j, 'L': a.L, 'result': tag, 'sec': round(dt, 2), 'solver': a.solver}) + '\n')
                outf.flush()
                if model:
                    with open(f"{a.out}.sat{j}.json", 'w', encoding='utf-8') as f:
                        json.dump({'germ_index': j, 'L': a.L, 'rules': dict(sorted(model.items()))}, f, indent=1)
    unsat = sum(1 for r in res.values() if r is False)
    print(f"{a.germs}: L={a.L} germ {len(jobs)} 個 → UNSAT {unsat}、SAT {len(jobs)-unsat}（{time.time()-st:.0f}秒）", flush=True)


if __name__ == '__main__':
    main()

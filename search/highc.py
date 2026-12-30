"""複雑度が K より大きい germ を、列挙せずに1つの論理式でまとめて反証する。

論理式（すべて完全解の必要条件）:
  - 長さ 2..L のラインを時刻 2n-2 で同期（sat_search.Enc と同じ符号化）、return chain
  - 半直線は反斜線 M（=78）まで F を出さない
  - 先頭セル C(t,t+1) は Q でない（Lemma 2.4）
  - PUMP(n,n') for 4 <= n < n' <= (M+2)/2（Lemma 3.3）
  - 半直線の t>=1, t+i<=M のセルで使われる近傍（QQQ 以外）が K+1 種類以上（= 複雑度 > K）
UNSAT なら「複雑度 > K の germ はどれも 2..L を同期できない」。

使い方: python highc.py --K 50 [--L 10] [--fix rule.json] [--budget 0]
"""
import argparse, itertools, json, sys, time
from pysat.card import CardEnc, EncType
import sat_search as ss


def build(K, L, M, fix=None):
    ss.set_states(5)
    Q, G, F, X = ss.Q, ss.G, ss.F, ss.BORDER
    e = ss.Enc('cadical195', chain=True, extra=0)
    for n in range(2, L + 1):
        e.add_line(n)
    cells = []
    for s in range(2, M + 1):
        for t in range(1, s):
            i = s - t
            if t + 1 >= i:
                e.half_cell(t, i)
                cells.append((t, i))
    # 先頭セルは Q でない
    for t in range(0, (M - 1) // 2 + 1):
        c = e.half_cell(t, t + 1)
        for v, lit in e.options(c):
            if v == Q:
                if lit is None:
                    raise RuntimeError('先頭が定数 Q')
                e.add([-lit])
    # PUMP(n, n')
    def lower(n, k):
        return ('const', Q) if n + k < 3 else e.half_cell(n + k - 3, n - k)
    def upper(n, k):
        return e.half_cell(n + k - 2, n - k)
    npump = 0
    for n2 in range(5, (M + 2) // 2 + 1):
        for n in range(4, n2):
            pos = [(upper(n, 0), upper(n2, 0))]
            for k in range(1, n // 2 + 1):
                pos += [(lower(n, k), lower(n2, k)), (upper(n, k), upper(n2, k))]
            if n % 2 == 1:
                pos.append((lower(n, (n + 1) // 2), lower(n2, (n + 1) // 2)))
            zs = []
            for a, b in pos:
                z = e.new()
                zs.append(z)
                for (va, la), (vb, lb) in itertools.product(e.options(a), e.options(b)):
                    if va == vb:
                        e.add([-z] + [-x for x in (la, lb) if x is not None])
            e.add(zs)
            npump += 1
    # 使われた近傍の指示変数
    occ = {}
    for (t, i) in cells:
        Lc = e.half_cell(t - 1, i - 1) if i > 1 else ('const', X)
        Cc, Rc = e.half_cell(t - 1, i), e.half_cell(t - 1, i + 1)
        for (l, ll), (c, cl), (r, rl) in itertools.product(e.options(Lc), e.options(Cc), e.options(Rc)):
            k = (l, c, r)
            if k == (Q, Q, Q):
                continue
            o = e.new()
            for x in (ll, cl, rl):
                if x is not None:
                    e.add([-o, x])
            occ.setdefault(k, []).append(o)
    used = []
    for k, os_ in occ.items():
        u = e.new()
        e.add([-u] + os_)
        used.append(u)
    card = CardEnc.atleast(lits=used, bound=K + 1, top_id=e.nv, encoding=EncType.seqcounter)
    for cl in card.clauses:
        e.add(cl)
    e.nv = max(e.nv, card.nv)
    if fix:
        idx = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'F': 4, '#': X}
        for k, v in json.load(open(fix, encoding='utf-8'))['rules'].items():
            key = (idx[k[0]], idx[k[1]], idx[k[2]])
            if key in e.d:
                e.add([e.d[key][idx[v]]])
    return e, len(used), npump


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--K', type=int, required=True)
    ap.add_argument('--L', type=int, default=10)
    ap.add_argument('--M', type=int, default=78)
    ap.add_argument('--fix', default=None)
    ap.add_argument('--budget', type=int, default=0)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    st = time.time()
    e, nk, npump = build(a.K, a.L, a.M, a.fix)
    print(f"K={a.K} L={a.L}: 変数 {e.nv}、節 {e.ncl}、候補の近傍 {nk}、PUMP {npump} 組（構築 {time.time()-st:.0f}秒）", flush=True)
    st = time.time()
    if a.budget:
        e.s.conf_budget(a.budget)
        r = e.s.solve_limited()
    else:
        r = e.s.solve()
    tag = {True: 'SAT', False: 'UNSAT', None: '打切り'}[r]
    print(f"K={a.K}: {tag}（{time.time()-st:.0f}秒）", flush=True)
    if r is True:
        rule = e.model_rule()
        times = [ss.simulate(rule, n) for n in range(2, a.L + 1)]
        assert all(t == 2 * n - 2 for n, t in zip(range(2, a.L + 1), times)), times
        m = a.L
        while ss.simulate(rule, m + 1) == 2 * m:
            m += 1
        print(f"  見つかったルールは 2..{m} を同期", flush=True)
        if a.out:
            json.dump({'K': a.K, 'L': a.L, 'syncs_up_to': m, 'rules': dict(sorted(rule.items()))},
                      open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

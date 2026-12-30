"""既知の解（Mazoyer の6状態解）の時空図を、局所的な写像 h で5状態に塗り替えられるかを SAT で調べる。

X(t,i) = h( M の窓 (t+dt, i+di) for (dt,di) in O ) とし、X が5状態 CA の規則 δ5 で動くこと、
X(0,·) = G Q Q ...、発火行だけが F、δ5(QQQ)=δ5(QQ#)=Q を要求する。
h が見つかれば、X は M と同じ時刻に発火するので、（窓の種類が出尽くしていれば）全長で同期する5状態解になる。

使い方: python factor.py --window r1 [--nmin 3] [--nmax 40] [--out logs/factor_r1.json]
  窓: r1 = 同時刻の両隣まで、r2 = 同時刻の2つ隣まで、r1p = r1 + 1時刻前の両隣まで、r2p = r2 + 1時刻前の r1
"""
import argparse, itertools, json, sys, time
from pysat.solvers import Solver

WINDOWS = {
    'r0': [(0, 0)],
    'r1': [(0, -1), (0, 0), (0, 1)],
    'r2': [(0, -2), (0, -1), (0, 0), (0, 1), (0, 2)],
    'r1p': [(0, -1), (0, 0), (0, 1), (-1, -1), (-1, 0), (-1, 1)],
    'r2p': [(0, -2), (0, -1), (0, 0), (0, 1), (0, 2), (-1, -1), (-1, 0), (-1, 1)],
    'r1pp': [(0, -1), (0, 0), (0, 1), (-1, -1), (-1, 0), (-1, 1), (-2, -1), (-2, 0), (-2, 1)],
}
W5 = 'QGAB'


def diagram(rule, n):
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, 2 * n - 1):
        p = ['#'] + rows[-1] + ['#']
        rows.append([rule[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    assert all(x == 'F' for x in rows[-1]) and all('F' not in r for r in rows[:-1]), n
    return rows


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='../docs/mazoyer_coq/mazoyer6.json')
    ap.add_argument('--window', default='r1')
    ap.add_argument('--nmin', type=int, default=3)
    ap.add_argument('--nmax', type=int, default=40)
    ap.add_argument('--out', default=None)
    ap.add_argument('--states', type=int, default=5, help='写す先の状態数（F を含む）')
    ap.add_argument('--maxtrans', type=int, default=0, help='写した先のルールが使う遷移（QQQ 以外）の数の上限')
    a = ap.parse_args()
    global W5
    W5 = 'QGABCDE'[:a.states - 1]
    rule = json.load(open(a.src, encoding='utf-8'))['rules']
    O = WINDOWS[a.window]
    wid = {}
    cons = set()
    init = {}  # 窓 -> 強制する値
    for n in range(a.nmin, a.nmax + 1):
        rows = diagram(rule, n)
        T = 2 * n - 2

        def cell(t, i):
            if i < 1 or i > n:
                return '#'
            if t < 0:
                return '^'
            return rows[t][i - 1]

        def X(t, i):
            if i == 0 or i == n + 1:
                return '#'
            if t == T:
                return 'F'
            w = tuple(cell(t + dt, i + di) for dt, di in O)
            return wid.setdefault(w, len(wid))

        for i in range(1, n + 1):
            init[X(0, i)] = 'G' if i == 1 else 'Q'
        for t in range(T):
            for i in range(1, n + 1):
                cons.add((X(t, i - 1), X(t, i), X(t, i + 1), X(t + 1, i)))
    print(f"窓 {a.window}: 窓の種類 {len(wid)}、制約 {len(cons)} 個（長さ {a.nmin}..{a.nmax}）", flush=True)

    s = Solver(name='cadical195')
    nv = [0]

    def new():
        nv[0] += 1
        return nv[0]

    def exactly_one(vs):
        s.add_clause(vs)
        for x, y in itertools.combinations(vs, 2):
            s.add_clause([-x, -y])

    h = {w: {c: new() for c in W5} for w in range(len(wid))}
    for w in h:
        exactly_one(list(h[w].values()))
    for w, v in init.items():
        s.add_clause([h[w][v]])
    d = {}
    for l in W5 + '#':
        for c in W5:
            for r in W5 + '#':
                if l == '#' and r == '#':
                    continue
                d[l + c + r] = {v: new() for v in W5 + 'F'}
                exactly_one(list(d[l + c + r].values()))
    s.add_clause([d['QQQ']['Q']])
    s.add_clause([d['QQ#']['Q']])

    def opts(x):
        return [('#', None)] if x == '#' else [(c, h[x][c]) for c in W5]

    u = {k: new() for k in d if k != 'QQQ'} if a.maxtrans else None
    for L, M, R, N in cons:
        for (lc, ll), (mc, ml), (rc, rl) in itertools.product(opts(L), opts(M), opts(R)):
            pre = [-x for x in (ll, ml, rl) if x is not None]
            k = lc + mc + rc
            if u is not None and k != 'QQQ':
                s.add_clause(pre + [u[k]])
            if N == 'F':
                s.add_clause(pre + [d[k]['F']])
            else:
                s.add_clause(pre + [-d[k]['F']])
                for v in W5:
                    s.add_clause(pre + [-d[k][v], h[N][v]])
    if u is not None:
        from pysat.card import CardEnc, EncType
        card = CardEnc.atmost(lits=list(u.values()), bound=a.maxtrans, top_id=nv[0], encoding=EncType.seqcounter)
        for cl in card.clauses:
            s.add_clause(cl)
    st = time.time()
    r = s.solve()
    print(f"  → {'写像がある（SAT）' if r else '写像はない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
    if not r:
        return
    m = set(x for x in s.get_model() if x > 0)
    rule5 = {k: next(v for v in vs if vs[v] in m) for k, vs in d.items()}

    def sim(n):
        c = ['G'] + ['Q'] * (n - 1)
        for t in range(1, 2 * n):
            p = ['#'] + c + ['#']
            c = [rule5[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)]
            if 'F' in c:
                return t if all(x == 'F' for x in c) else -t
        return 0

    usedk = set()
    for n in range(3, 81):
        c = ['G'] + ['Q'] * (n - 1)
        for t in range(1, 2 * n - 1):
            p = ['#'] + c + ['#']
            for i in range(1, n + 1):
                usedk.add(p[i - 1] + p[i] + p[i + 1])
            c = [rule5[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)]
            if 'F' in c:
                break
    usedk.discard('QQQ')
    print(f"  長さ 3..80 で実際に使う遷移: {len(usedk)} 個", flush=True)
    ok = [n for n in range(2, 301) if sim(n) == 2 * n - 2]
    bad = [n for n in range(2, 301) if sim(n) != 2 * n - 2]
    print(f"  得られた5状態ルール: 長さ 2..300 のうち {len(ok)} 個を同期。失敗: {bad[:15]}", flush=True)
    if a.out:
        json.dump({'states': list(W5 + 'F'), 'window': a.window, 'rules': dict(sorted(rule5.items()))},
                  open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

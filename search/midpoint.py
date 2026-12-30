"""部品の問題「中点に、いちばん早い時刻に印を付ける」に必要な最小の状態数を SAT で調べる。

状態は 0=Q, 1=G, 2..k-2 = 補助, k-1 = X（印）。境界は #。QQQ→Q、QQ#→Q は固定（FSSP と同じ静止条件）。
長さ n のライン（時刻0で セル1 が G、他は Q）について:
  中点 m（奇数 n なら (n+1)/2。偶数 n は --even で左右どちらかの中点）が、右端の折り返しが届く時刻
  τ = 2n − 1 − m に初めて X になる。時刻 τ までに、それ以外のセル・それ以前の時刻で X になるセルはない。
  （右端の情報がセル i に届くのは時刻 2n−1−i なので、τ が中点で印を付けられるいちばん早い時刻）
長さ 2..L（--odd なら奇数だけ）でこれを満たす k 状態の規則があるかを調べる。

使い方: python midpoint.py --k 4 --L 41 [--odd] [--even]
"""
import argparse, itertools, sys, time
from pysat.solvers import Solver


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--k', type=int, required=True)
    ap.add_argument('--L', type=int, default=41)
    ap.add_argument('--odd', action='store_true', help='奇数の長さだけを要求する')
    ap.add_argument('--allpar', action='store_true', help='--levels と併用：すべての長さ n を使い、各段の区間 [1,L_j] の中点（奇数なら1セル、偶数なら2セル）に印を付ける。L_1=n、L_{j+1}=ceil(L_j/2)')
    ap.add_argument('--levels', type=int, default=0, help='J>0 なら、長さ n = 2^J·k+1 だけを使い、左側の分割点 p_j = (n−1)/2^j + 1（j=1..J）すべてに、時刻 2n−1−p_j に初めて印 X を付ける')
    a = ap.parse_args()
    K = a.k
    X = K - 1
    BD = K  # 境界の記号
    nv = [0]

    def new():
        nv[0] += 1
        return nv[0]

    s = Solver(name='cadical195')
    # 規則の変数 rule[(l,c,r)][v]
    rule = {}
    for l in list(range(K)) + [BD]:
        for c in range(K):
            for r in list(range(K)) + [BD]:
                if l == BD and r == BD:
                    continue
                vs = [new() for _ in range(K)]
                rule[(l, c, r)] = vs
                s.add_clause(vs)
                for x, y in itertools.combinations(vs, 2):
                    s.add_clause([-x, -y])
    s.add_clause([rule[(0, 0, 0)][0]])
    s.add_clause([rule[(0, 0, BD)][0]])

    def solve_upto():
        st = time.time()
        ok = s.solve()
        return ok, time.time() - st

    for n in range(2, a.L + 1):
        if a.odd and n % 2 == 0:
            continue
        J = a.levels
        if J > 0 and a.allpar:
            marks = []
            Lj = n
            for j in range(J):
                if Lj < 2:
                    break
                marks += [(Lj + 1) // 2] if Lj % 2 == 1 else [Lj // 2, Lj // 2 + 1]
                Lj = (Lj + 1) // 2
            marks = sorted(set(marks))
            if len(marks) == 0:
                continue
            ms = [marks[-1]]
        elif J > 0:
            if (n - 1) % (2 ** J) != 0 or n < 2 ** J + 1:
                continue
            marks = [(n - 1) // (2 ** j) + 1 for j in range(1, J + 1)]
            ms = [marks[0]]
        else:
            marks = None
            ms = [(n + 1) // 2] if n % 2 == 1 else [n // 2, n // 2 + 1]
        # 偶数の n：左右どちらかの中点が、自分の時刻に X になればよい（選択変数）
        taus = {m: 2 * n - 1 - m for m in (marks or ms)}
        T = max(taus.values())
        # セルの変数
        cell = {}
        for t in range(T + 1):
            for i in range(1, n + 1):
                if t == 0:
                    cell[(t, i)] = ('c', 1 if i == 1 else 0)
                elif t + 1 < i:
                    cell[(t, i)] = ('c', 0)   # 光円錐の外は Q（静止条件から従う）
                else:
                    vs = [new() for _ in range(K)]
                    s.add_clause(vs)
                    for x, y in itertools.combinations(vs, 2):
                        s.add_clause([-x, -y])
                    cell[(t, i)] = ('v', vs)

        def opts(t, i):
            if i == 0 or i == n + 1:
                return [(BD, None)]
            c = cell[(t, i)]
            return [(c[1], None)] if c[0] == 'c' else [(v, c[1][v]) for v in range(K)]

        for t in range(1, T + 1):
            for i in range(1, n + 1):
                c = cell[(t, i)]
                if c[0] == 'c':
                    continue
                for (l, ll), (cc, cl), (r, rl) in itertools.product(opts(t - 1, i - 1), opts(t - 1, i), opts(t - 1, i + 1)):
                    pre = [-x for x in (ll, cl, rl) if x is not None]
                    for v in range(K):
                        s.add_clause(pre + [-rule[(l, cc, r)][v], c[1][v]])
        if marks:
            # 複数段の印：各 p_j は時刻 τ_j に初めて X（それ以前は X でない）。時刻 T までに、印の点以外のセルは X にならない
            for t in range(1, T + 1):
                for i in range(1, n + 1):
                    c = cell[(t, i)]
                    isx = None if c[0] == 'c' else c[1][X]
                    if i in taus:
                        tau = taus[i]
                        if t < tau:
                            if isx is None:
                                if c[1] == X: s.add_clause([])
                            else:
                                s.add_clause([-isx])
                        elif t == tau:
                            if isx is None:
                                if c[1] != X: s.add_clause([])
                            else:
                                s.add_clause([isx])
                    else:
                        if isx is None:
                            if c[1] == X: s.add_clause([])
                        else:
                            s.add_clause([-isx])
            ok, el = solve_upto()
            print(f"k={K}: {J} 段、{'すべての長さ' if a.allpar else f'長さ n=2^{J}k+1'}で {n} まで: {'ある（SAT）' if ok else 'ない（UNSAT）'}（{el:.1f}秒、変数 {nv[0]}）", flush=True)
            if not ok:
                print(f"→ {K} 状態では、{J} 段の分割点に最速で印を付けられない（長さ {n}）", flush=True)
                return
            continue
        # 印の条件
        sel = {}
        if len(ms) == 2:
            sel = {ms[0]: new(), ms[1]: new()}
            s.add_clause([sel[ms[0]], sel[ms[1]]])
        for t in range(1, T + 1):
            for i in range(1, n + 1):
                c = cell[(t, i)]
                isx = None if c[0] == 'c' else c[1][X]
                for m in ms:
                    tau = taus[m]
                    guard = [-sel[m]] if sel else []
                    if t > tau:
                        continue
                    if i == m and t == tau:
                        if isx is None:
                            if c[1] != X:
                                s.add_clause(guard)
                        else:
                            s.add_clause(guard + [isx])
                    else:
                        if isx is None:
                            if c[1] == X:
                                s.add_clause(guard)
                        else:
                            s.add_clause(guard + [-isx])
        ok, el = solve_upto()
        print(f"k={K}: 長さ {'奇数 ' if a.odd else ''}2..{n}: {'ある（SAT）' if ok else 'ない（UNSAT）'}（{el:.1f}秒、変数 {nv[0]}）", flush=True)
        if not ok:
            print(f"→ {K} 状態では、長さ {n} まで中点に最速で印を付けられない", flush=True)
            return
    print(f"→ {K} 状態で、長さ {a.L} まで中点に最速で印を付けられる", flush=True)


if __name__ == '__main__':
    main()

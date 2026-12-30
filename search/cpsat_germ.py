"""germ を固定した問題を OR-Tools CP-SAT で解く（CaDiCaL との比較用）。

各セルは「値 = 遷移表[20*左 + 5*中 + 右]」を Element 制約で表す（表は germ の遷移は定数、他は変数）。
発火行のセルは遷移表の値が F、それ以外のセルは値が Q,G,A,B のどれか（F 禁止）。return chain は半直線と異なる。
同じ前のセル3つを持つセルは同じ変数を共有する（germsat.py と同じ）。

使い方: python cpsat_germ.py --germs logs/surv_c15_cl.txt --select 4 --L 15 [--threads 1] [--tlimit 1200]
"""
import argparse, sys, time
from ortools.sat.python import cp_model
import germsat as gs

Q, G, A, B, F, X = gs.Q, gs.G, gs.A, gs.B, gs.F, gs.X
BDI = 4  # 近傍の番号での境界


def kidx(l, c, r):
    l = BDI if l == X else l
    r = BDI if r == X else r
    return (l * 4 + c) * 5 + r


def build(germ, L, chain=True):
    m = cp_model.CpModel()
    # 遷移表（100 要素）。germ の遷移は定数、他は 0..4 の変数、使われない番号は 0
    table = []
    evars = {}
    for idx in range(100):
        l, c, r = idx // 20, (idx // 5) % 4, idx % 5
        lk = X if l == BDI else l
        rk = X if r == BDI else r
        key = (lk, c, rk)
        if key in germ:
            table.append(germ[key])
        elif l == BDI and r == BDI:
            table.append(0)
        else:
            v = m.NewIntVar(0, 4, f"e{idx}")
            evars[key] = v
            table.append(v)
    half = gs.GermSat.__new__(gs.GermSat)
    half.germ = germ
    half.simulate_half(2 * L)
    hget = half.hget
    nodes = {}  # (前の3つの表現) -> 変数または定数
    memo = {}

    def rep(x):
        return ('v', x.Index()) if isinstance(x, cp_model.IntVar) else ('c', x)

    def cell(n, t, i):
        if i == 0 or i == n + 1:
            return X
        if t + i <= 2 * n - 2:
            return hget(t, i)
        key = (n, t, i)
        if key in memo:
            return memo[key]
        a, b, c = cell(n, t - 1, i - 1), cell(n, t - 1, i), cell(n, t - 1, i + 1)
        hk = (rep(a), rep(b), rep(c))
        if hk in nodes:
            memo[key] = nodes[hk]
            return nodes[hk]
        if all(not isinstance(x, cp_model.IntVar) for x in (a, b, c)) and (a, b, c) in germ:
            res = germ[(a, b, c)]
        else:
            res = m.NewIntVar(0, 3, f"x{n}_{t}_{i}")
            m.AddElement(index_expr(a, b, c), table, res)
        nodes[hk] = res
        memo[key] = res
        return res

    def index_expr(a, b, c):
        def term(x, w):
            if isinstance(x, cp_model.IntVar):
                return w * x
            return w * (BDI if x == X else x)
        e = term(a, 20) + term(b, 5) + term(c, 1)
        return e

    for n in range(2, L + 1):
        T = 2 * n - 2
        for i in range(1, n + 1):
            a, b, c = cell(n, T - 1, i - 1), cell(n, T - 1, i), cell(n, T - 1, i + 1)
            if all(not isinstance(x, cp_model.IntVar) for x in (a, b, c)) and (a, b, c) in germ:
                if germ[(a, b, c)] != F:
                    m.AddBoolOr([])  # 矛盾
                continue
            m.AddElement(index_expr(a, b, c), table, F)
    if chain:
        for n in range(2, L):
            for i in range(1, n + 1):
                t = 2 * n - 1 - i
                if t >= 2 * n - 2:
                    continue
                x = cell(n, t, i)
                h = hget(t, i)
                if isinstance(x, cp_model.IntVar):
                    m.Add(x != h)
                elif x == h:
                    m.AddBoolOr([])
    return m, evars


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germs', required=True)
    ap.add_argument('--select', required=True)
    ap.add_argument('--L', type=int, default=15)
    ap.add_argument('--threads', type=int, default=1)
    ap.add_argument('--tlimit', type=float, default=1200)
    a = ap.parse_args()
    lines = [l for l in open(a.germs, encoding='utf-8') if l.strip()]
    for j in map(int, a.select.split(',')):
        st = time.time()
        m, ev = build(gs.parse_germ(lines[j]), a.L)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = a.threads
        solver.parameters.max_time_in_seconds = a.tlimit
        r = solver.Solve(m)
        dt = time.time() - st
        tag = {cp_model.OPTIMAL: 'SAT', cp_model.FEASIBLE: 'SAT', cp_model.INFEASIBLE: 'UNSAT'}.get(r, '時間切れ')
        if tag == 'SAT':
            rule = {gs.kname(k): gs.NAME[v] for k, v in parse_rule(lines[j]).items()}
            for k, v in ev.items():
                rule[gs.kname(k)] = gs.NAME[solver.Value(v)]
            bad = [n for n in range(2, a.L + 1) if gs.simulate(rule, n) != 2 * n - 2]
            assert not bad, f"モデルが長さ {bad} を同期しない"
        print(f"  germ {j}: {tag} {dt:.2f}s（矛盾 {solver.NumConflicts()}、分岐 {solver.NumBranches()}）", flush=True)


def parse_rule(line):
    return gs.parse_germ(line)


if __name__ == '__main__':
    main()

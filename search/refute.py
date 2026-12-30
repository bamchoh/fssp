"""germ を1つずつ固定して SAT で反証する（論文 命題 6.4 の SAT 部分）。

使い方: python refute.py --germs logs/germs_c14.txt --L 10 [--workers 16] [--budget 0] [--out logs/surv.txt]

論理式: 長さ 2..L のラインを時刻 2n-2 で同期、半直線は反斜線 M (=78) まで F 禁止、return chain（--chain）。
germ の遷移を仮定として与えて解く。UNSAT なら、その germ を含むルールは 2..L を同期できない。
SAT（またはbudget切れ）の germ を --out に書き出す（次の段で長い L や定理 4.1 にかける）。
"""
import argparse, multiprocessing as mp, sys, time
import sat_search as ss

_enc = None
IDX = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'F': 4}


def parse_germ(line):
    out = []
    for item in line.strip().split(','):
        k, v = item.split('=')
        f = lambda ch: ss.BORDER if ch == '#' else IDX[ch]
        out.append(((f(k[0]), f(k[1]), f(k[2])), IDX[v]))
    return out


def init_worker(L, M, chain, solver, n2=0, rows=0):
    global _enc
    ss.set_states(5)
    _enc = ss.Enc(solver, chain=chain, extra=0)
    for n in range(2, L + 1):
        _enc.add_line(n)
    # 先読み（論文 G2, G3）: 長さ L+1..n2 のラインの反射後 rows 行は F を出さず、
    # その範囲の return chain（反斜線 2m-1）は半直線と異なる。完全解なら必ず成り立つ。
    import itertools
    for m in range(L + 1, n2 + 1):
        tmax = min(2 * m - 3, m - 1 + rows)
        for i in range(1, m + 1):
            if tmax + i > 2 * m - 2:
                _enc.line_cell(m, tmax, i)
        if m < n2:
            for i in range(max(1, m - rows), m + 1):
                t = 2 * m - 1 - i
                if t > tmax:
                    continue
                Lc, Hc = _enc.line_cell(m, t, i), _enc.half_cell(t, i)
                for (a, al), (b, bl) in itertools.product(_enc.options(Lc), _enc.options(Hc)):
                    if a == b:
                        _enc.add([-x for x in (al, bl) if x is not None])
    for s in range(2, M + 1):  # 半直線を反斜線 M まで（F 禁止）
        for i in range(1, s + 1):
            if s - i >= i - 1:
                _enc.half_cell(s - i, i)


def solve(job):
    j, germ, budget = job
    lits = [_enc.d[k][v] for k, v in germ]
    st = time.time()
    if budget > 0:
        _enc.s.conf_budget(budget)
        r = _enc.s.solve_limited(assumptions=lits)
    else:
        r = _enc.s.solve(assumptions=lits)
    model = _enc.model_rule() if r is True else None
    return j, r, time.time() - st, model


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germs', required=True)
    ap.add_argument('--L', type=int, default=10)
    ap.add_argument('--M', type=int, default=78)
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--budget', type=int, default=0, help='衝突回数の上限（0 は無制限）')
    ap.add_argument('--no-chain', action='store_true')
    ap.add_argument('--out', default=None)
    ap.add_argument('--solver', default='cadical195', help='pysat のソルバー名')
    ap.add_argument('--n2', type=int, default=0, help='先読みするラインの最大長（G2, G3）')
    ap.add_argument('--rows', type=int, default=0, help='先読みラインで反射後に見る行数')
    ap.add_argument('--select', default=None, help='処理する germ の番号（カンマ区切り、0始まり）')
    a = ap.parse_args()
    lines = [l for l in open(a.germs, encoding='utf-8') if l.strip()]
    if a.select:
        lines = [lines[int(x)] for x in a.select.split(',')]
    germs = [parse_germ(l) for l in lines]
    st = time.time()
    res = {}
    with mp.Pool(a.workers, initializer=init_worker, initargs=(a.L, a.M, not a.no_chain, a.solver, a.n2, a.rows)) as pool:
        for k, (j, r, dt, model) in enumerate(pool.imap_unordered(solve, [(j, g, a.budget) for j, g in enumerate(germs)])):
            res[j] = (r, dt)
            if model is not None and a.out:
                import json
                path = f"{a.out}.sat{j}.json"
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump({'germ_index': j, 'L': a.L, 'rules': dict(sorted(model.items()))}, f, indent=1)
            if len(germs) <= 200:
                tag = 'UNSAT' if r is False else 'SAT' if r is True else '未決'
                print(f"  germ {j}: {tag} {dt:.1f}s", flush=True)
            elif (k + 1) % 1000 == 0:
                print(f"  {k+1}/{len(germs)} 件 {time.time()-st:.0f}s", flush=True)
    unsat = sum(1 for r, _ in res.values() if r is False)
    sat = sum(1 for r, _ in res.values() if r is True)
    undec = len(germs) - unsat - sat
    tmax = max(dt for _, dt in res.values())
    print(f"{a.germs}: L={a.L} germ {len(germs)} 個 → UNSAT {unsat}、SAT {sat}、未決 {undec}"
          f"（{time.time()-st:.0f}秒、最長 {tmax:.1f}秒）", flush=True)
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            for j in range(len(germs)):
                if res[j][0] is not False:
                    f.write(lines[j].strip() + '\n')


if __name__ == '__main__':
    main()

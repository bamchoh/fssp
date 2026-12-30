"""右端が「壁」（Mazoyer 型）になる最小時間ルールを SAT で探す。

長さ n のラインで、先頭が右端に着いてからの相対時刻を τ = t − (n−1) とする。
右端のセル n が d ≤ τ ≤ floor(frac·(n−1)) の間ずっと Q であることを要求する（区間が空の n には何も課さない）。
Mazoyer の6状態解は d=4、frac=0.6 を満たす（Q は τ=4 から約 2(n−1)/3 まで続く）。634番型（右端が将軍）は満たさない。

--tri：右端から κ ≤ τ−d の三角形全体を Q にする（Mazoyer は d=4, frac=0.3 で長さ 3..150 すべて満たす。CVF 718個は1個も満たさない）。

使い方: python wall.py [--states 5] [--d 4] [--frac 0.6] [--to 20] [--out logs/wall.json]
"""
import argparse, json, math, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--states', type=int, default=5)
    ap.add_argument('--d', type=int, default=4)
    ap.add_argument('--frac', type=float, default=0.6)
    ap.add_argument('--to', type=int, default=20)
    ap.add_argument('--out', default=None)
    ap.add_argument('--tri', action='store_true', help='右端のセルだけでなく、反射した先頭の後ろの三角形 κ ≤ τ−d 全体を Q にする')
    a = ap.parse_args()
    ss.set_states(a.states)
    e = ss.Enc('cadical195')
    for L in range(2, a.to + 1):
        e.add_line(L)
        hi = math.floor(a.frac * (L - 1))
        for tau in range(a.d, hi + 1):
            for k in (range(0, tau - a.d + 1) if a.tri else (0,)):
                c = e.line_cell(L, L - 1 + tau, L - k)
                if c[0] == 'const':
                    if c[1] != ss.Q:
                        e.add([])
                else:
                    e.add([c[1][ss.Q]])
        st = time.time()
        ok = e.s.solve()
        print(f"長さ 2..{L}（右端 Q: τ={a.d}..{hi}）: {'ある（SAT）' if ok else 'ない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            print(f"  → 右端が壁（d={a.d}, frac={a.frac}）の{a.states}状態ルールで、長さ 2..{L} を同期するものはない", flush=True)
            return
        rule = e.model_rule()
        sync = [m for m in range(2, 60) if ss.simulate(rule, m) == 2 * m - 2]
        print(f"   同期する長さ: {sync}", flush=True)
        if a.out:
            json.dump({'required_upto': L, 'd': a.d, 'frac': a.frac, 'syncs': sync, 'rules': dict(sorted(rule.items()))},
                      open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

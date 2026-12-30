"""既知の6状態解の「扇の内側」を固定したまま、5状態（発火以外4状態）で同期できるかを SAT で調べる。

半直線のセル (t, i) のうち i >= imin のものを、元の解と同じ値に固定する（元の解の内側が Q・G・もう1状態だけでできていることが前提。
そのもう1状態を A に写す）。左端の imin-1 個のセルと、反射後の遷移は自由。
長さ 2..L を順に足して、最小時間で同期するルールがあるかを調べる。

使い方: python fixfan.py --src ../docs/ccvf/json/sol_634.json [--imin 3] [--to 20] [--M 80] [--out logs/fixfan634.json]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--imin', type=int, default=3, help='この番号以降のセルを固定する')
    ap.add_argument('--to', type=int, default=20)
    ap.add_argument('--M', type=int, default=80, help='半直線を少なくともこの反斜線まで固定する')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    # 元の解の半直線
    T = max(a.M, 2 * a.to) + 4
    n = T + 10
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, T + 1):
        p = ['#'] + rows[-1] + ['#']
        rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    inner = set(rows[t][i - 1] for t in range(T + 1) for i in range(a.imin, t + 2))
    extra = sorted(inner - {'Q', 'G'})
    print(f"元の解の内側（セル {a.imin} 以降）に現れる状態: {sorted(inner)}", flush=True)
    if len(extra) > 2:
        print("内側が4状態に収まらないので、この実験はできない")
        return
    ss.set_states(5)
    mp = {'Q': ss.Q, 'G': ss.G}
    for j, x in enumerate(extra):
        mp[x] = 2 + j  # A, B の順に割り当てる
    e = ss.Enc('cadical195')
    fixed = set()

    def fix_upto(S):
        for s in range(2, S + 1):
            for t in range(1, s):
                i = s - t
                if i < a.imin or t + 1 < i or (t, i) in fixed:
                    continue
                fixed.add((t, i))
                want = mp[rows[t][i - 1]]
                c = e.half_cell(t, i)
                if c[0] == 'const':
                    if c[1] != want:
                        e.add([])
                else:
                    e.add([c[1][want]])

    for L in range(2, a.to + 1):
        e.add_line(L)
        fix_upto(max(a.M, 2 * L - 2))
        st = time.time()
        ok = e.s.solve()
        print(f"長さ 2..{L}: 変数 {e.nv}、節 {e.ncl} → {'ある（SAT）' if ok else 'ない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            print(f"  → 扇の内側（セル {a.imin} 以降）を保ったまま、5状態で長さ 2..{L} を同期することはできない", flush=True)
            return
        rule = e.model_rule()
        sync = [m for m in range(2, 80) if ss.simulate(rule, m) == 2 * m - 2]
        print(f"   同期する長さ: {sync}", flush=True)
        if a.out:
            json.dump({'required_upto': L, 'syncs': sync, 'rules': dict(sorted(rule.items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

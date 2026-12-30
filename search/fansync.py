"""扇の G の配置（セル imin 以降）を保ち、半直線では B を使わず（Q・G・A だけ）、長さ 2..L を同期する5状態ルールがあるかを SAT で調べる。

fixfan.py との違い：内側のセルの色そのものは固定せず、G かどうかだけを元の解に合わせる。G 以外のセルは Q か A を SAT が選ぶ。
B は反射後（ライン固有のセル）でだけ使える。左端の imin−1 セルは自由（ただし B は使えない）。

使い方: python fansync.py --src ../docs/ccvf/json/sol_634.json [--imin 3] [--M 120] [--to 22] [--out logs/fansync634.json]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--imin', type=int, default=3)
    ap.add_argument('--M', type=int, default=120)
    ap.add_argument('--to', type=int, default=22)
    ap.add_argument('--out', default=None)
    ap.add_argument('--bfree', type=int, default=1, help='この番号より左のセルは半直線でも B を使ってよい')
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    T = max(a.M, 2 * a.to) + 4
    n = T + 10
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, T + 1):
        p = ['#'] + rows[-1] + ['#']
        rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    ss.set_states(5)
    B = ss.NAME.index('B')
    e = ss.Enc('cadical195')
    fixed = set()

    def fix_upto(S):
        for s in range(2, S + 1):
            for t in range(1, s):
                i = s - t
                if t + 1 < i or (t, i) in fixed:
                    continue
                fixed.add((t, i))
                c = e.half_cell(t, i)
                if i < a.bfree:
                    continue  # 左端の bfree−1 セルは B も使える
                if c[0] == 'const':
                    if c[1] == B:
                        e.add([])
                else:
                    e.add([-c[1][B]])
                if i < a.imin:
                    continue
                isg = rows[t][i - 1] == 'G'
                if c[0] == 'const':
                    if (c[1] == ss.G) != isg:
                        e.add([])
                else:
                    e.add([c[1][ss.G]] if isg else [-c[1][ss.G]])

    for L in range(2, a.to + 1):
        e.add_line(L)
        fix_upto(max(a.M, 2 * L - 2))
        st = time.time()
        ok = e.s.solve()
        print(f"長さ 2..{L}: {'ある（SAT）' if ok else 'ない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            print(f"  → 扇の G 配置（セル {a.imin} 以降、反斜線 {a.M} まで）を保ち、半直線を Q・G・A だけで描く5状態ルールで、長さ 2..{L} を同期するものはない", flush=True)
            return
        rule = e.model_rule()
        sync = [m for m in range(2, 60) if ss.simulate(rule, m) == 2 * m - 2]
        print(f"   同期する長さ: {sync}", flush=True)
        if a.out:
            json.dump({'required_upto': L, 'syncs': sync, 'rules': dict(sorted(rule.items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

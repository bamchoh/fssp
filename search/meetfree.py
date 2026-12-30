"""中点の出会いで右向きの新しい信号が生まれるかを、出会いの形を借りずに調べる。

条件:
  - 半直線：元の解の G 配置（セル imin 以降）を保ち、セル bfree 以降では --forbid の状態を使わない。
  - 長さ n ∈ --ns の各ラインについて、中点 (t0, i0) = (⌊1.5n⌋−1, ⌊n/2⌋) の近く（時刻のずれ dt ∈ [−W, W]、位置のずれ di ∈ [−W, W]、
    ライン・ずれごとに SAT が1つ選ぶ）から、右へ速さ1で進む信号が D 時刻続く：
    d = 0..D−1 で、セル (t0+dt+d, i0+di+d) は G、そのすぐ右 (t0+dt+d, i0+di+d+1) は G でない。
  - --rightfan のとき：各ラインの反射後で、中点の出会いより前（τ < n/2 − 2）かつ右端に近い範囲（κ < τ − 2）では、元の解の G 配置を保つ。
同期（発火）は要求しない。

使い方: python meetfree.py --src ../docs/ccvf/json/sol_634.json [--ns 40,48,56,64] [--W 4] [--D 8] [--rightfan]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--ns', default='40,48,56,64')
    ap.add_argument('--W', type=int, default=4)
    ap.add_argument('--D', type=int, default=8)
    ap.add_argument('--imin', type=int, default=3)
    ap.add_argument('--bfree', type=int, default=3)
    ap.add_argument('--forbid', default='B')
    ap.add_argument('--rightfan', action='store_true')
    ap.add_argument('--states', type=int, default=5)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    ns = [int(x) for x in a.ns.split(',')]
    N = max(ns)
    T = 2 * N
    rows = [['G'] + ['Q'] * (T + 5)]
    for t in range(1, T + 1):
        p = ['#'] + rows[-1] + ['Q']
        rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, len(rows[-1]) + 1)])
    ss.set_states(a.states)
    e = ss.Enc('cadical195')
    forb = [ss.NAME.index(x) for x in a.forbid]

    def isg(c):
        return None if c[0] == 'const' else c[1][ss.G]

    def req(c, want):
        if c[0] == 'const':
            if (c[1] == ss.G) != want:
                e.add([])
        else:
            e.add([c[1][ss.G]] if want else [-c[1][ss.G]])

    # 半直線（必要な範囲：反斜線 2N−2 まで、時刻は最大のラインの解析範囲まで）
    tmax = max(int(1.5 * n) + a.W + a.D for n in ns)
    for s in range(2, 2 * N - 1):
        for t in range(1, s):
            i = s - t
            if t + 1 < i or t > tmax:
                continue
            c = e.half_cell(t, i)
            if i >= a.bfree:
                for v in forb:
                    if c[0] == 'const':
                        if c[1] == v:
                            e.add([])
                    else:
                        e.add([-c[1][v]])
            if i >= a.imin:
                req(c, rows[t][i - 1] == 'G')
    for n in ns:
        line = [['G'] + ['Q'] * (n - 1)]
        for t in range(1, 2 * n - 1):
            p = ['#'] + line[-1] + ['#']
            line.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
        t0, i0 = (3 * n) // 2 - 1, n // 2
        sels = []
        for dt in range(-a.W, a.W + 1):
            for di in range(-a.W, a.W + 1):
                e.nv += 1
                x = e.nv
                sels.append(x)
                for d in range(a.D):
                    t, i = t0 + dt + d, i0 + di + d
                    if i + 1 > n or t >= 2 * n - 2:
                        e.add([-x])
                        break
                    c1 = e.line_cell(n, t, i)
                    c2 = e.line_cell(n, t, i + 1)
                    for c, want in ((c1, True), (c2, False)):
                        if c[0] == 'const':
                            if (c[1] == ss.G) != want:
                                e.add([-x])
                        else:
                            e.add([-x, c[1][ss.G] if want else -c[1][ss.G]])
        e.add(sels)
        if a.rightfan:
            for tau in range(0, n // 2 - 2):
                for k in range(0, max(0, tau - 2)):
                    t, i = n - 1 + tau, n - k
                    if t + i <= 2 * n - 2:
                        continue
                    req(e.line_cell(n, t, i), line[t][i - 1] == 'G')
    st = time.time()
    ok = e.s.solve()
    print(f"{a.src.split('/')[-1]}、長さ {ns}、{'右端の扇あり' if a.rightfan else '右端の条件なし'}："
          f"{'右向きの信号を生める（SAT）' if ok else '生めない（UNSAT）'}（{time.time()-st:.1f}秒、変数 {e.nv}）", flush=True)
    if ok and a.out:
        json.dump({'rules': dict(sorted(e.model_rule().items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

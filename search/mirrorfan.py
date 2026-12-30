"""中点分割型の「右端の将軍」問題：半直線の扇と、右端から出る左向きの扇を、k 状態で両立できるかを SAT で調べる。

1本の長いライン（長さ n）だけを考え、同期（発火）は要求しない。課す条件:
  - 半直線の部分（t+i <= 2n-2）：元の解の G の配置を、セル imin 以降で保つ。--forbid の状態は半直線に出さない。
  - 反射後の右端付近（相対時刻 τ <= TR、右端からの距離 κ <= τ）：元の解の G の配置を保つ（左向きの扇）。
G 以外のセルは自由。n が大きければ、右端付近は半直線の先頭付近だけで決まる（Giam §3）ので、n による違いは小さい。

使い方: python mirrorfan.py --src ../docs/ccvf/json/sol_634.json [--states 5] [--forbid B] [--n 90] [--TR 40] [--imin 3]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--states', type=int, default=5)
    ap.add_argument('--forbid', default='')
    ap.add_argument('--n', type=int, default=90)
    ap.add_argument('--TR', type=int, default=40)
    ap.add_argument('--imin', type=int, default=3)
    ap.add_argument('--step', type=int, default=10)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    n = a.n
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, n - 1 + a.TR + 1):
        p = ['#'] + rows[-1] + ['#']
        rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    ss.set_states(a.states)
    e = ss.Enc('cadical195')

    def constrain(c, orig, i, half):
        if half:
            for x in a.forbid:
                v = ss.NAME.index(x)
                if c[0] == 'const':
                    if c[1] == v:
                        e.add([])
                else:
                    e.add([-c[1][v]])
        if i < a.imin:
            return
        if c[0] == 'const':
            if (c[1] == ss.G) != (orig == 'G'):
                e.add([])
        else:
            e.add([c[1][ss.G]] if orig == 'G' else [-c[1][ss.G]])

    # 半直線の部分（ラインの t+i <= 2n-2）
    for s in range(2, 2 * n - 1):
        for t in range(1, s):
            i = s - t
            if t + 1 < i or i > n or t > n - 1 + a.TR:
                continue
            constrain(e.half_cell(t, i), rows[t][i - 1], i, True)
    st = time.time()
    ok = e.s.solve()
    print(f"半直線（反斜線 {2*n-2} まで、{'・'.join(x for x in ss.NAME[:-1] if x not in a.forbid)} だけ）: {'描ける' if ok else '描けない'}（{time.time()-st:.1f}秒）", flush=True)
    if not ok:
        return
    # 反射後の右端付近を τ を増やしながら
    done = -1
    for TR in list(range(a.step, a.TR + 1, a.step)) + ([a.TR] if a.TR % a.step else []):
        for tau in range(done + 1, TR + 1):
            for k in range(0, tau + 1):
                t, i = n - 1 + tau, n - k
                if t + i <= 2 * n - 2:
                    continue
                constrain(e.line_cell(n, t, i), rows[t][i - 1], i, False)
        done = TR
        st = time.time()
        ok = e.s.solve()
        print(f"  ＋右端から左向きの扇（τ <= {TR}）: {'両立する（SAT）' if ok else '両立しない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            return
        if a.out:
            json.dump({'n': n, 'TR': TR, 'rules': dict(sorted(e.model_rule().items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

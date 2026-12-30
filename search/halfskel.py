"""既知の解の半直線の「骨組み」（指定した状態のセルの配置）を、5状態（発火以外4状態）で描けるかを SAT で調べる。

半直線のセル (t, i)（反斜線 t+i <= S）について「元の解で s ⇔ 5状態ルールで s」を課す（s は --keep の各状態）。
他のセルは残りの状態で自由。ラインの同期は要求しない（扇を描けるかだけを調べる）。
S を --step ずつ増やし、どこで描けなくなるかを報告する。

使い方: python halfskel.py --src ../docs/mazoyer_coq/mazoyer6.json --keep G [--S 160] [--step 10]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--keep', default='G')
    ap.add_argument('--S', type=int, default=160)
    ap.add_argument('--step', type=int, default=10)
    ap.add_argument('--out', default=None)
    ap.add_argument('--imin', type=int, default=1, help='G の配置を保つのはこの番号以降のセルだけ（左端の時計は自由にする）')
    ap.add_argument('--forbid', default='', help='半直線に現れてはいけない状態（例: B）。半直線を Q・G・A の3状態だけで描けるかを調べる')
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    n = a.S + 5
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, a.S + 1):
        p = ['#'] + rows[-1] + ['Q']
        rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    ss.set_states(5)
    idx = {'Q': ss.Q, 'G': ss.G}
    e = ss.Enc('cadical195')
    done = 1
    for S in list(range(a.step, a.S + 1, a.step)) + ([a.S] if a.S % a.step else []):
        for s in range(done + 1, S + 1):
            for t in range(1, s):
                i = s - t
                if t + 1 < i:
                    continue
                c = e.half_cell(t, i)
                orig = rows[t][i - 1]
                for x in a.forbid:
                    v = ss.NAME.index(x)
                    if c[0] == 'const':
                        if c[1] == v:
                            e.add([])
                    else:
                        e.add([-c[1][v]])
                for k in (a.keep if i >= a.imin else ''):
                    v = idx[k]
                    if c[0] == 'const':
                        if (c[1] == v) != (orig == k):
                            e.add([])
                    else:
                        e.add([c[1][v]] if orig == k else [-c[1][v]])
        done = S
        st = time.time()
        ok = e.s.solve()
        print(f"反斜線 {S} まで: {'描ける（SAT）' if ok else '描けない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            return
        if a.out:
            json.dump({'S': S, 'keep': a.keep, 'rules': dict(sorted(e.model_rule().items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

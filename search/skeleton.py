"""既知の解の「骨組み」（指定した状態のセルの配置）を保ったまま、5状態で同期できるかを SAT で調べる。

長さ 2..L のすべてのラインの、発火前のすべてのセルについて、
  元の解でそのセルが骨組みの状態 s ⇔ 5状態ルールでもそのセルが s
を課す（--keep G なら G の配置だけ、--keep GQ なら G と Q の両方の配置を保つ）。それ以外のセルは残りの状態で自由に塗る。
局所的な塗り替え（factor.py）と違い、新しい状態がどれだけ遠くの情報に依存してもよい。

使い方: python skeleton.py --src ../docs/ccvf/json/sol_634.json --keep G [--to 20]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--keep', default='G')
    ap.add_argument('--to', type=int, default=20)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    ss.set_states(5)
    idx = {'Q': ss.Q, 'G': ss.G}
    e = ss.Enc('cadical195')
    for L in range(2, a.to + 1):
        e.add_line(L)
        rows = [['G'] + ['Q'] * (L - 1)]
        for t in range(1, 2 * L - 2):
            p = ['#'] + rows[-1] + ['#']
            rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, L + 1)])
        for t in range(1, 2 * L - 2):
            for i in range(1, L + 1):
                orig = rows[t][i - 1]
                c = e.line_cell(L, t, i)
                for s in a.keep:
                    v = idx[s]
                    if c[0] == 'const':
                        if (c[1] == v) != (orig == s):
                            e.add([])
                    else:
                        e.add([c[1][v]] if orig == s else [-c[1][v]])
        st = time.time()
        ok = e.s.solve()
        print(f"長さ 2..{L}: {'ある（SAT）' if ok else 'ない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            print(f"  → 元の解の {'・'.join(a.keep)} の配置を保ったまま、5状態で長さ 2..{L} を同期することはできない", flush=True)
            return
        if a.out:
            rule = e.model_rule()
            json.dump({'required_upto': L, 'keep': a.keep, 'rules': dict(sorted(rule.items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

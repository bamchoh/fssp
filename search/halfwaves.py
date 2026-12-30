"""半直線に「分割波」を2本以上出す5状態ルールがあるかを SAT で調べる。

波の定義（Mazoyer の6状態解の半直線に合わせる）:
  速さ v の波: 時刻 t0..T の各時刻で、位置 round(v*t) の ±w の範囲に目印の状態 m が少なくとも1つある。
  隣り合う波の間（どちらの線からも gap 以上離れたセル）と、最初の波と先頭の間には m が現れない。
  最も遅い波より左の領域は自由（さらに遅い波があってよい）。
型: mazoyer = 速さ 1/2, 2/7（線を 2/3, 4/9 で分ける）、waksman = 速さ 1/3, 1/7（1/2, 1/4 で分ける）
--L を付けると、長さ 2..L のラインの同期（return chain 込み）も同時に課す。

使い方: python halfwaves.py --type mazoyer --marker Q [--T 100] [--w 2] [--gap 3] [--t0 20] [--L 0]
"""
import argparse, json, sys, time
from fractions import Fraction
import sat_search as ss

TYPES = {'mazoyer': [Fraction(1, 2), Fraction(2, 7)], 'waksman': [Fraction(1, 3), Fraction(1, 7)]}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--type', default='mazoyer', choices=list(TYPES))
    ap.add_argument('--marker', default='Q')
    ap.add_argument('--T', type=int, default=100)
    ap.add_argument('--w', type=int, default=2)
    ap.add_argument('--gap', type=int, default=3)
    ap.add_argument('--t0', type=int, default=20)
    ap.add_argument('--L', type=int, default=0)
    ap.add_argument('--nwaves', type=int, default=2)
    ap.add_argument('--out', default=None)
    ap.add_argument('--nofill', action='store_true', help='目印が横に3つ以上続くことを禁止する')
    ap.add_argument('--fan', action='store_true', help='分割波の扇をすべて要求する（fan.py の定義）')
    ap.add_argument('--minpos', type=int, default=3)
    ap.add_argument('--maxk', type=int, default=0, help='半直線（時刻 T まで）で使う近傍（QQQ 以外）の種類の上限')
    a = ap.parse_args()
    ss.set_states(5)
    Q = ss.Q
    m = 'QGAB'.index(a.marker)
    speeds = TYPES[a.type][:a.nwaves]
    st = time.time()
    e = ss.Enc('cadical195', chain=True, extra=0)
    for n in range(2, a.L + 1):
        e.add_line(n)
    # 半直線のセル（時刻 T まで、先頭まで）
    for t in range(1, a.T + 1):
        for i in range(1, t + 2):
            e.half_cell(t, i)
    # 先頭は Q でない
    for t in range(0, a.T + 1):
        for v, lit in e.options(e.half_cell(t, t + 1)):
            if v == Q and lit is not None:
                e.add([-lit])

    def mlit(t, i):
        """セル (t,i) が目印 m である、を表すリテラル（定数なら True/False）"""
        c = e.half_cell(t, i)
        for v, lit in e.options(c):
            if v == m:
                return True if lit is None else lit
        return False

    if a.fan:
        # 分割波の扇: 見えるはずの波をすべて要求し、それ以外の場所（先頭より後ろ）に目印を許さない
        import fan as fanmod
        for t in range(a.t0, a.T + 1):
            req, allowed = fanmod.windows(a.type, t, a.w, a.minpos)
            for p in req:
                cl, ok = [], False
                for i in range(max(1, p - a.w), min(t + 1, p + a.w) + 1):
                    x = mlit(t, i)
                    if x is True:
                        ok = True
                    elif x is not False:
                        cl.append(x)
                if not ok:
                    e.add(cl)
            for i in range(a.minpos, t + 1):
                if i in allowed:
                    continue
                x = mlit(t, i)
                if x is True:
                    e.add([])
                elif x is not False:
                    e.add([-x])
    for t in (range(a.t0, a.T + 1) if not a.fan else []):
        pos = [round(v * t) for v in speeds]
        # 各波の線の近くに目印
        for p in pos:
            cl = []
            ok = False
            for i in range(max(1, p - a.w), min(t + 1, p + a.w) + 1):
                x = mlit(t, i)
                if x is True:
                    ok = True
                elif x is not False:
                    cl.append(x)
            if not ok:
                e.add(cl)
        # 目印が現れてはいけない領域: 最初の波と先頭の間、隣り合う波の間
        bounds = [t + 1] + pos  # 先頭, 波1, 波2, ...
        for k in range(len(bounds) - 1):
            right, left = bounds[k], bounds[k + 1]
            lo = left + a.gap
            hi = right - (1 if k == 0 else a.gap)
            for i in range(lo, hi + 1):
                x = mlit(t, i)
                if x is True:
                    e.add([])
                elif x is not False:
                    e.add([-x])
    # 目印で領域を塗りつぶす抜け道を防ぐ: 先頭より後ろで、目印が横に3つ以上続かない
    if a.nofill:
        for t in range(a.t0, a.T + 1):
            for i in range(1, t - 1):
                xs = [mlit(t, i + d) for d in range(3)]
                if all(x is True for x in xs):
                    e.add([])
                elif not any(x is False for x in xs):
                    e.add([-x for x in xs if x is not True])
    if a.maxk:
        # 使われた近傍の指示変数 u_k（使われたら必ず真）と、その個数の上限
        from pysat.card import CardEnc, EncType
        import itertools
        used = {}
        for t in range(1, a.T + 1):
            for i in range(1, t + 2):
                Lc = e.half_cell(t - 1, i - 1) if i > 1 else ('const', ss.BORDER)
                Cc, Rc = e.half_cell(t - 1, i), e.half_cell(t - 1, i + 1)
                for (l, ll), (c, cl), (r, rl) in itertools.product(e.options(Lc), e.options(Cc), e.options(Rc)):
                    k = (l, c, r)
                    if k == (Q, Q, Q):
                        continue
                    if k not in used:
                        used[k] = e.new()
                    e.add([-x for x in (ll, cl, rl) if x is not None] + [used[k]])
        card = CardEnc.atmost(lits=list(used.values()), bound=a.maxk, top_id=e.nv, encoding=EncType.seqcounter)
        for cl in card.clauses:
            e.add(cl)
        e.nv = max(e.nv, card.nv)
        print(f"遷移の種類の上限 {a.maxk}（候補 {len(used)} 種類）", flush=True)
    print(f"型 {a.type}（速さ {', '.join(str(v) for v in speeds)}）、目印 {a.marker}、T={a.T}、L={a.L}: "
          f"変数 {e.nv}、節 {e.ncl}（構築 {time.time()-st:.0f}秒）", flush=True)
    st = time.time()
    r = e.s.solve()
    print(f"  → {'作れる（SAT）' if r else '作れない（UNSAT）'}（{time.time()-st:.0f}秒）", flush=True)
    if r:
        rule = e.model_rule()
        if a.L:
            m2 = a.L
            while ss.simulate(rule, m2 + 1) == 2 * m2:
                m2 += 1
            print(f"  見つかったルールは長さ 2..{m2} を同期", flush=True)
        if a.out:
            json.dump({'type': a.type, 'marker': a.marker, 'T': a.T, 'L': a.L, 'rules': dict(sorted(rule.items()))},
                      open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()

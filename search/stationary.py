"""自己コピー構造を持つ解が必ず含む「定常な左端」を SAT で調べる（写しの開始長さ・幅・germ によらない必要条件）。

長さ n >= n0 がすべて長さ p(n) の写し（幅 g）なら、写しを k 回たどって同じ長さ q に着く n は連続して多数ある（1/2 型なら 2^k 個）。
それらのラインの反射後の左側（セル 1..q-g）はすべて C_q と同じ。よって q と k を大きくとれば、どんな I, E に対しても次が存在する:
  Z[d][i]（d = 0..2E、i = 1..I）: 半直線の反斜線 t+i = d+const の並び。Z[d][i] = δ(Z[d-2][i-1], Z[d-1][i], Z[d][i+1])、F は出ない
  u[τ][i]（1 <= τ <= i <= I）    : 反射後の左側（τ は反射からの反斜線の番号）。u[i][i] = F、τ < i なら F でない
  すべての e で、Z の反斜線 2e-1, 2e を入力とする反射後が同じ u になる（d が偶数 = 反斜線 2n-2）
  反射の鎖: Z[2e+1][i] != u[1][i]
さらに δ が長さ 2..N を同期することを足せる（N = 0 なら足さない）。
使い方: python stationary.py OUT.cnf I E N [--k 非発火状態数] [--fix rule.json] [--first n] [--extra X] [--germ IDX]
"""
import argparse, json
from selfcopy_free import Enc, WALL, germ, ST


def only(e, I, E, G):
    """半直線が germ G の遷移だけで決まる場合: Z で使う近傍を G のものに限る。"""
    ok = {tuple(e.K if c == '#' else ST[c] for c in k) for k in G} | {(0, 0, 0)}
    for d in range(2, 2 * E + 1):
        for i in range(1, I):
            q = [('Z', d - 2, i - 1) if i > 1 else WALL, ('Z', d - 1, i), ('Z', d, i + 1)]
            for (a, la), (b, lb), (c, lc) in ((x, y, z) for x in e.lits(q[0]) for y in e.lits(q[1]) for z in e.lits(q[2])):
                if (a, b, c) not in ok:
                    e.cl.append([-x for x in (la, lb, lc) if x])


def add(e, I, E):
    Z = lambda d, i: WALL if i == 0 else ('Z', d, i)
    U = lambda s, i: WALL if i == 0 else 'F' if s == i else ('u', s, i)
    for d in range(2, 2 * E + 1):
        for i in range(1, I):
            e.quad(Z(d - 2, i - 1), Z(d - 1, i), Z(d, i + 1), Z(d, i))
    for i in range(1, I):
        for s in range(1, i + 1):
            if s >= 3:
                e.quad(U(s - 2, i - 1), U(s - 1, i), U(s, i + 1), U(s, i))
            for d in range(2, 2 * E + 1, 2) if s <= 2 else ():
                e.quad(Z(d - 1 if s == 1 else d, i - 1), Z(d, i) if s == 1 else U(1, i), U(s, i + 1), U(s, i))
    for i in range(2, I + 1):
        for d in range(1, 2 * E + 1, 2):
            if d >= 3:
                e.differ(Z(d, i), U(1, i))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    for x in 'IEN':
        ap.add_argument(x, type=int)
    ap.add_argument('--k', type=int, default=4)
    ap.add_argument('--extra', type=int, default=0, help='半直線・PUMP を長さ N+extra まで課す')
    ap.add_argument('--first', type=int, default=2)
    ap.add_argument('--fix'); ap.add_argument('--germ', type=int)
    a = ap.parse_args()
    e = Enc(a.k, None, 0, 0, a.N, a.N + a.extra if a.N else 0, sym=not a.fix and a.germ is None, first=a.first, copy=False)
    add(e, a.I, a.E)
    if a.germ is not None:
        e.fix(germ(a.germ))
        only(e, a.I, a.E, germ(a.germ))
    if a.fix:
        with open(a.fix, encoding='utf-8') as f:
            e.fix(json.load(f)['rules'])
    e.write(a.out)

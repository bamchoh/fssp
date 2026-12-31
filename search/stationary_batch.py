"""germ の一覧（logs/germs_c*.txt の形式）の全部に、stationary_germ.py の検査をまとめて当てる。

1つのソルバーを使い回す。長さ 2..N の同期と u の漸化式を固定の節とし、germ と、実際の半直線の遠方に現れる入力の組を仮定で与える。
各 germ で、遷移表だけで決まる範囲（最大 反斜線 2*NMAX）を求め、q（写しの開始長さの上限）を QS の大きい方から、
q から2段以上（長さ 4q まで）使える最大のものに選ぶ。UNSAT なら、長さ q 以下から始まる写し（幅 q-I 以下）を持つ解はない。
使い方: python stationary_batch.py GERMS OUT 型[,型] N I QS NMAX [workers] [矛盾回数の上限] [飛ばす幅]
OUT: 1行に「番号 型 q 半直線の範囲 N I 結果」。q=0 は半直線がすぐ途切れ、長さ 2..N の同期だけを使ったもの。
"""
import ctypes, multiprocessing as mp, os, sys, time
import numpy as np
from pysat.solvers import Solver
from selfcopy_free import Enc, WALL, PFUN, ST
from stationary_germ import members, selectors

S = {}


def init(N, I, QS, NMAX, budget, M0=0, fan=None, start=0):
    # start > 0 なら、長さ start 以上がすべて 1/2 型（幅3）の写しであることも課す
    e = Enc(4, PFUN['half'], 3, start, N, max(N, M0), sym=False, copy=start > 0)
    if fan:
        e.fan(*fan)
    U = lambda s, i: WALL if i == 0 else 'F' if s == i else ('u', s, i)
    sel = {}

    def guarded(k, f):
        e.nv += 1
        sel[k] = g = e.nv
        m = len(e.cl)
        f()
        e.done.clear()                   # 選択変数つきの節は共有しない
        e.cl[m:] = [c if new_cell(c) else [-g] + c for c in e.cl[m:]]
    # u の変数の「ちょうど1つ」の節には選択変数を付けない: 先に全部作っておく
    for i in range(1, I + 1):
        for s in range(1, i):
            e.lits(U(s, i))
    new_cell = lambda c: False
    for i in range(1, I):
        for s in range(3, i + 1):
            e.quad(U(s - 2, i - 1), U(s - 1, i), U(s, i + 1), U(s, i))
        for a in range(4) if i > 1 else (4,):
            A = WALL if a == 4 else ('c', a)
            for b in range(4):
                guarded((1, i, a, b), lambda: e.quad(A, ('c', b), U(1, i + 1), U(1, i)))
            if i > 1:
                guarded((2, i, a), lambda: e.quad(A, U(1, i), U(2, i + 1), U(2, i)))
    for i in range(2, I + 1):
        for a in range(4):
            guarded((3, i, a), lambda: e.differ(U(1, i), ('c', a)))
    S.update(N=N, s=Solver('cadical195' if not budget else 'glucose42', bootstrap_with=e.cl), T=e.T, sel=sel, I=I, QS=sorted(QS, reverse=True), NMAX=NMAX, budget=budget)
    S['lib'] = ctypes.CDLL(os.path.abspath('libhstrip.so'))


def job(a):
    j, line, types = a
    g = {x[:3]: x[4] for x in line.split(',')}
    c = lambda x: 4 if x in '#F' else ST[x]
    T = np.full(128, 99, np.uint8); T[0] = 0
    for k, v in g.items():
        T[c(k[0]) * 16 + c(k[1]) * 4 + c(k[2])] = 99 if v == 'F' else c(v)
    D, W, I = 2 * S['NMAX'], S['I'], S['I']
    H = np.empty((D + 1, W + 1), np.uint8)
    d = S['lib'].strip(T.ctypes.data_as(ctypes.c_void_p), D, W, H.ctypes.data_as(ctypes.c_void_p))
    fix = [S['T'][tuple(map(c, k))][c(v)] for k, v in g.items()]
    out = []
    for ty in types:
        q = next((q for q in S['QS'] if 4 * q <= d // 2), 0)
        A = fix + ([S['sel'][k] for k in selectors(H, np.array(members(PFUN[ty], q, d // 2)), I)] if q else [])
        t = time.time()
        if S['budget']:
            S['s'].conf_budget(S['budget'])
            r = S['s'].solve_limited(assumptions=A)
        else:
            r = S['s'].solve(assumptions=A)
        out.append(f"{j} {ty} {q} {d} {'SAT' if r else 'UNSAT' if r is False else '未決'} {time.time() - t:.2f}")
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    f, o, ty, N, I, QS, NMAX = sys.argv[1:8]
    w = int(sys.argv[8]) if len(sys.argv) > 8 else 4
    b = int(sys.argv[9]) if len(sys.argv) > 9 else 0
    step = int(sys.argv[10]) if len(sys.argv) > 10 else 1
    L = [(j, x.strip(), ty.split(',')) for j, x in enumerate(open(f)) if x.strip()][::step]
    done = {int(x.split()[0]) for x in open(o)} if os.path.exists(o) else set()
    L = [x for x in L if x[0] not in done]
    t = time.time(); cnt = {}
    with mp.Pool(w, init, (int(N), int(I), [int(x) for x in QS.split(',')], int(NMAX), b)) as P, open(o, 'a', buffering=1) as fo:
        for r in P.imap_unordered(job, L, chunksize=1):
            for x in r:
                fo.write(x + '\n'); k = (x.split()[1], x.split()[4]); cnt[k] = cnt.get(k, 0) + 1
    print(len(L), '個', cnt, f'{time.time() - t:.0f}s')

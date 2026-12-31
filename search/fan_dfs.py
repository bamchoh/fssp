"""既知の扇の印の配置を持つ半直線を全部数え上げ、自己コピー構造（1/2 型・2/3 型）が矛盾するかを確かめる。

半直線を反斜線の順に計算し、入力がすべてわかっている未定義の遷移（必ず使われる）のうち、残る値が一番少ないもので分岐する。
印の状態は1つだけ（扇の印のセルは、入力がわからなくてもその状態と決まる）。枝を切る条件:
  - セル w 以降で、印の状態の配置が既知の扇（logs/fan_masks.json）と食い違う
  - 長さ 2..N の同期（と半直線の反斜線 2*M0 までの扇の配置、反射の鎖、PUMP）が、そこまでの遷移と矛盾する（SAT。矛盾3000回までに決まらなければ切らない）
  - 半直線が反斜線 8q まで決まったら、stationary_batch.py の検査（セル I まで）で矛盾する。この枝で否定されるのは、
    長さ q 以下から始まる幅 q-I 以下の写しだけ（使った q ごとに数える）。反斜線 2*NMAX まで決まれば末端とする
印の状態に A・B の片方だけを使わない限り、A が B より先に現れるものだけを調べる。
使い方: python fan_dfs.py 扇 w 印の状態 N I q[,q...] NMAX M0 workers 制限秒 [OUT [STATE]]   （扇は 634|3|464。libhstrip.so をカレントディレクトリに置く）
STATE があれば、残りの枝を保存し、次回はそこから続ける（OUT には追記する）。印の状態を「G-B」と書くと、セル w 以降に B が現れないものに限る。
OUT には、最後まで矛盾しなかった半直線の遷移を書く。
"""
import ctypes, json, multiprocessing as mp, os, sys, time
import numpy as np
import stationary_batch as sb
from selfcopy_free import PFUN
from stationary_germ import members, selectors

P = ctypes.c_void_p
KEY = {a * 16 + b * 4 + c: (a, b, c) for a in range(5) for b in range(4) for c in range(5) if not a == c == 4}
MD = 600
W = {}


def big_mask(name, D):
    """扇の印の配置を反斜線 D まで（元のルールを動かして延ばす。240 までは fan_masks.json と一致することを確かめる）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, 'logs', 'fan_masks.json'), encoding='utf-8') as f:
        d = json.load(f)[name]
    with open(os.path.join(here, 'logs', d['元'] + '.json'), encoding='utf-8') as f:
        r = json.load(f)['rules']
    M = np.full((D + 1, D + 1), 2, np.uint8)
    c = 'G' + 'Q' * D
    for t in range(D):
        for i in range(1, min(t + 1, D - t) + 1):
            M[t + i, i] = c[i - 1] == 'G'
            if t + i <= 240 and (c[i - 1] == 'G') != (d['G'][t][i - 1] == '1'):
                raise SystemExit('扇の印が合わない')
        p = '#' + c + 'Q'
        c = ''.join(r[p[j:j + 3]] for j in range(D - t)) + 'Q'
    return M


def init(name, w, marks, N, I, q, NMAX, M0, start=0):
    M = big_mask(name, MD); M[:, :w] = 2
    sb.init(N, I, q, NMAX, 1, M0, (name, w, marks), start)
    mk, _, no = marks.partition('-')
    W.update(M=M, mark=np.array([2 if c in no else c in mk for c in 'QGAB'], np.uint8), sym=len({'A', 'B'} & set(marks)) != 1,
             lib=sb.S['lib'], s=sb.S['s'], T=sb.S['T'], sel=sb.S['sel'], I=I, Q=sorted(q, reverse=True), NMAX=NMAX,
             g='QGAB'.index(mk), look=12, probe=100, budget=3000)


def solve(A, budget):
    """矛盾回数の上限つき。None は未決。"""
    W['s'].conf_budget(budget)
    return W['s'].solve_limited(assumptions=A)


def ptr(x):
    return x.ctypes.data_as(P)


def expand(g):
    """g: 遷移の組 ((近傍の番号, 値), ...)。戻り値: ('dead', 理由) / ('left', g) / ('kids', [...])"""
    T = np.full(128, 99, np.uint8); T[0] = 0
    for k, v in g:
        T[k] = v
    given = T.copy()
    keys, full = np.zeros(64, np.int32), np.zeros(1, np.int32)
    n = W['lib'].frontier(ptr(T), ptr(W['mark']), W['g'], MD, ptr(W['M']), MD, ptr(keys), 64, ptr(full))
    if n < 0:
        return 'dead', '扇の配置'
    g += tuple((int(k), int(T[k])) for k in np.flatnonzero(T != given))      # 扇の配置から決まった遷移
    A = [W['T'][KEY[k]][v] for k, v in g]
    D, d, C, q = 2 * W['NMAX'], 0, [], 0
    if n == 0:                                                              # 反斜線 MD まで決まった
        used = np.zeros(128, np.uint8)
        d = W['lib'].walk(ptr(T), ptr(W['mark']), D, ptr(W['M']), MD, ptr(used))
        if d < D and not used[100]:
            return 'dead', '扇の配置'
        keys[0], n = int(used[100]) - 1, d < D
        q = next((q for q in W['Q'] if 8 * q <= d), 0)
        H = np.empty((d + 1, W['I'] + 1), np.uint8)
        W['lib'].strip(ptr(T), d, W['I'], ptr(H))
        C = [W['sel'][k] for k in set.intersection(*(selectors(H, np.array(members(PFUN[y], q, d // 2)), W['I']) for y in ('half', 'twothirds')))]
    r = solve(A + C, 100000 if d == D else W['budget'])
    if r is False:
        return 'dead', f'写し q={q}' if C and solve(A, W['budget']) is not False else '同期'
    if d == D:
        return 'left', g
    vals = {v for _, v in g}
    base = [0, 1, 2, 3] if not W['sym'] or vals & {2, 3} else [0, 1, 2]
    best = None
    for k in keys[:min(int(n), W['look'])]:                       # 残る値が一番少ない遷移で分岐する
        ok = [v for v in base if W['s'].propagate(A + [W['T'][KEY[int(k)]][v]])[0]]
        if len(ok) > 1 and n > 1:
            ok = [v for v in ok if solve(A + [W['T'][KEY[int(k)]][v]], W['probe']) is not False]
        if best is None or len(ok) < len(best[1]):
            best = int(k), ok
        if len(ok) <= 1:
            break
    if not best[1]:
        return 'dead', '同期（先読み）'
    return 'kids', [g + ((best[0], v),) for v in best[1]]


def work(a):
    g, limit = a
    st = [g]; cnt = {}; left = []; t0 = time.time()
    while st and time.time() - t0 < limit:
        x = st.pop()
        k, r = expand(x)
        cnt['節点'] = cnt.get('節点', 0) + 1
        if k == 'kids':
            st += r
        elif k == 'left':
            left.append(x)
        else:
            cnt[r] = cnt.get(r, 0) + 1
    return cnt, left, st


def main():
    name, w, marks = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    N, I, q, NMAX, M0, workers, lim = [[int(y) for y in x.split(',')] if j == 2 else int(x) for j, x in enumerate(sys.argv[4:11])]
    out = open(sys.argv[11], 'a', encoding='utf-8') if len(sys.argv) > 11 else None
    state = sys.argv[12] if len(sys.argv) > 12 else None
    t0 = time.time(); tot = {}; left = 0; todo = [()]
    if state and os.path.exists(state):
        with open(state) as f:
            tot, left, todo = json.load(f)
        todo = [tuple(map(tuple, g)) for g in todo]
    with mp.Pool(workers, init, (name, w, marks, N, I, q, NMAX, M0)) as pool:
        while todo and time.time() - t0 < lim:
            batch, todo = todo[-8 * workers:], todo[:-8 * workers]         # 深いものから。長い仕事は区切って戻す
            for c, l, st in pool.imap_unordered(work, [(g, 0.05 if len(todo) < 50 else 1) for g in batch]):
                for k, v in c.items():
                    tot[k] = tot.get(k, 0) + v
                left += len(l); todo += st
                for g in l:
                    if out:
                        out.write(','.join(''.join('QGAB#'[x] for x in KEY[k]) + '=' + 'QGAB'[v] for k, v in g) + '\n'); out.flush()
    if state:
        with open(state, 'w') as f:
            json.dump([tot, left, todo], f)
    print('全部調べた' if not todo else f'時間切れ（残り {len(todo)} 枝、未調査の割合の目安 {sum(4.0 ** -len(g) for g in todo):.2g}）', ' '.join(sys.argv[1:9]), tot, f'矛盾しない半直線 {left} 個', f'{time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()

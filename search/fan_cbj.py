"""fan_dfs.py と同じ数え上げを、矛盾の原因をたどって大きく戻る方式（conflict-directed backjumping）で行う。

各節点の矛盾を「原因になった遷移の組」として返し、子の原因が分岐した遷移を含まなければ、残りの値を試さずに戻る。
得られた原因は禁止の節としてソルバーに足し、ほかの枝でも使う（プロセス間はファイルで共有）。
使い方: python fan_cbj.py 扇 w 印の状態 N I q[,q...] NMAX M0 start workers 制限秒 名前
  start > 0 なら、長さ start 以上がすべて 1/2 型（幅3）の写しであることも課す。印の状態を「G-B」と書くとセル w 以降に B は現れない。
  名前.nogoods に原因、名前.left に矛盾しない半直線、名前.state に残りの仕事を書き、次回は続きから始める。
"""
import json, multiprocessing as mp, os, sys, time
import numpy as np
import fan_dfs as fd
from fan_dfs import KEY, W, ptr, solve
from selfcopy_free import PFUN
from stationary_germ import members, selectors


class Stop(Exception):
    pass


def lit(k, v):
    return W['T'][KEY[k]][v]


def core_of(A):
    c = W['s'].get_core()
    return frozenset(c) if c else frozenset()


def learn(c):
    """c の遷移が同時に成り立つことはない。"""
    W['s'].add_clause([-x for x in c])
    if W['log'] is not None and len(c) <= 40:
        W['log'].append(sorted(c))


def look(g):
    """節点 g（リテラルの列）を調べる。('dead', 原因) / ('left', None) / ('kids', 近傍, {値: 原因 または None})"""
    T = np.full(128, 99, np.uint8); T[0] = 0
    for x in g:
        k, v = W['inv'][x]
        T[k] = v
    if solve(g, W['budget']) is False:
        return 'dead', core_of(g), '同期'
    keys, full = np.zeros(64, np.int32), np.zeros(1, np.int32)
    n = W['lib'].frontier(ptr(T), ptr(W['mark']), W['g'], fd.MD, ptr(W['M']), fd.MD, ptr(keys), 64, ptr(full))
    if n < 0:
        return 'dead', frozenset(g), '扇の配置'
    if n == 0:
        used = np.zeros(128, np.uint8)
        D = 2 * W['NMAX']
        d = W['lib'].walk(ptr(T), ptr(W['mark']), D, ptr(W['M']), fd.MD, ptr(used))
        if d < D and not used[100]:
            return 'dead', frozenset(g), '扇の配置'
        q = next((q for q in W['Q'] if 8 * q <= d), 0)
        H = np.empty((d + 1, W['I'] + 1), np.uint8)
        W['lib'].strip(ptr(T), d, W['I'], ptr(H))
        types = ('half',) if W['start'] else ('half', 'twothirds')
        C = [W['sel'][k] for k in set.intersection(*(selectors(H, np.array(members(PFUN[y], q, d // 2)), W['I']) for y in types))]
        r = solve(list(g) + C, 100000 if d == D else W['budget'])
        if r is False:
            c = core_of(g)
            return ('dead', c, '同期') if c <= set(g) else ('dead', frozenset(g), f'写し q={q}')
        if d == D:
            return 'left', None, T
        keys[0], n = int(used[100]) - 1, 1
    best = None
    for k in keys[:min(int(n), W['look'])]:
        k = int(k); val = {}
        for v in range(5):                         # 4 = F（使われる遷移なので、ふつうは伝播だけで否定される）
            A = list(g) + [lit(k, v)]
            if not W['s'].propagate(A)[0] or solve(A, W['probe']) is False:
                r = W['s'].solve_limited(assumptions=A) if W['s'].conf_budget(100000) is None else None
                if r is False:
                    val[v] = core_of(A)
        a = 5 - len(val)
        if best is None or a < best[0]:
            best = a, k, {v: val.get(v) for v in range(5)}
        if a <= 1:
            break
    return 'kids', best[1], best[2]


def rec(g, cnt, left, end):
    """g の下を調べ尽くし、原因を返す。時間切れなら Stop。"""
    if time.time() > end:
        raise Stop
    cnt['節点'] = cnt.get('節点', 0) + 1
    r = look(g)
    if r[0] == 'dead':
        cnt[r[2]] = cnt.get(r[2], 0) + 1
        if len(r[1]) < len(g):
            learn(r[1])
        return r[1]
    if r[0] == 'left':
        left.append(sorted((k, int(r[2][k])) for k in KEY if r[2][k] < 99))
        return frozenset(g)
    k, val = r[1], r[2]
    c = frozenset()
    for v in sorted(val, key=lambda v: val[v] is None):   # 否定済みのものから
        x = lit(k, v)
        y = val[v] if val[v] is not None else rec(g + (x,), cnt, left, end)
        if x not in y:
            cnt['戻り'] = cnt.get('戻り', 0) + (val[v] is None)
            return y
        c |= y - {x}
    if len(c) < len(g):
        learn(c)
    return c


def init(args, start, log):
    fd.init(*args, start)
    W.update(look=int(os.environ.get('LOOK', 12)), start=start, inv={W['T'][KEY[k]][v]: (k, v) for k in KEY for v in range(5)}, log=[], path=log, pos=0)


def work(a):
    g, limit = a
    if W['path'] and os.path.exists(W['path']):    # ほかのプロセスの原因を取り込む
        with open(W['path']) as f:
            f.seek(W['pos'])
            for l in f:
                if l.endswith('\n'):
                    W['s'].add_clause([-int(x) for x in l.split()]); W['pos'] += len(l)
    W['log'] = []
    cnt, left = {}, []
    try:
        c = rec(g, cnt, left, time.time() + limit)
        kids = None
    except Stop:                                    # 終わらなければ子に分ける
        c = None; left = []
        r = look(g)
        kids = [g + (lit(r[1], v),) for v, y in r[2].items() if y is None] if r[0] == 'kids' else [g]
    if W["path"] and W["log"]:
        with open(W['path'], 'a') as f:
            f.write(''.join(' '.join(map(str, x)) + '\n' for x in W['log']))
    return g, sorted(c) if c is not None else None, kids, cnt, left


def main():
    a = sys.argv
    args = (a[1], int(a[2]), a[3], int(a[4]), int(a[5]), [int(x) for x in a[6].split(',')], int(a[7]), int(a[8]))
    start, workers, lim, name = int(a[9]), int(a[10]), int(a[11]), a[12]
    todo, tot, nl = [()], {}, 0
    if os.path.exists(name + '.state'):
        with open(name + '.state') as f:
            todo, tot, nl = json.load(f)
        todo = [tuple(g) for g in todo]
    t0 = time.time()
    with mp.Pool(workers, init, (args, start, name + '.nogoods')) as pool, open(name + '.left', 'a') as fl:
        busy, dead = [], []
        while (todo and time.time() - t0 < lim) or busy:
            while todo and len(busy) < 2 * workers and time.time() - t0 < lim:
                g = todo.pop(0 if len(todo) < 4 * workers else -1)
                if not any(set(c) <= set(g) for c in dead):
                    busy.append(pool.apply_async(work, ((g, 5 if len(todo) < 4 * workers else 30),)))
            i = next((i for i, b in enumerate(busy) if b.ready()), None)
            if i is None:
                time.sleep(0.02); continue
            g, c, kids, cnt, left = busy.pop(i).get()
            for k, v in cnt.items():
                tot[k] = tot.get(k, 0) + v
            if kids is None:
                dead.append(c); nl += len(left)
                for x in left:
                    fl.write(','.join(''.join('QGAB#'[y] for y in KEY[k]) + '=' + 'QGABF'[v] for k, v in x) + '\n')
                fl.flush()
            else:
                todo += kids
    todo = [g for g in todo if not any(set(c) <= set(g) for c in dead)]
    with open(name + '.state', 'w') as f:
        json.dump([todo, tot, nl], f)
    print('全部調べた' if not todo else f'時間切れ（残り {len(todo)} 枝）', ' '.join(a[1:10]), tot, f'矛盾しない半直線 {nl} 個', f'{time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()

"""反射の後の領域（長さ n のラインで t+i >= 2n−1 のセル）の粒を、形で種類分けする（ptypes.py の反射側版）。

右端の境界も1つの記号（#）として窓に入れる。F が早く出たら、その時刻の手前までを解析する。
使い方: python rtypes.py --rule ... --n 120 [--name ...]
"""
import argparse, json, sys, collections
import numpy as np

SYM = 'QGABCF#'


def line_grid(r, n):
    idx = {c: k for k, c in enumerate(SYM)}
    c = ['G'] + ['Q'] * (n - 1)
    rows = [c]
    T = 2 * n - 2
    early = None
    for t in range(1, T + 1):
        p = ['#'] + c + ['#']
        c = [r.get(p[i - 1] + p[i] + p[i + 1], '?') for i in range(1, n + 1)]
        if '?' in c:
            early = ('未定義の近傍', t)
            break
        if t < T and 'F' in c:
            early = ('早すぎる発火', t)
            rows.append(c)
            break
        rows.append(c)
    H = np.full((len(rows), n + 2), idx['#'], dtype=np.int16)
    for t, row in enumerate(rows):
        for i, x in enumerate(row):
            H[t, i + 1] = idx[x]
    return H, early


def analyze_grid(H, region, pmax=12, minc=3):
    nT, nI = H.shape

    def win_eq(p, q):
        ok = np.ones((nT, nI), dtype=bool)
        for dt in (-1, 0, 1):
            for di in (-1, 0, 1):
                x = np.full((nT, nI), -2, dtype=np.int16)
                y = np.full((nT, nI), -3, dtype=np.int16)
                t0, t1 = max(0, -dt, p - dt), min(nT, nT - dt)
                i0, i1 = max(0, -di, q - di), min(nI, nI - di, nI - di + q)
                if t1 <= t0 or i1 <= i0:
                    return np.zeros((nT, nI), dtype=bool)
                x[t0:t1, i0:i1] = H[t0 + dt:t1 + dt, i0 + di:i1 + di]
                y[t0:t1, i0:i1] = H[t0 + dt - p:t1 + dt - p, i0 + di - q:i1 + di - q]
                ok &= (x == y)
        return ok & region

    spatial = np.zeros_like(region)
    for qs in range(1, pmax + 1):
        spatial |= win_eq(0, qs) | win_eq(0, -qs)
    temporal = np.zeros_like(region)
    for p_ in range(1, pmax + 1):
        for q_ in range(-pmax, pmax + 1):
            temporal |= win_eq(p_, q_)
    defect = region & ~(spatial & temporal)
    segs = {}
    for t in range(nT):
        out = []
        for i in range(nI):
            if defect[t, i]:
                if out and i <= out[-1][1] + 1:
                    out[-1][1] = i
                else:
                    out.append([i, i])
        segs[t] = [tuple(x) for x in out]

    def shape(t, sg):
        a, b = sg
        return ''.join(SYM[H[t, i]] if 0 <= i < nI else '#' for i in range(a - 1, b + 2))

    edges = collections.Counter()
    shift = collections.defaultdict(list)
    for t in range(nT - 1):
        for a_ in segs[t]:
            nb = [b_ for b_ in segs[t + 1] if b_[0] <= a_[1] + 1 and a_[0] <= b_[1] + 1]
            if len(nb) != 1:
                continue
            b_ = nb[0]
            back = [c_ for c_ in segs[t] if c_[0] <= b_[1] + 1 and b_[0] <= c_[1] + 1]
            if len(back) != 1:
                continue
            u, v = shape(t, a_), shape(t + 1, b_)
            edges[(u, v)] += 1
            shift[(u, v)].append((b_[0] + b_[1]) / 2 - (a_[0] + a_[1]) / 2)
    E = {e: c for e, c in edges.items() if c >= minc}
    adj = collections.defaultdict(list)
    for (u, v) in E:
        adj[u].append(v)
    index, low, onst, st, comps = {}, {}, set(), [], []
    counter = [0]
    sys.setrecursionlimit(100000)

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        st.append(v)
        onst.add(v)
        for w in adj[v]:
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in onst:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = st.pop()
                onst.discard(w)
                comp.append(w)
                if w == v:
                    break
            comps.append(comp)

    nodes = set(u for e in E for u in e)
    for v in nodes:
        if v not in index:
            strong(v)
    types = []
    for comp in comps:
        cs = set(comp)
        inner = [(e, c) for e, c in E.items() if e[0] in cs and e[1] in cs]
        if not inner:
            continue
        start = max(comp, key=lambda x: sum(c for (e, c) in inner if e[0] == x))
        path, cur, seen = [], start, {}
        while cur not in seen and len(path) < 300:
            seen[cur] = len(path)
            nxt = max([(c, e) for (e, c) in inner if e[0] == cur], default=None)
            if nxt is None:
                break
            path.append(nxt[1])
            cur = nxt[1][1]
        if cur not in seen:
            continue
        cyc = path[seen[cur]:]
        per = len(cyc)
        disp = sum(np.mean(shift[e]) for e in cyc)
        types.append({'period': per, 'speed': disp / per, 'width': np.mean([len(e[0]) - 2 for e in cyc]),
                      'count': sum(c for (e, c) in inner), 'example': cyc[0][0],
                      'border': any('#' in e[0] for e in cyc)})
    types.sort(key=lambda x: -x['count'])
    return types, defect.sum() / max(1, region.sum())


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--rule', required=True)
    ap.add_argument('--n', type=int, default=120)
    ap.add_argument('--name', default='')
    a = ap.parse_args()
    d = json.load(open(a.rule, encoding='utf-8'))
    r = d['rules'] if 'rules' in d else d
    H, early = line_grid(r, a.n)
    nT, nI = H.shape
    region = np.zeros((nT, nI), dtype=bool)
    for t in range(nT):
        for i in range(1, a.n + 1):
            if t + i >= 2 * a.n - 1 and i >= 4:
                region[t, i] = True
    types, frac = analyze_grid(H, region)
    print(f"== {a.name}（長さ {a.n}、反射後）" + (f"  ※{early[0]}：時刻 {early[1]}" if early else "  （正しく同期）"))
    print(f"  乱れの割合 {frac:.3f}、粒の種類 {len(types)}")
    for ty in types[:20]:
        print(f"   周期 {ty['period']:3d}  速さ {ty['speed']:+.3f}  幅 {ty['width']:.1f}  出現 {ty['count']:5d}  {'右端' if ty['border'] else '    '}  例 {ty['example']}")


if __name__ == '__main__':
    main()

"""粒を「形」で種類分けする（particles.py の続き）。

1. 背景 = 3×3 の窓が空間方向（同じ時刻で横に q ずらす）と時間方向（(p>0, q) ずらす）の両方で一致するセル。それ以外が乱れ。
2. 各時刻の乱れの区間（先頭付近 i >= t−2 と左端の3セルは除く）の中身を、両側1セルの余白つきで「形」として記録する。
3. 時刻 t の区間と時刻 t+1 の区間が1対1で重なるとき、形から形への遷移を数える（中心の移動量も記録）。
4. 遷移のグラフの強連結成分のうち、何度も（--minc 回以上）通られた閉路を「粒の種類」とする。
   種類ごとに、周期（閉路の長さ）、1周の移動量（→ 速さ）、幅、出現回数を出す。

使い方: python ptypes.py --rule ../docs/ccvf/json/sol_634.json [--T 300] [--name 634]
"""
import argparse, json, sys, collections
import numpy as np
from particles import halfline


def analyze(r, T=300, pmax=12, minc=3, verbose=True):
    H, S = halfline(r, T)
    nT, nI = H.shape
    region = np.zeros_like(H, dtype=bool)
    for t in range(20, T + 1):
        region[t, 4:t] = True

    def win_eq(p, q):
        ok = np.ones((nT, nI), dtype=bool)
        for dt in (-1, 0, 1):
            for di in (-1, 0, 1):
                x = np.full((nT, nI), -2, dtype=np.int16)
                y = np.full((nT, nI), -3, dtype=np.int16)
                t0, t1 = max(0, -dt, p - dt), min(nT, nT - dt)
                i0, i1 = max(0, -di, q - di), min(nI, nI - di, nI - di + q)
                if t1 <= t0 or i1 <= i0:
                    return np.zeros_like(region)
                x[t0:t1, i0:i1] = H[t0 + dt:t1 + dt, i0 + di:i1 + di]
                y[t0:t1, i0:i1] = H[t0 + dt - p:t1 + dt - p, i0 + di - q:i1 + di - q]
                ok &= (x == y) & (x >= 0)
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
        for i in range(4, max(4, t - 2)):
            if defect[t, i]:
                if out and i <= out[-1][1] + 1:
                    out[-1][1] = i
                else:
                    out.append([i, i])
        segs[t] = [tuple(x) for x in out]

    def shape(t, sg):
        a, b = sg
        return ''.join(S[H[t, i]] if 0 <= i < nI and H[t, i] >= 0 else '#' for i in range(a - 1, b + 2))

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
    # 強連結成分（Tarjan）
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
        # いちばん多く通られた閉路を1つたどる
        start = max(comp, key=lambda x: sum(c for (e, c) in inner if e[0] == x))
        path, cur, seen = [], start, {}
        while cur not in seen and len(path) < 200:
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
        width = np.mean([len(e[0]) - 2 for e in cyc])
        count = sum(c for (e, c) in inner)
        types.append({'period': per, 'speed': disp / per, 'width': width, 'count': count,
                      'states': ''.join(sorted(set(''.join(x for e in cyc for x in e[0][1:-1])))), 'example': cyc[0][0]})
    types.sort(key=lambda x: -x['count'])
    if verbose:
        print(f"  乱れのセルの割合 {defect.sum()/region.sum():.3f}、形の種類 {len(nodes)}、粒の種類 {len(types)}")
        for ty in types:
            print(f"   周期 {ty['period']:3d}  速さ {ty['speed']:+.3f}  幅 {ty['width']:.1f}  状態 {ty['states']:5s}  出現 {ty['count']:5d}  例 {ty['example']}")
    return types


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--rule', required=True)
    ap.add_argument('--T', type=int, default=300)
    ap.add_argument('--name', default='')
    a = ap.parse_args()
    d = json.load(open(a.rule, encoding='utf-8'))
    r = d['rules'] if 'rules' in d else d
    print(f"== {a.name or a.rule}")
    analyze(r, a.T)


if __name__ == '__main__':
    main()

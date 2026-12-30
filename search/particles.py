"""時空図を「背景（周期的な領域）」と「粒（その乱れ）」に分ける（計算力学の考え方の簡単な版）。

1. 背景：ずれのベクトル (p, q)（p 時刻前、q セル左）について、3×3 の窓が C(t−p, i−q) の窓と一致するセルの割合を数え、
   いちばん多くのセルを覆うベクトルを選ぶ。覆われなかったセルで次のベクトルを選ぶ、を被覆率が --cover に達するか --kmax 本までくり返す。
2. 粒：どの背景ベクトルにも覆われないセル（乱れ）を、8近傍でつないだ連結成分。
3. 各成分について、時刻の範囲、平均位置の直線近似の速さ、平均の幅を測る。

使い方: python particles.py --rule ../docs/ccvf/json/sol_634.json [--T 300] [--png logs/particles_634.png]
"""
import argparse, json, sys
import numpy as np


def halfline(r, T):
    S = 'QGABCF'
    idx = {c: k for k, c in enumerate(S)}
    H = np.full((T + 1, T + 4), -1, dtype=np.int16)  # -1 = 光円錐の外
    row = ['G'] + ['Q'] * (T + 3)
    H[0, 1] = idx['G']
    for t in range(1, T + 1):
        p = ['#'] + row + ['Q']
        row = [r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, len(row) + 1)]
        for i in range(1, t + 2):
            H[t, i] = idx[row[i - 1]]
    return H, S


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--rule', required=True)
    ap.add_argument('--T', type=int, default=300)
    ap.add_argument('--cover', type=float, default=0.97)
    ap.add_argument('--kmax', type=int, default=4)
    ap.add_argument('--pmax', type=int, default=12)
    ap.add_argument('--png', default=None)
    a = ap.parse_args()
    d = json.load(open(a.rule, encoding='utf-8'))
    r = d['rules'] if 'rules' in d else d
    T = a.T
    H, S = halfline(r, T)
    nT, nI = H.shape
    # 対象領域：時刻 20 以降、セル 1..t−1（先頭の2セルは除く）
    region = np.zeros_like(H, dtype=bool)
    for t in range(20, T + 1):
        region[t, 4:t] = True

    def win_eq(p, q):
        """3×3 の窓が (t−p, i−q) の窓と一致するセル"""
        eq = np.zeros_like(region)
        A = H
        ok = np.ones((nT, nI), dtype=bool)
        for dt in (-1, 0, 1):
            for di in (-1, 0, 1):
                x = np.full((nT, nI), -2, dtype=np.int16)
                y = np.full((nT, nI), -3, dtype=np.int16)
                # x[t,i] = A[t+dt, i+di], y[t,i] = A[t+dt-p, i+di-q]
                t0, t1 = max(0, -dt, p - dt), min(nT, nT - dt)
                i0, i1 = max(0, -di, q - di), min(nI, nI - di, nI - di + q)
                if t1 <= t0 or i1 <= i0:
                    return eq
                x[t0:t1, i0:i1] = A[t0 + dt:t1 + dt, i0 + di:i1 + di]
                y[t0:t1, i0:i1] = A[t0 + dt - p:t1 + dt - p, i0 + di - q:i1 + di - q]
                ok &= (x == y) & (x >= 0)
        return ok & region

    # 背景 = 3×3 の窓が、同じ時刻で横に q_s ずらしても一致し（空間の周期）、かつ時間方向にもあるずれ (p>0, q) で一致する（時間の周期）セル。
    # 粒は自分の進む向きにしか周期を持たないので、空間の周期を持たない。
    spatial = np.zeros_like(region)
    for qs in range(1, a.pmax + 1):
        spatial |= win_eq(0, qs) | win_eq(0, -qs)
    temporal = np.zeros_like(region)
    for p_ in range(1, a.pmax + 1):
        for q_ in range(-a.pmax, a.pmax + 1):
            temporal |= win_eq(p_, q_)
    covered = spatial & temporal
    total = region.sum()
    print(f"背景（空間・時間の両方に周期）の被覆率 {covered.sum()/total:.3f}", flush=True)
    defect = region & ~covered
    # 追跡：時刻ごとに乱れのセルの区間を切り出し、隣の時刻の区間と重なり（±1）でつなぐ。1対1のつながりが続く間を1本の通り道とし、
    # 分かれる・合わさる点を衝突として記録する。先頭付近（i >= t−2）は除く。
    segs = {}
    for t in range(nT):
        row = [i for i in range(nI) if defect[t, i] and i < t - 2]
        out = []
        for i in row:
            if out and i <= out[-1][1] + 1:
                out[-1][1] = i
            else:
                out.append([i, i])
        segs[t] = [tuple(x) for x in out]
    nxt_links = {}
    prv_links = {}
    for t in range(nT - 1):
        for a_ in segs[t]:
            for b_ in segs[t + 1]:
                if b_[0] <= a_[1] + 1 and a_[0] <= b_[1] + 1:
                    nxt_links.setdefault((t, a_), []).append((t + 1, b_))
                    prv_links.setdefault((t + 1, b_), []).append((t, a_))
    used = set()
    tracks = []
    events = []
    for t in range(nT):
        for sg in segs[t]:
            node = (t, sg)
            if node in used:
                continue
            pl = prv_links.get(node, [])
            if len(pl) == 1 and len(nxt_links.get(pl[0], [])) == 1:
                continue  # 途中のノード（始点ではない）
            if len(pl) >= 2 or (len(pl) == 1 and len(nxt_links.get(pl[0], [])) >= 2):
                events.append((t, (sg[0] + sg[1]) / 2, len(pl), len(nxt_links.get(pl[0], [])) if pl else 0))
            tr = [node]
            used.add(node)
            cur = node
            while True:
                nl = nxt_links.get(cur, [])
                if len(nl) != 1 or len(prv_links.get(nl[0], [])) != 1:
                    break
                cur = nl[0]
                used.add(cur)
                tr.append(cur)
            tracks.append(tr)
    rows = []
    for tr in tracks:
        if len(tr) < 12:
            continue
        tt = np.array([u for u, _ in tr], dtype=float)
        xx = np.array([(g[0] + g[1]) / 2 for _, g in tr])
        ww = np.mean([g[1] - g[0] + 1 for _, g in tr])
        sp = np.polyfit(tt, xx, 1)[0]
        rows.append((int(tt[0]), int(tt[-1]), sp, ww, xx[0], xx[-1]))
    rows.sort(key=lambda x: -(x[1] - x[0]))
    print(f"粒の通り道（12時刻以上続くもの）{len(rows)} 本。長い順に:")
    for t0, t1, sp, w, x0, x1 in rows[:25]:
        print(f"  時刻 {t0:3d}〜{t1:3d}  速さ {sp:+.3f}  幅 {w:.1f}  位置 {x0:.0f} → {x1:.0f}")
    import collections
    hist = collections.Counter(round(x[2], 2) for x in rows)
    print("速さの分布（小数第2位で丸め）:", sorted(hist.items()))
    print(f"衝突（分かれる・合わさる）の数: {len(events)}")
    if a.png:
        from PIL import Image
        pal = [(240, 240, 244), (242, 169, 59), (91, 141, 239), (70, 179, 123), (200, 90, 200), (30, 30, 30)]
        s = 3
        img = Image.new('RGB', (nI * s, nT * s), (255, 255, 255))
        px = img.load()
        for t in range(nT):
            for i in range(nI):
                if H[t, i] < 0:
                    continue
                c = pal[H[t, i]]
                if region[t, i] and not defect[t, i]:
                    c = tuple(int(255 - (255 - x) * 0.25) for x in c)  # 背景は薄く
                elif defect[t, i]:
                    c = (0, 0, 0)
                for x in range(s):
                    for y in range(s):
                        px[i * s + x, t * s + y] = c
        img.save(a.png)
        print('図:', a.png)


if __name__ == '__main__':
    main()

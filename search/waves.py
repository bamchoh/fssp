"""半直線に現れる信号（波）を数える。

速さ v の信号はセル i を時刻 i/v に通過し、そこで列（時間方向のセルの並び）の周期模様が切り替わる。
各列 i について模様が切り替わる時刻 t を求め、比 r = t/i を集計する。多くの列に共通して現れる r が波。
先頭（r = 1 付近）は除く。r ≈ 2 は 1/2 波、r ≈ 3 は 1/3 波、r ≈ 7 は 1/7 波。

使い方: python waves.py ルール.json [...]   （ワイルドカード可）
"""
import collections, glob, math, sys
import division as dv


def breaks(seq, maxp=12, win=16):
    """列の並び seq で周期模様が切り替わる位置の一覧"""
    out = []
    n = len(seq)
    t = 0
    p = None
    while t < n:
        if p is None:
            # 位置 t から win 区間で成り立つ最小周期を探す
            for q in range(1, maxp + 1):
                if t + win + q <= n and all(seq[k] == seq[k - q] for k in range(t + q, t + win + q)):
                    p = q
                    break
            if p is None:
                t += 1
                continue
            t += win
        elif t >= p and seq[t] != seq[t - p]:
            out.append(t)
            p = None
        else:
            t += 1
    return out


def wave_ratios(rule, H=480, imin=6, imax=None):
    rows, reach = dv.half(rule, H)
    T = len(rows) - 1
    imax = imax or T // 3
    hist = collections.Counter()
    ncols = 0
    for i in range(imin, imax + 1):
        if i - 1 > T:
            break
        col = [rows[t][i] for t in range(i - 1, T + 1)]
        ncols += 1
        seen = set()
        for b in breaks(col):
            t = (i - 1) + b
            r = t / i
            if r < 1.3:
                continue
            # 対数目盛りで 5% 刻みに丸める
            key = round(math.log(r) / math.log(1.05))
            if key not in seen:
                seen.add(key)
                hist[key] += 1
    return hist, ncols, reach


def waves(rule, frac=0.4, **kw):
    hist, ncols, reach = wave_ratios(rule, **kw)
    if ncols == 0:
        return [], reach
    # 隣り合う区間をまとめて、十分多くの列に現れるものを波とする
    keys = sorted(hist)
    found = []
    used = set()
    for k in sorted(hist, key=lambda k: -hist[k]):
        if k in used:
            continue
        tot = hist[k] + hist.get(k - 1, 0) + hist.get(k + 1, 0)
        if tot >= frac * ncols:
            found.append(1.05 ** k)
            used.update({k - 1, k, k + 1})
    return sorted(found), reach


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    files = []
    for a in sys.argv[1:]:
        files += sorted(glob.glob(a))
    for f in files:
        w, reach = waves(dv.load(f))
        desc = '、'.join(f'1/{r:.2f}' for r in w) if w else 'なし'
        print(f"{f}: 波 {len(w)} 本（速さ {desc}）{'' if reach >= 480 else f'（半直線は時刻 {reach} まで）'}")


if __name__ == '__main__':
    main()

"""Clergue, Verel, Formenti (2018) の 718 個の6状態最小時間解（solutions_CVF/sol_N.cf）を読み込む。

ファイルの形式: 1行に「左 自分 右 次」の4つの数。0 = 静止、5 = 発火、6 = 境界、1..4 = その他（将軍は 1）。
私たちの記号に直す: 0→Q、1→G、2→A、3→B、4→C、5→F、6→#

使い方: python load_cvf.py   → 全ファイルを検証し、cvf_all.json（番号 → ルール）を書き出す
"""
import glob, json, os, re, sys

REN = {'0': 'Q', '1': 'G', '2': 'A', '3': 'B', '4': 'C', '5': 'F', '6': '#'}
here = os.path.dirname(os.path.abspath(__file__))


def load(path):
    rule = {}
    for line in open(path, encoding='utf-8'):
        p = line.split()
        if len(p) == 4:
            rule[REN[p[0]] + REN[p[1]] + REN[p[2]]] = REN[p[3]]
    return rule


def sim(rule, n):
    c = ['G'] + ['Q'] * (n - 1)
    used = set()
    for t in range(1, 2 * n):
        p = ['#'] + c + ['#']
        nc = []
        for i in range(1, n + 1):
            k = p[i - 1] + p[i] + p[i + 1]
            if k not in rule:
                return None, used
            used.add(k)
            nc.append(rule[k])
        c = nc
        if 'F' in c:
            return (t if all(x == 'F' for x in c) else -t), used
    return 0, used


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    files = sorted(glob.glob(os.path.join(here, 'solutions_CVF', 'sol_*.cf')), key=lambda f: int(re.search(r'sol_(\d+)', f).group(1)))
    allr = {}
    bad = []
    counts = []
    for f in files:
        num = int(re.search(r'sol_(\d+)', f).group(1))
        rule = load(f)
        used = set()
        ok = True
        for n in range(2, 151):
            t, u = sim(rule, n)
            used |= u
            if t != 2 * n - 2:
                ok = False
                bad.append((num, n, t))
                break
        used.discard('QQQ')
        allr[num] = rule
        if ok:
            counts.append((len(used), num, len(rule)))
    print(f'ファイル {len(files)} 個、長さ 2..150 をすべて最小時間で同期: {len(counts)} 個、失敗: {bad[:10]}')
    counts.sort()
    print('実際に使う遷移（QQQ 以外）の数: 最小', counts[0], ' 最大', counts[-1])
    import collections
    hist = collections.Counter(c[0] for c in counts)
    print('分布:', dict(sorted(hist.items())))
    print('遷移が少ない順に10個（使う数, 番号, ファイルの行数）:', counts[:10])
    json.dump({str(k): v for k, v in allr.items()}, open(os.path.join(here, 'cvf_all.json'), 'w', encoding='utf-8'))

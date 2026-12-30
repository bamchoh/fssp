"""半直線の左端の領域が周期的になるかを調べる（Giam の左端の補題が禁じる形かどうか）。

左端に近いセル i = 1..K それぞれについて、時間方向の並び t -> C(t, i) が周期的になる時刻を測る
（周期は maxp 以下、時刻 H まで。最後の tail 区間で周期を決めて、そこから遡る）。
どれかの列が最後まで周期的にならなければ「左端が周期的でない」。

使い方: python leftwedge.py ルール.json [...]   （6状態の Mazoyer の表も読める）
"""
import glob, json, sys
import division as dv

M = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'F': 4, 'C': 5, '#': '#'}


def load(f):
    r = json.load(open(f, encoding='utf-8'))['rules']
    return {(M[k[0]], M[k[1]], M[k[2]]): M[v] for k, v in r.items()}


def onset(seq, maxp, tail):
    n = len(seq)
    for p in range(1, maxp + 1):
        if n >= tail + p and all(seq[k] == seq[k - p] for k in range(n - tail, n)):
            k = n - 1
            while k - p >= 0 and seq[k] == seq[k - p]:
                k -= 1
            return max(0, k - p + 1), p
    return None, None


def left_wedge(rule, H=480, K=8, maxp=24, tail=120):
    rows, reach = dv.half(rule, H)
    if reach < H:
        return None, reach
    res = []
    for i in range(1, K + 1):
        seq = [rows[t][i] for t in range(i - 1, len(rows))]
        o, p = onset(seq, maxp, tail)
        res.append((i, None if o is None else o + i - 1, p))
    return res, reach


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    files = []
    for a in sys.argv[1:]:
        files += sorted(glob.glob(a))
    for f in files:
        res, reach = left_wedge(load(f))
        if res is None:
            print(f"{f}: 半直線が時刻 {reach} で止まる（判定できず）")
            continue
        aper = [i for i, o, p in res if o is None]
        desc = '、'.join(f"セル{i}: {'周期的でない' if o is None else f'時刻{o}から周期{p}'}" for i, o, p in res[:4])
        print(f"{f}: {'左端が周期的でない' if aper else '左端は周期的'}（{desc} …）")


if __name__ == '__main__':
    main()

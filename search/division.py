"""ルールの半直線から、模様が切り替わる信号の速さ v と線の分割比を推定する。

深さ j の対角線（先頭から j 個後ろのセル列）が周期的になる時刻 θ(j) を測る（周期 12 以下、時刻 H まで）。
信号が速さ v で進み、深さの対角線がそこで周期的になるなら θ(j) ≈ j/(1-v)（Giam 2026, Remark 3.5）。
v = 1 - j/θ(j) の中央値から、分割点 2v/(1+v)（将軍から見た割合）を求める。
  v ≈ 1/3 → 1/2 で分割（Waksman/Balzer 型）、v ≈ 1/2 → 2/3 で分割（Mazoyer 型）

使い方: python division.py ルール.json [...]
"""
import glob, json, statistics, sys

Q, G, A, B, F, X = 0, 1, 2, 3, 4, '#'
IDX = {'Q': 0, 'G': 1, 'A': 2, 'B': 3, 'F': 4, '#': X}


def half(rule, H):
    rows = [[Q] * (H + 4) for _ in range(H + 1)]
    rows[0][1] = G
    for t in range(1, H + 1):
        prev, cur = rows[t - 1], rows[t]
        for i in range(1, t + 2):
            k = (X if i == 1 else prev[i - 1], prev[i], prev[i + 1])
            v = rule.get(k)
            if v is None or v == F:
                return rows[:t], t  # ここで先に進めない
            cur[i] = v
    return rows, H


def theta(rows, j, maxp=12, tail=60):
    """深さ j の対角線 t -> C(t, t+1-j) が周期的になる最初の時刻（最後の tail 区間で周期を決める）"""
    T = len(rows) - 1
    seq = [rows[t][t + 1 - j] for t in range(j, T + 1)]
    n = len(seq)
    if n < tail + maxp:
        return None
    for p in range(1, maxp + 1):
        if all(seq[k] == seq[k - p] for k in range(n - tail, n)):
            # 周期 p が成り立つ最初の位置まで遡る
            k = n - 1
            while k - p >= 0 and seq[k] == seq[k - p]:
                k -= 1
            return j + max(0, k - p + 1)
    return None


def analyze(rule, H=500, jmin=10, jmax=120):
    rows, reach = half(rule, H)
    vs = []
    for j in range(jmin, jmax + 1):
        th = theta(rows, j)
        if th and th > j:
            vs.append(1 - j / th)
    if len(vs) < 10:
        return None, reach
    return statistics.median(vs), reach


def load(f):
    r = json.load(open(f, encoding='utf-8'))['rules']
    return {(IDX[k[0]], IDX[k[1]], IDX[k[2]]): IDX[v] for k, v in r.items()}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    files = []
    for a in sys.argv[1:]:
        files += sorted(glob.glob(a))
    for f in files:
        v, reach = analyze(load(f))
        if v is None:
            print(f"{f}: 判定できず（半直線は時刻 {reach} まで）")
        else:
            print(f"{f}: 信号の速さ v ≈ {v:.3f} → 分割点 ≈ {2*v/(1+v):.3f}")


if __name__ == '__main__':
    main()

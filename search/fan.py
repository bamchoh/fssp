"""分割波の扇（Mazoyer 型 / Waksman 型）の定義と、それを満たすかの検査。

Mazoyer 型: 線を (2/3)^k の位置で分ける波。速さ v_k = f/(2-f), f = (2/3)^k（k = 1, 2, ...）
            = 1/2, 2/7, 4/23, 8/65, ...
Waksman 型: 線を (1/2)^k の位置で分ける波。速さ v_k = 1/(2^(k+1) - 1) = 1/3, 1/7, 1/15, ...
条件（時刻 t0..T の各時刻 t、目印の状態 m）:
  (1) 位置 round(v_k t) が minpos 以上の各波 k について、その ±w の範囲に m が少なくとも1つある
  (2) セル minpos..t（先頭より後ろ）で、どの波の ±w の範囲にも入らないセルには m がない
"""
from fractions import Fraction


def speeds(kind, kmax=40):
    out = []
    for k in range(1, kmax + 1):
        if kind == 'mazoyer':
            f = Fraction(2, 3) ** k
            out.append(f / (2 - f))
        else:
            out.append(Fraction(1, 2 ** (k + 1) - 1))
    return out


def windows(kind, t, w, minpos):
    """時刻 t の各波の位置と、目印を許す範囲"""
    req = []
    allowed = set()
    for v in speeds(kind):
        p = round(v * t)
        for i in range(p - w, p + w + 1):
            allowed.add(i)
        if p >= minpos:
            req.append(p)
        if p + w < minpos:
            break
    return req, allowed


def check(rows, m, kind, t0, T, w=2, minpos=3):
    """rows[t][i] の半直線が条件を満たすか。違反の一覧（最大10個）を返す"""
    bad = []
    for t in range(t0, T + 1):
        req, allowed = windows(kind, t, w, minpos)
        for p in req:
            if not any(rows[t][i] == m for i in range(max(1, p - w), min(t + 1, p + w) + 1)):
                bad.append((t, '波なし', p))
        for i in range(minpos, t + 1):
            if i not in allowed and rows[t][i] == m:
                bad.append((t, '余分な目印', i))
        if len(bad) >= 10:
            break
    return bad

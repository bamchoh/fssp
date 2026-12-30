"""探索空間の分割（cube）。

部分ルール（使われた近傍だけを定めたルール）を cube とする。
半直線（右端なし, 反斜線 t+i <= S, F 禁止）と短いライン 2..L（時刻 2n-2 で全 F）を
遅延評価でシミュレートし、最初に未定義の近傍に出会ったら、その近傍の値で場合分けする。
場合分けは重ならず全体を覆うので、子がすべて UNSAT なら親も UNSAT。

補助状態の対称性: 探索順で補助状態は A, B, ... の順に初めて現れるとする（value precedence）。
探索順は補助状態の置換で不変なので、これで対称な解の片方だけを残せる。

状態番号は sat_search.py と同じ: Q=0, G=1, A=2, B=3, ..., F=K-1。境界は '#'。
"""
Q, G = 0, 1
X = '#'


class Need(Exception):
    def __init__(self, key, final):
        self.key, self.final = key, final


class Fail(Exception):
    pass


def check(rule, F, S, L):
    """未定義の近傍に出会ったら Need、矛盾なら Fail、問題なければ None。"""
    def get(k, final):
        v = rule.get(k)
        if v is None:
            raise Need(k, final)
        if (v == F) != final:
            raise Fail()
        return v
    for n in range(2, L + 1):
        c = [G] + [Q] * (n - 1)
        T = 2 * n - 2
        for t in range(1, T + 1):
            p = [X] + c + [X]
            c = [get((p[i - 1], p[i], p[i + 1]), t == T) for i in range(1, n + 1)]
    prev = [X, G] + [Q] * (S + 2)
    for t in range(1, S):
        cur = [X] + [Q] * (S + 2)
        for i in range(1, S - t + 1):
            if t < i - 1:
                break
            cur[i] = get((prev[i - 1], prev[i], prev[i + 1]), False)
        prev = cur


def stages(N):
    """分割で使う (L, S) の順序。半直線を深くしつつ、届いた長さのラインも含める。"""
    for S in range(4, 4 * N):
        yield min(N, S // 2 + 1), S


def values(rule, K, final):
    F = K - 1
    if final:
        return [F]
    aux = list(range(2, K - 1))
    used = set(v for v in rule.values() if v in aux)
    vals = [Q, G] + [a for a in aux if a in used]
    new = [a for a in aux if a not in used]
    if new:
        vals.append(new[0])
    return vals


def split(rule, K, N):
    """cube を次の未定義近傍で分ける。
    戻り値: ('fail', None) | ('leaf', None)（分ける近傍がない）| ('split', [(子cube, 重み比)...])"""
    F = K - 1
    for L, S in stages(N):
        try:
            check(rule, F, S, L)
        except Fail:
            return 'fail', None
        except Need as e:
            vals = values(rule, K, e.final)
            kids = []
            for v in vals:
                r = dict(rule)
                r[e.key] = v
                kids.append(r)
            return 'split', kids
    return 'leaf', None


def root(K):
    return {(Q, Q, Q): Q, (Q, Q, X): Q}


def initial(K, N, depth):
    """根から depth 回分割した cube の列（各 (cube, 重み)）。即矛盾した cube の重みも返す。"""
    level = [(root(K), 1.0)]
    failed = 0.0
    for _ in range(depth):
        nxt = []
        for c, w in level:
            st, kids = split(c, K, N)
            if st == 'fail':
                failed += w
            elif st == 'leaf':
                nxt.append((c, w))
            else:
                nxt.extend((k, w / len(kids)) for k in kids)
        level = nxt
    return level, failed


def key_str(rule, K):
    names = "QGABCDE"[:K - 1] + "F"
    def nm(x):
        return '#' if x == X else names[x]
    return ",".join(f"{nm(l)}{nm(c)}{nm(r)}={names[v]}" for (l, c, r), v in sorted(rule.items(), key=str))

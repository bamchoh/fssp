"""germ を無作為に抜き出し、複雑度ごとの germ の総数（Knuth の推定法）と、長さ 2..L で反証できる割合を調べる。

germs.rs と同じ規則で半直線を反斜線 M まで進める（F を出さない、先頭セルが Q でない、PUMP(n,n')、A を B より先に）。
新しい近傍に出会うたびに、許される値から無作為に1つ選ぶ。選択肢の数の積を重みにすると、
「重み × [複雑度 = c]」の平均が複雑度 c の germ の総数の不偏推定になる。複雑度の上限はかけない。

使い方: python sample_germs.py --samples 20000 [--L 10] [--workers 3] [--out logs/sample_germs]
"""
import argparse, collections, json, math, multiprocessing as mp, random, sys, time
import germsat as gs

Q, G, A, B, X = 0, 1, 2, 3, '#'


def sample(rng, M=78):
    h = {(0, 1): G}
    def get(t, i):
        if i == 0:
            return X
        if t + 1 < i:
            return Q
        return h[(t, i)]
    rule = {(Q, Q, Q): Q}
    used_aux = False
    w = 1
    def pump_ok(n, n2):
        lower = lambda n, k: Q if n + k < 3 else get(n + k - 3, n - k)
        upper = lambda n, k: get(n + k - 2, n - k)
        if upper(n, 0) != upper(n2, 0):
            return True
        for k in range(1, n // 2 + 1):
            if lower(n, k) != lower(n2, k) or upper(n, k) != upper(n2, k):
                return True
        if n % 2 == 1 and lower(n, (n + 1) // 2) != lower(n2, (n + 1) // 2):
            return True
        return False
    for s in range(2, M + 1):
        for t in range(1, s):
            i = s - t
            if t + 1 < i:
                continue
            k = (get(t - 1, i - 1), get(t - 1, i), get(t - 1, i + 1))
            if k not in rule:
                vals = [Q, G, A] + ([B] if used_aux else [])
                if i == t + 1:
                    vals = [v for v in vals if v != Q]
                v = rng.choice(vals)
                w *= len(vals)
                rule[k] = v
                if v in (A, B):
                    used_aux = True
            v = rule[k]
            if i == t + 1 and v == Q:
                return None, w, 'front'
            h[(t, i)] = v
        if s % 2 == 0 and 5 <= (s + 2) // 2 <= (M + 2) // 2:
            n2 = (s + 2) // 2
            for n in range(4, n2):
                if not pump_ok(n, n2):
                    return None, w, 'pump'
    germ = {k: v for k, v in rule.items() if k != (Q, Q, Q)}
    return germ, w, 'ok'


def germ_line(germ):
    nm = lambda x: '#' if x == X else 'QGAB'[x]
    return ','.join(f"{nm(k[0])}{nm(k[1])}{nm(k[2])}={'QGAB'[v]}" for k, v in sorted(germ.items(), key=str))


def refute(job):
    line, L = job
    g = gs.GermSat(gs.parse_germ(line), L)
    r = False if g.unsat else g.s.solve()
    return r


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', type=int, default=20000)
    ap.add_argument('--L', type=int, default=10)
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    st = time.time()
    est = collections.Counter()      # 複雑度 -> 重みの合計
    fails = collections.Counter()
    germs = []
    for _ in range(a.samples):
        germ, w, why = sample(rng)
        fails[why] += 1
        if germ is not None:
            c = len(germ)
            est[c] += w
            germs.append((c, w, germ_line(germ)))
    print(f"{a.samples} 本の道筋（{time.time()-st:.0f}秒）: 条件を満たした germ {fails['ok']}、"
          f"先頭が Q で失敗 {fails['front']}、PUMP で失敗 {fails['pump']}", flush=True)
    with mp.Pool(a.workers) as pool:
        res = pool.map(refute, [(line, a.L) for _, _, line in germs], chunksize=4)
    by_c = collections.defaultdict(lambda: [0, 0])
    for (c, w, line), r in zip(germs, res):
        by_c[c][0] += 1
        by_c[c][1] += (r is False)
    print(f"\n複雑度  推定 germ 数        抜き出した数  長さ2-{a.L}で反証")
    for c in sorted(set(est) | set(by_c)):
        n, u = by_c[c]
        e = est[c] / a.samples
        print(f"  {c:3d}   {e:14.4g}   {n:6d}        {u}/{n}（{100*u/n:.0f}%）" if n else f"  {c:3d}   {e:14.4g}")
    total = sum(est.values()) / a.samples
    print(f"\ngerm の総数（全複雑度）の推定: {total:.4g}")
    if a.out:
        with open(a.out + '.json', 'w', encoding='utf-8') as f:
            json.dump({'samples': a.samples, 'fails': fails, 'est': {c: est[c] / a.samples for c in est},
                       'by_c': {c: by_c[c] for c in by_c}}, f, indent=1)


if __name__ == '__main__':
    main()

"""分割並列方式の総コストを見積もる（Knuth の推定法）。

根から無作為に分割をたどって深さ d の cube を取り、その SAT 求解コスト（衝突回数・秒）を測る。
cube の重み w（分割ごとに 1/生きている子の数 を掛けたもの）で割った値の平均が、
「深さ d で分割したときの全 cube の合計コスト」の不偏推定になる。途中で即矛盾した道筋はコスト 0。

使い方: python estimate.py --N 17 --depths 4,8,16,24 --samples 32 --budget 1000000
"""
import argparse, multiprocessing as mp, random, statistics, sys, time
import cubes
import sat_search as ss

_enc = None


def init_worker(K, N, chain, extra):
    global _enc
    ss.set_states(K)
    _enc = ss.Enc('cadical195', chain=chain, extra=extra)
    for n in range(2, N + 1):
        _enc.add_line(n)


def solve(job):
    rule, budget = job
    lits = [_enc.d[k][v] for k, v in rule.items()]
    c0 = _enc.s.accum_stats().get('conflicts', 0)
    _enc.s.conf_budget(budget)
    st = time.time()
    r = _enc.s.solve_limited(assumptions=lits)
    return r, _enc.s.accum_stats().get('conflicts', 0) - c0, time.time() - st


def sample(K, N, d, rng):
    c, w = cubes.root(K), 1.0
    for _ in range(d):
        st, kids = cubes.split(c, K, N)
        if st == 'fail':
            return None, w
        if st == 'leaf':
            break
        live = [k for k in kids if cubes.split(k, K, N)[0] != 'fail']  # 即矛盾する子はコスト0なので除外
        if not live:
            return None, w
        c = rng.choice(live)
        w /= len(live)
    return c, w


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--K', type=int, default=5)
    ap.add_argument('--N', type=int, required=True)
    ap.add_argument('--depths', default='4,8,16,24')
    ap.add_argument('--samples', type=int, default=32)
    ap.add_argument('--budget', type=int, default=1000000)
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--chain', action='store_true')
    ap.add_argument('--extra', type=int, default=0)
    ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    with mp.Pool(a.workers, initializer=init_worker, initargs=(a.K, a.N, a.chain, a.extra)) as pool:
        for d in map(int, a.depths.split(',')):
            smp = [sample(a.K, a.N, d, rng) for _ in range(a.samples)]
            live = [(c, w) for c, w in smp if c is not None]
            res = pool.map(solve, [(c, a.budget) for c, w in live], chunksize=1)
            est_conf, est_sec, cnt = [], [], {'SAT': 0, 'UNSAT': 0, 'TIMEOUT': 0}
            for (c, w), (r, conf, sec) in zip(live, res):
                cnt['SAT' if r is True else 'UNSAT' if r is False else 'TIMEOUT'] += 1
                est_conf.append(conf / w)
                est_sec.append(sec / w)
            est_conf += [0.0] * (len(smp) - len(live))
            est_sec += [0.0] * (len(smp) - len(live))
            secs = [sec for r, conf, sec in res]
            print(f"d={d:3d} 即矛盾 {len(smp)-len(live):3d}/{len(smp)}  {cnt}  "
                  f"cube中央値 {statistics.median(secs) if secs else 0:7.1f}s 最大 {max(secs) if secs else 0:7.1f}s  "
                  f"推定総コスト {statistics.mean(est_sec)/3600:.3g} コア時間"
                  f"{'（打切りあり→下限）' if cnt['TIMEOUT'] else ''}", flush=True)


if __name__ == '__main__':
    main()

"""半直線が4状態（発火以外）に収まる6状態解について、半直線を丸ごと固定したまま、5状態で長さ 2..L を同期できるかを一括で調べる。

各解の半直線で使われる遷移を germ として取り出し（状態は Q, G と残り2つを A, B に写す）、germsat の軽い符号化で解く。
L を順に上げ、衝突回数の上限内で SAT が続く最大の L を記録する。

使い方: python fixhalf_batch.py [--to 16] [--budget 400000] [--workers 6] [--out logs/fixhalf.jsonl]
"""
import argparse, json, multiprocessing as mp, sys, time
import germsat as gs


def half_germ(r, T=260):
    """6状態解 r の半直線（時刻 T まで）で使われる遷移と、現れる状態"""
    n = T + 10
    row = ['G'] + ['Q'] * (n - 1)
    used = {}
    states = set('QG')
    for t in range(1, T + 1):
        p = ['#'] + row + ['#']
        new = list(row)
        for i in range(1, t + 2):
            k = p[i - 1] + p[i] + p[i + 1]
            v = r[k]
            if i <= t + 1:
                used[k] = v
                states.add(v)
            new[i - 1] = v
        row = new
    return used, states


def work(job):
    k, r, to, budget = job
    used, states = half_germ(r)
    extra = sorted(states - {'Q', 'G'})
    if len(extra) > 2:
        return k, None, None, 'skip'
    best = None
    for perm in ((0, 1),):
        mp_ = {'Q': 'Q', 'G': 'G', '#': '#'}
        for j, x in enumerate(extra):
            mp_[x] = 'AB'[perm[j]] if len(extra) > 1 else 'A'
        line = ','.join(f"{mp_[a]}{mp_[b]}{mp_[c]}={mp_[v]}" for (a, b, c), v in ((tuple(kk), vv) for kk, vv in used.items()) if (a, b, c) != ('Q', 'Q', 'Q'))
        germ = gs.parse_germ(line)
        st = time.time()
        last_sat, status = 1, 'ok'
        g = gs.GermSat(germ, to, start=2)
        for L in range(3, to + 2):
            g.s.conf_budget(budget)
            res = False if g.unsat else g.s.solve_limited()
            if res is True:
                last_sat = g.top
            elif res is False:
                status = f'UNSAT at {g.top}'
                break
            else:
                status = f'budget at {g.top}'
                break
            if L <= to:
                g.extend(L)
        best = (last_sat, status, round(time.time() - st, 1), len(used))
    return k, best[0], best[3], best[1]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--to', type=int, default=16)
    ap.add_argument('--budget', type=int, default=400000)
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--out', default='logs/fixhalf.jsonl')
    ap.add_argument('--only', default=None)
    a = ap.parse_args()
    allr = json.load(open('../docs/ccvf/cvf_all.json', encoding='utf-8'))
    keys = a.only.split(',') if a.only else sorted(allr, key=int)
    jobs = [(k, allr[k], a.to, a.budget) for k in keys]
    st = time.time()
    res = []
    with mp.Pool(a.workers) as pool, open(a.out, 'a', encoding='utf-8') as f:
        for k, L, nt, status in pool.imap_unordered(work, jobs):
            if status == 'skip':
                continue
            res.append((L, k, status, nt))
            f.write(json.dumps({'sol': k, 'syncs_upto': L, 'status': status, 'half_transitions': nt}) + '\n')
            f.flush()
            if len(res) % 50 == 0:
                print(f"  {len(res)} 個完了（{time.time()-st:.0f}秒）", flush=True)
    import collections
    print(f"調べた解 {len(res)} 個（{time.time()-st:.0f}秒）")
    print('半直線を固定して5状態で同期できた最大の長さの分布:', dict(sorted(collections.Counter(x[0] for x in res).items())))
    res.sort(reverse=True)
    print('上位:', [(L, k, s) for L, k, s, _ in res[:12]])


if __name__ == '__main__':
    main()

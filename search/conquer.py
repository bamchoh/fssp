"""分割並列方式（cube-and-conquer）で「2..N を最小時間で同期する K 状態ルールがあるか」を判定する。

使い方:
  python conquer.py --N 17 --workers 16 --budget 20000 --depth 8 --log logs/cc_N17.jsonl

- 根から --depth 回分割した cube を作り、各 cube を固定して SAT で解く（衝突回数 --budget で打ち切り）。
- UNSAT の cube は確定、打ち切られた cube は次の未定義近傍で分割してキューに戻す。
- SAT の cube が出たら 2..N を同期するルールが見つかったことになる（ルールを保存、--stop-on-sat なら終了）。
- すべての cube が UNSAT なら: K 状態の最小時間解は存在しない。
- 結果は --log に1行ずつ追記し、同じ --log で再実行すると解決済みの cube を飛ばして再開する。
- 重み: 分割のたびに親の重みを子に等分する。閉じた重みの合計が 1 になれば完了。
"""
import argparse, json, multiprocessing as mp, os, sys, time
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
    _enc.s.conf_budget(budget)
    st = time.time()
    r = _enc.s.solve_limited(assumptions=lits)
    dt = time.time() - st
    if r is True:
        return 'SAT', dt, _enc.model_rule()
    if r is False:
        return 'UNSAT', dt, None
    return 'TIMEOUT', dt, None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--K', type=int, default=5, help='状態数')
    ap.add_argument('--N', type=int, required=True)
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--budget', type=int, default=20000, help='1 cube あたりの衝突回数上限')
    ap.add_argument('--grow', type=float, default=1.0, help='分割した子の budget 倍率')
    ap.add_argument('--depth', type=int, default=8, help='最初の分割回数')
    ap.add_argument('--chain', action='store_true')
    ap.add_argument('--extra', type=int, default=0)
    ap.add_argument('--stop-on-sat', action='store_true')
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    K, N = a.K, a.N

    done = {}
    if os.path.exists(a.log):
        with open(a.log, encoding='utf-8') as f:
            for line in f:
                d = json.loads(line)
                if 'cube' in d:
                    done[d['cube']] = d['status']
    logf = open(a.log, 'a', encoding='utf-8')

    def log(d):
        logf.write(json.dumps(d, ensure_ascii=False) + '\n')
        logf.flush()

    log({'start': time.strftime('%Y-%m-%d %H:%M:%S'), 'args': vars(a)})
    level, closed = cubes.initial(K, N, a.depth)
    print(f"K={K} N={N}: 初期 cube {len(level)} 個（即矛盾の重み {closed:.4f}）", flush=True)

    queue = [(c, w, a.budget) for c, w in level]
    sat_w = 0.0
    stats = {'SAT': 0, 'UNSAT': 0, 'TIMEOUT': 0, 'fail': 0}
    found = []
    t0 = time.time()
    last = 0

    def handle_timeout(c, w, b):
        nonlocal closed
        st, kids = cubes.split(c, K, N)
        if st == 'fail':
            closed += w
            stats['fail'] += 1
            return
        if st == 'leaf':
            queue.append((c, w, int(b * 2)))  # これ以上分けられない: 予算を増やして再挑戦
            return
        for kc in kids:
            queue.append((kc, w / len(kids), int(b * a.grow)))

    with mp.Pool(a.workers, initializer=init_worker, initargs=(K, N, a.chain, a.extra)) as pool:
        while queue:
            # 再開: ログにある cube はそのまま反映
            batch = []
            rest = []
            for item in queue:
                ks = cubes.key_str(item[0], K)
                st = done.get(ks)
                if st == 'UNSAT':
                    closed += item[1]
                    stats['UNSAT'] += 1
                elif st == 'TIMEOUT':
                    rest.append(item)
                else:
                    batch.append(item)
            queue = []
            for c, w, b in rest:
                handle_timeout(c, w, b)
            if not batch:
                continue
            jobs = [(c, b) for c, w, b in batch]
            for (c, w, b), (st, dt, model) in zip(batch, pool.imap(solve, jobs, chunksize=1)):
                ks = cubes.key_str(c, K)
                stats[st] += 1
                log({'cube': ks, 'status': st, 'w': w, 'budget': b, 'sec': round(dt, 2)})
                if st == 'UNSAT':
                    closed += w
                elif st == 'SAT':
                    sat_w += w
                    times = [ss.simulate(model, n) for n in range(2, N + 1)]
                    assert all(t == 2 * n - 2 for n, t in zip(range(2, N + 1), times)), times
                    reach = N
                    while ss.simulate(model, reach + 1) == 2 * reach:
                        reach += 1
                    found.append(model)
                    path = os.path.splitext(a.log)[0] + f'_sat{len(found)}.json'
                    with open(path, 'w', encoding='utf-8') as f:
                        json.dump({'N': N, 'syncs_up_to': reach, 'rules': dict(sorted(model.items()))}, f, indent=1)
                    print(f"  SAT: 2..{reach} を同期するルールを発見 → {path}", flush=True)
                    if a.stop_on_sat:
                        pool.terminate()
                        report(stats, closed, sat_w, queue, t0, final=True)
                        return
                else:
                    handle_timeout(c, w, b)
                if time.time() - last > 30:
                    last = time.time()
                    report(stats, closed, sat_w, queue, t0)
    report(stats, closed, sat_w, queue, t0, final=True)
    if not found:
        msg = f"全 cube が UNSAT: 2..{N} を最小時間で同期する {K} 状態ルールは存在しない"
        if a.chain or a.extra:
            msg += "（完全解の必要条件 chain/extra を含む）"
        print(msg + f" → {K} 状態の最小時間解は存在しない", flush=True)
        log({'result': 'UNSAT', 'N': N, 'K': K})
    else:
        log({'result': 'SAT', 'N': N, 'K': K, 'count': len(found)})


def report(stats, closed, sat_w, queue, t0, final=False):
    tag = '完了' if final else '進捗'
    print(f"[{tag} {time.time()-t0:7.0f}s] 閉じた重み {closed:.6f}  SAT重み {sat_w:.6f}  "
          f"UNSAT {stats['UNSAT']}  SAT {stats['SAT']}  打切→分割 {stats['TIMEOUT']}  即矛盾 {stats['fail']}  "
          f"待ち {len(queue)}", flush=True)


if __name__ == '__main__':
    main()

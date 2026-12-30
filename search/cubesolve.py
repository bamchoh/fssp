"""germ を固定した問題を、先読みによる分割（cube-and-conquer）で解く。

部分問題（cube）= germ にない近傍の値をいくつか固定したもの。各 cube を衝突回数の上限つきで解き、
打ち切られたら先読みで次に固定する近傍を選んで分割する（重い部分だけが細かく分かれる）。
  先読み: 各候補近傍 k の各値 v を仮定して単位伝播。矛盾する値は除外（その枝は解なし）。
          残る値が少ない近傍、次に伝播で決まるリテラルが多い近傍を選ぶ。
子は残った値ごとに作るので、分割に漏れはない。どれかの cube が SAT なら全体も SAT。

使い方: python cubesolve.py --germs logs/surv_c15_cl.txt --index 5 --L 15 [--workers 6] [--budget 20000]
"""
import argparse, json, math, multiprocessing as mp, sys, time
import germsat as gs

_g = None


def init(line, L):
    global _g
    _g = gs.GermSat(gs.parse_germ(line), L)


def lits_of(cube):
    return [_g.d[k][v] for k, v in cube]


def lookahead(cube):
    base = lits_of(cube)
    fixed = set(k for k, _ in cube)
    best = None
    for k, vs in _g.d.items():
        if k in fixed:
            continue
        alive, total = [], 0
        for v in range(5):
            ok, imp = _g.s.propagate(assumptions=base + [vs[v]])
            if ok:
                alive.append(v)
                total += len(imp)
        if len(alive) == 1:
            # 1つしか残らない近傍は分割せず固定してよい（他の値は矛盾）
            pass
        score = (len(alive), -total)
        if best is None or score < best[0]:
            best = (score, k, alive)
        if len(alive) == 0:
            break
    return best


def task(job):
    cube, budget = job
    st = time.time()
    _g.s.conf_budget(budget)
    r = _g.s.solve_limited(assumptions=lits_of(cube))
    if r is True:
        return 'SAT', cube, _g.model_rule(), time.time() - st
    if r is False:
        return 'UNSAT', cube, None, time.time() - st
    best = lookahead(cube)
    if best is None:
        return 'LEAF', cube, None, time.time() - st
    _, k, alive = best
    return 'SPLIT', cube, [cube + [(k, v)] for v in alive], time.time() - st


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germs', required=True)
    ap.add_argument('--index', type=int, required=True)
    ap.add_argument('--L', type=int, default=15)
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--budget', type=int, default=20000)
    ap.add_argument('--grow', type=float, default=1.0, help='分割した子の budget 倍率')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    line = [l for l in open(a.germs, encoding='utf-8') if l.strip()][a.index]
    st = time.time()
    weight = {(): 1.0}
    closed = 0.0
    stats = {'UNSAT': 0, 'SPLIT': 0, 'SAT': 0, 'LEAF': 0, 'failed': 0}
    pending = 0
    last = 0
    found = None
    with mp.Pool(a.workers, initializer=init, initargs=(line, a.L)) as pool:
        import queue
        q = queue.Queue()

        def submit(cube, budget):
            nonlocal pending
            pending += 1
            pool.apply_async(task, ((cube, budget),), callback=q.put)

        submit([], a.budget)
        budgets = {(): a.budget}
        while pending:
            r, cube, extra, dt = q.get()
            pending -= 1
            key = tuple(cube)
            w = weight.pop(key)
            b = budgets.pop(key)
            stats[r] += 1
            if r == 'UNSAT':
                closed += w
            elif r == 'SAT':
                found = extra
                print(f"SAT: 解が見つかった（cube の深さ {len(cube)}）", flush=True)
                pool.terminate()
                break
            elif r == 'LEAF':
                # 全近傍が固定済みなのに打ち切り: 予算を増やして再挑戦
                weight[key] = w
                budgets[key] = b * 2
                submit(cube, b * 2)
            else:
                kids = extra
                nfail = 5 - len(kids)
                stats['failed'] += nfail
                closed += w * nfail / 5 if False else 0.0
                if not kids:
                    closed += w
                for kc in kids:
                    weight[tuple(kc)] = w / len(kids)
                    nb = int(b * a.grow)
                    budgets[tuple(kc)] = nb
                    submit(kc, nb)
            if time.time() - last > 30:
                last = time.time()
                print(f"[{time.time()-st:7.0f}s] 閉じた重み {closed:.6f}  UNSAT {stats['UNSAT']}  分割 {stats['SPLIT']}  "
                      f"待ち {pending}  最深 {max((len(k) for k in weight), default=0)}", flush=True)
    dt = time.time() - st
    if found:
        res = 'SAT'
        bad = [n for n in range(2, a.L + 1) if gs.simulate(found, n) != 2 * n - 2]
        assert not bad, bad
        if a.out:
            json.dump({'germ_index': a.index, 'L': a.L, 'rules': dict(sorted(found.items()))},
                      open(a.out + '.sat.json', 'w', encoding='utf-8'), indent=1)
    else:
        res = 'UNSAT'
    print(f"germ {a.index} L={a.L}: {res}（{dt:.0f}秒、UNSAT cube {stats['UNSAT']}、分割 {stats['SPLIT']}、"
          f"矛盾で除外した値 {stats['failed']}、閉じた重み {closed:.6f}）", flush=True)
    if a.out:
        with open(a.out + '.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps({'germ': a.index, 'L': a.L, 'result': res, 'sec': round(dt, 1),
                                'workers': a.workers, 'budget': a.budget, 'stats': stats}) + '\n')


if __name__ == '__main__':
    main()

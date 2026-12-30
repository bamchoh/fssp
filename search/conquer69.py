"""germ 6・9 の cube-and-conquer（全数）。

分割の木（estimate69.py と同じ）を深さ D まで全部たどり、生き残った葉（cube）を germ 固定の SAT（長さ 2..L）で解く。
打ち切られた cube は、さらに深く分割して解き直す。
全部の cube が UNSAT なら「この germ を含むルールで長さ 2..L を同期するものはない」。

検算として、最初に仮定なしで短い衝突上限の求解を行い、（解なしと即答しないこと＝符号化が自明に矛盾していないこと）を確かめる。

使い方: python conquer69.py --germ 6 --L 15 --D 6 --budget 2000000 --workers 2
"""
import argparse, json, multiprocessing as mp, sys, time
import germsat as gs
from estimate69 import GERMS, W, sim_until_need

SAT = None


def init(germ_line, L):
    global SAT
    SAT = gs.GermSat(gs.parse_germ(germ_line), L)


def solve(job):
    cube, budget = job
    assum = [SAT.d[(gs.IDX[k[0]], gs.IDX[k[1]], gs.IDX[k[2]])][gs.IDX[v]] for k, v in cube.items()]
    SAT.s.conf_budget(budget)
    st = time.time()
    res = SAT.s.solve_limited(assumptions=assum)
    rule = SAT.model_rule() if res else None
    return cube, {True: 'SAT', False: 'UNSAT', None: 'budget'}[res], time.time() - st, rule


def enumerate_cubes(base, L, D, start=None):
    """深さ D（start からの追加の深さ）までの生き残った葉を全部返す。('ok' で全ライン通過したものも葉)"""
    out = []
    dead = 0

    def rec(rule, cube, d):
        nonlocal dead
        r = sim_until_need(rule, L)
        if r[0] == 'fail':
            dead += 1
            return
        if r[0] == 'ok' or d == D:
            out.append(dict(cube))
            return
        k, final = r[1], r[2]
        for v in (['F'] if final else W):
            rule[k] = v
            cube[k] = v
            rec(rule, cube, d + 1)
            del rule[k]
            del cube[k]

    rule = dict(base)
    cube = dict(start or {})
    rule.update(cube)
    rec(rule, cube, 0)
    return out, dead


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germ', default='6')
    ap.add_argument('--L', type=int, default=15)
    ap.add_argument('--D', type=int, default=6)
    ap.add_argument('--more', type=int, default=4, help='打ち切られた cube を追加で分割する深さ')
    ap.add_argument('--budget', type=int, default=2000000)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--log', default=None)
    ap.add_argument('--retry', action='store_true', help='ログの最後のラウンドで打ち切られた cube を、分けずにそのまま（新しい --budget で）解き直す')
    ap.add_argument('--resume', action='store_true', help='ログから、最後のラウンドで打ち切られた cube の子のうち未解決のものを続ける')
    a = ap.parse_args()
    line = GERMS[a.germ]
    base = {k: v for k, v in (x.split('=') for x in line.split(','))}
    base['QQQ'] = 'Q'
    base['QQ#'] = 'Q'
    logf = open(a.log or f'logs/conquer69_g{a.germ}_L{a.L}.jsonl', 'a', encoding='utf-8')

    # 検算：仮定なしで短く解く
    init(line, a.L)
    SAT.s.conf_budget(20000)
    r0 = SAT.s.solve_limited()
    print(f"検算（仮定なし、衝突 2万）: {r0}（None = 打ち切り。False なら符号化だけで矛盾している）", flush=True)

    st = time.time()
    stats = {'UNSAT': 0, 'SAT': 0, 'split': 0}
    rnd = 0
    lp = a.log or f'logs/conquer69_g{a.germ}_L{a.L}.jsonl'
    if a.retry:
        rows = [json.loads(l) for l in open(lp, encoding='utf-8') if l.strip()]
        rnd = max(r['round'] for r in rows)
        key = lambda c: tuple(sorted(c.items()))
        done_ok = {key(r['cube']) for r in rows if r['res'] == 'UNSAT'}
        todo = []
        seen = set()
        for r in rows:
            if r['round'] == rnd and r['res'] == 'budget' and key(r['cube']) not in done_ok and key(r['cube']) not in seen:
                seen.add(key(r['cube']))
                todo.append(r['cube'])
        stats['UNSAT'] = len(done_ok)
        print(f"解き直し：ラウンド {rnd} で打ち切られた cube {len(todo)} 個を、衝突 {a.budget} で分けずに解く（UNSAT 累計 {stats['UNSAT']}）", flush=True)
    elif a.resume:
        rows = [json.loads(l) for l in open(lp, encoding='utf-8') if l.strip()]
        rnd = max(r['round'] for r in rows)
        key = lambda c: tuple(sorted(c.items()))
        solved = {key(r['cube']) for r in rows}
        stats['UNSAT'] = sum(1 for r in rows if r['res'] == 'UNSAT')
        stats['split'] = sum(1 for r in rows if r['res'] == 'budget')
        prev = [r['cube'] for r in rows if r['round'] == rnd - 1 and r['res'] == 'budget'] if any(r['round'] == rnd - 1 for r in rows) else []
        cur_round_cubes = []
        for c in prev:
            sub, _ = enumerate_cubes(base, a.L, a.more, start=c)
            cur_round_cubes.extend(sub)
        todo = [c for c in cur_round_cubes if key(c) not in solved]
        # 最後のラウンドで打ち切られたものの子（次のラウンド）も加える
        for r in rows:
            if r['round'] == rnd and r['res'] == 'budget':
                sub, _ = enumerate_cubes(base, a.L, a.more, start=r['cube'])
                todo.extend(c for c in sub if key(c) not in solved)
        rnd -= 1
        print(f"再開：ラウンド {rnd + 1} から、未解決の cube {len(todo)} 個（UNSAT 累計 {stats['UNSAT']}）", flush=True)
    else:
        todo, dead = enumerate_cubes(base, a.L, a.D)
        print(f"germ {a.germ}、L={a.L}、深さ {a.D}：cube {len(todo)} 個（シミュレーションだけで切れた枝 {dead}）", flush=True)
    while todo:
        rnd += 1
        nxt = []
        with mp.Pool(a.workers, initializer=init, initargs=(line, a.L)) as pool:
            for cube, res, el, rule in pool.imap_unordered(solve, [(c, a.budget) for c in todo]):
                logf.write(json.dumps({'round': rnd, 'cube': cube, 'res': res, 'sec': round(el, 2)}) + '\n')
                logf.flush()
                if res == 'UNSAT':
                    stats['UNSAT'] += 1
                elif res == 'SAT':
                    stats['SAT'] += 1
                    print(f"  ★ SAT の cube があった: {cube}", flush=True)
                    syncs = [m for m in range(2, 40) if gs.simulate({(gs.IDX[k[0]], gs.IDX[k[1]], gs.IDX[k[2]]): gs.IDX[v] for k, v in rule.items()}, m)]
                    print(f"    同期する長さ: {syncs}", flush=True)
                    json.dump(rule, open(f'logs/conquer69_g{a.germ}_sat.json', 'w', encoding='utf-8'), indent=1)
                    return
                else:
                    stats['split'] += 1
                    sub, d2 = enumerate_cubes(base, a.L, a.more, start=cube)
                    nxt.extend(sub)
        print(f"  ラウンド {rnd}: 解いた {len(todo)} 個 → UNSAT 累計 {stats['UNSAT']}、打ち切り {stats['split']}（次のラウンドの cube {len(nxt)} 個）、{time.time()-st:.0f}秒", flush=True)
        todo = nxt
    print(f"**germ {a.germ}：長さ 2..{a.L} を同期するルールはない**（cube 計 {stats['UNSAT']} 個がすべて UNSAT、{time.time()-st:.0f}秒）", flush=True)


if __name__ == '__main__':
    main()

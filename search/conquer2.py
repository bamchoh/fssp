"""germ を固定した SAT の cube-and-conquer（先読み分割版）。

conquer69.py との違い：分ける遷移を「最初に出会った未定義の近傍」ではなく、先読み（lookahead）で選ぶ。
  - 各 cube をまず短い衝突上限（--leaf）で解く。決着しなければ、
  - 値の決まっていない遷移 k と値 v のすべてについて propagate(仮定 + [k=v]) を行い、
    矛盾する値を除き、値が1つしか残らない遷移はその値に確定させ（失敗リテラル推論）、
    残りの遷移のうち「生き残った各値で決まるリテラル数（+1）の積」が最大のものの値で分ける。
出発点は conquer69 のログの最後のラウンドで打ち切られた cube（--from）。それ以外の cube はすべて UNSAT 確定済みであること。

使い方: python conquer2.py --germ 6 --L 15 --from logs/conquer69_g6_L15.jsonl --leaf 100000 --workers 12
"""
import argparse, json, sys, time
from concurrent.futures import ProcessPoolExecutor, FIRST_COMPLETED, wait
import germsat as gs
from estimate69 import GERMS

S = None
LIT2KV = {}


def init(germ_line, L):
    global S, LIT2KV
    S = gs.GermSat(gs.parse_germ(germ_line), L)
    for k, vs in S.d.items():
        for v, lit in enumerate(vs):
            LIT2KV[lit] = (gs.kname(k), gs.NAME[v])


def lits_of(cube):
    return [S.d[(gs.IDX[k[0]], gs.IDX[k[1]], gs.IDX[k[2]])][gs.IDX[v]] for k, v in cube.items()]


def lookahead(cube):
    """('unsat',) / ('split', 子の cube のリスト)"""
    cube = dict(cube)
    while True:
        assum = lits_of(cube)
        ok, imp = S.s.propagate(assumptions=assum)
        if not ok:
            return ('unsat',)
        # propagate の結果には仮定のリテラルが全部は含まれないので、仮定も足しておく
        impset = set(imp) | set(assum)
        best = None
        forced = []
        for k, vs in S.d.items():
            if gs.kname(k) in cube or any(l in impset for l in vs):
                continue  # すでに値が決まっている
            alive = []
            for v, lit in enumerate(vs):
                if -lit in impset:
                    continue
                ok2, imp2 = S.s.propagate(assumptions=assum + [lit])
                if ok2:
                    alive.append((v, len(imp2)))
            if not alive:
                return ('unsat',)
            if len(alive) == 1:
                forced.append((k, alive[0][0]))
                continue
            score = 1
            for _, c in alive:
                score *= (c + 1)
            if best is None or score > best[0]:
                best = (score, k, [v for v, _ in alive])
        if forced:
            for k, v in forced:
                cube[gs.kname(k)] = gs.NAME[v]
            continue
        if best is None:
            return ('split', [])  # すべて決まっている（SAT のはず）
        _, k, vals = best
        kn = gs.kname(k)
        return ('split', [dict(cube, **{kn: gs.NAME[v]}) for v in vals])


def work(job):
    cube, leaf = job
    st = time.time()
    S.s.conf_budget(leaf)
    res = S.s.solve_limited(assumptions=lits_of(cube))
    if res is False:
        return cube, 'UNSAT', [], time.time() - st, None
    if res is True:
        return cube, 'SAT', [], time.time() - st, S.model_rule()
    la = lookahead(cube)
    if la[0] == 'unsat':
        return cube, 'UNSAT-la', [], time.time() - st, None
    return cube, 'split', la[1], time.time() - st, None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germ', default='6')
    ap.add_argument('--L', type=int, default=15)
    ap.add_argument('--from', dest='src', required=True)
    ap.add_argument('--leaf', type=int, default=100000)
    ap.add_argument('--workers', type=int, default=12)
    ap.add_argument('--log', default=None)
    a = ap.parse_args()
    line = GERMS[a.germ]
    rows = [json.loads(l) for l in open(a.src, encoding='utf-8') if l.strip()]
    key = lambda c: tuple(sorted(c.items()))
    unsat = {key(r['cube']) for r in rows if r['res'] == 'UNSAT'}
    r3 = max(r['round'] for r in rows if r['res'] == 'budget' and r['round'] <= 3)
    start = []
    seen = set()
    for r in rows:
        if r['round'] == r3 and r['res'] == 'budget' and key(r['cube']) not in unsat and key(r['cube']) not in seen:
            seen.add(key(r['cube']))
            start.append(r['cube'])
    logf = open(a.log or f'logs/conquer2_g{a.germ}_L{a.L}_dfs.jsonl', 'a', encoding='utf-8')
    print(f"germ {a.germ}、L={a.L}：出発点の cube {len(start)} 個（ラウンド {r3} の打ち切り）。葉の衝突上限 {a.leaf}、{a.workers} 並列、深さ優先", flush=True)
    st = time.time()
    cnt = {'UNSAT': 0, 'UNSAT-la': 0, 'split': 0}
    last = time.time()
    # 深さ優先：スタックの上（最後に積んだ＝いちばん深い）から取り出す。根ごとに未処理数を数え、0 になったら「その木が閉じた」
    stack = [(i, c) for i, c in reversed(list(enumerate(start)))]
    outstanding = {i: 1 for i in range(len(start))}
    nodes = {i: 0 for i in range(len(start))}
    t_open = {i: None for i in range(len(start))}
    closed = 0
    with ProcessPoolExecutor(a.workers, initializer=init, initargs=(line, a.L)) as ex:
        running = {}
        while stack or running:
            while stack and len(running) < a.workers:
                root, c = stack.pop()
                if t_open[root] is None:
                    t_open[root] = time.time()
                running[ex.submit(work, (c, a.leaf))] = root
            done, _ = wait(set(running), return_when=FIRST_COMPLETED)
            for f in done:
                root = running.pop(f)
                cube, res, kids, el, rule = f.result()
                logf.write(json.dumps({'root': root, 'cube': cube, 'res': res, 'kids': kids, 'sec': round(el, 2), 'depth': len(cube)}) + '\n')
                nodes[root] += 1
                if res == 'SAT':
                    print(f"★ SAT: {cube}", flush=True)
                    json.dump(rule, open(f'logs/conquer2_g{a.germ}_sat.json', 'w', encoding='utf-8'), indent=1)
                    for p in running:
                        p.cancel()
                    return
                cnt[res] += 1
                outstanding[root] += len(kids) - 1
                for c in reversed(kids):
                    stack.append((root, c))
                if outstanding[root] == 0:
                    closed += 1
                    logf.flush()
                    print(f"  木 {root} が閉じた（{nodes[root]} 個の cube、{time.time()-t_open[root]:.0f}秒）。閉じた木 {closed}/{len(start)}", flush=True)
            if time.time() - last > 300:
                logf.flush()
                act = sorted({r for r in running.values()})
                print(f"  {time.time()-st:.0f}秒: UNSAT {cnt['UNSAT']}、先読みで UNSAT {cnt['UNSAT-la']}、分割 {cnt['split']}、スタック {len(stack)}、"
                      f"閉じた木 {closed}/{len(start)}、作業中の木 {act}", flush=True)
                last = time.time()
    logf.flush()
    print(f"**germ {a.germ}：長さ 2..{a.L} を同期するルールはない**（出発点 {len(start)} 個の下をすべて UNSAT で閉じた。"
          f"UNSAT {cnt['UNSAT']}、先読みで UNSAT {cnt['UNSAT-la']}、分割 {cnt['split']}、{time.time()-st:.0f}秒）", flush=True)


if __name__ == '__main__':
    main()

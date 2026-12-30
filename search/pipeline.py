"""germ を長さ 2..L で段階的に絞り込む（新しい符号化 germsat.py を使う）。

各段階では、前の段階で SAT（その長さまで同期する完成形がある）だった germ だけを次の L にかける。
結果は logs/<tag>_L<L>.jsonl に1行ずつ追記し、再実行すると終わった germ を飛ばして続きから進む。
SAT になった germ のルールは logs/<tag>_L<L>.sat<番号>.json に保存する。
最後の段階で SAT が出たら、長さ 2..L を同期する5状態ルールが見つかったことになる。

使い方: python pipeline.py --germs logs/surv_c16_cl.txt --tag ex_c16 --stages 12,14,16,17 [--workers 6]
"""
import argparse, json, multiprocessing as mp, os, sys, time
import germsat as gs

here = os.path.dirname(os.path.abspath(__file__))


def load(path):
    res = {}
    if os.path.exists(path):
        for l in open(path, encoding='utf-8'):
            if l.strip():
                d = json.loads(l)
                res[d['germ']] = d['result']
    return res


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germs', required=True)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--stages', default='12,14,16,17')
    ap.add_argument('--workers', type=int, default=6)
    a = ap.parse_args()
    lines = [l for l in open(os.path.join(here, a.germs), encoding='utf-8') if l.strip()]
    cand = list(range(len(lines)))
    for L in map(int, a.stages.split(',')):
        base = os.path.join(here, 'logs', f'{a.tag}_L{L}')
        done = load(base + '.jsonl')
        todo = [j for j in cand if j not in done]
        print(f"[{time.strftime('%m-%d %H:%M')}] 長さ2-{L}: 候補 {len(cand)} 個（済み {len(cand)-len(todo)}、残り {len(todo)}）", flush=True)
        if todo:
            with mp.Pool(min(a.workers, len(todo))) as pool, open(base + '.jsonl', 'a', encoding='utf-8') as f:
                jobs = [(j, lines[j], L, True, 'cadical195') for j in todo]
                for j, r, dt, build, nv, ncl, model in pool.imap_unordered(gs.solve_one, jobs):
                    tag = 'SAT' if r else 'UNSAT'
                    done[j] = tag
                    f.write(json.dumps({'germ': j, 'L': L, 'result': tag, 'sec': round(dt, 2)}) + '\n')
                    f.flush()
                    if model:
                        with open(f"{base}.sat{j}.json", 'w', encoding='utf-8') as g:
                            m = L
                            while gs.simulate(model, m + 1) == 2 * m:
                                m += 1
                            json.dump({'germ_index': j, 'L': L, 'syncs_up_to': m, 'rules': dict(sorted(model.items()))}, g, indent=1)
                        if m >= 17:
                            print(f"  ★ germ {j}: 長さ 2..{m} を同期する5状態ルールを発見 → {base}.sat{j}.json", flush=True)
                    print(f"  germ {j}: {tag} {dt/60:.1f}分", flush=True)
        cand = [j for j in cand if done.get(j) == 'SAT']
        print(f"[{time.strftime('%m-%d %H:%M')}] 長さ2-{L} 完了: 残った germ {len(cand)} 個", flush=True)
        if not cand:
            print("すべての germ が反証された", flush=True)
            break


if __name__ == '__main__':
    main()

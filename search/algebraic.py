"""代数的な型の特徴（長さ 2^k+1 を最小時間で同期）を持ち、かつ長さ 2..L も同期する5状態ルールを SAT で探す。

まず --special の長さ（既定 3,5,9,17,33）を全部課し、そのうえで L を 2 から順に増やして解けるかを調べる。
各段階で見つかったルールは --out に保存し、実際に同期する長さの一覧も表示する。

使い方: python algebraic.py [--special 3,5,9,17,33] [--to 24] [--out logs/alg.json]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--special', default='3,5,9,17,33')
    ap.add_argument('--to', type=int, default=24)
    ap.add_argument('--states', type=int, default=5)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    ss.set_states(a.states)
    e = ss.Enc('cadical195')
    special = [int(x) for x in a.special.split(',')]
    done = set()
    for n in special:
        e.add_line(n)
        done.add(n)

    def step(label):
        st = time.time()
        ok = e.s.solve()
        print(f"{label}: 変数 {e.nv}、節 {e.ncl} → {'ある（SAT）' if ok else 'ない（UNSAT）'}（{time.time()-st:.0f}秒）", flush=True)
        if ok:
            rule = e.model_rule()
            sync = [n for n in range(2, 140) if ss.simulate(rule, n) == 2 * n - 2]
            assert all(n in sync for n in done), (sorted(done), sync)
            print(f"   同期する長さ: {sync}", flush=True)
            if a.out:
                json.dump({'required': sorted(done), 'syncs': sync, 'rules': dict(sorted(rule.items()))},
                          open(a.out, 'w', encoding='utf-8'), indent=1)
        return ok

    if not step(f"長さ {special} のみ"):
        return
    for L in range(2, a.to + 1):
        if L in done:
            continue
        e.add_line(L)
        done.add(L)
        if not step(f"長さ {special} ＋ 2..{L}"):
            break


if __name__ == '__main__':
    main()

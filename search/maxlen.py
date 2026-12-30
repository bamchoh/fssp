"""germ を固定して、長さ 2..L を同期するルールがある最大の L を、L を1ずつ増やしながら調べる（germsat の符号化）。

使い方: python maxlen.py --germs logs/surv_c16_cl.txt --index 54 [--from 10] [--to 20] [--out logs/maxlen_54.json]
"""
import argparse, json, sys, time
import germsat as gs


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germs', required=True)
    ap.add_argument('--index', type=int, required=True)
    ap.add_argument('--from', dest='start', type=int, default=10)
    ap.add_argument('--to', type=int, default=20)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    line = open(a.germs, encoding='utf-8').read().strip().splitlines()[a.index]
    g = gs.parse_germ(line)
    S = gs.GermSat(g, a.to, start=a.start)
    print(f"germ {a.index}：長さ 2..{a.start} から始める（変数 {S.nv}、節 {S.ncl}）", flush=True)
    L = a.start
    while True:
        st = time.time()
        ok = False if S.unsat else S.s.solve()
        el = time.time() - st
        print(f"  長さ 2..{L}: {'ある（SAT）' if ok else 'ない（UNSAT）'}（{el:.1f}秒）", flush=True)
        if not ok:
            print(f"→ germ {a.index} を含むルールで同期できる最大の長さは {L - 1}", flush=True)
            return
        rule = S.model_rule()
        if a.out:
            json.dump({'germ': a.index, 'upto': L, 'rules': rule}, open(a.out, 'w', encoding='utf-8'), indent=1)
        if L >= a.to:
            print(f"→ 長さ 2..{a.to} まで同期できるルールがある", flush=True)
            return
        L += 1
        S.extend(L)


if __name__ == '__main__':
    main()

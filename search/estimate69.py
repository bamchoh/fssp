"""germ 6・9 の cube-and-conquer の総コストを Knuth の推定法で見積もる。

分割の木：germ を固定し、ライン 2, 3, ... を短い順に実際に動かして、最初に出会う未定義の近傍の値で場合分けする
（dfs69.py と同じ）。発火前に F が出るなどで即座に失敗する子は数えない。
無作為な道筋を深さ D まで下り、各段の「生き残った子の数」を掛けた重み w を記録する。
深さ D の葉（cube）は、germ 固定の SAT（長さ 2..L、germsat の符号化）に、cube の遷移を仮定として与えて解く。
推定総コスト = 平均（w × 葉の求解時間）。推定 cube 数 = 平均（w）。

使い方: python estimate69.py --germ 6 --L 15 --depths 6,10,14 --samples 12 --budget 3000000 --workers 4
"""
import argparse, json, math, multiprocessing as mp, random, sys, time
import germsat as gs

GERMS = {
    '6': "#GQ=G,GQQ=A,#GA=G,GAQ=A,AQQ=A,GAA=A,AAQ=Q,AQA=A,QAQ=G,AAG=Q,AGA=A,QAA=Q,AAA=A,QAG=A,GAG=G",
    '9': "#GQ=A,GQQ=B,#AB=A,ABQ=B,BQQ=B,ABB=B,BBQ=Q,BQB=B,QBQ=A,BBA=Q,BAB=B,QBB=Q,BBB=B,QBA=B,ABA=A",
}
W = 'QGAB'


def sim_until_need(rule, L):
    """ライン 2..L を順に動かす。('need', key, final) / ('fail',) / ('ok',)"""
    for n in range(2, L + 1):
        c = ['G'] + ['Q'] * (n - 1)
        T = 2 * n - 2
        for t in range(1, T + 1):
            p = ['#'] + c + ['#']
            nc = []
            for i in range(1, n + 1):
                k = p[i - 1] + p[i] + p[i + 1]
                v = rule.get(k)
                if v is None:
                    return ('need', k, t == T)
                if (v == 'F') != (t == T):
                    return ('fail',)
                nc.append(v)
            c = nc
    return ('ok',)


def walk(base, L, D, rng):
    """無作為な道筋を深さ D まで下る。(重み, cube の遷移, 状態)"""
    rule = dict(base)
    cube = {}
    w = 1
    for _ in range(D):
        r = sim_until_need(rule, L)
        if r[0] != 'need':
            return w, cube, r[0]
        k, final = r[1], r[2]
        alive = []
        for v in (['F'] if final else W):
            rule[k] = v
            if sim_until_need(rule, L)[0] != 'fail':
                alive.append(v)
            del rule[k]
        if not alive:
            return 0, cube, 'dead'
        w *= len(alive)
        v = rng.choice(alive)
        rule[k] = v
        cube[k] = v
    return w, cube, 'leaf'


SAT = None


def init(germ_line, L):
    global SAT
    g = gs.parse_germ(germ_line)
    SAT = gs.GermSat(g, L)


def solve(job):
    D, w, cube, budget = job
    if w == 0:
        return D, 0, 0.0, 'dead'
    assum = []
    for k, v in cube.items():
        key = (gs.IDX[k[0]], gs.IDX[k[1]], gs.IDX[k[2]])
        assum.append(SAT.d[key][gs.IDX[v]])
    SAT.s.conf_budget(budget)
    st = time.time()
    res = SAT.s.solve_limited(assumptions=assum)
    el = time.time() - st
    return D, w, el, {True: 'SAT', False: 'UNSAT', None: 'budget'}[res]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--germ', default='6')
    ap.add_argument('--L', type=int, default=15)
    ap.add_argument('--depths', default='6,10,14')
    ap.add_argument('--samples', type=int, default=12)
    ap.add_argument('--budget', type=int, default=3000000)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args()
    line = GERMS[a.germ]
    base = {k: v for k, v in (x.split('=') for x in line.split(','))}
    base['QQQ'] = 'Q'
    base['QQ#'] = 'Q'
    rng = random.Random(a.seed)
    jobs = []
    for D in map(int, a.depths.split(',')):
        for _ in range(a.samples):
            w, cube, stt = walk(base, a.L, D, rng)
            jobs.append((D, w, cube, a.budget))
    print(f"germ {a.germ}、L={a.L}：道筋 {len(jobs)} 本を作成。SAT を {a.workers} 並列で解く（1 cube あたり衝突 {a.budget}）", flush=True)
    st = time.time()
    res = {}
    with mp.Pool(a.workers, initializer=init, initargs=(line, a.L)) as pool:
        for D, w, el, stt in pool.imap_unordered(solve, jobs):
            res.setdefault(D, []).append((w, el, stt))
            print(f"  深さ {D}: 重み {w:.3g}、{stt}、{el:.1f}秒", flush=True)
    print(f"（全体 {time.time()-st:.0f}秒）")
    for D in sorted(res):
        rs = res[D]
        cubes = sum(w for w, _, _ in rs) / len(rs)
        cost = sum(w * el for w, el, _ in rs) / len(rs)
        nb = sum(1 for _, _, s in rs if s == 'budget')
        print(f"深さ {D}: 推定 cube 数 {cubes:.3g}、推定総コスト {cost/3600:.3g} コア時間"
              f"（下限。打ち切り {nb}/{len(rs)}）、葉の平均 {sum(el for _, el, _ in rs)/len(rs):.1f}秒")


if __name__ == '__main__':
    main()

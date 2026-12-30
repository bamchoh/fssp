"""半直線が germ だけで完全に決まる germ（germ 6・9 など）について、反射後の遷移を深さ優先で場合分けする。

ライン 2, 3, ..., L を短い順に実際に動かし、未定義の近傍に出会ったらその値で場合分けする。
発火前に F が出る、発火時刻に全セルが F でない、などで即座に枝を切る。
全部の枝が切れれば「この germ を含むルールで長さ 2..L を同期するものはない」。

使い方: python dfs69.py --germ "<germ の文字列>" --L 15 [--limit 1e8]
"""
import argparse, sys, time

W = 'QGAB'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.setrecursionlimit(100000)
    ap = argparse.ArgumentParser()
    ap.add_argument('--germ', required=True)
    ap.add_argument('--L', type=int, default=15)
    ap.add_argument('--limit', type=float, default=1e8)
    a = ap.parse_args()
    rule = {k: v for k, v in (x.split('=') for x in a.germ.split(','))}
    rule['QQQ'] = 'Q'
    rule['QQ#'] = 'Q'
    stats = {'nodes': 0, 'maxline': 0}
    deadline_nodes = a.limit
    st = time.time()

    def sim(n):
        """ライン n を動かす。('ok',) / ('fail',) / ('need', key, final)"""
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

    best = None

    def rec(n):
        nonlocal best
        stats['nodes'] += 1
        if stats['nodes'] > deadline_nodes:
            raise TimeoutError
        while n <= a.L:
            r = sim(n)
            if r[0] == 'fail':
                return False
            if r[0] == 'need':
                k, final = r[1], r[2]
                for v in (['F'] if final else W):
                    rule[k] = v
                    if rec(n):
                        return True
                    del rule[k]
                return False
            if n > stats['maxline']:
                stats['maxline'] = n
            n += 1
        best = dict(rule)
        return True

    try:
        ok = rec(2)
        el = time.time() - st
        if ok:
            print(f"長さ 2..{a.L} を同期するルールがある（{stats['nodes']} ノード、{el:.1f}秒）。遷移数 {len(best)}")
            print(','.join(f'{k}={v}' for k, v in sorted(best.items())))
        else:
            print(f"**長さ 2..{a.L} を同期するルールはない**（{stats['nodes']} ノード、{el:.1f}秒、到達した最長のライン {stats['maxline']}）")
    except TimeoutError:
        print(f"打ち切り（{stats['nodes']} ノード、{time.time()-st:.1f}秒、到達した最長のライン {stats['maxline']}）")


if __name__ == '__main__':
    main()

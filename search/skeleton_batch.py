"""718個の6状態解それぞれについて、骨組み（既定は G の配置）を保ったまま5状態で同期できる最大の長さを調べる。

1個終わるごとに logs/skeleton_<keep>.jsonl に追記し、再実行すると終わったものを飛ばす。
使い方: python skeleton_batch.py [--keep G] [--to 24] [--workers 3] [--timeout 300]
"""
import argparse, json, os, re, subprocess, sys, time, collections
from concurrent.futures import ThreadPoolExecutor

here = os.path.dirname(os.path.abspath(__file__))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--keep', default='G')
    ap.add_argument('--to', type=int, default=24)
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--timeout', type=int, default=300)
    ap.add_argument('--redo', default=None, help='この jsonl で決着しなかった解だけを調べ直す')
    ap.add_argument('--out', default=None)
    ap.add_argument('--only', default=None, help='カンマ区切りの解番号だけを調べる')
    a = ap.parse_args()
    out = a.out or os.path.join(here, 'logs', f'skeleton_{a.keep}.jsonl')
    done = {}
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            d = json.loads(l)
            done[d['sol']] = d
    keys = sorted(json.load(open(os.path.join(here, '../docs/ccvf/cvf_all.json'), encoding='utf-8')), key=int)
    if a.redo:
        prev = [json.loads(l) for l in open(a.redo, encoding='utf-8') if l.strip()]
        keys = sorted({d['sol'] for d in prev if d['unsat_at'] is None}, key=int)
    if a.only:
        keys = a.only.split(',')
    todo = [k for k in keys if k not in done]
    print(f"全 {len(keys)} 個、済み {len(done)}、残り {len(todo)}", flush=True)

    def run(k):
        try:
            o = subprocess.run([sys.executable, os.path.join(here, 'skeleton.py'), '--src', os.path.join(here, f'../docs/ccvf/json/sol_{k}.json'),
                                '--keep', a.keep, '--to', str(a.to)], capture_output=True, text=True, encoding='utf-8', timeout=a.timeout, cwd=here).stdout
            status = 'ok'
        except subprocess.TimeoutExpired as ex:
            o = ex.stdout.decode('utf-8', 'replace') if isinstance(ex.stdout, bytes) else (ex.stdout or '')
            status = 'timeout'
        sat = [int(x) for x in re.findall(r'長さ 2\.\.(\d+): ある', o)]
        m = re.search(r'長さ 2\.\.(\d+): ない', o)
        return {'sol': k, 'max_sat': max(sat) if sat else 1, 'unsat_at': int(m.group(1)) if m else None, 'status': status}

    st = time.time()
    with ThreadPoolExecutor(a.workers) as ex, open(out, 'a', encoding='utf-8') as f:
        for n, d in enumerate(ex.map(run, todo), 1):
            done[d['sol']] = d
            f.write(json.dumps(d) + '\n')
            f.flush()
            if n % 50 == 0:
                print(f"  {n}/{len(todo)}（{time.time()-st:.0f}秒）", flush=True)
    c = collections.Counter(d['unsat_at'] for d in done.values())
    print('骨組みを保てなくなる長さの分布（None = 決着せず）:', dict(sorted(c.items(), key=lambda x: (x[0] is None, x[0]))))
    und = [(d['sol'], d['max_sat'], d['status']) for d in done.values() if d['unsat_at'] is None]
    print('決着しなかったもの（番号, 同期できた最大の長さ, 状態）:', und[:30])


if __name__ == '__main__':
    main()
